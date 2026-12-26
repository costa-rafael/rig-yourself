"""Curated spec database for the compatibility engine.

Values are best-effort knowledge of parts released 2020-2026. Many numbers are
APPROXIMATIONS (marked "approx" in comments): power figures are the sustained
package/board power used for PSU sizing (AMD PPT, Intel PL2, GPU TBP), GPU
lengths are the typical range across partner cards, and case/cooler limits are
manufacturer figures that can change with fan/radiator configuration.
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# CPUs
# key = normalized model (as produced by compat.extract_specs)
# power_w   : PSU-sizing power (AMD PPT / Intel PL2)  (approx)
# igpu      : has integrated graphics
# cooler    : stock cooler in the retail box (approx, varies per region/SKU)
# tier      : 1 (entry) .. 6 (top) gaming performance, for bottleneck hints
# gen       : family id used by BIOS rules
# ---------------------------------------------------------------------------
CPUS: dict[str, dict] = {}


def _cpu(model, socket, power_w, mem, igpu, cooler, tier, gen):
    CPUS[model] = {"socket": socket, "tdp_w": power_w, "memory_type": mem,
                   "igpu": igpu, "cooler_included": cooler, "tier": tier, "gen": gen}


# --- AMD AM5 (DDR5) --- 65W TDP -> 88W PPT, 105W -> 142W, 120W -> 162W, 170W -> 230W
for m, p, igpu, cool, t, g in [
    ("ryzen 5 7500f", 88, False, True, 3, "zen4"),
    ("ryzen 5 7600", 88, True, True, 3, "zen4"),
    ("ryzen 5 7600x", 142, True, False, 3, "zen4"),
    ("ryzen 5 7600x3d", 88, True, False, 4, "zen4"),
    ("ryzen 7 7700", 88, True, True, 3, "zen4"),
    ("ryzen 7 7700x", 142, True, False, 3, "zen4"),
    ("ryzen 7 7800x3d", 162, True, False, 5, "zen4"),
    ("ryzen 9 7900", 88, True, True, 4, "zen4"),
    ("ryzen 9 7900x", 230, True, False, 4, "zen4"),
    ("ryzen 9 7900x3d", 162, True, False, 4, "zen4"),
    ("ryzen 9 7950x", 230, True, False, 4, "zen4"),
    ("ryzen 9 7950x3d", 162, True, False, 5, "zen4"),
    ("ryzen 5 8400f", 88, False, True, 2, "zen4g"),
    ("ryzen 5 8500g", 88, True, True, 2, "zen4g"),
    ("ryzen 5 8600g", 88, True, True, 2, "zen4g"),
    ("ryzen 7 8700f", 88, False, True, 3, "zen4g"),
    ("ryzen 7 8700g", 88, True, False, 3, "zen4g"),   # approx: box w/o cooler in EU
    ("ryzen 5 9600", 88, True, True, 3, "zen5"),      # approx
    ("ryzen 5 9600x", 88, True, False, 3, "zen5"),
    ("ryzen 7 9700x", 88, True, False, 4, "zen5"),
    ("ryzen 9 9900x", 162, True, False, 4, "zen5"),
    ("ryzen 9 9950x", 230, True, False, 5, "zen5"),
    ("ryzen 7 9800x3d", 162, True, False, 6, "zen5"),
    ("ryzen 7 9850x3d", 162, True, False, 6, "zen5"),
    ("ryzen 9 9900x3d", 162, True, False, 5, "zen5"),
    ("ryzen 9 9950x3d", 230, True, False, 6, "zen5"),
]:
    _cpu(m, "AM5", p, "DDR5", igpu, cool, t, g)

# --- AMD AM4 (DDR4) — common on the used market ---
for m, p, igpu, cool, t in [
    ("ryzen 5 3600", 88, False, True, 1),
    ("ryzen 5 5500", 88, False, True, 2),
    ("ryzen 5 5600", 88, False, True, 2),
    ("ryzen 5 5600x", 88, False, True, 2),
    ("ryzen 5 5600g", 88, True, True, 1),
    ("ryzen 7 5700g", 88, True, True, 2),
    ("ryzen 7 5700x", 88, False, False, 2),
    ("ryzen 7 5800x", 142, False, False, 3),
    ("ryzen 7 5700x3d", 142, False, False, 3),
    ("ryzen 7 5800x3d", 142, False, False, 4),
    ("ryzen 9 5900x", 142, False, False, 3),
    ("ryzen 9 5950x", 142, False, False, 3),
]:
    _cpu(m, "AM4", p, "DDR4", igpu, cool, t, "zen2" if m.endswith("3600") else "zen3")

# --- Intel LGA1700 (DDR4 or DDR5, depends on board) ---
# (base, power_w, boxed_cooler, tier, gen); K/KF/F variants generated below.
for base, p, cool, t, g, variants in [
    ("core i3-12100", 89, True, 1, "alder", ["", "f"]),
    ("core i3-13100", 89, True, 1, "raptor", ["", "f"]),
    ("core i3-14100", 110, True, 1, "raptor14", ["", "f"]),
    ("core i5-12400", 117, True, 2, "alder", ["", "f"]),
    ("core i5-13400", 148, True, 2, "raptor", ["", "f"]),
    ("core i5-14400", 148, True, 2, "raptor14", ["", "f"]),
    ("core i5-12600", 150, False, 3, "alder", ["k", "kf"]),
    ("core i5-13600", 181, False, 3, "raptor", ["k", "kf"]),
    ("core i5-14600", 181, False, 3, "raptor14", ["k", "kf"]),
    ("core i7-12700", 190, False, 3, "alder", ["k", "kf"]),
    ("core i7-13700", 253, False, 4, "raptor", ["k", "kf"]),
    ("core i7-14700", 253, False, 4, "raptor14", ["k", "kf"]),
    ("core i7-14700", 219, True, 4, "raptor14", ["", "f"]),
    ("core i9-12900", 241, False, 4, "alder", ["k", "kf"]),
    ("core i9-13900", 253, False, 4, "raptor", ["k", "kf", "ks"]),
    ("core i9-14900", 253, False, 4, "raptor14", ["k", "kf", "ks"]),
    ("core i9-14900", 219, True, 4, "raptor14", ["", "f"]),
]:
    for v in variants:
        _cpu(base + v, "LGA1700", p, "DDR4/DDR5", "f" not in v, cool, t, g)

# --- Intel Core Ultra 200S, LGA1851 (DDR5) ---
for base, p, cool, t, variants in [
    ("core ultra 5 225", 121, True, 2, ["", "f"]),
    ("core ultra 5 235", 121, True, 2, [""]),
    ("core ultra 5 245", 121, True, 3, ["", "f"]),
    ("core ultra 5 245", 159, False, 3, ["k", "kf"]),
    ("core ultra 5 250", 159, False, 3, ["k plus"]),     # 2026 refresh, approx
    ("core ultra 7 265", 182, True, 4, ["", "f"]),
    ("core ultra 7 265", 250, False, 4, ["k", "kf"]),
    ("core ultra 7 270", 250, False, 4, ["k plus"]),     # 2026 refresh, approx
    ("core ultra 9 285", 182, True, 4, [""]),
    ("core ultra 9 285", 250, False, 4, ["k"]),
]:
    for v in variants:
        _cpu((base + v).strip(), "LGA1851", p, "DDR5", "f" not in v.split()[0] if v else True,
             cool, t, "arrow")


# ---------------------------------------------------------------------------
# GPUs
# tdp_w = typical total board power; rec_psu_w = vendor recommendation;
# length = (min, max) typical partner-card length in mm (approx);
# connector = "12V-2x6" (16-pin, aka 12VHPWR) or "8-pin";
# vram = default/most common VRAM; vram_variants = SKUs with several sizes.
# ---------------------------------------------------------------------------
GPUS: dict[str, dict] = {}


def _gpu(model, tdp, rec, length, conn, slots, vram, tier, variants=None):
    GPUS[model] = {"tdp_w": tdp, "rec_psu_w": rec, "length_mm_range": length,
                   "power_connector": conn, "slots": slots, "vram_gb": vram,
                   "tier": tier, "vram_variants": variants or []}


for row in [
    # NVIDIA RTX 30 (used market)
    ("rtx 3060", 170, 550, (200, 300), "8-pin", 2, 12, 2, [8, 12]),
    ("rtx 3060 ti", 200, 600, (220, 300), "8-pin", 2, 8, 2),
    ("rtx 3070", 220, 650, (240, 320), "8-pin", 2.5, 8, 3),
    ("rtx 3070 ti", 290, 750, (270, 330), "8-pin", 2.5, 8, 3),
    ("rtx 3080", 320, 750, (285, 340), "8-pin", 2.7, 10, 3, [10, 12]),
    ("rtx 3080 ti", 350, 750, (285, 340), "8-pin", 2.7, 12, 4),
    ("rtx 3090", 350, 750, (300, 340), "8-pin", 3, 24, 4),
    ("rtx 3090 ti", 450, 850, (300, 340), "12V-2x6", 3, 24, 4),
    # NVIDIA RTX 40
    ("rtx 4060", 115, 550, (200, 300), "8-pin", 2, 8, 2),
    ("rtx 4060 ti", 160, 550, (200, 300), "8-pin", 2, 8, 2, [8, 16]),
    ("rtx 4070", 200, 650, (240, 340), "8-pin", 2.5, 12, 3),          # mix 8-pin / 16-pin
    ("rtx 4070 super", 220, 650, (240, 340), "8-pin", 2.5, 12, 3),    # mix 8-pin / 16-pin
    ("rtx 4070 ti", 285, 700, (260, 340), "12V-2x6", 3, 12, 4),
    ("rtx 4070 ti super", 285, 700, (260, 340), "12V-2x6", 3, 16, 4),
    ("rtx 4080", 320, 750, (300, 360), "12V-2x6", 3, 16, 5),
    ("rtx 4080 super", 320, 750, (300, 360), "12V-2x6", 3, 16, 5),
    ("rtx 4090", 450, 850, (304, 360), "12V-2x6", 3.5, 24, 6),
    # NVIDIA RTX 50
    ("rtx 5050", 130, 550, (190, 260), "8-pin", 2, 8, 1),
    ("rtx 5060", 145, 550, (200, 300), "8-pin", 2, 8, 2),
    ("rtx 5060 ti", 180, 600, (200, 300), "8-pin", 2, 16, 3, [8, 16]),
    ("rtx 5070", 250, 650, (240, 340), "12V-2x6", 2.5, 12, 3),         # some partner cards 8-pin
    ("rtx 5070 ti", 300, 750, (280, 360), "12V-2x6", 3, 16, 4),
    ("rtx 5080", 360, 850, (300, 360), "12V-2x6", 3, 16, 5),
    ("rtx 5090", 575, 1000, (304, 360), "12V-2x6", 3.5, 32, 6),
    # AMD RX 6000 (used market)
    ("rx 6600", 132, 450, (190, 280), "8-pin", 2, 8, 1),
    ("rx 6650 xt", 180, 500, (200, 280), "8-pin", 2, 8, 2),
    ("rx 6700 xt", 230, 650, (240, 320), "8-pin", 2.5, 12, 2),
    ("rx 6750 xt", 250, 650, (240, 320), "8-pin", 2.5, 12, 2),
    ("rx 6800", 250, 650, (260, 330), "8-pin", 2.5, 16, 3),
    ("rx 6800 xt", 300, 750, (267, 340), "8-pin", 2.7, 16, 3),
    ("rx 6900 xt", 300, 850, (267, 340), "8-pin", 2.7, 16, 3),
    ("rx 6950 xt", 335, 850, (267, 340), "8-pin", 3, 16, 4),
    # AMD RX 7000
    ("rx 7600", 165, 550, (200, 280), "8-pin", 2, 8, 2),
    ("rx 7600 xt", 190, 600, (200, 300), "8-pin", 2, 16, 2),
    ("rx 7700 xt", 245, 700, (260, 330), "8-pin", 2.5, 12, 3),
    ("rx 7800 xt", 263, 700, (267, 340), "8-pin", 2.5, 16, 3),
    ("rx 7900 gre", 260, 700, (276, 340), "8-pin", 2.5, 16, 3),
    ("rx 7900 xt", 315, 750, (276, 350), "8-pin", 3, 20, 4),
    ("rx 7900 xtx", 355, 800, (287, 360), "8-pin", 3, 24, 5),
    # AMD RX 9000
    ("rx 9060 xt", 160, 500, (200, 300), "8-pin", 2, 16, 2, [8, 16]),
    ("rx 9070", 220, 650, (260, 340), "8-pin", 2.5, 16, 4),
    ("rx 9070 xt", 304, 750, (280, 350), "8-pin", 3, 16, 4),            # some models 12V-2x6
    # Intel Arc
    ("arc b570", 150, 550, (220, 280), "8-pin", 2, 10, 1),
    ("arc b580", 190, 600, (220, 290), "8-pin", 2, 12, 2),
    ("arc a770", 225, 650, (270, 310), "8-pin", 2, 16, 2),
]:
    _gpu(*row)


# ---------------------------------------------------------------------------
# Chipsets
# gen = board generation used for BIOS warnings
# ---------------------------------------------------------------------------
CHIPSETS: dict[str, dict] = {}
for c in ["a620", "b650", "b650e", "x670", "x670e"]:
    CHIPSETS[c] = {"socket": "AM5", "memory_type": "DDR5", "gen": "am5-600"}
for c in ["b840", "b850", "x870", "x870e"]:
    CHIPSETS[c] = {"socket": "AM5", "memory_type": "DDR5", "gen": "am5-800"}
for c in ["a320", "b350", "x370", "b450", "x470"]:
    CHIPSETS[c] = {"socket": "AM4", "memory_type": "DDR4", "gen": "am4-old"}
for c in ["a520", "b550", "x570"]:
    CHIPSETS[c] = {"socket": "AM4", "memory_type": "DDR4", "gen": "am4-500"}
for c in ["h610", "b660", "h670", "z690"]:
    CHIPSETS[c] = {"socket": "LGA1700", "memory_type": None, "gen": "intel-600"}
for c in ["b760", "h770", "z790"]:
    CHIPSETS[c] = {"socket": "LGA1700", "memory_type": None, "gen": "intel-700"}
for c in ["h810", "b860", "z890"]:
    CHIPSETS[c] = {"socket": "LGA1851", "memory_type": "DDR5", "gen": "intel-800"}


# ---------------------------------------------------------------------------
# Cases (approx manufacturer figures; GPU length with front fans, radiator =
# largest supported, cooler = max CPU air-cooler height)
# entry: (regex on lowercase title, model, form_factors, gpu_mm, cooler_mm, radiator_mm)
# Longer/more specific patterns first.
# ---------------------------------------------------------------------------
_FULL = ["E-ATX", "ATX", "mATX", "ITX"]
_ATX = ["ATX", "mATX", "ITX"]
_MATX = ["mATX", "ITX"]
_ITX = ["ITX"]

CASES: list[tuple[str, str, list, int, int, int]] = [
    (r"o11\s*dynamic\s*evo\s*xl", "lian li o11 dynamic evo xl", _FULL, 460, 167, 420),
    (r"o11\s*dynamic\s*evo\s*rgb", "lian li o11 dynamic evo rgb", _FULL, 426, 167, 360),
    (r"o11\s*dynamic\s*evo", "lian li o11 dynamic evo", _FULL, 426, 167, 360),
    (r"o11\s*vision\s*compact", "lian li o11 vision compact", _ATX, 400, 170, 360),
    (r"o11\s*vision", "lian li o11 vision", _FULL, 455, 167, 360),
    (r"o11\s*air\s*mini", "lian li o11 air mini", _ATX, 362, 170, 360),
    (r"o11\s*dynamic\s*mini", "lian li o11 dynamic mini", _ATX, 395, 170, 360),
    (r"o11\s*dynamic", "lian li o11 dynamic", _FULL, 420, 155, 360),
    (r"lancool\s*iii", "lian li lancool iii", _FULL, 435, 187, 420),
    (r"lancool\s*217", "lian li lancool 217", _FULL, 400, 180, 360),
    (r"lancool\s*216", "lian li lancool 216", _FULL, 392, 180, 360),
    (r"lancool\s*215", "lian li lancool 215", _FULL, 384, 176, 360),
    (r"lancool\s*207", "lian li lancool 207", _ATX, 375, 170, 360),
    (r"lancool\s*205\s*m", "lian li lancool 205m", _MATX, 350, 170, 280),
    (r"a3[\s-]*m?atx", "lian li a3-matx", _MATX, 415, 165, 360),
    (r"north\s*xl", "fractal design north xl", _FULL, 413, 185, 420),
    (r"\bnorth\b", "fractal design north", _ATX, 355, 170, 360),
    (r"meshify\s*2\s*compact", "fractal design meshify 2 compact", _ATX, 360, 169, 360),
    (r"meshify\s*2\s*xl", "fractal design meshify 2 xl", _FULL, 524, 185, 480),
    (r"meshify\s*2", "fractal design meshify 2", _FULL, 467, 185, 420),
    (r"meshify\s*c", "fractal design meshify c", _ATX, 315, 170, 360),
    (r"pop\s*air", "fractal design pop air", _ATX, 405, 170, 360),
    (r"torrent\s*compact", "fractal design torrent compact", _FULL, 330, 176, 280),
    (r"torrent", "fractal design torrent", _FULL, 461, 188, 420),
    (r"define\s*7\s*compact", "fractal design define 7 compact", _ATX, 341, 169, 360),
    (r"define\s*7", "fractal design define 7", _FULL, 467, 185, 420),
    (r"\bterra\b", "fractal design terra", _ITX, 322, 77, 0),
    (r"ridge", "fractal design ridge", _ITX, 335, 70, 0),
    (r"\bh9\s*(flow|elite)", "nzxt h9", _ATX, 435, 165, 360),
    (r"\bh7(?!\d)\s*(flow|elite)?", "nzxt h7 flow", _FULL, 400, 185, 420),
    (r"\bh6\s*flow", "nzxt h6 flow", _ATX, 365, 163, 360),
    (r"\bh5(?!\d)\s*(flow|elite)?", "nzxt h5 flow", _ATX, 365, 165, 280),
    (r"\bh1\b", "nzxt h1", _ITX, 324, 0, 140),
    (r"frame\s*4000d", "corsair frame 4000d", _FULL, 430, 175, 420),
    (r"6500x|6500d", "corsair 6500x", _ATX, 400, 190, 360),
    (r"5000d|5000x|5000t", "corsair 5000d airflow", _FULL, 420, 170, 360),
    (r"4000d|4000x", "corsair 4000d airflow", _ATX, 360, 170, 360),
    (r"3500x", "corsair 3500x", _ATX, 410, 170, 360),
    (r"2500x|2500d", "corsair 2500x", _MATX, 400, 180, 360),
    (r"7000d|7000x", "corsair 7000d airflow", _FULL, 450, 190, 480),
    (r"xt\s*pro\s*ultra", "phanteks xt pro ultra", _FULL, 415, 184, 360),
    (r"xt\s*pro", "phanteks xt pro", _FULL, 415, 184, 360),
    (r"nv7", "phanteks nv7", _FULL, 450, 175, 420),
    (r"nv5", "phanteks nv5", _ATX, 415, 175, 360),
    (r"g360a", "phanteks eclipse g360a", _ATX, 400, 162, 360),
    (r"g400a", "phanteks eclipse g400a", _FULL, 425, 175, 360),
    (r"pure\s*base\s*501", "be quiet pure base 501", _ATX, 369, 190, 360),
    (r"pure\s*base\s*500\s*dx", "be quiet pure base 500dx", _ATX, 369, 190, 360),
    (r"pure\s*base\s*500", "be quiet pure base 500", _ATX, 369, 190, 360),
    (r"shadow\s*base\s*800", "be quiet shadow base 800", _FULL, 430, 180, 420),
    (r"light\s*base\s*900", "be quiet light base 900", _FULL, 450, 185, 420),
    (r"light\s*base\s*600", "be quiet light base 600", _ATX, 410, 170, 360),
    (r"air\s*903", "montech air 903", _FULL, 400, 180, 360),
    (r"king\s*95", "montech king 95", _FULL, 420, 175, 360),
    (r"sky\s*two", "montech sky two", _FULL, 400, 175, 360),
    (r"\bxr\b", "montech xr", _ATX, 420, 175, 360),
    (r"air\s*100", "montech air 100", _MATX, 330, 161, 240),
    (r"td500\s*mesh", "cooler master td500 mesh", _ATX, 410, 165, 360),
    (r"haf\s*700", "cooler master haf 700", _FULL, 490, 166, 420),
    (r"ch560", "deepcool ch560", _FULL, 380, 175, 360),
    (r"ch510", "deepcool ch510", _ATX, 380, 175, 360),
    (r"cg580", "deepcool cg580", _ATX, 380, 175, 360),
    (r"ch370", "deepcool ch370", _MATX, 320, 167, 280),
    (r"y70", "hyte y70", _FULL, 422, 180, 360),
    (r"y60", "hyte y60", _ATX, 375, 160, 360),
    (r"y40", "hyte y40", _ATX, 335, 180, 360),
    (r"gt502", "asus tuf gaming gt502", _ATX, 400, 163, 360),
    (r"gt302", "asus tuf gaming gt302", _ATX, 415, 170, 360),
    (r"ap201", "asus prime ap201", _MATX, 338, 170, 360),
    (r"hyperion", "asus rog hyperion gr701", _FULL, 460, 190, 420),
    (r"\bc8\b", "antec c8", _FULL, 425, 175, 420),
    (r"flux\s*pro", "antec flux pro", _FULL, 455, 190, 420),
    (r"forge\s*m100r", "msi mag forge m100r", _MATX, 330, 160, 240),
    (r"view\s*270", "thermaltake view 270", _ATX, 420, 170, 360),
    (r"jonsbo\s*d31", "jonsbo d31", _MATX, 400, 168, 360),
]


# ---------------------------------------------------------------------------
# Air coolers (approx heights). AIOs are parsed from the title (radiator size).
# entry: (regex, model, height_mm)
# ---------------------------------------------------------------------------
MODERN_SOCKETS = ["AM4", "AM5", "LGA1700", "LGA1851"]

AIR_COOLERS: list[tuple[str, str, int]] = [
    (r"nh[\s-]*d15\s*g2", "noctua nh-d15 g2", 168),
    (r"nh[\s-]*d15s", "noctua nh-d15s", 160),
    (r"nh[\s-]*d15", "noctua nh-d15", 165),
    (r"nh[\s-]*u12a", "noctua nh-u12a", 158),
    (r"nh[\s-]*u12s", "noctua nh-u12s", 158),
    (r"nh[\s-]*u9s", "noctua nh-u9s", 125),
    (r"nh[\s-]*l12s", "noctua nh-l12s", 70),
    (r"nh[\s-]*l9", "noctua nh-l9", 37),
    (r"dark\s*rock\s*pro\s*5", "be quiet dark rock pro 5", 168),
    (r"dark\s*rock\s*elite", "be quiet dark rock elite", 168),
    (r"dark\s*rock\s*5", "be quiet dark rock 5", 161),
    (r"pure\s*rock\s*pro\s*3", "be quiet pure rock pro 3", 162),
    (r"pure\s*rock\s*3", "be quiet pure rock 3", 155),
    (r"pure\s*rock\s*2", "be quiet pure rock 2", 155),
    (r"peerless\s*assassin\s*140", "thermalright peerless assassin 140", 155),
    (r"peerless\s*assassin", "thermalright peerless assassin 120", 155),
    (r"phantom\s*spirit\s*120", "thermalright phantom spirit 120", 154),
    (r"phantom\s*spirit", "thermalright phantom spirit", 154),
    (r"royal\s*pretor", "thermalright royal pretor 130", 157),
    (r"assassin\s*(iv|4)", "deepcool assassin iv", 164),
    (r"ak620", "deepcool ak620", 160),
    (r"ak500", "deepcool ak500", 158),
    (r"ak400", "deepcool ak400", 155),
    (r"ag620", "deepcool ag620", 157),
    (r"ag400", "deepcool ag400", 150),
    (r"freezer\s*36", "arctic freezer 36", 159),
    (r"freezer\s*34", "arctic freezer 34", 157),
    (r"freezer\s*7", "arctic freezer 7", 133),
    (r"hyper\s*212", "cooler master hyper 212", 158),
    (r"hyper\s*622", "cooler master hyper 622", 155),
    (r"fuma\s*3", "scythe fuma 3", 155),
    (r"mugen\s*6", "scythe mugen 6", 154),
    (r"a500", "corsair a500", 169),
]

# Known AIO model families with implied radiator size: (regex, radiator_mm)
AIO_IMPLIED_RADIATOR = [
    (r"h170i", 420), (r"h150i", 360), (r"h115i", 280), (r"h100i", 240), (r"h60i?", 120),
    (r"titan\s*360|nautilus\s*360", 360),
]
