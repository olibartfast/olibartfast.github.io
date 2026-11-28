# Francesco Oliva — personal site and blog

The source for [olibartfast.ninja](https://olibartfast.ninja): a personal
portfolio and long-form engineering blog about computer vision, machine
learning, GPU computing, C++, build systems, and AI-assisted development.

The site is intentionally small: static HTML, hand-written CSS, and a single
TypeScript entry point with no runtime dependencies. There is no site generator
or template layer — the pages in this repository are the source.

The original layout was based on
[Sergey Panfilov's personal site](https://github.com/se-panfilov/se-panfilov.github.io).

## Structure

| Path | What it is |
| --- | --- |
| `index.html` | Landing page |
| `blog/index.html` | Post index — cards are hand-maintained |
| `blog/*.html` | The posts themselves |
| `css/site.css` | Landing page + blog index |
| `css/main.css` | Article pages |
| `src/main.ts` | Site behaviour (source of truth) |
| `js/main.js`, `js/main.js.map` | Committed TypeScript build output |
| `blog/rss.xml` | Generated RSS feed (Substack import source) — do not hand-edit |
| `scripts/build-rss.py` | Rebuilds `blog/rss.xml` from `blog/index.html` + `blog/*.html` |
| `CNAME` | Custom domain used by GitHub Pages |
| `.travis.yml` | Type-check and build validation |

## Local development

Node.js LTS and npm are the only build requirements. Python is optional and is
used by the convenience command for the local static server.

```bash
npm ci
npm run build       # compile src/*.ts into js/*.js and source maps
npm run serve       # preview at http://localhost:8080
```

Useful commands while editing:

```bash
npm run watch       # recompile TypeScript on save
npm run typecheck   # validate without emitting files
npm run build:rss   # rebuild blog/rss.xml from blog/index.html + posts
npm test            # current test suite (an alias for typecheck)
```

Edit `src/main.ts`, not the generated files in `js/`. Run `npm run build` and
commit the source, JavaScript, and source map together.

## Design

Cyberpunk terminal palette: near-black ground, cyan primary, magenta secondary.
Every colour, font and spacing step is a custom property on `:root` in
`css/site.css`. Article pages never load that file, so `css/main.css` declares
its own copy of the same handful of tokens at the top — **the two sets are
duplicated and must be changed together**, or the blog will drift from the
landing page.

Article pages carry a second styling layer at the bottom of `css/main.css`,
scoped under `.blog-scrollable-content`. That scoping is deliberate: every post
has an inline `<style>` block left over from the original theme, still using a
grey/bootstrap-blue palette. The scoped selectors outrank them, so posts pick up
the current design without rewriting every article. **If a rule mysteriously
does nothing on a post page, check that post's inline block first.**

Motion is opt-out. `src/main.ts` injects an `FX:ON` / `FX:OFF` control into the
nav (or the article back-button row) that writes `data-fx` on `<html>` and
persists the choice; `prefers-reduced-motion` turns effects off by default.
Scanlines, the nav beam and the title glitch all key off that attribute, so
anything animated you add should too.

## Publishing a post

1. Copy an existing file in `blog/` — they share one skeleton: `body.blog-page`,
   `.blog-view-wrapper` containing the back button and
   `.blog-scrollable-content`, followed by
   `<script type="module" src="../js/main.js"></script>`.
2. Set the document title, description, visible metadata, and article content.
   If syntax highlighting is needed, load only the Prism language components
   used by the post.
3. Add a card to `blog/index.html`. Keep the three most recent posts in the
   teaser grid in `index.html`.
4. Run `npm test` and `npm run build`, then `npm run build:rss` to regenerate
   the feed from the index cards (dates/excerpts) and article bodies. Commit
   the new post, both index files, and `blog/rss.xml` together.
5. Preview the page locally and check both wide and narrow layouts.

Substack is a manual mirror: `blog/rss.xml` is only the import source at
`https://olibartfast.ninja/blog/rss.xml`. New posts do not auto-sync —
re-run `Settings → Import/Export → Import posts` in Substack or cross-post
the single article.

## Deployment

GitHub Pages serves the repository from `master` using the domain in `CNAME`.
Although Pages runs Jekyll, the HTML files have no front matter and pass through
unchanged; the theme in `_config.yml` is therefore not applied. Merging or
pushing a finished change to `master` publishes it. The Travis CI configuration
defines a job that runs the TypeScript type-check and build.

## License

Released under the [MIT License](LICENSE).
