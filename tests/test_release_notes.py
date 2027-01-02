"""Release notes come from the changelog section for one exact version."""

import unittest

from scripts.release_notes import ROOT, notes

CHANGELOG = """# Changelog

<!-- towncrier release notes start -->

## [0.2.0] - 2027-02-01

### Breaking

- Changed a setting. (@someone)

---

## [0.2.0a1] - 2027-01-15

### Added

- Added a feature. (@someone)

---
"""


class ReleaseNotesTests(unittest.TestCase):
    def test_returns_only_the_requested_section(self):
        self.assertEqual(
            notes(CHANGELOG, "0.2.0"),
            "### Breaking\n\n- Changed a setting. (@someone)",
        )
        self.assertEqual(
            notes(CHANGELOG, "0.2.0a1"), "### Added\n\n- Added a feature. (@someone)"
        )

    def test_missing_or_empty_section_is_refused(self):
        empty = "## [0.3.0] - 2027-03-01\n\n---\n"
        for text, version in (
            (CHANGELOG, "0.2"),
            (CHANGELOG, "9.9.9"),
            (empty, "0.3.0"),
        ):
            with self.subTest(version=version), self.assertRaises(ValueError):
                notes(text, version)

    def test_snapshot_has_no_changelog_section(self):
        self.assertIn("snapshot", notes(CHANGELOG, "0.3.0.dev1").lower())

    def test_published_version(self):
        text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        result = notes(text, "0.1.0a1")
        self.assertTrue(result.startswith("### Breaking"))
        self.assertIn("### Security", result)


if __name__ == "__main__":
    unittest.main()
