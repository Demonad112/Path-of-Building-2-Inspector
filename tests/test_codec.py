import base64
import zlib

import pytest

from pob2_workbench.codec import decode_pob_code, encode_pob_code

SAMPLE_XML = "<PathOfBuilding2><Build level=\"90\" className=\"Witch\"/></PathOfBuilding2>"


def test_round_trip():
    code = encode_pob_code(SAMPLE_XML)
    xml, warning = decode_pob_code(code)
    assert xml == SAMPLE_XML
    assert warning is None


def test_code_is_base64url():
    xml = "<a>" + "".join(chr(0x3FF + i % 200) for i in range(4000)) + "</a>"
    code = encode_pob_code(xml)
    assert "+" not in code and "/" not in code
    assert decode_pob_code(code)[0] == xml


def test_decode_tolerates_whitespace_and_missing_padding():
    code = encode_pob_code(SAMPLE_XML)
    messy = "  " + code.rstrip("=")[:10] + "\n" + code.rstrip("=")[10:] + " \r\n"
    assert decode_pob_code(messy)[0] == SAMPLE_XML


def test_standard_base64_alphabet_also_accepted():
    packed = zlib.compress(SAMPLE_XML.encode())
    std = base64.b64encode(packed).decode()
    assert decode_pob_code(std)[0] == SAMPLE_XML


def test_truncated_stream_is_recovered_with_warning():
    # large, poorly compressible XML so a truncated stream still yields a long prefix
    body = "".join(f'<Item id="{i}">Rarity: RARE\nItem {i*7919 % 10007}\nBase {i*104729 % 99991}</Item>' for i in range(600))
    xml = f"<PathOfBuilding2><Build level=\"90\" className=\"Witch\"/><Items>{body}</Items></PathOfBuilding2>"
    code = encode_pob_code(xml)
    cut = code[: len(code) // 2]
    raw = base64.b64decode(cut.replace("-", "+").replace("_", "/") + "=" * (-len(cut) % 4))
    with pytest.raises(zlib.error):  # a naive zlib.decompress() fails with Error -5 on truncated input
        zlib.decompress(raw)
    recovered, warning = decode_pob_code(cut)
    assert warning and "Truncated" in warning
    assert recovered.startswith("<PathOfBuilding2><Build")
    assert 0 < len(recovered) < len(xml)
    assert xml.startswith(recovered)


def test_empty_and_garbage_raise():
    with pytest.raises(ValueError):
        decode_pob_code("   \n ")
    with pytest.raises(ValueError):
        decode_pob_code("!!!not-a-code!!!")


@pytest.mark.parametrize("drop", [0, 1, 2, 3, 5, 7])
def test_any_truncation_point_is_tolerated(drop):
    body = "".join(f'<Item id="{i}">Rarity: RARE\nItem {i*7919 % 10007}</Item>' for i in range(400))
    xml = f"<PathOfBuilding2><Build level=\"90\"/>{body}</PathOfBuilding2>"
    code = encode_pob_code(xml).rstrip("=")
    recovered, warning = decode_pob_code(code[: len(code) // 2 - drop])
    assert warning and xml.startswith(recovered) and recovered
