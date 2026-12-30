"""CI-Trigger (29.12.2026): der Secrets-Scan laeuft bei push auf jeden Branch und bei pull_request,
ci.yml (Lint, Tests) bei push nur auf master und bei pull_request.
YAML 1.1 liest den Schluessel "on" als True; beide Lesarten werden akzeptiert."""
from fnmatch import fnmatch
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

WF = Path(__file__).resolve().parents[1] / ".github" / "workflows"
SCAN = WF / "secrets-scan.yml"
CI = WF / "ci.yml"


def laden(pfad):
    return yaml.safe_load(pfad.read_text(encoding="utf-8"))


def trigger(daten):
    if "on" in daten:
        return daten["on"]
    return daten[True]


def glob_passt(muster, branch):
    # GitHub/Gitea-Filter: '**' passt auf jeden Namen, '*' nicht ueber '/'.
    if muster == "**":
        return True
    if "**" not in muster and "*" in muster:
        return fnmatch(branch, muster) and "/" not in branch
    return fnmatch(branch, muster)


def laeuft_bei_push(daten, branch):
    t = trigger(daten)
    if "push" not in t:
        return False
    push = t["push"] or {}
    muster = push.get("branches")
    if muster is None:
        return True
    return any(glob_passt(m, branch) for m in muster)


def laeuft_bei_pr(daten, basis="master"):
    t = trigger(daten)
    if "pull_request" not in t:
        return False
    pr = t["pull_request"] or {}
    muster = pr.get("branches")
    return muster is None or any(glob_passt(m, basis) for m in muster)


def test_scan_laeuft_bei_push_auf_jeden_branch_und_bei_pr():
    d = laden(SCAN)
    assert trigger(d)["push"]["branches"] == ["**"]
    for branch in ("master", "feature/x", "fix", "renovate/minor-patch"):
        assert laeuft_bei_push(d, branch), branch
    assert laeuft_bei_pr(d)


def test_scan_traegt_gitleaks_und_den_pflicht_status_namen():
    d = laden(SCAN)
    assert d["name"] == "CI"
    jobs = d["jobs"]
    assert list(jobs) == ["gitleaks"]
    assert jobs["gitleaks"]["name"] == "Secrets (gitleaks)"
    text = SCAN.read_text(encoding="utf-8")
    assert "gitleaks" in text and "--redact" in text


def test_ci_laeuft_bei_push_nur_auf_dem_basiszweig_und_bei_pr():
    if not CI.exists():
        pytest.skip("ci.yml hatte nur den Scan und ist entfernt")
    d = laden(CI)
    assert trigger(d)["push"]["branches"] == ["master"]
    assert laeuft_bei_push(d, "master")
    assert laeuft_bei_pr(d)
    assert "gitleaks" not in d["jobs"]


def test_gegenprobe_push_auf_feature_branch_loest_scan_aus_aber_nicht_ci():
    assert laeuft_bei_push(laden(SCAN), "feature/x")
    if CI.exists():
        assert not laeuft_bei_push(laden(CI), "feature/x")


def test_concurrency_wie_ci_und_je_datei_getrennt():
    # concurrency steht wie in ci.yml. Die Gruppe beginnt mit github.workflow, das Gitea auf den Dateinamen setzt;
    # so trennen sich die beiden Workflows, obwohl beide "CI" heissen.
    if not CI.exists():
        pytest.skip("keine ci.yml")
    c_scan = laden(SCAN)["concurrency"]
    assert c_scan == laden(CI)["concurrency"]
    assert c_scan["cancel-in-progress"] is True
    assert str(c_scan["group"]).startswith("${{ github.workflow }}")


def test_yaml_on_als_true_wird_gelesen():
    # Gegenprobe der Hilfsfunktion: PyYAML macht aus "on" den Schluessel True.
    d = yaml.safe_load("on:\n  push:\n    branches: [main]\n")
    assert True in d
    assert laeuft_bei_push(d, "main")
    assert not laeuft_bei_push(d, "feature/x")
