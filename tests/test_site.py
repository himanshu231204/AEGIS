"""Keep facts shown on the project website in step with the repository."""

import re
import unittest
from pathlib import Path

from mutex_ai.safety import REQUIRED

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "site/app.js").read_text()


class SiteTests(unittest.TestCase):
    def test_handbook_lists_every_indexed_guide(self):
        index = (ROOT / "docs/README.md").read_text()
        guides = re.findall(r"^- .*\]\(([\w-]+\.md)\)$", index, re.M)
        self.assertTrue(guides)
        self.assertEqual(re.findall(r"\['[^']+', '([\w-]+\.md)'\]", APP), guides)

    def test_mandatory_guards_match_the_enforced_plugins(self):
        block = re.search(r"MANDATORY_GUARDS = \[(.*?)\];", APP, re.S).group(1)
        names = [n.replace(" ", "") for n in re.findall(r"'([^']+)'", block)]
        self.assertEqual(
            names, [plugin.__name__.removesuffix("Plugin") for plugin in REQUIRED]
        )


if __name__ == "__main__":
    unittest.main()
