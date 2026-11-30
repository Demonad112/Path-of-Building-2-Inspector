"""No hardcoded user paths, credentials or personal build codes anywhere in the repository."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Built from fragments so this file does not match its own patterns.
FORBIDDEN = {
    "home directory path": re.compile("/" + "home/(?!user/Path)\\w+|/" + "Users/\\w+|[A-Z]:\\\\" + "Users\\\\"),
    "email address": re.compile(r"[\w.+-]+@(?!users\.noreply)[\w-]+\.(?:com|net|org|io|dev)\b"),
    "api key / token": re.compile(
        "(?:" + "sk-[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16}|xox[bap]-[\\w-]{10,}"
        + "|(?:api[_-]?key|secret|password|token)\\s*[:=]\\s*['\"][^'\"\\s]{8,})", re.I),
}
# A real PoB2 share code is a long unbroken base64url run starting with the zlib header (eNp...).
SHARE_CODE = re.compile(r"\beN[a-zA-Z0-9_\-]{200,}={0,2}")


def _tracked_files():
    out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"],
                         cwd=ROOT, capture_output=True, text=True)
    files = [ROOT / p for p in out.stdout.splitlines()] if out.returncode == 0 else list(ROOT.rglob("*"))
    return [p for p in files if p.is_file() and ".git" not in p.parts and p.suffix not in {".png", ".pyc"}]


def test_no_personal_data_or_secrets():
    offenders = []
    for path in _tracked_files():
        if path.name == "test_hygiene.py":
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for label, pattern in FORBIDDEN.items():
            for m in pattern.finditer(text):
                offenders.append(f"{path.relative_to(ROOT)}: {label}: {m.group(0)[:60]}")
        if SHARE_CODE.search(text):
            offenders.append(f"{path.relative_to(ROOT)}: embedded PoB2 share code")
    assert not offenders, "\n".join(offenders)
