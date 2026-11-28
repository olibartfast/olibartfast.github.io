#!/usr/bin/env python3
"""Rebuild blog/rss.xml from local blog/*.html + blog/index.html.

Source of truth for dates/excerpts is blog/index.html cards
(card-kicker date + card-body excerpt), matching what readers see.
Post bodies are extracted from each article file, links made absolute.

Usage:
    python3 scripts/build-rss.py
Run from repo root. No third-party deps (stdlib only).
"""
import re
import html as ihtml
from pathlib import Path
from datetime import datetime, timezone
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
BLOG_DIR = ROOT / "blog"
INDEX = BLOG_DIR / "index.html"
OUT = BLOG_DIR / "rss.xml"

BASE = "https://olibartfast.ninja"
BLOG_BASE = BASE + "/blog/"


def strip_tags(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s).strip()


def parse_index(index_html: str):
    """Return list of (slug, human_date, card_title, card_excerpt) in page order."""
    cards = []
    pat = re.compile(
        r'<a\s+href="([^"]+\.html)"[^>]*class="[^"]*card[^"]*"[^>]*>.*?'
        r'<div\s+class="card-kicker">(.*?)</div>.*?'
        r'<div\s+class="card-title">(.*?)</div>.*?'
        r'<p\s+class="card-body">(.*?)</p>',
        re.S,
    )
    for m in pat.finditer(index_html):
        slug, human, title, excerpt = (
            m.group(1).strip(),
            strip_tags(m.group(2)),
            strip_tags(m.group(3)),
            strip_tags(m.group(4)),
        )
        # skip external links; only local blog files
        if "/" in slug or slug.startswith("http"):
            continue
        cards.append((slug, human, title, excerpt))
    return cards


def parse_human_date(human: str) -> datetime:
    # e.g. "November 17, 2026"
    dt = datetime.strptime(human.strip(), "%B %d, %Y")
    return dt.replace(hour=12, minute=0, second=0, tzinfo=timezone.utc)


def absolutize(html_content: str, page_url: str) -> str:
    def repl(m):
        attr, quote, val = m.group(1), m.group(2), m.group(3)
        if val.startswith(("http://", "https://", "mailto:", "data:")):
            return m.group(0)
        if val.startswith("#"):
            return f'{attr}={quote}{page_url}{val}{quote}'
        if val.startswith("/"):
            return f'{attr}={quote}{BASE}{val}{quote}'
        if val.startswith("../"):
            v = val
            while v.startswith("../"):
                v = v[3:]
            return f'{attr}={quote}{BASE}/{v}{quote}'
        return f'{attr}={quote}{BLOG_BASE}{val}{quote}'

    return re.sub(r'(href|src)=("|\')(.*?)\2', repl, html_content)


def extract_div_inner_by_class(html_text: str, marker: str) -> str | None:
    """Find first <div ... class="...marker..."> and return its inner HTML."""
    start_pat = re.compile(
        r'<div[^>]*class="[^"]*' + re.escape(marker) + r'[^"]*"[^>]*>', re.I
    )
    m = start_pat.search(html_text)
    if not m:
        return None
    pos = m.end()
    depth = 1
    tag_pat = re.compile(r"<(/?)div\b[^>]*>", re.I)
    for tm in tag_pat.finditer(html_text, pos):
        if tm.group(1) == "/":
            depth -= 1
        else:
            depth += 1
        if depth == 0:
            return html_text[pos : tm.start()]
    return None


def clean_old_container(inner: str) -> str:
    # remove scripts/styles, back button, h1, post-meta lines, first hr
    inner = re.sub(r"<script.*?</script>", "", inner, flags=re.S | re.I)
    inner = re.sub(r"<style.*?</style>", "", inner, flags=re.S | re.I)
    inner = re.sub(
        r'<a[^>]*class="[^"]*blog-back-button[^"]*"[^>]*>.*?</a>',
        "",
        inner,
        flags=re.S | re.I,
    )
    inner = re.sub(r"<h1[^>]*>.*?</h1>", "", inner, flags=re.S | re.I, count=1)
    inner = re.sub(
        r'<p\s+class="post-meta">.*?</p>', "", inner, flags=re.S | re.I
    )
    inner = re.sub(r"<hr[^>]*>", "", inner, count=1)
    return inner.strip()


