"""The three skill folders must be self-contained and in sync with src/pob2_workbench."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"


def test_vendored_copies_are_up_to_date():
    proc = subprocess.run([sys.executable, str(ROOT / "tools" / "sync_skills.py"), "--check"],
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout


@pytest.mark.parametrize("skill", ["pob2-decoder", "pob2-inspector", "pob2-workbench"])
def test_skill_folder_is_importable_standalone(skill):
    text = (SKILLS / skill / "SKILL.md").read_text()
    assert text.startswith("---\nname: " + skill + "\n")
    assert "description:" in text.split("---")[1]


def _run_isolated(script: Path, *args: str, cwd: Path):
    """Run a skill script with only its own folder available (no repo src/ on the path)."""
    return subprocess.run([sys.executable, "-I", str(script), *args], capture_output=True, text=True,
                          cwd=cwd, env={"PATH": ""})


def test_decoder_skill_runs_standalone(tmp_path, synthetic_code):
    code = tmp_path / "code.txt"
    code.write_text(synthetic_code)
    proc = _run_isolated(SKILLS / "pob2-decoder/scripts/decode_pob2.py", "--file", str(code), cwd=tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "# Level 80 Witch" in proc.stdout and "Controlled Destruction" in proc.stdout


def test_decoder_skill_json_and_truncation(tmp_path, synthetic_code):
    code = tmp_path / "code.txt"
    code.write_text(synthetic_code[: int(len(synthetic_code) * 0.7)])
    proc = _run_isolated(SKILLS / "pob2-decoder/scripts/decode_pob2.py", "--file", str(code), "--format", "json", cwd=tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "Truncated" in proc.stdout


def test_inspector_skill_xml_only(tmp_path, synthetic_code):
    code = tmp_path / "code.txt"
    code.write_text(synthetic_code)
    proc = _run_isolated(SKILLS / "pob2-inspector/scripts/pob2_inspect.py", "--file", str(code), cwd=tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "XML-only mode" in proc.stdout


def test_workbench_skill_help(tmp_path):
    proc = _run_isolated(SKILLS / "pob2-workbench/scripts/pob2_workbench.py", "--help", cwd=tmp_path)
    assert proc.returncode == 0 and "--apply-best" in proc.stdout
