import pytest

from pcbuilder.compat import SPEC_FIELDS, check_build, extract_specs
from pcbuilder.models import CATEGORIES

# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------
PARSE_CASES = [
    ("gpu", "Placa Gráfica ASUS TUF Gaming GeForce RTX 5080 OC 16GB GDDR7",
     {"model": "rtx 5080", "vram_gb": 16, "tdp_w": 360, "power_connector": "12V-2x6"}),
    ("gpu", "Gigabyte GeForce RTX™ 5070 Ti WINDFORCE OC SFF 16G", {"model": "rtx 5070 ti", "tdp_w": 300}),
    ("gpu", "MSI GeForce RTX 5070 12G VENTUS 2X OC", {"model": "rtx 5070"}),
    ("gpu", "Sapphire Pulse AMD Radeon RX 9070XT 16GB GDDR6", {"model": "rx 9070 xt", "power_connector": "8-pin"}),
    ("gpu", "Placa Gráfica Palit GeForce RTX 5060 Ti Infinity 3 8GB", {"model": "rtx 5060 ti 8gb", "vram_gb": 8}),
    ("gpu", "PowerColor Hellhound RX 7900 XTX 24GB 332mm", {"model": "rx 7900 xtx", "length_mm": 332}),
    ("gpu", "Zotac RTX4070 TI SUPER Trinity 16GB", {"model": "rtx 4070 ti super"}),
    ("gpu", "RTX 5090 Founders Edition 32GB", {"model": "rtx 5090", "tdp_w": 575}),
    ("cpu", "Processador AMD Ryzen 7 9800X3D 8-Core 4.7GHz AM5",
     {"model": "ryzen 7 9800x3d", "socket": "AM5", "memory_type": "DDR5", "cooler_included": False}),
    ("cpu", "AMD Ryzen 5 7600 6-Core 3.8GHz c/ Wraith Stealth", {"model": "ryzen 5 7600", "cooler_included": True}),
    ("cpu", "Processador Intel Core Ultra 7 265K 20-Core LGA1851",
     {"model": "core ultra 7 265k", "socket": "LGA1851", "igpu": True}),
    ("cpu", "Intel Core i5-14600KF 3.5GHz LGA1700", {"model": "core i5-14600kf", "socket": "LGA1700", "igpu": False}),
    ("cpu", "CPU AMD 5800X3D AM4 usado", {"model": "ryzen 7 5800x3d", "socket": "AM4", "memory_type": "DDR4"}),
    ("motherboard", "Motherboard MSI MAG X870 TOMAHAWK WIFI ATX",
     {"model": "msi mag x870 tomahawk wifi", "chipset": "x870", "socket": "AM5", "memory_type": "DDR5",
      "form_factor": "ATX", "wifi": True}),
    ("motherboard", "Motherboard MSI MAG X870 Tomahawk WiFi 7 (AM5)", {"model": "msi mag x870 tomahawk wifi"}),
    ("motherboard", "Motherboard ASUS ROG STRIX B650E-F GAMING WIFI AM5", {"chipset": "b650e", "socket": "AM5"}),
    ("motherboard", "Gigabyte B650M AORUS ELITE AX", {"chipset": "b650", "form_factor": "mATX", "wifi": True}),
    ("motherboard", "ASUS PRIME B760M-A D4", {"socket": "LGA1700", "memory_type": "DDR4", "form_factor": "mATX"}),
    ("motherboard", "ASRock B650I Lightning WiFi Mini-ITX", {"form_factor": "ITX", "memory_slots": 2}),
    ("motherboard", "MSI MAG Z890 TOMAHAWK WIFI", {"socket": "LGA1851", "memory_type": "DDR5"}),
    ("ram", "Kit Memória Corsair Vengeance 32GB (2x16GB) DDR5-6000MHz CL30",
     {"model": "ddr5 32gb 6000 cl30", "memory_type": "DDR5", "capacity_gb": 32, "modules": 2,
      "speed_mts": 6000, "cas": 30}),
    ("ram", "G.Skill Trident Z5 Neo RGB 64GB (2x32GB) DDR5 6000MT/s C30", {"model": "ddr5 64gb 6000 cl30"}),
    ("ram", "Kingston FURY Beast 16GB DDR4 3200MHz CL16", {"memory_type": "DDR4", "capacity_gb": 16, "cas": 16}),
    ("storage", "SSD Samsung 990 PRO 2TB M.2 NVMe PCIe 4.0",
     {"model": "samsung 990 pro 2tb", "capacity_gb": 2000, "interface": "nvme", "pcie_gen": 4}),
    ("storage", "WD_BLACK SN850X 1TB NVMe", {"model": "wd black sn850x 1tb"}),
    ("storage", 'Disco SSD Crucial MX500 500GB SATA 2.5"', {"model": "crucial mx500 500gb", "interface": "sata"}),
    ("storage", "SSD Lexar 4TB M.2 2280 PCIe Gen4", {"capacity_gb": 4000, "pcie_gen": 4}),
    ("psu", "Fonte Corsair RM1000x 1000W 80 Plus Gold ATX 3.1",
     {"model": "corsair rm1000x", "wattage": 1000, "efficiency": "Gold", "atx3": True}),
    ("psu", "Fonte MSI MAG A850GL PCIE5 850W 80+ Gold Full Modular",
     {"model": "msi mag a850gl", "wattage": 850, "atx3": True, "modular": "full"}),
    ("psu", "Seasonic Focus GX-850 850W Gold", {"model": "seasonic focus gx-850", "wattage": 850}),
    ("psu", "Fonte Nox Urano 650W 80 Plus Bronze", {"wattage": 650, "efficiency": "Bronze"}),
    ("case", "Caixa Lian Li O11 Dynamic EVO",
     {"model": "lian li o11 dynamic evo", "max_gpu_length_mm": 426, "max_radiator_mm": 360}),
    ("case", "Caixa NZXT H5 Flow (2024) Preta", {"model": "nzxt h5 flow"}),
    ("case", "Caixa Sharkoon VS4 ATX Mid Tower", {"form_factors_supported": ["ATX", "mATX", "ITX"]}),
    ("cooler", "Water Cooler Arctic Liquid Freezer III 360",
     {"model": "arctic liquid freezer iii 360", "type": "aio", "radiator_mm": 360}),
    ("cooler", "Cooler Noctua NH-D15", {"model": "noctua nh-d15", "type": "air", "height_mm": 165}),
    ("cooler", "Corsair iCUE H150i Elite LCD XT", {"type": "aio", "radiator_mm": 360}),
]


