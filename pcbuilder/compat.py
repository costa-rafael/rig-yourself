"""Compatibility engine.

Public API:

extract_specs(category: str, title: str) -> dict
    Parse a shop/listing title into structured specs. Always includes
    "model": a normalized key (lowercase) used to group the same product
    across shops for price comparison, e.g. "rtx 5080", "rtx 5060 ti 16gb",
    "ryzen 7 9800x3d", "core ultra 7 265k", "msi mag x870 tomahawk wifi",
    "ddr5 32gb 6000 cl30", "samsung 990 pro 2tb", "corsair rm1000x".
    Unknown fields are omitted.

check_build(items: list[dict]) -> dict
    items: [{"category", "title", "specs": dict, "qty": int, "price": float|None}]
    returns {
      "issues": [{"level": "error"|"warning"|"info", "message": str (PT-PT),
                  "parts": [category, ...]}],
      "summary": {"est_watts": int|None, "recommended_psu_w": int|None, "psu_w": int|None,
                  "missing": [category, ...], "total_price": float}
    }

SPEC_FIELDS: dict[category, list[{"key", "label", "type", "options"?}]]
    Fields the UI shows so the user can correct/complete a part's specs.

Spec values may come from the UI as strings ("1000", "sim", "ATX, mATX");
check_build coerces them. Unknown specs never cause errors — they produce an
"info" asking the user to fill the field.
"""
from __future__ import annotations

import math
import re
import unicodedata

from .models import CATEGORIES
from .specs_db import (AIO_IMPLIED_RADIATOR, AIR_COOLERS, CASES, CHIPSETS, CPUS,
                       GPUS, MODERN_SOCKETS)

# ---------------------------------------------------------------------------
# Spec fields shown in the UI
# ---------------------------------------------------------------------------
SOCKETS = ["AM5", "AM4", "LGA1851", "LGA1700"]
MEM_TYPES = ["DDR5", "DDR4"]
FORM_FACTORS = ["E-ATX", "ATX", "mATX", "ITX"]
_FF_ORDER = {"ITX": 0, "mATX": 1, "ATX": 2, "E-ATX": 3}

SPEC_FIELDS: dict[str, list[dict]] = {
    "cpu": [
        {"key": "model", "label": "Modelo", "type": "text"},
        {"key": "socket", "label": "Socket", "type": "select", "options": SOCKETS},
        {"key": "tdp_w", "label": "Consumo máx. (W)", "type": "number"},
        {"key": "memory_type", "label": "Tipo de memória", "type": "select",
         "options": ["DDR5", "DDR4", "DDR4/DDR5"]},
        {"key": "igpu", "label": "Gráfica integrada", "type": "select", "options": ["sim", "não"]},
        {"key": "cooler_included", "label": "Inclui cooler", "type": "select", "options": ["sim", "não"]},
    ],
    "gpu": [
        {"key": "model", "label": "Modelo", "type": "text"},
        {"key": "vram_gb", "label": "VRAM (GB)", "type": "number"},
        {"key": "tdp_w", "label": "Consumo da placa (W)", "type": "number"},
        {"key": "length_mm", "label": "Comprimento (mm)", "type": "number"},
        {"key": "power_connector", "label": "Conector de energia", "type": "select",
         "options": ["12V-2x6", "8-pin"]},
        {"key": "slots", "label": "Espessura (slots)", "type": "number"},
    ],
    "motherboard": [
        {"key": "model", "label": "Modelo", "type": "text"},
        {"key": "chipset", "label": "Chipset", "type": "select", "options": sorted(CHIPSETS)},
        {"key": "socket", "label": "Socket", "type": "select", "options": SOCKETS},
        {"key": "memory_type", "label": "Tipo de memória", "type": "select", "options": MEM_TYPES},
        {"key": "form_factor", "label": "Formato", "type": "select", "options": FORM_FACTORS},
        {"key": "memory_slots", "label": "Slots de RAM", "type": "number"},
        {"key": "wifi", "label": "Wi-Fi", "type": "select", "options": ["sim", "não"]},
    ],
    "ram": [
        {"key": "model", "label": "Modelo", "type": "text"},
        {"key": "memory_type", "label": "Tipo", "type": "select", "options": MEM_TYPES},
        {"key": "capacity_gb", "label": "Capacidade total (GB)", "type": "number"},
        {"key": "modules", "label": "Nº de módulos", "type": "number"},
        {"key": "speed_mts", "label": "Velocidade (MT/s)", "type": "number"},
        {"key": "cas", "label": "Latência CL", "type": "number"},
    ],
    "storage": [
        {"key": "model", "label": "Modelo", "type": "text"},
        {"key": "capacity_gb", "label": "Capacidade (GB)", "type": "number"},
        {"key": "interface", "label": "Interface", "type": "select", "options": ["nvme", "sata"]},
        {"key": "pcie_gen", "label": "Geração PCIe", "type": "select", "options": ["3", "4", "5"]},
    ],
    "psu": [
        {"key": "model", "label": "Modelo", "type": "text"},
        {"key": "wattage", "label": "Potência (W)", "type": "number"},
        {"key": "efficiency", "label": "Certificação 80 Plus", "type": "select",
         "options": ["White", "Bronze", "Silver", "Gold", "Platinum", "Titanium"]},
        {"key": "atx3", "label": "ATX 3.x / 12V-2x6 nativo", "type": "select", "options": ["sim", "não"]},
        {"key": "modular", "label": "Modular", "type": "select", "options": ["full", "semi", "no"]},
    ],
    "case": [
        {"key": "model", "label": "Modelo", "type": "text"},
        {"key": "form_factors_supported", "label": "Motherboards suportadas (ex: ATX, mATX, ITX)",
         "type": "text"},
        {"key": "max_gpu_length_mm", "label": "Comprimento máx. da gráfica (mm)", "type": "number"},
        {"key": "max_cooler_height_mm", "label": "Altura máx. do cooler (mm)", "type": "number"},
        {"key": "max_radiator_mm", "label": "Radiador máx. (mm)", "type": "number"},
    ],
    "cooler": [
        {"key": "model", "label": "Modelo", "type": "text"},
        {"key": "type", "label": "Tipo", "type": "select", "options": ["air", "aio"]},
        {"key": "radiator_mm", "label": "Radiador (mm)", "type": "number"},
        {"key": "height_mm", "label": "Altura (mm)", "type": "number"},
        {"key": "sockets", "label": "Sockets suportados (ex: AM5, LGA1700)", "type": "text"},
    ],
}
for _c in CATEGORIES:
    SPEC_FIELDS.setdefault(_c, [{"key": "model", "label": "Modelo", "type": "text"}])

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
_BRANDS = [
    "asus", "msi", "gigabyte", "asrock", "biostar", "nzxt", "zotac", "palit", "gainward", "pny",
    "inno3d", "sapphire", "powercolor", "xfx", "corsair", "kingston", "crucial", "g.skill", "gskill",
    "teamgroup", "team group", "patriot", "adata", "xpg", "samsung", "wd", "western digital",
    "seagate", "lexar", "solidigm", "sabrent", "sk hynix", "seasonic", "be quiet", "be quiet!",
    "cooler master", "thermaltake", "evga", "fsp", "deepcool", "lian li", "antec", "super flower",
    "montech", "fractal design", "fractal", "phanteks", "hyte", "noctua", "arctic", "thermalright",
    "scythe", "ekwb", "mars gaming", "nox", "tacens", "sharkoon", "aerocool", "jonsbo", "kolink",
    "intel", "amd", "nvidia", "lenovo", "hp", "netac", "toshiba", "pny", "fury", "silverstone",
]


