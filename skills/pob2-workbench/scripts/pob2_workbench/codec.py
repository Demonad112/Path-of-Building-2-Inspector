"""PoB2 share-code codec: base64url + zlib <-> XML.

PoB2 share codes are base64url-encoded, zlib-compressed XML. Pasted codes are
frequently truncated, which makes a plain ``zlib.decompress()`` fail with
``Error -5 ... incomplete or truncated stream``. ``decode_pob_code`` therefore
falls back to ``zlib.decompressobj()`` and returns whatever XML could be
recovered together with a human-readable warning.
"""

from __future__ import annotations

import base64
import re
import zlib
from typing import Optional, Tuple


def decode_pob_code(code: str) -> Tuple[str, Optional[str]]:
    """Decode a PoB2 base64url+zlib string into XML text and an optional warning."""
    cleaned = re.sub(r"\s+", "", code.strip())
    if not cleaned:
        raise ValueError("Empty PoB2 code provided.")

    b64 = cleaned.replace("-", "+").replace("_", "/")
    if len(b64) % 4 == 1:
        # A truncated paste can leave one dangling character, which cannot encode a byte.
        b64 = b64[:-1]
    pad = len(b64) % 4
    if pad:
        b64 += "=" * (4 - pad)

    try:
        raw = base64.b64decode(b64, validate=False)
    except Exception as exc:  # pragma: no cover - b64decode(validate=False) rarely raises
        raise ValueError(f"Base64 decoding failed: {exc}") from exc

    warning: Optional[str] = None
    try:
        xml_bytes = zlib.decompress(raw)
    except zlib.error as exc:
        # Truncated stream: recover as much XML as the partial data yields.
        decomp = zlib.decompressobj()
        try:
            xml_bytes = decomp.decompress(raw)
        except zlib.error as inner_exc:
            raise ValueError(f"Zlib decompression failed: {inner_exc}") from inner_exc
        if not xml_bytes:
            raise ValueError(f"Zlib decompression failed: {exc}") from exc
        warning = f"Truncated or incomplete zlib stream ({exc}); recovered partial XML."

    return xml_bytes.decode("utf-8", errors="replace"), warning


def encode_pob_code(xml_text: str) -> str:
    """Compress XML with zlib and encode it as a PoB2 share code (base64url, padded like PoB)."""
    packed = zlib.compress(xml_text.encode("utf-8"), 9)
    return base64.b64encode(packed).decode("ascii").replace("+", "-").replace("/", "_")
