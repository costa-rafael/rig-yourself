"""Offline tests for the second-hand marketplace scrapers (no network)."""
from pcbuilder.scrapers.olx import OLX, matches
from pcbuilder.scrapers.custojusto import CustoJusto


def test_olx_matches():
    assert matches("RTX 4080", "Palit rtx4080 Game Rock")
    assert not matches("RTX 4080", "MSI RTX 2080 Super")
    assert matches("Ryzen 7 9800X3D", "AMD RYZEN 7 9800 X3D")
    assert matches("DDR5 32GB 6000 CL30", "Corsair 32 GB DDR5 6000MHz CL36")  # CL optional


def test_olx_offer_parsing():
    s = OLX.__new__(OLX)
    ad = {"title": "RTX 4080", "url": "https://www.olx.pt/d/anuncio/x-ID1.html?r=1",
          "status": "active", "isBusiness": False,
          "price": {"free": False, "exchange": False, "regularPrice": {"value": 900}},
          "location": {"cityName": "Belém", "regionName": "Lisboa"},
          "photos": ["https://img/x;s=1000x700"], "params": [{"key": "state", "normalizedValue": "new"}],
          "category": {"id": 5371}}
    o = s._to_offer(ad, "RTX 4080", "gpu")
    assert o.price == 900 and o.condition == "used" and o.location == "Belém, Lisboa"
    assert o.url.endswith("ID1.html") and o.specs == {"listing_state": "novo"}
    assert s._to_offer({**ad, "price": {"exchange": True}}, "q", "gpu") is None
    assert s._to_offer({**ad, "price": {"regularPrice": {"value": None}}}, "q", "gpu") is None


def test_custojusto_offer_parsing():
    s = CustoJusto.__new__(CustoJusto)
    it = {"title": "RTX 3080", "url": "/lisboa/informatica/x-123", "type": "sell", "price": 400,
          "imageFullURL": "https://img", "locationNames": {"district": "Lisboa", "county": "Cascais"},
          "name": "Seller Name", "userID": "1"}
    o = s._to_offer(it, "RTX 3080", "gpu")
    assert o.url == "https://www.custojusto.pt/lisboa/informatica/x-123"
    assert o.location == "Cascais, Lisboa" and o.condition == "used"
    assert "Seller" not in repr(o)
    assert s._to_offer({**it, "type": "buy"}, "q", "gpu") is None
    assert s._to_offer({**it, "price": 0}, "q", "gpu") is None