@pytest.mark.parametrize("cat,title,expected", PARSE_CASES)
def test_extract_specs(cat, title, expected):
    s = extract_specs(cat, title)
    for k, v in expected.items():
        assert s.get(k) == v, f"{k}: {s.get(k)!r} != {v!r} ({s})"


def test_model_grouping_across_shops():
    a = extract_specs("gpu", "Placa Gráfica ASUS TUF Gaming GeForce RTX 5080 OC 16GB GDDR7")
    b = extract_specs("gpu", "MSI GeForce RTX 5080 16G VENTUS 3X OC")
    c = extract_specs("gpu", "Gigabyte RTX 5070 Ti Gaming OC 16GB")
    assert a["model"] == b["model"] == "rtx 5080"
    assert c["model"] == "rtx 5070 ti"


def test_garbage_titles_do_not_crash():
    for cat in CATEGORIES:
        for t in ["", "???", "Compro tudo", "a" * 500]:
            assert "model" in extract_specs(cat, t)


def test_spec_fields_cover_categories():
    for cat in CATEGORIES:
        keys = {f["key"] for f in SPEC_FIELDS[cat]}
        assert "model" in keys
        for f in SPEC_FIELDS[cat]:
            assert f["type"] in ("text", "number", "select")
            if f["type"] == "select":
                assert f["options"]


# ---------------------------------------------------------------------------
# Build checking
# ---------------------------------------------------------------------------
def item(cat, title, price=None, qty=1, **specs):
    return {"category": cat, "title": title, "specs": {**extract_specs(cat, title), **specs},
            "qty": qty, "price": price}


