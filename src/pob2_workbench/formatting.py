"""Number formatting helpers shared by the renderers."""

from __future__ import annotations

from typing import Any, Optional


def fmt_num(val: Any, decimals: int = 1) -> str:
    if val is None or val == "":
        return "-"
    try:
        num = float(val)
        if abs(num) < 1e-9:
            return "0"
        if abs(num - round(num)) < 1e-6:
            return f"{int(round(num)):,}"
        return f"{num:,.{decimals}f}"
    except (ValueError, TypeError):
        return str(val)


def fmt_pct_mult(val: Any, decimals: int = 1) -> str:
    if val is None or val == "":
        return "-"
    try:
        return f"{float(val) * 100:.{decimals}f}%"
    except (ValueError, TypeError):
        return str(val)


def pct_delta(live_val: Any, xml_val: Any) -> Optional[float]:
    try:
        lv = float(live_val)
        xv = float(xml_val)
        if abs(xv) < 1e-9:
            return None
        return (lv - xv) / abs(xv) * 100.0
    except (ValueError, TypeError):
        return None



def fmt_signed_pct(val: Any, decimals: int = 1) -> str:
    """Format a percentage delta such as ``+12.3%`` / ``-4.0%`` (``0%`` when negligible)."""
    try:
        num = float(val)
    except (ValueError, TypeError):
        return "-"
    if abs(num) < 0.05:
        return "0%"
    return f"{num:+.{decimals}f}%"
