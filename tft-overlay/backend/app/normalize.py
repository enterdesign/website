"""Nazwy wewnętrzne z Overwolf GEP -> jedno kanoniczne id.

GEP:        DA_Varus19, DA_18_Varus, DA_Component_BFSword, TFT_Item_BFSword
Community Dragon: TFT17_Varus, TFT_Item_BFSword
Wszystko sprowadzamy do małych liter bez prefiksów i numeru setu: "varus", "bfsword".
Numer setu siedzi w nazwie (Varus19 / 18_Varus), więc normalizacja jest potrzebna,
nawet jeśli sama nazwa postaci się nie zmienia.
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
