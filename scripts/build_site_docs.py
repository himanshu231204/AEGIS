"""Render the engineering handbook in docs/ as pages of the project website."""

import posixpath
import re
import shutil
from html import escape
from pathlib import Path
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt
from markdown_it.token import Token

try:
    from scripts.check_docs import add_anchor
except ModuleNotFoundError:  # Run as a file, with scripts/ on the path.
    from check_docs import add_anchor

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OUT = ROOT / "site/docs"
REPO = "https://github.com/himanshu231204/mutex-ai"
# Pinned with its hash, so a changed CDN file is refused by the browser.
MERMAID = (
    '<script defer src="https://cdn.jsdelivr.net/npm/mermaid@13.0.0/dist/mermaid.min.js"'
    ' integrity="sha384-TxQHtmX41zT7+Usuq2Lc2q3Scx8O5jnvSSzQp9Gc4i6ikEsihcZ8gi3eLehP3b5F" crossorigin="anonymous"></script>'
)
# Raw HTML stays disabled, so Markdown cannot add scripts to the site.
MD = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])

PAGE = """<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title} — mutex-ai</title>
  <link rel="icon" type="image/svg+xml" href="../assets/mutex-ai-logo.svg" />
  <link rel="stylesheet" href="../styles.css" />
  <link rel="stylesheet" href="../docs.css" />
  <script>
    try {{
      if (localStorage.getItem('mutex-ai-theme') === 'light') document.documentElement.setAttribute('data-theme', 'light');
    }} catch (e) {{}}
  </script>
  {mermaid}
  <script defer src="../docs.js"></script>
</head>
<body>
  <a class="skip-link" href="#content">Skip to content</a>
  <header class="topbar">
    <div class="container topbar-inner">
      <a href="../index.html" class="brand" aria-label="mutex-ai home">
        {logo}
        <span class="brand-wordmark">mutex<span class="brand-dash">-</span><span class="brand-ai">ai</span></span>
      </a>
      <div class="topbar-actions">
        <a href="index.html" class="nav-link">Handbook</a>
        <button id="theme-toggle" class="btn btn-secondary btn-sm" type="button">Theme</button>
        <a href="{repo}" class="btn btn-secondary btn-sm">GitHub</a>
      </div>
    </div>
  </header>
  <div class="container doc-layout">
    <details class="doc-nav" open>
      <summary>Handbook pages</summary>
      <nav aria-label="Handbook">
{nav}
      </nav>
    </details>
    <main id="content" class="doc-body">
{body}
      <p class="doc-source"><a href="{repo}/blob/main/docs/{source}">View the source on GitHub</a></p>
    </main>
  </div>
</body>
</html>
"""


def brand_mark() -> str:
    """Reuse the landing page logo, which follows the color theme."""
    home = (ROOT / "site/index.html").read_text(encoding="utf-8")
    match = re.search(r'<svg class="brand-mark".*?</svg>', home, re.S)
    if not match:
        raise SystemExit("site/index.html: brand-mark logo not found")
    return match[0]


def page_name(source: str) -> str:
    return "index.html" if source == "README.md" else source[:-3] + ".html"


def rewrite(href: str, pages: set[str]) -> str:
    """Point handbook links at site pages and other repository links at GitHub."""
    url = urlsplit(href)
    if url.scheme or url.netloc or not url.path:
        return href
    target = posixpath.normpath(posixpath.join("docs", unquote(url.path)))
    fragment = f"#{url.fragment}" if url.fragment else ""
    name = target.removeprefix("docs/")
    if target.startswith("docs/") and name in pages:
        return page_name(name) + fragment
    kind = "tree" if (ROOT / target).is_dir() else "blob"
    return f"{REPO}/{kind}/main/{target}{fragment}"


def text(token: Token) -> str:
    return "".join(
        " " if t.type == "softbreak" else t.content for t in token.children or []
    )


def render(source: str, pages: set[str]) -> tuple[str, str, bool]:
    """Return the title, the HTML body and whether the page has diagrams."""
    tokens = MD.parse(source)
    anchors: set[str] = set()
    title = ""
    diagrams = False
    for index, token in enumerate(tokens):
        if token.type == "heading_open":
            label = text(tokens[index + 1])
            title = title or label
            token.attrSet("id", add_anchor(label, anchors))
        elif token.type == "fence" and token.info.strip() == "mermaid":
            diagrams = True
            token.type = "html_block"
            token.content = f'<pre class="mermaid">{escape(token.content)}</pre>\n'
        for child in token.children or []:
            if child.type == "link_open":
                child.attrSet("href", rewrite(str(child.attrGet("href")), pages))
    body = MD.renderer.render(tokens, MD.options, {})
    body = body.replace("<table>", '<div class="table-wrap"><table>')
    return title, body.replace("</table>", "</table></div>"), diagrams


def navigation(index: str, current: str, pages: set[str]) -> str:
    """Build the sidebar from the section lists in docs/README.md."""
    lines = []
    for section in re.split(r"^## ", index, flags=re.M)[1:]:
        heading, _, rest = section.partition("\n")
        guides = [
            (label, name)
            for label, name in re.findall(r"^- \[(.+?)\]\(([\w-]+\.md)\)$", rest, re.M)
            if name in pages
        ]
        if not guides:
            continue
        lines.append(f"<h2>{escape(heading.strip())}</h2>\n<ul>")
        for label, name in guides:
            mark = ' aria-current="page"' if name == current else ""
            lines.append(
                f'<li><a href="{page_name(name)}"{mark}>{escape(label)}</a></li>'
            )
        lines.append("</ul>")
    return "\n".join(lines)


def build(out: Path = OUT) -> int:
    sources = {p.name: p.read_text(encoding="utf-8") for p in DOCS.glob("*.md")}
    pages = set(sources)
    logo = brand_mark()
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for name, source in sorted(sources.items()):
        title, body, diagrams = render(source, pages)
        html = PAGE.format(
            title=escape(title),
            logo=logo,
            mermaid=MERMAID if diagrams else "",
            nav=navigation(sources["README.md"], name, pages),
            body=body,
            source=name,
            repo=REPO,
        )
        (out / page_name(name)).write_text(html, encoding="utf-8")
    return len(pages)


if __name__ == "__main__":
    print(f"Rendered {build()} handbook pages into {OUT.relative_to(ROOT)}.")
