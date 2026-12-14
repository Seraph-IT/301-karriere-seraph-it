"""Variable href in den Hugo-Vorlagen nur mit Begruendung (Semgrep var-in-href, DEV-00290).

Hugo rendert mit html/template: href wird nach Kontext maskiert, javascript:-Adressen werden
ersetzt. Die Werte kommen aus hugo.toml oder sind Permalinks. Jede Zeile mit href="{{ ... }}"
traegt deshalb einen Hugo-Kommentar {{/* nosemgrep: <regel> -- <Grund> */}}.
"""

import pathlib
import re

WURZEL = pathlib.Path(__file__).resolve().parents[1]
HREF = re.compile(r'href="\{\{[^}]*\}\}"')  # Wert besteht nur aus der Variablen, wie in der Regel
KOMMENTAR = re.compile(
    r"\{\{/\* nosemgrep: generic\.html-templates\.security\.var-in-href\.var-in-href -- [^*]{10,} \*/\}\}"
)


def _verstoesse(text):
    fehler = []
    for nr, zeile in enumerate(text.splitlines(), 1):
        if HREF.search(zeile) and not KOMMENTAR.search(zeile):
            fehler.append(nr)
        if "{{/*" in zeile and "*/}}" not in zeile:
            fehler.append(nr)
    return fehler


def test_variable_href_sind_begruendet():
    alle = []
    for p in sorted((WURZEL / "layouts").rglob("*.html")):
        alle += [f"{p.relative_to(WURZEL).as_posix()}:{z}" for z in _verstoesse(p.read_text(encoding="utf-8"))]
    assert alle == []


def test_pruefung_erkennt_fehlende_begruendung():
    assert _verstoesse('<a href="{{ .Permalink }}">x</a>\n') == [1]
    gut = ('<a href="{{ .Permalink }}">x</a>{{/* nosemgrep: generic.html-templates.security.'
           'var-in-href.var-in-href -- Hugo-Permalink, maskiert */}}\n')
    assert _verstoesse(gut) == []
    assert _verstoesse('<a href="/jobs/">x</a>\n') == []
    assert _verstoesse('<a href="{{ .Site.BaseURL }}jobs/">x</a>\n') == []
    assert _verstoesse("{{/* offen\n") == [1]
