"""Locate runtime data in a source checkout or an installed package."""

from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
BUNDLE = PACKAGE / "_data"
INSTALLED = BUNDLE.is_dir()
# Registry, model routes, role instructions and SQL. Reviewed, read-only files.
DATA = BUNDLE if INSTALLED else PACKAGE.parent
# Local .env and .mutex-ai. Never read or write these inside site-packages.
WORK = Path.cwd() if INSTALLED else PACKAGE.parent
