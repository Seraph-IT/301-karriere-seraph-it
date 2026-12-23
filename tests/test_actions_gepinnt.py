"""Actions nur mit Commit-SHA (Semgrep github-actions-mutable-action-tag).

Ein Tag wie v4 laesst sich umhaengen, ein Commit-SHA nicht. Jede fremde Action in den Workflows
steht deshalb als 'owner/name@<40 Hex-Zeichen> # <Version>'. Neue Tags fallen hier auf.
"""

import pathlib
import re
import unittest

WURZEL = pathlib.Path(__file__).resolve().parents[1]
USES = re.compile(r"^\s*-?\s*uses:\s*['\"]?([^\s'\"#]+)")
SHA = re.compile(r"@[0-9a-f]{40}$")


def _verstoesse(text):
    aus = []
    for nr, zeile in enumerate(text.splitlines(), 1):
        m = USES.match(zeile)
        if not m:
            continue
        ziel = m.group(1)
        if ziel.startswith(("./", "docker://")):
            continue
        if not SHA.search(ziel):
            aus.append(nr)
    return aus


AUSSEN = {".git", "node_modules", ".venv", "venv", "collections"}


def _dateien():
    """Workflows unter .github/, .gitea/, ci/ und allen Ordnern workflows/ (auch Vorlagen)."""
    for p in sorted(WURZEL.rglob("*.y*ml")):
        teile = p.relative_to(WURZEL).parts
        if not p.is_file() or AUSSEN & set(teile):
            continue
        if "workflows" in teile[:-1] or teile[0] in (".github", ".gitea", "ci"):
            yield p


class ActionsGepinntTest(unittest.TestCase):
    def test_alle_actions_haben_commit_sha(self):
        alle = []
        for p in _dateien():
            text = p.read_text(encoding="utf-8", errors="replace")
            alle += [(str(p.relative_to(WURZEL)), z) for z in _verstoesse(text)]
        self.assertEqual(alle, [])

    def test_pruefung_erkennt_tags(self):
        sha = "11d5960a326750d5838078e36cf38b85af677262"
        self.assertEqual(_verstoesse("      - uses: actions/checkout@v4\n"), [1])
        self.assertEqual(_verstoesse("    uses: 'actions/setup-python@main'\n"), [1])
        self.assertEqual(_verstoesse(f"      - uses: actions/checkout@{sha} # v4.4.0\n"), [])
        self.assertEqual(_verstoesse("    uses: ./.github/workflows/hub.yml\n"), [])
        self.assertEqual(_verstoesse("      - uses: docker://alpine:3.20\n"), [])


if __name__ == "__main__":
    unittest.main()
