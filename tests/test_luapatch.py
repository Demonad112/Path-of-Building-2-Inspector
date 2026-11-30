import shutil
import subprocess

import pytest

from pob2_workbench.luapatch import needs_patch, patch_lua_source

CASES = {
    "compound assign": ("count += 1", "count = count + (1)"),
    "compound minus": ("limit.count -= count", "limit.count = limit.count - (count)"),
    "indexed assign": ("t[i + 1] *= 2", "t[i + 1] = t[i + 1] * (2)"),
    "concat assign": ('url ..= "/" .. league', 'url = url .. ("/" .. league)'),
    "lambda": ("local f = |a, b| -> a + b", "local f = function(a, b) return a + b end"),
    "optional chain": ("local x = gem.gemData?.gameId", "local x = (gem.gemData and gem.gemData.gameId)"),
    "optional index": ("local t = SkillType?.[map[k]]", "local t = (SkillType and SkillType[map[k]])"),
}


@pytest.mark.parametrize("name", CASES)
def test_constructs_are_rewritten(name):
    src, expected = CASES[name]
    out = patch_lua_source(src + "\n")
    assert expected in out
    assert not needs_patch(out)


def test_rhs_is_parenthesised_to_keep_precedence():
    # `a -= b + c` must subtract the whole sum, not (a - b) + c
    assert "a = a - (b + c)" in patch_lua_source("a -= b + c\n")


def test_inline_block_keywords_end_the_expression():
    out = patch_lua_source('if c == "{" then depth += 1 elseif c == "}" then depth -= 1 end\n')
    assert "depth = depth + (1) elseif" in out and "depth = depth - (1) end" in out


def test_strings_and_comments_are_left_alone():
    src = 'local s = "a += 1 and x?.y"  -- n += 1 and |a| -> a\nlocal t = [[ z -= 1 ]]\n'
    assert patch_lua_source(src) == src


def test_continue_becomes_goto_with_unique_label():
    src = (
        "for i = 1, 3 do\n"
        "  if i == 2 then continue end\n"
        "  for j = 1, 2 do\n"
        "    if j == 1 then continue end\n"
        "    print(i, j)\n"
        "  end\n"
        "end\n"
    )
    out = patch_lua_source(src)
    assert "continue" not in out
    assert out.count("goto __pob2_cont_") == 2
    assert len(set(l for l in out.split() if l.startswith("::__pob2_cont_"))) == 2


def test_existing_goto_continue_is_untouched():
    src = "for i = 1, 3 do\n  if i == 2 then goto continue end\n  ::continue::\nend\n"
    assert patch_lua_source(src) == src


def test_patch_is_idempotent():
    src = "for i = 1, 3 do\n  if i == 2 then continue end\n  n += i\nend\n"
    once = patch_lua_source(src)
    assert patch_lua_source(once) == once


@pytest.mark.skipif(not shutil.which("luajit"), reason="luajit not installed")
def test_patched_code_compiles_and_runs_under_luajit():
    src = (
        "local total, skipped = 0, 0\n"
        "for i = 1, 5 do\n"
        "  if i % 2 == 0 then skipped += 1 continue end\n"
        "  total += i\n"
        "end\n"
        "local cfg = { a = { b = 7 } }\n"
        "local f = |x| -> x * 2\n"
        "local v = cfg.a?.b\n"
        "local missing = cfg.zzz?.b\n"
        "print(total, skipped, f(4), v, tostring(missing))\n"
    )
    out = subprocess.run(
        ["luajit", "-e", patch_lua_source(src)], capture_output=True, text=True, timeout=30
    )
    assert out.returncode == 0, out.stderr
    assert out.stdout.split() == ["9", "2", "8", "7", "nil"]
