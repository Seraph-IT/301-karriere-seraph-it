"""Haelt fest, dass jede Kopie des Helfers _urlopen nur http und https durchlaesst (B310, Erlaubnisliste statt Sperrliste)."""
import ast
import pathlib
import unittest
import urllib.parse
import urllib.request
from unittest import mock

WURZEL = pathlib.Path(__file__).resolve().parents[1]
AUSLASSEN = {".git", "node_modules", ".venv", "venv", "__pycache__", ".tox"}


def _helfer_dateien():
    for p in sorted(WURZEL.rglob("*.py")):
        if AUSLASSEN.intersection(p.relative_to(WURZEL).parts) or p.resolve() == pathlib.Path(__file__).resolve():
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        if "def _urlopen(" not in text:
            continue
        knoten = _knoten(text)
        if knoten is not None and "urllib.request.urlopen" in (ast.get_source_segment(text, knoten) or ""):
            yield p, text


def _knoten(text):
    return next((n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef) and n.name == "_urlopen"), None)


def _helfer(text):
    knoten = _knoten(text)
    ns = {"urllib": urllib}
    exec(compile(ast.Module(body=[knoten], type_ignores=[]), "<_urlopen>", "exec"), ns)  # nosec B102 -- nur die Funktionsdefinition _urlopen aus dem eigenen Repo, Gegenstand des Tests
    return ns["_urlopen"]


class UrlopenSchemaTest(unittest.TestCase):
    def test_helfer_gefunden(self):
        self.assertTrue(list(_helfer_dateien()), "kein _urlopen-Helfer gefunden")

    def test_nur_http_und_https(self):
        for p, text in _helfer_dateien():
            f = _helfer(text)
            name = str(p.relative_to(WURZEL))
            with mock.patch.object(urllib.request, "urlopen", return_value="durch") as stub:
                for boese in ("file:///etc/passwd", "FILE:///etc/passwd", "/etc/passwd", "jar:file:///x.jar!/", "gopher://h/"):
                    with self.subTest(datei=name, url=boese), self.assertRaises(ValueError):
                        f(boese, timeout=5)
                self.assertEqual(stub.call_count, 0, name)
            with mock.patch.object(urllib.request, "urlopen", return_value="ok") as stub:
                self.assertEqual(f("https://example.org/x", timeout=5), "ok", name)
                self.assertEqual(f(urllib.request.Request("HTTPS://example.org/y"), timeout=5), "ok", name)
                self.assertEqual(stub.call_count, 2, name)


if __name__ == "__main__":
    unittest.main()