def high_end_am5():
    return [
        item("cpu", "Processador AMD Ryzen 7 9800X3D 8-Core 4.7GHz AM5", 479.9),
        item("motherboard", "Motherboard MSI MAG X870 TOMAHAWK WIFI ATX", 299.9),
        item("gpu", "Placa Gráfica ASUS TUF Gaming GeForce RTX 5080 OC 16GB GDDR7 348mm", 1299.0),
        item("ram", "Kit Memória Corsair Vengeance 32GB (2x16GB) DDR5-6000MHz CL30", 119.9),
        item("storage", "SSD Samsung 990 PRO 2TB M.2 NVMe PCIe 4.0", 169.9),
        item("psu", "Fonte Corsair RM1000x 1000W 80 Plus Gold ATX 3.1", 179.9),
        item("case", "Caixa Lian Li O11 Dynamic EVO", 149.9),
        item("cooler", "Water Cooler Arctic Liquid Freezer III 360", 99.9),
    ]


def levels(res, level):
    return [i for i in res["issues"] if i["level"] == level]


def test_compatible_high_end_build():
    res = check_build(high_end_am5())
    assert levels(res, "error") == [], res["issues"]
    assert levels(res, "warning") == [], res["issues"]
    s = res["summary"]
    assert s["missing"] == []
    assert s["total_price"] == pytest.approx(2798.3)
    assert s["est_watts"] == 162 + 360 + 75
    assert s["recommended_psu_w"] == 850
    assert s["psu_w"] == 1000


def test_psu_w_in_summary():
    assert check_build([])["summary"]["psu_w"] is None
    b = [item("psu", "Fonte Nox Urano 650W 80 Plus Bronze")]
    assert check_build(b)["summary"]["psu_w"] == 650
    b[0]["specs"]["wattage"] = "750 W"  # edited in the UI as a string
    assert check_build(b)["summary"]["psu_w"] == 750


def test_ddr4_ram_on_am5_board_is_error():
    b = high_end_am5()
    b[3] = item("ram", "Kingston FURY Beast 16GB DDR4 3200MHz CL16")
    res = check_build(b)
    assert any("DDR4" in i["message"] and "ram" in i["parts"] for i in levels(res, "error"))


def test_intel_cpu_on_am5_board_is_error():
    b = high_end_am5()
    b[0] = item("cpu", "Processador Intel Core Ultra 7 265K 20-Core LGA1851")
    res = check_build(b)
    assert any("Socket" in i["message"] for i in levels(res, "error"))


def test_650w_psu_with_rtx_5090_is_error():
    b = high_end_am5()
    b[2] = item("gpu", "RTX 5090 Founders Edition 32GB")
    b[5] = item("psu", "Fonte Nox Urano 650W 80 Plus Bronze")
    res = check_build(b)
    assert any("psu" in i["parts"] for i in levels(res, "error"))
    assert res["summary"]["recommended_psu_w"] >= 1000
    # non-ATX3 PSU with 12V-2x6 GPU -> adapter info
    assert any("12V-2x6" in i["message"] for i in levels(res, "info"))


def test_psu_below_recommended_is_warning():
    b = high_end_am5()
    b[5] = item("psu", "Fonte MSI MAG A750GL PCIE5 750W 80+ Gold")
    res = check_build(b)
    assert not levels(res, "error")
    assert any("psu" in i["parts"] for i in levels(res, "warning"))


def test_ryzen_9000_on_b650_needs_bios_warning():
    b = high_end_am5()
    b[1] = item("motherboard", "Motherboard ASUS ROG STRIX B650E-F GAMING WIFI ATX")
    res = check_build(b)
    assert any("BIOS" in i["message"] for i in levels(res, "warning"))
    assert not levels(res, "error")


def test_gpu_too_long_for_case():
    b = high_end_am5()
    b[6] = item("case", "Caixa Fractal Design Meshify C")  # 315 mm
    res = check_build(b)
    assert any("gpu" in i["parts"] and "case" in i["parts"] for i in levels(res, "error"))


def test_atx_board_in_itx_case_and_tall_cooler():
    b = high_end_am5()
    b[6] = item("case", "Caixa Fractal Design Terra Mini-ITX")
    b[7] = item("cooler", "Cooler Noctua NH-D15")
    res = check_build(b)
    errs = levels(res, "error")
    assert any("motherboard" in i["parts"] and "case" in i["parts"] for i in errs)
    assert any("cooler" in i["parts"] and "case" in i["parts"] for i in errs)