def _norm_text(title: str) -> str:
    t = (title or "").replace("™", " ").replace("®", " ").replace("©", " ")
    t = unicodedata.normalize("NFKC", t).lower().replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", t).strip()


def _brand(t: str) -> str | None:
    for b in sorted(_BRANDS, key=len, reverse=True):
        if re.search(r"(?<![a-z0-9])" + re.escape(b) + r"(?![a-z0-9])", t):
            return {"western digital": "wd", "gskill": "g.skill", "team group": "teamgroup",
                    "be quiet!": "be quiet", "fractal": "fractal design"}.get(b, b)
    return None


_STOP = {
    "placa", "gráfica", "grafica", "processador", "motherboard", "board", "mãe", "mae", "caixa",
    "torre", "fonte", "alimentação", "alimentacao", "de", "da", "do", "com", "para", "pc", "gaming",
    "kit", "memória", "memoria", "ram", "ssd", "disco", "cooler", "cpu", "dissipador", "water",
    "novo", "nova", "usado", "usada", "selado", "selada", "garantia", "the", "and", "e", "-", "|",
    "/", "+", "case", "chassis", "atx", "matx", "micro-atx", "e-atx", "mini-itx", "itx", "mid",
    "tower", "midi", "full", "am5", "am4", "lga1700", "lga1851", "lga", "socket", "ddr5", "ddr4",
    "preto", "preta", "branco", "branca", "black", "white", "vidro", "temperado", "rgb", "argb",
    "(am5)", "(am4)", "(atx)", "(matx)", "intel", "amd",
}


def _clean_model(t: str, max_tokens: int = 5, keep_brand: str | None = None) -> str:
    toks = [x.strip("()[],;:.!\"'") for x in re.split(r"[\s,/|()\[\]]+", t)]
    toks = [x for x in toks if x and x not in _STOP and not re.fullmatch(r"\d+(gb|tb|w|mm|mhz)?", x)]
    if keep_brand:
        btoks = keep_brand.split()
        toks = [x for x in toks if x not in btoks]
        toks = btoks + toks
    return " ".join(toks[:max_tokens]) or t[:40]