def extract_post(blog_file: Path):
    h = blog_file.read_text(encoding="utf-8", errors="ignore")
    m_title = re.search(r"<title>(.*?)</title>", h, re.S | re.I)
    full_title = ihtml.unescape(m_title.group(1).strip()) if m_title else blog_file.name
    title = re.sub(r"\s*-\s*Francesco Oliva\s*$", "", full_title).strip()

    m_desc = re.search(
        r'<meta\s+name="description"\s+content="(.*?)"', h, re.S | re.I
    )
    meta_desc = ihtml.unescape(m_desc.group(1)).strip() if m_desc else ""

    subtitle = ""
    for mm in re.finditer(r'<p\s+class="post-meta">(.*?)</p>', h, re.S | re.I):
        txt = strip_tags(mm.group(1))
        if "Posted on" in txt or "Read time" in txt or "Tags:" in txt:
            continue
        if txt:
            subtitle = txt
            break

    m_art = re.search(
        r'<article\s+class="blog-content">(.*?)</article>', h, re.S | re.I
    )
    if m_art:
        body = m_art.group(1).strip()
    else:
        inner = extract_div_inner_by_class(h, "blog-scrollable-content")
        if inner is None:
            raise ValueError(f"no article container in {blog_file.name}")
        body = clean_old_container(inner)
    return title, meta_desc, subtitle, body


def main() -> None:
    index_html = INDEX.read_text(encoding="utf-8", errors="ignore")
    cards = parse_index(index_html)
    if not cards:
        raise SystemExit("no cards found in blog/index.html")

    posts = []
    for slug, human, card_title, card_excerpt in cards:
        f = BLOG_DIR / slug
        if not f.exists():
            print(f"SKIP missing file: {slug}")
            continue
        title, meta_desc, subtitle, body = extract_post(f)
        # Prefer on-page <title> but fall back to card title
        if not title:
            title = card_title
        if not subtitle:
            subtitle = meta_desc or card_excerpt
        dt = parse_human_date(human)
        iso = dt.strftime("%Y-%m-%d")
        pub_rfc = dt.strftime("%a, %d %b %Y %H:%M:%S +0000")
        page_url = BLOG_BASE + slug
        body_abs = absolutize(body, page_url)
        posts.append(
            {
                "slug": slug,
                "url": page_url,
                "title": title,
                "subtitle": subtitle,
                "desc": card_excerpt or meta_desc or subtitle,
                "human": human,
                "iso": iso,
                "pub_rfc": pub_rfc,
                "dt": dt,
                "body": body_abs,
            }
        )
        print(f"{iso} | {title[:60]} | len={len(body_abs)}")

    for p in posts:
        assert len(p["body"]) > 500, f"body too short for {p['slug']}"

    posts_sorted = sorted(posts, key=lambda p: p["dt"], reverse=True)
    items = []
    for p in posts_sorted:
        content = p["body"].replace("]]>", "]]&gt;")
        items.append(
            "    <item>\n"
            f'      <title>{escape(p["title"])}</title>\n'
            f'      <link>{p["url"]}</link>\n'
            f'      <guid isPermaLink="true">{p["url"]}</guid>\n'
            f'      <pubDate>{p["pub_rfc"]}</pubDate>\n'
            "      <dc:creator>Francesco Oliva</dc:creator>\n"
            f'      <description>{escape(p["desc"])}</description>\n'
            f"      <content:encoded><![CDATA[{content}]]></content:encoded>\n"
            "    </item>"
        )

    rss = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
        "  <channel>\n"
        "    <title>Francesco Oliva - Notes on ML &amp; CV</title>\n"
        f"    <link>{BLOG_BASE}index.html</link>\n"
        "    <description>Thoughts and explorations in Computer Vision, "
        "Machine Learning, C++, and more.</description>\n"
        "    <language>en-us</language>\n"
        f"    <lastBuildDate>{posts_sorted[0]['pub_rfc']}</lastBuildDate>\n"
        + "\n".join(items)
        + "\n  </channel>\n</rss>\n"
    )
    OUT.write_text(rss, encoding="utf-8")

    import xml.etree.ElementTree as ET

    ET.fromstring(rss.encode("utf-8"))
    print(f"Wrote {OUT} ({len(rss)} bytes, {len(posts_sorted)} items)")


if __name__ == "__main__":
    main()
