"""Check the changelog entry rules and that Towncrier renders every entry."""

import re
import subprocess
import sys
import unittest

from scripts.check_changelog import (
    DIRECTORY,
    ROOT,
    SUPPORT,
    check_entries,
    credits_author,
    entry_types,
)


class ChangelogTests(unittest.TestCase):
    def test_entry_names_and_credit(self):
        good = "Fixed a lease. (#1) (@some-user)\n"
        valid = {"lease.fixed.md": good, "12.security.2.md": good}
        self.assertEqual(check_entries(valid, entry_types()), [])
        invalid = {
            "lease.md": good,
            "lease.bugfix.md": good,
            "nested/lease.fixed.md": good,
            "lease.fixed.txt": good,
            "no-credit.fixed.md": "Fixed a lease.\n",
            "credit-first.fixed.md": "(@some-user) Fixed a lease.\n",
            "only-credit.fixed.md": "(@some-user)\n",
            "empty.fixed.md": "",
        }
        self.assertEqual(len(check_entries(invalid, entry_types())), len(invalid))

    def test_author_must_match_exactly(self):
        entries = {"a.fixed.md": "Fixed a lease. (@Some-User)\n"}
        self.assertTrue(credits_author(entries, "some-user"))
        self.assertFalse(credits_author(entries, "user"))
        self.assertFalse(credits_author({}, "some-user"))

    def test_guide_lists_the_configured_types(self):
        guide = (ROOT / DIRECTORY / "README.md").read_text()
        self.assertEqual(re.findall(r"^\| `(\w+)` \|", guide, re.M), entry_types())

    def test_towncrier_renders_every_entry(self):
        command = [sys.executable, "-m", "towncrier", "build", "--draft"]
        draft = subprocess.run(
            [*command, "--version", "preview"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        for path in (ROOT / DIRECTORY).iterdir():
            if path.name not in SUPPORT:
                self.assertIn(f"- {path.read_text().strip()}", draft)


if __name__ == "__main__":
    unittest.main()