def _num(v):
    """Coerce UI values ("1000", "1000W", "2,5", 650) to float; None if impossible."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return None if (isinstance(v, float) and math.isnan(v)) else float(v)
    m = re.search(r"-?\d+(?:[.,]\d+)?", str(v))
    return float(m.group(0).replace(",", ".")) if m else None


def _int(v):
    n = _num(v)
    return int(round(n)) if n is not None else None


def _bool(v):
    if isinstance(v, bool):
        return v
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return bool(v)
    s = str(v).strip().lower()
    if s in {"true", "sim", "s", "yes", "y", "1", "x", "on"}:
        return True
    if s in {"false", "não", "nao", "n", "no", "0", "off"}:
        return False
    return None


def _norm_socket(v):
    if not v:
        return None
    s = re.sub(r"[\s_-]", "", str(v).lower())
    for k in ("am5", "am4"):
        if s == k:
            return k.upper()
    m = re.search(r"(1700|1851|1200)", s)
    if m:
        return "LGA" + m.group(1)
    return str(v).strip().upper() or None


def _norm_mem(v):
    if not v:
        return None
    s = str(v).upper().replace(" ", "")
    has4, has5 = "DDR4" in s or s == "D4", "DDR5" in s or s == "D5"
    if has4 and has5:
        return "DDR4/DDR5"
    return "DDR4" if has4 else "DDR5" if has5 else None


def _norm_ff(v):
    if not v:
        return None
    s = str(v).lower().replace(" ", "").replace("_", "-")
    if s in {"e-atx", "eatx", "ssi-eeb", "eeb"}:
        return "E-ATX"
    if s in {"matx", "m-atx", "micro-atx", "microatx", "uatx"}:
        return "mATX"
    if s in {"itx", "mini-itx", "miniitx", "m-itx"}:
        return "ITX"
    if s == "atx":
        return "ATX"
    return None


def _list(v, norm=None):
    if v is None or v == "":
        return None
    items = v if isinstance(v, (list, tuple, set)) else re.split(r"[,;/|]+|\s+e\s+", str(v))
    out = []
    for x in items:
        x = norm(x.strip()) if norm else str(x).strip()
        if x and x not in out:
            out.append(x)
    return out or None


def _fmt_cap(gb: int) -> str:
    if gb >= 1000 and gb % 1000 == 0:
        return f"{gb // 1000}tb"
    if gb >= 1000:
        return f"{gb / 1000:g}tb"
    return f"{gb}gb"


# ---------------------------------------------------------------------------
# Parsers per category
# ---------------------------------------------------------------------------
def _cpu_model(t: str) -> str | None:
    m = re.search(r"ryzen\s*([3579])\s*(?:pro\s*)?(\d{4})\s?(x3d|xt|x|gt|ge|g|f)?(?![a-z0-9])", t)
    if m:
        return f"ryzen {m.group(1)} {m.group(2)}{m.group(3) or ''}"
    m = re.search(r"(?:core\s*)?ultra\s*([579])\s*(2\d{2})\s?(kf|k|f|t)?(\s*plus)?(?![a-z0-9])", t)
    if m:
        return f"core ultra {m.group(1)} {m.group(2)}{m.group(3) or ''}{' plus' if m.group(4) else ''}"
    m = re.search(r"\bi([3579])[\s-]*(1[0-4]\d{3})(ks|kf|k|f|t)?(?![a-z0-9])", t)
    if m:
        return f"core i{m.group(1)}-{m.group(2)}{m.group(3) or ''}"
    # bare AMD number, e.g. "AMD 9800X3D"
    m = re.search(r"\b([5789]\d{3})(x3d|x|g|f)?(?![a-z0-9])", t)
    if m and ("amd" in t or "ryzen" in t or m.group(2)):
        suffix = m.group(1) + (m.group(2) or "")
        for k in CPUS:
            if k.startswith("ryzen") and k.endswith(" " + suffix):
                return k
    return None


def _parse_cpu(t: str) -> dict:
    s: dict = {}
    model = _cpu_model(t)
    db = CPUS.get(model or "")
    if db:
        s.update({k: db[k] for k in ("socket", "tdp_w", "memory_type", "igpu", "cooler_included")})
    else:
        m = re.search(r"\b(am5|am4|lga\s*-?1700|lga\s*-?1851)\b", t)
        if m:
            s["socket"] = _norm_socket(m.group(1))
        if s.get("socket") in ("AM5", "LGA1851"):
            s["memory_type"] = "DDR5"
        elif s.get("socket") == "AM4":
            s["memory_type"] = "DDR4"
    s["model"] = model or _clean_model(t)
    return s


def _gpu_model(t: str) -> str | None:
    m = re.search(r"(?:rtx|gtx|geforce)\s*(?:rtx\s*)?(\d{4})(?:\s?(ti\s*super|ti|super))?(?![a-z0-9])", t)
    if m:
        suf = re.sub(r"\s+", " ", m.group(2) or "").strip()
        return f"rtx {m.group(1)}" + (f" {suf}" if suf else "")
    m = re.search(r"(?:\brx|radeon)\s*(?:rx\s*)?(\d{4})\s?(xtx|xt|gre)?(?![a-z0-9])", t)
    if m:
        return f"rx {m.group(1)}" + (f" {m.group(2)}" if m.group(2) else "")
    m = re.search(r"\barc\s*([ab]\d{3})", t)
    if m:
        return f"arc {m.group(1)}"
    return None


def _parse_gpu(t: str) -> dict:
    s: dict = {}
    base = _gpu_model(t)
    db = GPUS.get(base or "")
    m = re.search(r"\b(\d{1,2})\s*gb", t)
    if m and 2 <= int(m.group(1)) <= 48:
        s["vram_gb"] = int(m.group(1))
    elif db:
        s["vram_gb"] = db["vram_gb"]
    model = base
    if db and db["vram_variants"] and s.get("vram_gb") in db["vram_variants"]:
        model = f"{base} {s['vram_gb']}gb"
    if db:
        s["tdp_w"] = db["tdp_w"]
        s["power_connector"] = db["power_connector"]
        s["slots"] = db["slots"]
    m = re.search(r"(\d{3})(?:[.,]\d)?\s*mm", t)
    if m and 150 <= int(m.group(1)) <= 450:
        s["length_mm"] = int(m.group(1))
    if re.search(r"12v[\s-]*2x6|12vhpwr|16[\s-]*pin", t):
        s["power_connector"] = "12V-2x6"
    s["model"] = model or _clean_model(t)
    return s


_CHIPSET_RE = re.compile(
    r"\b(a320|b350|x370|b450|x470|a520|b550|x570|a620|b650e|b650|x670e|x670|b840|b850|x870e|x870|"
    r"h610|b660|h670|z690|b760|h770|z790|h810|b860|z890)(m|i)?(?![a-z0-9])")


def _parse_mb(t: str) -> dict:
    s: dict = {}
    m = _CHIPSET_RE.search(t)
    suffix = None
    if m:
        s["chipset"] = m.group(1)
        suffix = m.group(2)
        cs = CHIPSETS[m.group(1)]
        s["socket"] = cs["socket"]
        if cs["memory_type"]:
            s["memory_type"] = cs["memory_type"]
    else:
        m2 = re.search(r"\b(am5|am4|lga\s*-?1700|lga\s*-?1851)\b", t)
        if m2:
            s["socket"] = _norm_socket(m2.group(1))
    if "memory_type" not in s:
        if re.search(r"ddr4|\bd4\b", t):
            s["memory_type"] = "DDR4"
        elif re.search(r"ddr5|\bd5\b", t):
            s["memory_type"] = "DDR5"
        elif s.get("socket") == "LGA1700":
            s["memory_type"] = "DDR5"
            s["memory_type_guess"] = True  # B760/Z790 exist in DDR4 and DDR5 versions
    # form factor
    if re.search(r"\be-?atx\b|\beeb\b", t):
        s["form_factor"] = "E-ATX"
    elif re.search(r"micro[\s-]*atx|\bm-?atx\b|\bu-?atx\b", t) or suffix == "m":
        s["form_factor"] = "mATX"
    elif re.search(r"mini[\s-]*itx|\bitx\b", t) or suffix == "i" or re.search(r"\d{3}-i\b", t):
        s["form_factor"] = "ITX"
    elif re.search(r"\batx\b", t):
        s["form_factor"] = "ATX"
    if s.get("form_factor"):
        s["memory_slots"] = 2 if s["form_factor"] == "ITX" else 4
    s["wifi"] = bool(re.search(r"wi-?fi|\bax\b|\bwifi\d?\b|\bbe\b", t))
    # model: brand + product line, without generic words, e.g. "msi mag x870 tomahawk wifi"
    tt = re.sub(r"wi-?fi(?:\s*\d(?:e)?)?(?![a-z0-9])", "wifi", t)
    tt = re.sub(r"\b(ddr[45]|d[45]|am[45]|lga\s*-?\d{4}|socket|atx|e-?atx|micro[\s-]*atx|m-?atx|"
                r"mini[\s-]*itx|itx|placa[\s-]*m[ãa]e|motherboard|board|bluetooth|bt|\d\.\d)\b", " ", tt)
    s["model"] = _clean_model(tt, 7, keep_brand=_brand(t)) if s.get("chipset") or _brand(t) else _clean_model(t)
    return s


def _parse_ram(t: str) -> dict:
    s: dict = {}
    m = re.search(r"ddr\s*([345])", t)
    if m:
        s["memory_type"] = f"DDR{m.group(1)}"
    kit = re.search(r"(\d)\s*x\s*(\d{1,3})\s*gb", t)
    if kit:
        s["modules"] = int(kit.group(1))
        s["capacity_gb"] = int(kit.group(1)) * int(kit.group(2))
    else:
        m = re.search(r"\b(\d{1,3})\s*gb", t)
        if m:
            s["capacity_gb"] = int(m.group(1))
            s["modules"] = 2 if re.search(r"\bkit\b|dual", t) else 1
    m = (re.search(r"ddr[45]\s*[-\s]?\s*(\d{4})", t)
         or re.search(r"\b(\d{4})\s*(?:mhz|mt/?s|mts)", t)
         or re.search(r"\b((?:2[1-9]|3[0-9]|4[0-9]|[5-9][0-9])\d{2})\b(?!\s*(?:gb|tb|mb))", t))
    if m and 1600 <= int(m.group(1)) <= 10000:
        s["speed_mts"] = int(m.group(1))
    m = re.search(r"\bc(?:l)?\s?-?(\d{2})\b", t)
    if m and 10 <= int(m.group(1)) <= 60:
        s["cas"] = int(m.group(1))
    if "memory_type" not in s and s.get("speed_mts"):
        s["memory_type"] = "DDR5" if s["speed_mts"] >= 4800 else "DDR4"
    parts = [p for p in (
        s.get("memory_type", "").lower() or None,
        f"{s['capacity_gb']}gb" if s.get("capacity_gb") else None,
        str(s["speed_mts"]) if s.get("speed_mts") else None,
        f"cl{s['cas']}" if s.get("cas") else None) if p]
    s["model"] = " ".join(parts) if len(parts) >= 2 else _clean_model(t)
    return s


# (regex, brand, line, interface, pcie_gen)
_SSD_LINES = [
    (r"9100\s*pro", "samsung", "9100 pro", "nvme", 5),
    (r"990\s*evo\s*plus", "samsung", "990 evo plus", "nvme", 4),
    (r"990\s*evo", "samsung", "990 evo", "nvme", 4),
    (r"990\s*pro", "samsung", "990 pro", "nvme", 4),
    (r"980\s*pro", "samsung", "980 pro", "nvme", 4),
    (r"970\s*evo\s*plus", "samsung", "970 evo plus", "nvme", 3),
    (r"\b980\b", "samsung", "980", "nvme", 3),
    (r"870\s*evo", "samsung", "870 evo", "sata", None),
    (r"870\s*qvo", "samsung", "870 qvo", "sata", None),
    (r"sn8100", "wd", "black sn8100", "nvme", 5),
    (r"sn850x", "wd", "black sn850x", "nvme", 4),
    (r"sn850\b", "wd", "black sn850", "nvme", 4),
    (r"sn7100", "wd", "black sn7100", "nvme", 4),
    (r"sn770", "wd", "black sn770", "nvme", 4),
    (r"sn5000", "wd", "blue sn5000", "nvme", 4),
    (r"sn580", "wd", "blue sn580", "nvme", 4),
    (r"sn570", "wd", "blue sn570", "nvme", 3),
    (r"\bt705\b", "crucial", "t705", "nvme", 5),
    (r"\bt710\b", "crucial", "t710", "nvme", 5),
    (r"\bt700\b", "crucial", "t700", "nvme", 5),
    (r"\bt500\b", "crucial", "t500", "nvme", 4),
    (r"p5\s*plus", "crucial", "p5 plus", "nvme", 4),
    (r"p3\s*plus", "crucial", "p3 plus", "nvme", 4),
    (r"\bp310\b", "crucial", "p310", "nvme", 4),
    (r"\bp3\b", "crucial", "p3", "nvme", 3),
    (r"mx500", "crucial", "mx500", "sata", None),
    (r"renegade\s*g5", "kingston", "fury renegade g5", "nvme", 5),
    (r"fury\s*renegade", "kingston", "fury renegade", "nvme", 4),
    (r"kc3000", "kingston", "kc3000", "nvme", 4),
    (r"\bnv3\b", "kingston", "nv3", "nvme", 4),
    (r"\bnv2\b", "kingston", "nv2", "nvme", 4),
    (r"\ba400\b", "kingston", "a400", "sata", None),
    (r"\bkc600\b", "kingston", "kc600", "sata", None),
    (r"nm1090", "lexar", "nm1090", "nvme", 5),
    (r"nm790", "lexar", "nm790", "nvme", 4),
    (r"nm710", "lexar", "nm710", "nvme", 4),
    (r"p44\s*pro", "solidigm", "p44 pro", "nvme", 4),
    (r"p41\s*plus", "solidigm", "p41 plus", "nvme", 4),
    (r"platinum\s*p41", "sk hynix", "platinum p41", "nvme", 4),
    (r"mp700", "corsair", "mp700", "nvme", 5),
    (r"mp600\s*pro", "corsair", "mp600 pro", "nvme", 4),
    (r"mp600", "corsair", "mp600", "nvme", 4),
    (r"firecuda\s*540", "seagate", "firecuda 540", "nvme", 5),
    (r"firecuda\s*530", "seagate", "firecuda 530", "nvme", 4),
    (r"rocket\s*5", "sabrent", "rocket 5", "nvme", 5),
    (r"rocket\s*4\s*plus", "sabrent", "rocket 4 plus", "nvme", 4),
    (r"s70\s*blade", "adata", "xpg s70 blade", "nvme", 4),
    (r"legend\s*960", "adata", "xpg legend 960", "nvme", 4),
    (r"legend\s*850", "adata", "xpg legend 850", "nvme", 4),
    (r"\bmp44\b", "teamgroup", "mp44", "nvme", 4),
]


def _parse_storage(t: str) -> dict:
    s: dict = {}
    caps = [(float(a.replace(",", ".")), u) for a, u in re.findall(r"(\d+(?:[.,]\d+)?)\s*(tb|gb)\b", t)]
    caps = [int(round(v * 1000)) if u == "tb" else int(v) for v, u in caps]
    caps = [c for c in caps if c >= 120]
    if caps:
        s["capacity_gb"] = max(caps)
    is_hdd = bool(re.search(r"\bhdd\b|disco r[ií]gido|barracuda|ironwolf|\b\d{4}\s*rpm|3[.,]5\"?\s*sata", t))
    line = next((row for row in _SSD_LINES if re.search(row[0], t)), None)
    if line:
        s["interface"] = line[3]
        if line[4]:
            s["pcie_gen"] = line[4]
    if re.search(r"nvme|m\.2|pci-?e|gen\s*[345]", t) and not is_hdd:
        s["interface"] = "nvme"
    elif "interface" not in s and (re.search(r"\bsata\b|2[.,]5\s*(?:\"|''|pol)", t) or is_hdd):
        s["interface"] = "sata"
    m = re.search(r"(?:pci-?e(?:xpress)?|gen)\s*([345])(?:\.0)?\b", t)
    if m and s.get("interface") == "nvme":
        s["pcie_gen"] = int(m.group(1))
    if is_hdd:
        s["kind"] = "hdd"
    cap = _fmt_cap(s["capacity_gb"]) if s.get("capacity_gb") else ""
    if line:
        s["model"] = f"{line[1]} {line[2]} {cap}".strip()
    else:
        brand = _brand(t)
        kind = "hdd" if is_hdd else s.get("interface", "ssd")
        s["model"] = (" ".join(x for x in (brand, kind, cap) if x) if cap else _clean_model(t))
    return s


def _parse_psu(t: str) -> dict:
    s: dict = {}
    m = re.search(r"\b(\d{3,4})\s*w\b", t)
    if m and 300 <= int(m.group(1)) <= 2000:
        s["wattage"] = int(m.group(1))
    m = (re.search(r"80\s*\+?\s*(?:plus)?\s*(titanium|platinum|gold|silver|bronze|white)", t)
         or re.search(r"\b(titanium|platinum|gold|silver|bronze)\b", t))
    if m:
        s["efficiency"] = m.group(1).capitalize()
    if re.search(r"atx\s*3(?:\.[0-9])?|pcie?\s*5(?:\.[0-9])?|12v[\s-]*2x6|12vhpwr", t):
        s["atx3"] = True
    if re.search(r"semi[\s-]*modular", t):
        s["modular"] = "semi"
    elif re.search(r"n[ãa]o[\s-]*modular|non[\s-]*modular", t):
        s["modular"] = "no"
    elif re.search(r"modular", t):
        s["modular"] = "full"
    brand = _brand(t)
    model = None
    patterns = [
        (r"\b(rm\d{3,4}[xei]?(?:\s*shift)?|hx\d{3,4}i?|sf\d{3,4}l?|cx\d{3}[mf]?|rm\d{3,4})\b", "corsair"),
        (r"\b(mag\s*a\d{3,4}[a-z]{0,3}|mpg\s*a\d{3,4}[a-z]{0,2})\b", "msi"),
        (r"\b((?:focus|vertex|prime|core)\s*(?:gx|gm|px|tx|gc|gx)[\s-]*\d{3,4})\b", "seasonic"),
        (r"\b((?:straight|pure|dark|system)\s*power\s*\d{1,2}(?:\s*m)?)\b", "be quiet"),
        (r"\b(c\d{3,4})\b", "nzxt"),
        (r"\b(ud\d{3,4}gm)\b", "gigabyte"),
        (r"\b(px\d{3,4}[gp]?|pq\d{3,4}m)\b", "deepcool"),
        (r"\b(toughpower\s*gf\d?|smart\s*bx\d)\b", "thermaltake"),
        (r"\b(mwe\s*gold(?:\s*v\d)?|v\d{3,4}\s*sfx|v\d{3,4})\b", "cooler master"),
        (r"\b((?:rog\s*)?(?:thor|loki|strix)|tuf\s*gaming)\b", "asus"),
    ]
    for rx, b in patterns:
        if brand in (None, b) or b in t:
            mm = re.search(rx, t)
            if mm and (brand == b or b in t):
                line = re.sub(r"\s+", " ", mm.group(1)).replace(" -", "-").strip()
                model = f"{b} {line}"
                if b in ("be quiet", "asus", "thermaltake", "cooler master") and s.get("wattage") \
                        and str(s["wattage"]) not in model:
                    model += f" {s['wattage']}w"
                break
    if not model:
        if brand and s.get("wattage"):
            model = f"{brand} {s['wattage']}w" + (f" {s['efficiency'].lower()}" if s.get("efficiency") else "")
        elif s.get("wattage"):
            model = f"{s['wattage']}w" + (f" {s['efficiency'].lower()}" if s.get("efficiency") else "")
        else:
            model = _clean_model(t)
    m = re.search(r"\d{3,4}", model)
    if "wattage" not in s and m and 300 <= int(m.group(0)) <= 2000:
        s["wattage"] = int(m.group(0))
    s["model"] = model
    return s


def _parse_case(t: str) -> dict:
    s: dict = {}
    for rx, model, ffs, gpu, cool, rad in CASES:
        if re.search(rx, t):
            s.update({"model": model, "form_factors_supported": list(ffs), "max_gpu_length_mm": gpu,
                      "max_cooler_height_mm": cool, "max_radiator_mm": rad})
            return s
    if re.search(r"\be-?atx\b|full[\s-]*tower", t):
        s["form_factors_supported"] = ["E-ATX", "ATX", "mATX", "ITX"]
    elif re.search(r"\batx\b|mid[\s-]*tower|midi[\s-]*tower|torre\s*m[ée]dia", t):
        s["form_factors_supported"] = ["ATX", "mATX", "ITX"]
    elif re.search(r"micro[\s-]*atx|\bm-?atx\b", t):
        s["form_factors_supported"] = ["mATX", "ITX"]
    elif re.search(r"mini[\s-]*itx|\bitx\b", t):
        s["form_factors_supported"] = ["ITX"]
    m = re.search(r"(?:gr[áa]fica|gpu|vga)[^\d]{0,25}(\d{3})\s*mm", t)
    if m:
        s["max_gpu_length_mm"] = int(m.group(1))
    s["model"] = _clean_model(t, 5, keep_brand=_brand(t))
    return s


def _parse_cooler(t: str) -> dict:
    s: dict = {}
    is_aio = bool(re.search(r"water|\baio\b|liquid|l[íi]quid|kraken|\bh\d{2,3}i\b|galahad|ryujin|"
                            r"\bml\d{3}|\blt\d{3}|castle|nautilus|titan\s*\d{3}|ls\d{3}|"
                            r"refrigera[çc][ãa]o\s*l[íi]quida", t))
    sockets = []
    for tok, sock in (("am5", "AM5"), ("am4", "AM4"), ("1700", "LGA1700"), ("1851", "LGA1851")):
        if tok in t:
            sockets.append(sock)
    if is_aio:
        s["type"] = "aio"
        m = re.search(r"\b(120|140|240|280|360|420)\s*(?:mm)?\b", t)
        rad = int(m.group(1)) if m else None
        if not rad:
            rad = next((r for rx, r in AIO_IMPLIED_RADIATOR if re.search(rx, t)), None)
        if rad:
            s["radiator_mm"] = rad
        brand = _brand(t)
        fam = None
        for rx in (r"liquid\s*freezer\s*(?:iii|ii|3|2)?\s*(?:pro)?", r"kraken\s*(?:elite|plus|z\d+|x\d+)?",
                   r"\bh\d{2,3}i(?:\s*(?:elite|rgb|lcd|capellix))*", r"ml\d{3}[a-z]*", r"galahad\s*ii?",
                   r"ryujin\s*(?:ii|iii)?", r"ls\d{3}", r"lt\d{3}", r"castle\s*\d{3}\w*", r"nautilus",
                   r"titan", r"silent\s*loop\s*\d?", r"light\s*loop", r"pure\s*loop\s*\d?", r"tuf\s*gaming\s*lc"):
            m = re.search(rx, t)
            if m:
                fam = re.sub(r"\s+", " ", m.group(0)).strip()
                break
        if fam:
            fam = fam.replace("liquid freezer 3", "liquid freezer iii").replace("liquid freezer 2",
                                                                               "liquid freezer ii")
            model = " ".join(x for x in (brand, fam) if x)
            if rad and str(rad) not in model:
                model += f" {rad}"
            s["model"] = model
        else:
            s["model"] = _clean_model(t, 5, keep_brand=brand)
    else:
        s["type"] = "air"
        for rx, model, h in AIR_COOLERS:
            if re.search(rx, t):
                s.update({"model": model, "height_mm": h, "sockets": list(MODERN_SOCKETS)})
                break
        else:
            m = re.search(r"(\d{2,3})\s*mm\s*(?:de\s*)?(?:altura|height|alto)", t) or \
                re.search(r"(?:altura|height)\D{0,5}(\d{2,3})\s*mm", t)
            if m:
                s["height_mm"] = int(m.group(1))
            s["model"] = _clean_model(t, 5, keep_brand=_brand(t))
    if sockets:
        s["sockets"] = sorted(set(sockets) | set(s.get("sockets") or []))
    return s


_PARSERS = {"cpu": _parse_cpu, "gpu": _parse_gpu, "motherboard": _parse_mb, "ram": _parse_ram,
            "storage": _parse_storage, "psu": _parse_psu, "case": _parse_case, "cooler": _parse_cooler}


def extract_specs(category: str, title: str) -> dict:
    t = _norm_text(title)
    parser = _PARSERS.get(category)
    if not parser:
        return {"model": _clean_model(t)}
    try:
        s = parser(t)
    except Exception:  # never break scraping because of a weird title
        s = {}
    if not s.get("model"):
        s["model"] = _clean_model(t)
    return s


# ---------------------------------------------------------------------------
# Build checking
# ---------------------------------------------------------------------------
_CAT_PT = {"cpu": "processador", "gpu": "placa gráfica", "motherboard": "motherboard",
           "ram": "memória RAM", "storage": "armazenamento", "psu": "fonte de alimentação",
           "case": "caixa", "cooler": "cooler"}
_LABELS = {c: {f["key"]: f["label"] for f in fields} for c, fields in SPEC_FIELDS.items()}


def _merged_specs(item: dict) -> dict:
    """Specs parsed from the title, overridden by any non-empty stored/user specs."""
    cat = item.get("category")
    base = extract_specs(cat, item.get("title") or "") if item.get("title") else {}
    user = item.get("specs") or {}
    out = dict(base)
    for k, v in user.items():
        if v is None or (isinstance(v, str) and not v.strip()) or v == []:
            continue
        out[k] = v
    # if user edited the model, refresh DB-derived fields for keys the user didn't set
    if user.get("model") and str(user["model"]).strip().lower() != str(base.get("model", "")).lower():
        fresh = extract_specs(cat, str(user["model"]))
        for k, v in fresh.items():
            if k != "model" and k not in user:
                out[k] = v
    # a memory_type the user changed (or confirmed via memory_type_guess=false) is no longer a guess
    if cat == "motherboard" and out.get("memory_type_guess"):
        changed = user.get("memory_type") and _norm_mem(user["memory_type"]) != _norm_mem(base.get("memory_type"))
        if changed or ("memory_type_guess" in user and _bool(user["memory_type_guess"]) is False):
            out.pop("memory_type_guess", None)
    return out


def _qty(item) -> int:
    q = _int(item.get("qty"))
    return q if q and q > 0 else 1


def _db_cpu(model):
    if not model:
        return None
    m = str(model).lower().strip()
    return CPUS.get(m) or CPUS.get(_cpu_model(_norm_text(m)) or "")


def _db_gpu(model):
    if not model:
        return None
    base = _gpu_model(_norm_text(str(model)))
    return GPUS.get(base or "")


def _ceil50(x: float) -> int:
    return int(math.ceil(x / 50.0) * 50)


def check_build(items: list[dict]) -> dict:
    issues: list[dict] = []

    def add(level, msg, *parts):
        issues.append({"level": level, "message": msg, "parts": list(parts)})

    def ask(cat, key, title):
        add("info", f"Não consegui determinar «{_LABELS.get(cat, {}).get(key, key)}» de "
                    f"{_CAT_PT[cat]} «{title}». Preenche esse campo nas especificações "
                    f"para uma verificação completa.", cat)

    by_cat: dict[str, list[tuple[dict, dict]]] = {}
    for it in items or []:
        cat = it.get("category")
        if cat not in CATEGORIES:
            continue
        by_cat.setdefault(cat, []).append((it, _merged_specs(it)))

    total = round(sum((_num(i.get("price")) or 0) * _qty(i) for i in items or []), 2)
    missing = [c for c in CATEGORIES if c not in by_cat]

    for cat in ("cpu", "motherboard", "psu", "case", "cooler"):
        n = sum(_qty(i) for i, _ in by_cat.get(cat, []))
        if n > 1:
            add("warning", f"Tens {n} itens em «{CATEGORIES[cat]}»; um PC só usa um. "
                           f"A verificação considera apenas o primeiro.", cat)

    def first(cat):
        lst = by_cat.get(cat)
        return (lst[0][0].get("title") or lst[0][1].get("model") or cat, lst[0][1]) if lst else (None, None)

    cpu_t, cpu = first("cpu")
    mb_t, mb = first("motherboard")
    gpu_t, gpu = first("gpu")
    psu_t, psu = first("psu")
    case_t, case = first("case")
    cool_t, cool = first("cooler")

    cpu_db = _db_cpu(cpu.get("model")) if cpu else None
    gpu_db = _db_gpu(gpu.get("model")) if gpu else None

    # ---------------- CPU <-> motherboard ----------------
    cpu_socket = _norm_socket(cpu.get("socket")) if cpu else None
    mb_socket = _norm_socket(mb.get("socket")) if mb else None
    chipset = str(mb.get("chipset") or "").lower().strip() if mb else ""
    if cpu and not cpu_socket:
        ask("cpu", "socket", cpu_t)
    if mb and not mb_socket:
        ask("motherboard", "socket", mb_t)
    if cpu_socket and mb_socket:
        if cpu_socket != mb_socket:
            add("error", f"Socket incompatível: o processador usa {cpu_socket} e a motherboard é "
                         f"{mb_socket}.", "cpu", "motherboard")
        elif cpu_db and chipset in CHIPSETS:
            gen, bgen = cpu_db["gen"], CHIPSETS[chipset]["gen"]
            needs_bios = (
                (gen == "zen5" and bgen == "am5-600")
                or (gen == "zen4g" and bgen == "am5-600")
                or (gen == "zen3" and bgen == "am4-old")
                or (gen in ("raptor", "raptor14") and bgen == "intel-600")
            )
            if needs_bios:
                add("warning", f"A motherboard {chipset.upper()} pode precisar de atualização de BIOS "
                               f"para suportar o {cpu.get('model')}. Confirma a versão da BIOS ou "
                               f"escolhe uma com BIOS Flashback.", "cpu", "motherboard")

    # ---------------- RAM ----------------
    ram_list = by_cat.get("ram", [])
    ram_types = set()
    total_modules, total_cap, max_speed, unknown_modules = 0, 0, None, False
    for it, r in ram_list:
        q = _qty(it)
        rt = _norm_mem(r.get("memory_type"))
        if rt:
            ram_types.add(rt)
        else:
            ask("ram", "memory_type", it.get("title") or r.get("model"))
        mods = _int(r.get("modules"))
        if mods:
            total_modules += mods * q
        else:
            unknown_modules = True
        cap = _int(r.get("capacity_gb"))
        if cap:
            total_cap += cap * q
        sp = _int(r.get("speed_mts"))
        if sp:
            max_speed = max(max_speed or 0, sp)
    if len(ram_types) > 1:
        add("error", "Misturaste memória DDR4 e DDR5 — não podem ser usadas juntas.", "ram")
    ram_type = next(iter(ram_types)) if len(ram_types) == 1 else None
    mb_mem = _norm_mem(mb.get("memory_type")) if mb else None
    if mb and not mb_mem:
        ask("motherboard", "memory_type", mb_t)
    if ram_type and mb_mem and mb_mem != "DDR4/DDR5" and ram_type != mb_mem:
        if mb.get("memory_type_guess") and _bool(mb.get("memory_type_guess")) is not False:
            add("warning", f"A memória é {ram_type} mas esta motherboard ({chipset.upper() or 'LGA1700'}) "
                           f"existe em versões DDR4 e DDR5 e assumi {mb_mem}. Confirma qual é a versão.",
                "ram", "motherboard")
        else:
            add("error", f"Memória incompatível: a RAM é {ram_type} e a motherboard só aceita {mb_mem}.",
                "ram", "motherboard")
    elif ram_type and not mb and cpu:
        cpu_mem = _norm_mem(cpu.get("memory_type"))
        if cpu_mem and cpu_mem != "DDR4/DDR5" and cpu_mem != ram_type:
            add("error", f"O processador só suporta {cpu_mem} e a RAM escolhida é {ram_type}.", "ram", "cpu")
    if ram_list and max_speed and ram_type:
        plat = cpu_socket or mb_socket
        if ram_type == "DDR5":
            limit = {"AM5": 6400, "LGA1851": 8000, "LGA1700": 7200}.get(plat, 6400)
            if max_speed > limit:
                sweet = {"AM5": "6000–6400 MT/s", "LGA1851": "6400–8000 MT/s",
                         "LGA1700": "6000–7200 MT/s"}.get(plat, "6000–6400 MT/s")
                add("info", f"RAM a {max_speed} MT/s está acima do ponto ideal da plataforma ({sweet}); "
                            f"o ganho real é pequeno e pode não estabilizar. Kits 6000 CL30 costumam "
                            f"ser a melhor relação preço/desempenho.", "ram")
        elif ram_type == "DDR4" and max_speed > 3600:
            add("info", f"DDR4 a {max_speed} MT/s está acima do ponto ideal (3200–3600 MT/s); "
                        f"pode não compensar o preço.", "ram")
    if ram_list and total_modules:
        slots = _int(mb.get("memory_slots")) if mb else None
        if not slots and mb and _norm_ff(mb.get("form_factor")) == "ITX":
            slots = 2
        if slots and total_modules > slots:
            add("error", f"Tens {total_modules} módulos de RAM mas a motherboard só tem {slots} slots.",
                "ram", "motherboard")
        if ram_type == "DDR5" and total_modules > 2 and (max_speed or 0) >= 5600:
            add("warning", f"{total_modules} módulos DDR5 a {max_speed} MT/s raramente são estáveis; "
                           f"com 4 módulos a velocidade costuma ficar em 5200–5600 MT/s. "
                           f"Prefere 2 módulos de maior capacidade (ex: 2x32GB).", "ram")
    if ram_list and total_cap and not unknown_modules:
        gpu_tier = gpu_db["tier"] if gpu_db else 0
        if total_cap < 16:
            add("warning", f"Só {total_cap}GB de RAM — para jogos atuais recomenda-se pelo menos 32GB.", "ram")
        elif total_cap < 32 and gpu_tier >= 4:
            add("info", f"{total_cap}GB de RAM é curto para uma build deste nível; 32GB é o recomendado.", "ram")

    # ---------------- Motherboard <-> case ----------------
    mb_ff = _norm_ff(mb.get("form_factor")) if mb else None
    case_ffs = _list(case.get("form_factors_supported"), _norm_ff) if case else None
    if case_ffs:
        case_ffs = [x for x in case_ffs if x]
    if mb and not mb_ff:
        ask("motherboard", "form_factor", mb_t)
    if case and not case_ffs:
        ask("case", "form_factors_supported", case_t)
    if mb_ff and case_ffs and mb_ff not in case_ffs:
        add("error", f"A motherboard {mb_ff} não cabe na caixa (suporta: {', '.join(case_ffs)}).",
            "motherboard", "case")

    # ---------------- GPU <-> case ----------------
    gpu_len = _int(gpu.get("length_mm")) if gpu else None
    case_gpu = _int(case.get("max_gpu_length_mm")) if case else None
    if gpu and case:
        if gpu_len and case_gpu:
            if gpu_len > case_gpu:
                add("error", f"A placa gráfica ({gpu_len} mm) é maior do que o máximo da caixa "
                             f"({case_gpu} mm).", "gpu", "case")
            elif case_gpu - gpu_len < 15:
                add("info", f"A placa gráfica ({gpu_len} mm) cabe à justa na caixa (máx. {case_gpu} mm); "
                            f"confirma se ventoinhas/radiador frontais não reduzem o espaço.", "gpu", "case")
        elif case_gpu and gpu_db:
            lo, hi = gpu_db["length_mm_range"]
            if lo > case_gpu:
                add("warning", f"Placas {gpu.get('model')} costumam ter {lo}–{hi} mm e a caixa só aceita "
                               f"{case_gpu} mm. Confirma o comprimento deste modelo.", "gpu", "case")
            elif hi > case_gpu:
                add("info", f"Alguns modelos {gpu.get('model')} chegam a {hi} mm e a caixa aceita até "
                            f"{case_gpu} mm. Preenche o comprimento da placa para confirmar.", "gpu", "case")
        else:
            add("info", "Não sei o comprimento da placa gráfica e/ou o máximo da caixa — confirma que a "
                        "gráfica cabe (preenche «Comprimento (mm)» e «Comprimento máx. da gráfica»).",
                "gpu", "case")

    # ---------------- Cooler ----------------
    cpu_power = _num(cpu.get("tdp_w")) if cpu else None
    if cool:
        ctype = str(cool.get("type") or "").lower()
        height = _int(cool.get("height_mm"))
        rad = _int(cool.get("radiator_mm"))
        if case:
            case_cool = _int(case.get("max_cooler_height_mm"))
            case_rad = _num(case.get("max_radiator_mm"))
            if ctype != "aio" and height and case_cool is not None and case_cool > 0:
                if height > case_cool:
                    add("error", f"O cooler ({height} mm) é mais alto do que a caixa permite "
                                 f"({case_cool} mm).", "cooler", "case")
            elif ctype != "aio" and height and case_cool is None:
                ask("case", "max_cooler_height_mm", case_t)
            if ctype == "aio" and rad and case_rad is not None:
                if case_rad == 0:
                    add("warning", f"A caixa não suporta radiadores (ou só muito pequenos) e o water "
                                   f"cooler tem {rad} mm.", "cooler", "case")
                elif rad > case_rad:
                    add("warning", f"O radiador de {rad} mm pode não caber: a caixa suporta até "
                                   f"{int(case_rad)} mm.", "cooler", "case")
        if ctype == "aio" and not rad:
            ask("cooler", "radiator_mm", cool_t)
        csockets = _list(cool.get("sockets"), _norm_socket)
        if cpu_socket:
            if csockets:
                mount = {"AM4": {"AM4", "AM5"}, "AM5": {"AM4", "AM5"},
                         "LGA1700": {"LGA1700", "LGA1851"}, "LGA1851": {"LGA1700", "LGA1851"}}
                if not (set(csockets) & mount.get(cpu_socket, {cpu_socket})):
                    add("error", f"O cooler não suporta o socket {cpu_socket} "
                                 f"(suporta: {', '.join(csockets)}).", "cooler", "cpu")
            else:
                add("info", f"Confirma que o cooler suporta o socket {cpu_socket} (preenche «Sockets "
                            f"suportados»). Coolers antigos podem precisar de kit de montagem.", "cooler")
        if ctype == "air" and height and height < 100 and cpu_power and cpu_power > 120:
            add("warning", f"Um cooler low-profile ({height} mm) provavelmente não arrefece bem um "
                           f"processador de {int(cpu_power)} W.", "cooler", "cpu")
    elif cpu:
        inc = _bool(cpu.get("cooler_included"))
        if inc is False:
            add("warning", "O processador não inclui cooler e não há nenhum cooler na build.", "cpu", "cooler")
        elif inc is None:
            add("warning", "Não há cooler na build e não sei se o processador traz cooler de origem — "
                           "confirma ou adiciona um cooler.", "cpu", "cooler")
        elif cpu_power and cpu_power > 120:
            add("info", "Vais usar o cooler de origem; para este processador um cooler melhor reduz "
                        "temperatura e ruído.", "cpu", "cooler")

    # ---------------- Graphics ----------------
    if not gpu:
        igpu = _bool(cpu.get("igpu")) if cpu else None
        if cpu and igpu is False:
            add("error", "O processador não tem gráfica integrada e não há placa gráfica — o PC não dá imagem.",
                "cpu", "gpu")
        elif cpu and igpu is None:
            add("warning", "Não há placa gráfica e não sei se o processador tem gráfica integrada.", "cpu", "gpu")
        elif cpu:
            add("info", "Sem placa gráfica dedicada: vais usar a gráfica integrada do processador "
                        "(insuficiente para jogos exigentes).", "gpu")
    elif len(by_cat["gpu"]) > 1 or _qty(by_cat["gpu"][0][0]) > 1:
        add("info", "Tens mais do que uma placa gráfica; jogos não tiram partido de várias GPUs. "
                    "A estimativa de consumo usa só a primeira.", "gpu")

    # ---------------- Power ----------------
    gpu_power = _num(gpu.get("tdp_w")) if gpu else 0.0
    if gpu and gpu_power is None:
        ask("gpu", "tdp_w", gpu_t)
    if cpu and cpu_power is None:
        ask("cpu", "tdp_w", cpu_t)
    est = rec = None
    psu_w = _int(psu.get("wattage")) if psu else None
    if cpu and cpu_power is not None and gpu_power is not None:
        est = int(round(cpu_power + gpu_power + 75))
        rec = _ceil50(est * 1.4)
        if gpu_db:
            rec = max(rec, gpu_db["rec_psu_w"])
    if psu:
        watt = _int(psu.get("wattage"))
        if not watt:
            ask("psu", "wattage", psu_t)
        elif est:
            if watt < est:
                add("error", f"A fonte de {watt} W não chega: o consumo estimado é ~{est} W "
                             f"(recomendado {rec} W).", "psu")
            elif watt < rec:
                add("warning", f"A fonte de {watt} W está abaixo do recomendado ({rec} W) para um consumo "
                               f"estimado de ~{est} W; pode desligar-se em picos de carga.", "psu")
        if gpu:
            conn = str(gpu.get("power_connector") or "").lower()
            if "12v" in conn or "16" in conn:
                atx3 = _bool(psu.get("atx3"))
                if atx3 is not True:
                    add("info", "A placa gráfica usa conector 12V-2x6 (16 pinos). "
                                + ("Esta fonte não indica ser ATX 3.x" if atx3 is False
                                   else "Não sei se a fonte é ATX 3.x")
                                + " — se não tiver cabo 12V-2x6 nativo, terás de usar o adaptador "
                                  "8-pin da gráfica (encaixa-o bem até ao fim).", "psu", "gpu")
    elif cpu or gpu:
        if rec:
            add("info", f"Falta a fonte de alimentação; recomendo pelo menos {rec} W.", "psu")

    # ---------------- Storage ----------------
    if "storage" not in by_cat:
        add("warning", "Não há armazenamento (SSD) na build — precisas de pelo menos um para instalar o sistema.",
            "storage")

    # ---------------- Balance ----------------
    if cpu_db and gpu_db:
        ct, gt = cpu_db["tier"], gpu_db["tier"]
        if gt >= 5 and ct <= 2:
            add("info", f"O processador {cpu.get('model')} pode limitar a {gpu.get('model')} em muitos jogos "
                        f"(sobretudo a 1080p/1440p). Considera um CPU mais rápido (ex: Ryzen 7 9800X3D).",
                "cpu", "gpu")
        elif gt >= 6 and ct <= 3:
            add("info", f"Com uma {gpu.get('model')}, um processador mais rápido (ex: Ryzen 7 9800X3D) "
                        f"aproveitaria melhor a gráfica.", "cpu", "gpu")
        elif ct >= 5 and gt <= 2:
            add("info", f"Build desequilibrada: o processador é de topo mas a gráfica ({gpu.get('model')}) "
                        f"é de entrada — para jogos compensa investir mais na gráfica.", "cpu", "gpu")

    order = {"error": 0, "warning": 1, "info": 2}
    issues.sort(key=lambda i: order[i["level"]])
    return {
        "issues": issues,
        "summary": {"est_watts": est, "recommended_psu_w": rec, "psu_w": psu_w,
                    "missing": missing, "total_price": total},
    }
