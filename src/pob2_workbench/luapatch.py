"""Source patches that let stock Linux LuaJIT 2.1 run PathOfBuilding-PoE2.

PoB2 is developed against a customised Lua runtime (SimpleGraphic) that accepts
syntax stock LuaJIT rejects:

* compound assignment: ``+=``  ``-=``  ``*=``  ``/=``  ``..=``
* lambdas:              ``|a, b| -> expr``
* optional chaining:    ``a?.b``  ``a?.[k]``
* ``continue`` statements

``patch_lua_source`` rewrites those constructs into plain Lua 5.1/LuaJIT. It is
string/comment aware (code inside string literals is never touched), idempotent,
and only transforms files that actually contain one of the constructs.
"""

from __future__ import annotations

import re
from typing import List, Tuple

PATCH_VERSION = "2"

_TRIGGER_RE = re.compile(r"[-+*/]=|\.\.=|\?\.|->|\bcontinue\b")


def needs_patch(src: str) -> bool:
    return bool(_TRIGGER_RE.search(src))


def _code_mask(src: str) -> bytearray:
    """Return a mask with 1 for characters that are real code (not strings/comments)."""
    n = len(src)
    mask = bytearray(b"\x01" * n)
    i = 0
    while i < n:
        c = src[i]
        if c == "-" and src.startswith("--", i):
            j = i + 2
            m = re.match(r"\[(=*)\[", src[j:j + 64])
            if m:
                close = "]" + m.group(1) + "]"
                k = src.find(close, j + m.end())
                end = n if k < 0 else k + len(close)
            else:
                k = src.find("\n", j)
                end = n if k < 0 else k
            mask[i:end] = b"\x00" * (end - i)
            i = end
        elif c in "\"'":
            j = i + 1
            while j < n and src[j] != c and src[j] != "\n":
                j += 2 if src[j] == "\\" else 1
            end = min(j + 1, n)
            mask[i:end] = b"\x00" * (end - i)
            i = end
        elif c == "[":
            m = re.match(r"\[(=*)\[", src[i:i + 64])
            if m:
                close = "]" + m.group(1) + "]"
                k = src.find(close, i + m.end())
                end = n if k < 0 else k + len(close)
                mask[i:end] = b"\x00" * (end - i)
                i = end
            else:
                i += 1
        else:
            i += 1
    return mask


