"""Regression guard for the 26.12.2 vendored-package cleanup.

The 26.12.2 release removed seven vendored packages. These tests fail if any
of them come back or get imported again.

Only ``pathlib`` and ``re`` are used on purpose: the guard reads the source
tree as text and never imports the add-on, so it stays independent of the
Anki mock and of the modules it is guarding.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ADDON_DIR = REPO_ROOT / "superfreetts_addon"
EXTERNAL_DIR = REPO_ROOT / "external"

# Vendored packages deleted in 26.12.2.
REMOVED_VENDORED = [
    "databind",
    "nr",
    "typeapi",
    "dateutil",
    "deprecated",
    "wrapt",
    "six.py",
]

# Same list expressed as importable module names ("six.py" -> "six").
REMOVED_MODULES = ["databind", "nr", "typeapi", "dateutil", "deprecated", "wrapt", "six"]

IMPORT_LINE = re.compile(r"^\s*(?:from|import)\s")


def _addon_python_files():
    return sorted(ADDON_DIR.rglob("*.py"))


def _scan(pattern, only_import_lines=False):
    hits = []
    for path in _addon_python_files():
        text = path.read_text(encoding="utf-8", errors="replace")
        for lineno, line in enumerate(text.splitlines(), start=1):
            if only_import_lines and not IMPORT_LINE.match(line):
                continue
            if pattern.search(line):
                hits.append(
                    "{}:{}: {}".format(
                        path.relative_to(REPO_ROOT), lineno, line.strip()
                    )
                )
    return hits


def test_removed_vendored_packages_are_not_reintroduced():
    present = [name for name in REMOVED_VENDORED if (EXTERNAL_DIR / name).exists()]
    assert present == [], "vendored packages deleted in 26.12.2 came back: {}".format(
        present
    )


def test_addon_does_not_import_removed_vendored_packages():
    hits = []
    for module in REMOVED_MODULES:
        # ``package`` or ``package.submodule``, never a longer identifier.
        pattern = re.compile(
            r"(?<![A-Za-z0-9_.])" + re.escape(module) + r"(?![A-Za-z0-9_])"
        )
        hits.extend(_scan(pattern, only_import_lines=True))
    assert hits == [], "imports of removed vendored packages:\n" + "\n".join(hits)
