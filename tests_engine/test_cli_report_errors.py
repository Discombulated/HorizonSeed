"""Regression tests (2026-12-17 production verification): CLI must fail
cleanly (FAIL + exit 2, no traceback) on unwritable report paths, and
must not silently accept duplicate/empty feasibility capacity names
(the later value silently overwrote the earlier one)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.cli import main as cli_main  # noqa: E402


def test_analyse_unwritable_report_path_fails_cleanly(tmp_path, capsys):
    src = tmp_path / "a.txt"
    src.write_text("Capacity is 40 units per year.\n", encoding="utf-8")
    rc = cli_main(["analyse", str(src),
                   "--html", str(tmp_path / "no-such-dir" / "r.html"),
                   "--json", str(tmp_path / "r.json")])
    assert rc == 2
    assert "FAIL:" in capsys.readouterr().err


def test_feasibility_duplicate_capacity_rejected(capsys):
    rc = cli_main(["feasibility", "--target", "100",
                   "--capacity", "supply=40", "--capacity", "supply=90"])
    assert rc == 2
    assert "duplicate capacity" in capsys.readouterr().err


def test_feasibility_empty_capacity_name_rejected(capsys):
    rc = cli_main(["feasibility", "--target", "100", "--capacity", "=40"])
    assert rc == 2
    assert "non-empty" in capsys.readouterr().err


def test_feasibility_missing_equals_rejected(capsys):
    rc = cli_main(["feasibility", "--target", "100", "--capacity", "supply"])
    assert rc == 2
    assert "FAIL:" in capsys.readouterr().err
