import json
import subprocess
import sys
from pathlib import Path

import pytest

from pob2_workbench.cli import main

ROOT = Path(__file__).resolve().parents[1]


def test_no_calc_report(tmp_path, synthetic_code, capsys):
    code_file = tmp_path / "code.txt"
    code_file.write_text(synthetic_code)
    out = tmp_path / "report.md"
    raw = tmp_path / "build.xml"
    assert main(["--file", str(code_file), "--no-calc", "--out-md", str(out), "--raw-xml", str(raw)]) == 0
    text = out.read_text()
    assert text.startswith("# Level 80 Witch")
    assert "XML-only mode" in text
    assert raw.read_text().lstrip().startswith("<?xml") or raw.read_text().lstrip().startswith("<PathOfBuilding2")
    assert "Report written" in capsys.readouterr().out


def test_json_output(tmp_path, synthetic_code, capsys):
    f = tmp_path / "c.txt"
    f.write_text(synthetic_code)
    assert main(["--file", str(f), "--no-calc", "--format", "json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["build"]["character"]["class"] == "Witch"


def test_stdin_and_raw_xml_input(monkeypatch, synthetic_xml, capsys):
    import io

    monkeypatch.setattr(sys, "stdin", io.StringIO(synthetic_xml))
    assert main(["--file", "-", "--no-calc"]) == 0
    assert "Level 80 Witch" in capsys.readouterr().out


def test_bad_code_is_a_clean_error(tmp_path, capsys):
    f = tmp_path / "bad.txt"
    f.write_text("!!!")
    assert main(["--file", str(f), "--no-calc"]) == 1
    assert "Error:" in capsys.readouterr().err


def test_optimize_requires_engine(tmp_path, synthetic_code, capsys):
    f = tmp_path / "c.txt"
    f.write_text(synthetic_code)
    assert main(["--file", str(f), "--no-calc", "--optimize", "all"]) == 1
    assert "--no-calc" in capsys.readouterr().err


def test_unknown_pass_rejected(tmp_path, synthetic_code, capsys):
    f = tmp_path / "c.txt"
    f.write_text(synthetic_code)
    assert main(["--file", str(f), "--optimize", "bogus"]) == 1


def test_missing_luajit_degrades_to_xml_snapshot(tmp_path, synthetic_code, monkeypatch, capsys):
    monkeypatch.setenv("PATH", str(tmp_path))  # no luajit, no git
    f = tmp_path / "c.txt"
    f.write_text(synthetic_code)
    assert main(["--file", str(f), "--groups"] if False else ["--file", str(f), "--engine-dir", str(tmp_path / "eng")]) == 0
    out = capsys.readouterr().out
    assert "Live per-skill calculation unavailable" in out and "luajit is not installed" in out


def test_module_entry_point(tmp_path, synthetic_code):
    f = tmp_path / "c.txt"
    f.write_text(synthetic_code)
    proc = subprocess.run(
        [sys.executable, "-m", "pob2_workbench", "--file", str(f), "--no-calc"],
        capture_output=True, text=True, env={"PYTHONPATH": str(ROOT / "src"), "PATH": ""},
    )
    assert proc.returncode == 0 and "Level 80 Witch" in proc.stdout
