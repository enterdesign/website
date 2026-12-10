"""Overwolf GEP internal names -> one canonical id.

GEP:              DA_Varus19, DA_18_Varus, DA_Component_BFSword, TFT_Item_BFSword
Community Dragon: TFT17_Varus, TFT_Item_BFSword
Everything is reduced to lowercase without prefixes or set number: "varus", "bfsword".
The set number lives inside the raw name (Varus19 / 18_Varus), so normalisation is needed
even though the champion name itself stays the same.
"""
import re

_PREFIX = re.compile(r"^(da_|tft\d*_)", re.I)
_LEAD_NUM = re.compile(r"^\d+_")
_KIND = re.compile(r"^(item_|component_|consumable_|augment_)", re.I)
_TRAIL_NUM = re.compile(r"\d+$")


def canon(raw: object) -> str:
    s = str(raw or "").strip()
    s = _PREFIX.sub("", s)
    s = _LEAD_NUM.sub("", s)
    s = _KIND.sub("", s)
    s = _TRAIL_NUM.sub("", s)
    return re.sub(r"[^a-z0-9]", "", s.lower())
