import os
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pob2_workbench.codec import encode_pob_code  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def synthetic_xml() -> str:
    return (FIXTURES / "synthetic_build.xml").read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def synthetic_code(synthetic_xml) -> str:
    return encode_pob_code(synthetic_xml)


@pytest.fixture(scope="session")
def engine_dir():
    """A bootstrapped PathOfBuilding-PoE2 checkout, or skip when LuaJIT/git/network are unavailable."""
    from pob2_workbench.engine import DEFAULT_ENGINE_DIR, EngineError, ensure_engine

    if not shutil.which("luajit"):
        pytest.skip("luajit is not installed")
    if not shutil.which("git") and not (Path(DEFAULT_ENGINE_DIR) / "src" / "HeadlessWrapper.lua").exists():
        pytest.skip("git is not installed")
    try:
        return str(ensure_engine(os.environ.get("POB2_ENGINE_DIR") or DEFAULT_ENGINE_DIR))
    except EngineError as exc:
        pytest.skip(f"PathOfBuilding-PoE2 engine unavailable: {exc}")