def test_no_gpu_and_no_igpu_is_error():
    b = [x for x in high_end_am5() if x["category"] != "gpu"]
    b[0] = item("cpu", "Intel Core i5-14600KF 3.5GHz LGA1700")
    b[1] = item("motherboard", "MSI PRO Z790-P WIFI DDR5 ATX")
    res = check_build(b)
    assert any("gráfica integrada" in i["message"] for i in levels(res, "error"))
    assert "gpu" in res["summary"]["missing"]


def test_missing_cooler_and_storage_warnings():
    b = [x for x in high_end_am5() if x["category"] not in ("cooler", "storage")]
    res = check_build(b)
    w = levels(res, "warning")
    assert any("cooler" in i["parts"] for i in w)
    assert any("storage" in i["parts"] for i in w)
    assert set(res["summary"]["missing"]) == {"cooler", "storage"}


def test_four_fast_ddr5_modules_warning():
    b = high_end_am5()
    b[3] = item("ram", "Kit Memória Corsair Vengeance 32GB (2x16GB) DDR5-6000MHz CL30", qty=2)
    res = check_build(b)
    assert any("módulos DDR5" in i["message"] for i in levels(res, "warning"))


def test_bottleneck_info():
    b = high_end_am5()
    b[0] = item("cpu", "AMD Ryzen 5 8500G AM5")
    b[2] = item("gpu", "RTX 5090 Founders Edition 32GB")
    res = check_build(b)
    assert any("limitar" in i["message"] for i in levels(res, "info"))


def test_unknown_specs_give_info_not_errors():
    b = [
        {"category": "cpu", "title": "Processador misterioso", "specs": {}, "qty": 1, "price": 100},
        {"category": "motherboard", "title": "Board qualquer", "specs": {}, "qty": 1, "price": 100},
        {"category": "gpu", "title": "Placa gráfica usada", "specs": {}, "qty": 1, "price": 100},
        {"category": "case", "title": "Caixa genérica", "specs": {}, "qty": 1, "price": 50},
        {"category": "psu", "title": "Fonte genérica", "specs": {}, "qty": 1, "price": 50},
    ]
    res = check_build(b)
    assert levels(res, "error") == []
    assert any("Preenche" in i["message"] for i in levels(res, "info"))
    assert res["summary"]["est_watts"] is None


def test_string_specs_from_ui_are_coerced():
    b = high_end_am5()
    b[2]["specs"].update({"length_mm": "440 mm", "tdp_w": "360"})
    b[5]["specs"]["wattage"] = "500"
    b[6]["specs"]["form_factors_supported"] = "ATX, mATX, ITX"
    res = check_build(b)
    errs = levels(res, "error")
    assert any("gpu" in i["parts"] and "case" in i["parts"] for i in errs)  # 440 > 426
    assert any("psu" in i["parts"] for i in errs)


def test_lga1700_board_ddr_guess_is_warning_not_error():
    b = [
        item("cpu", "Intel Core i5-14600K LGA1700"),
        item("motherboard", "MSI PRO B760M-A WIFI"),  # no DDR4/DDR5 in title
        item("ram", "Kingston FURY Beast 16GB DDR4 3200MHz CL16", qty=2),
    ]
    res = check_build(b)
    assert not any("ram" in i["parts"] for i in levels(res, "error"))
    assert any("DDR4 e DDR5" in i["message"] for i in levels(res, "warning"))


def test_lga1700_user_confirmed_ddr5_is_error():
    mb = item("motherboard", "MSI PRO B760M-A WIFI", memory_type_guess=False)
    b = [item("cpu", "Intel Core i5-14600K LGA1700"), mb,
         item("ram", "Kingston FURY Beast 16GB DDR4 3200MHz CL16", qty=2)]
    assert any("ram" in i["parts"] for i in levels(check_build(b), "error"))


def test_search_queries_normalize_like_titles():
    assert extract_specs("ram", "DDR5 32GB 6000 CL30")["model"] == "ddr5 32gb 6000 cl30"
    assert extract_specs("storage", "SSD NVMe 2TB")["model"] == "nvme 2tb"