def _line_end(src: str, mask: bytearray, start: int) -> int:
    """End of the expression starting at ``start``: newline / ';' / block keyword at bracket depth 0."""
    depth = 0
    i = start
    n = len(src)
    while i < n:
        if not mask[i]:
            i += 1
            continue
        c = src[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                return i
            depth -= 1
        elif depth == 0:
            if c in "\n;":
                return i
            m = re.match(r"(end|else|elseif|until|goto|break)\b", src[i:i + 8])
            if m and (i == 0 or not (src[i - 1].isalnum() or src[i - 1] in "_.:")):
                return i
        i += 1
    return n


_ASSIGN_RE = re.compile(r"([A-Za-z_][\w]*(?:\s*(?:\.\s*[A-Za-z_]\w*|\[[^\]\n]*\]))*)\s*(\.\.|[-+*/])=(?!=)")


def _patch_compound_assign(src: str) -> str:
    out: List[str] = []
    pos = 0
    mask = _code_mask(src)
    for m in _ASSIGN_RE.finditer(src):
        if m.start() < pos or not mask[m.start()] or not mask[m.end() - 1]:
            continue
        lhs, op = m.group(1), m.group(2)
        # Skip comparison-like false positives such as `a ~= b` (op set excludes '~').
        rhs_start = m.end()
        rhs_end = _line_end(src, mask, rhs_start)
        rhs = src[rhs_start:rhs_end].strip()
        out.append(src[pos:m.start()])
        out.append(f"{lhs} = {lhs} {op} ({rhs}) ")
        pos = rhs_end
    out.append(src[pos:])
    return "".join(out)


_LAMBDA_RE = re.compile(r"\|([^|\n]*)\|\s*->\s*")


def _patch_lambdas(src: str) -> str:
    out: List[str] = []
    pos = 0
    mask = _code_mask(src)
    for m in _LAMBDA_RE.finditer(src):
        if m.start() < pos or not mask[m.start()]:
            continue
        body_start = m.end()
        body_end = _line_end(src, mask, body_start)
        body = src[body_start:body_end].strip()
        out.append(src[pos:m.start()])
        out.append(f"function({m.group(1).strip()}) return {body} end ")
        pos = body_end
    out.append(src[pos:])
    return "".join(out)


_OPT_RE = re.compile(r"([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\?\.")
_IDENT_RE = re.compile(r"[A-Za-z_]\w*")


def _balanced_bracket_end(src: str, start: int) -> int:
    """Index just past the ``]`` matching the ``[`` at ``start`` (or -1)."""
    depth = 0
    for i in range(start, len(src)):
        if src[i] == "[":
            depth += 1
        elif src[i] == "]":
            depth -= 1
            if depth == 0:
                return i + 1
        elif src[i] == "\n":
            return -1
    return -1


def _chain_end(src: str, start: int) -> int:
    """End of the access chain (``.name`` / ``[expr]`` segments) that begins at ``start``."""
    i = start
    first = True
    while i < len(src):
        if src[i] == "[":
            j = _balanced_bracket_end(src, i)
            if j < 0:
                break
            i = j
        elif src[i] == "." and not src.startswith("..", i) and not first:
            m = _IDENT_RE.match(src, i + 1)
            if not m:
                break
            i = m.end()
        elif first:
            m = _IDENT_RE.match(src, i)
            if not m:
                break
            i = m.end()
        else:
            break
        first = False
    return i


def _patch_optional_chaining(src: str) -> str:
    for _ in range(4):  # nested chains like a?.b?.c collapse over a few passes
        mask = _code_mask(src)
        parts: List[str] = []
        pos = 0
        for m in _OPT_RE.finditer(src):
            if m.start() < pos or not mask[m.start()]:
                continue
            end = _chain_end(src, m.end())
            if end == m.end():
                continue
            lhs = m.group(1)
            chain = src[m.end():end]
            access = chain if chain.startswith("[") else "." + chain
            parts.append(src[pos:m.start()])
            parts.append(f"({lhs} and {lhs}{access})")
            pos = end
        parts.append(src[pos:])
        new_src = "".join(parts)
        if new_src == src:
            break
        src = new_src
    return src


_WORD_RE = re.compile(r"[A-Za-z_]\w*")


def _patch_continue(src: str) -> str:
    """Rewrite ``continue`` into ``goto`` plus a unique label at the end of the enclosing loop."""
    mask = _code_mask(src)
    stack: List[List] = []  # frames: [kind, loop_id or None]
    pending_do = False
    inserts: List[Tuple[int, str]] = []  # (position, text)
    replaces: List[Tuple[int, int, str]] = []
    loop_counter = 0
    loop_has_continue = {}
    for m in _WORD_RE.finditer(src):
        if not mask[m.start()]:
            continue
        w = m.group(0)
        prev = src[max(0, m.start() - 6):m.start()]
        if src[m.start() - 1:m.start()] in (".", ":") or prev.rstrip().endswith(("goto", "::")):
            continue
        if w == "function" or w == "if":
            stack.append([w, None])
        elif w in ("for", "while"):
            loop_counter += 1
            stack.append(["loop", loop_counter])
            pending_do = True
        elif w == "repeat":
            stack.append(["repeat", None])
        elif w == "do":
            if pending_do:
                pending_do = False
            else:
                stack.append(["do", None])
        elif w == "end":
            if stack:
                frame = stack.pop()
                if frame[0] == "loop" and frame[1] in loop_has_continue:
                    inserts.append((m.start(), f"::__pob2_cont_{frame[1]}:: "))
        elif w == "until":
            if stack:
                stack.pop()
        elif w == "continue":
            after = src[m.end():m.end() + 3].lstrip()
            if after.startswith(("=", "(", ".", ":", ",")) and not after.startswith("::"):
                continue
            loop = None
            for frame in reversed(stack):
                if frame[0] == "function":
                    break
                if frame[0] == "loop":
                    loop = frame
                    break
            if loop is None:
                continue
            loop_has_continue[loop[1]] = True
            replaces.append((m.start(), m.end(), f"goto __pob2_cont_{loop[1]}"))
    edits = [(p, p, t) for p, t in inserts] + replaces
    for start, end, text in sorted(edits, key=lambda e: e[0], reverse=True):
        src = src[:start] + text + src[end:]
    return src


def patch_lua_source(src: str) -> str:
    """Return ``src`` rewritten into syntax stock LuaJIT 2.1 accepts."""
    if not needs_patch(src):
        return src
    if "continue" in src:
        src = _patch_continue(src)
    if "?." in src:
        src = _patch_optional_chaining(src)
    if "->" in src:
        src = _patch_lambdas(src)
    if re.search(r"[-+*/]=|\.\.=", src):
        src = _patch_compound_assign(src)
    return src
