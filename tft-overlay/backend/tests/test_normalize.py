import pytest

from app.normalize import canon


@pytest.mark.parametrize("raw,want", [
    ("DA_Varus19", "varus"), ("DA_18_Varus", "varus"), ("TFT17_Varus", "varus"),
    ("DA_Component_BFSword", "bfsword"), ("TFT_Item_BFSword", "bfsword"),
    ("DA_GuinsoosRageblade", "guinsoosrageblade"), ("TFT_Item_GuinsoosRageblade", "guinsoosrageblade"),
    ("", ""), (None, ""),
])
def test_canon(raw, want):
    assert canon(raw) == want
