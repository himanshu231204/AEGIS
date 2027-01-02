"""Regression tests for the offline documentation gate."""

import unittest

from scripts.check_docs import HANDBOOK, check_handbook, check_links, check_settings


class DocumentationTests(unittest.TestCase):
    def test_locations_and_missing_targets(self):
        errors = []
        pages = {
            "docs/a.md": "# Guide\n[bad](b.md)\n[escape](../../README.md)\n[bad](#absent)"
        }
        check_links(pages, set(pages), errors)
        self.assertEqual([e.split(":")[1] for e in errors], ["2", "3", "4"])

    def test_anchors_code_and_reference_definitions(self):
        errors = []
        pages = {
            HANDBOOK: "# Handbook\n[Guide](guide.md#an-example-1)\n[ref]: ../code/a.py\n",
            "docs/guide.md": "# Guide\n## An example\n## An example\n"
            "[ok](#an-example) [web](https://example.org) [dir](../code/)\n"
            "`[ignored](bad.md)`\n~~~md\n[ignored](bad.md)\n~~~",
        }
        indexed = check_links(pages, set(pages) | {"code/a.py"}, errors)
        self.assertEqual(errors, [])
        self.assertIn("docs/guide.md", indexed)

    def test_nested_directory_link_on_any_platform(self):
        errors = []
        pages = {"docs/a.md": "# Guide\n[dir](../code/nested/)"}
        check_links(pages, set(pages) | {"code/nested/a.py"}, errors)
        self.assertEqual(errors, [])

    def test_invalid_structure(self):
        errors = []
        pages = {"docs/test.md": "# One\n# Two\n~~~python"}
        check_links(pages, set(pages), errors)
        self.assertEqual(len(errors), 2)

    def test_missing_required_and_unindexed_pages(self):
        pages = {HANDBOOK: "# Handbook", "docs/new.md": "# New guide"}
        errors = check_handbook(pages, set(pages))
        self.assertIn("docs/deployment.md: missing required page", errors)
        self.assertIn("docs/new.md: add a link in docs/README.md", errors)

    def test_runtime_table(self):
        source = "class Settings:\n    zone: str\n"
        table = "## Runtime settings\n| MUTEX_AI_ZONE | operations |\n"
        errors = []
        check_settings(source, table + "## Test-only\n| MUTEX_AI_TEST | x |", errors)
        self.assertEqual(errors, [])
        for bad in (
            "",
            table + "| MUTEX_AI_ZONE | lab |",
            table + "| MUTEX_AI_NEW | x |",
        ):
            with self.subTest(bad=bad):
                errors = []
                check_settings(source, bad, errors)
                self.assertTrue(errors)
