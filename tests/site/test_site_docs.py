"""Check the handbook pages rendered for the project website."""

import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from scripts.build_site_docs import DOCS, REPO, build, navigation, render, rewrite


class Page(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.ids = set()
        self.links = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if "id" in values:
            self.ids.add(values["id"])
        if tag == "a":
            self.links.append(values["href"])


class SiteDocsTests(unittest.TestCase):
    def test_every_guide_is_published_with_working_links(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "docs"
            self.assertEqual(build(out), len(list(DOCS.glob("*.md"))))
            pages = {p.name: Page(p.read_text()) for p in out.glob("*.html")}
        self.assertEqual(
            set(pages),
            {
                "index.html" if p.stem == "README" else f"{p.stem}.html"
                for p in DOCS.glob("*.md")
            },
        )
        for name, page in pages.items():
            for href in page.links:
                if href.startswith(("http://", "https://", "mailto:", "../index.html")):
                    continue
                with self.subTest(page=name, href=href):
                    target, _, fragment = href.partition("#")
                    self.assertIn(target or name, pages)
                    if fragment:
                        self.assertIn(fragment, pages[target or name].ids)

    def test_links_go_to_site_pages_or_github(self):
        pages = {"README.md", "policy.md"}
        cases = {
            "policy.md#grants": "policy.html#grants",
            "README.md": "index.html",
            "#local": "#local",
            "https://example.org/a.md": "https://example.org/a.md",
            "../SECURITY.md": f"{REPO}/blob/main/SECURITY.md",
            "../db/": f"{REPO}/tree/main/db",
            "agent-registry.json": f"{REPO}/blob/main/docs/agent-registry.json",
        }
        for href, expected in cases.items():
            with self.subTest(href=href):
                self.assertEqual(rewrite(href, pages), expected)

    def test_markdown_cannot_inject_html(self):
        title, body, diagrams = render(
            "# A <b>\n<script>x</script>\n\n[x](javascript:x)\n\n"
            "```mermaid\nA --> B<script>\n```\n",
            set(),
        )
        self.assertTrue(diagrams)
        self.assertNotIn("<script", body)
        self.assertNotIn('href="javascript', body)
        self.assertIn('<pre class="mermaid">A --&gt; B&lt;script&gt;', body)
        self.assertEqual(title, "A <b>")

    def test_navigation_marks_the_current_page(self):
        nav = navigation(
            "# Handbook\n## One\n\n- [A & B](a.md)\n- [Web](https://example.org)\n",
            "a.md",
            {"a.md"},
        )
        self.assertIn('<a href="a.html" aria-current="page">A &amp; B</a>', nav)
        self.assertNotIn("example.org", nav)


if __name__ == "__main__":
    unittest.main()
