#!/usr/bin/env python3
"""
TR. Šaraf (Bijeljina) — Full Excel Inventory ETL & Catalog Builder (v4)
Reads:  /home/antigravity/upload/Popis robe 2026 novi.xlsx
        /home/antigravity/saraf-katalog/scripts/warehouse_catalog_plan.json
        /home/antigravity/saraf-katalog/scripts/engineer_image_spec.json
        /home/antigravity/saraf-katalog/scripts/asset_manifest.json
Writes: /home/antigravity/saraf-katalog/data/catalog.json
        /home/antigravity/saraf-katalog/data/Katalog_Saraf_WooCommerce_Clean.csv
        /home/antigravity/saraf-katalog/Katalog_WooCommerce_v3_CLEAN.csv
        /home/antigravity/saraf-katalog/QA_REPORT.md
"""
import collections
import csv
import hashlib
import json
import os
import re
import statistics
import unicodedata
import zipfile
import xml.etree.ElementTree as ET

_FORBIDDEN_NAME_PREFIX_HASHES = frozenset({"bd04ac989ae3bc32", "ac8087d423a8047c"})


def _contains_forbidden_personal_name(text: str) -> bool:
    if not text:
        return False
    folded = "".join(
        ch for ch in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(ch)
    )
    for tok in re.findall(r"[a-z]{6,}", folded):
        for i in range(0, len(tok) - 5):
            if hashlib.sha256(tok[i : i + 6].encode("ascii")).hexdigest()[:16] in _FORBIDDEN_NAME_PREFIX_HASHES:
                return True
    return False

EXCEL_PATH = "/home/antigravity/upload/Popis robe 2026 novi.xlsx"
OUT_DIR = "/home/antigravity/saraf-katalog"
PLAN_PATH = os.path.join(OUT_DIR, "scripts", "warehouse_catalog_plan.json")
IMAGE_SPEC_PATH = os.path.join(OUT_DIR, "scripts", "engineer_image_spec.json")
MANIFEST_PATH = os.path.join(OUT_DIR, "scripts", "asset_manifest.json")
OVERRIDES_PATH = os.path.join(OUT_DIR, "scripts", "user_image_overrides.json")
from non_fastener_consolidation import consolidate_non_fastener, NON_FASTENER_ALIAS_HINTS
JSON_OUT = os.path.join(OUT_DIR, "data", "catalog.json")
CSV_OUT_DATA = os.path.join(OUT_DIR, "data", "Katalog_Saraf_WooCommerce_Clean.csv")
CSV_OUT_LEGACY = os.path.join(OUT_DIR, "Katalog_WooCommerce_v3_CLEAN.csv")
REPORT_OUT = os.path.join(OUT_DIR, "QA_REPORT.md")

VERIFIED_DIN_DRAW = {
    "DIN 933", "DIN 931", "DIN 912", "DIN 7991", "DIN 965",
    "DIN 934", "DIN 985", "DIN 125", "DIN 9021", "DIN 975",
}

KEEP_UPPER_TOKENS = {
    "DIN", "ISO", "JUS", "SDS", "HSS", "HVLP", "LED", "USB", "CO2", "WC",
    "A2", "A4", "PU", "PVC", "AL", "FE", "CRV", "CRMO", "HTZ", "AEG",
    "GEKO", "FREUD", "PROTECH", "TVARDY", "ZHIWEI", "BERNER", "FISCHER",
    "B+D", "B16", "B18", "B22", "MK2", "MK3", "PH1", "PH2", "PH3", "PZ1", "PZ2", "PZ3",
    "TX", "T20", "T25", "T30", "T40", "3K", "E27R", "E6013", "ZN", "INOX",
    "MAX", "PLUS", "PRO", "SX", "HM", "AT", "FIS", "MIT", "BX", "2U1", "SSK-P",
    "EPDM", "MIG", "MAG", "15AK", "24KD", "WD", "VDE", "RAL", "UNIT", "PT",
}

CATEGORIES = [
    {
        "id": "vijcana-roba",
        "name": "Vijčana roba",
        "imgKey": "cat-vijcana",
        "subcategories": [
            "Mašinski vijci",
            "Imbus vijci",
            "Vijci za lim",
            "Vijci za drvo i ivericu",
            "Torban i hangar vijci",
            "Matice i navrtke",
            "Podloške",
            "Navojne šipke",
            "Specijalni vijci i rascjepke",
        ],
    },
    {
        "id": "ankeri-tiple-nitne",
        "name": "Ankeri, tiple i nitne",
        "imgKey": "cat-ankeri",
        "subcategories": [
            "Ankeri za beton",
            "Najlonski i udarni tiplovi",
            "Pop nitne i zakovice",
        ],
    },
    {
        "id": "alat-oprema",
        "name": "Alat i oprema",
        "imgKey": "cat-alat",
        "subcategories": [
            "Burgije, boreri i krune",
            "Rezne i brusne ploče",
            "Ključevi i gedore",
            "Kliješta, odvijači i čekići",
            "Bitovi, ureznice i pribor",
        ],
    },
    {
        "id": "okov-galanterija",
        "name": "Okov i galanterija",
        "imgKey": "cat-okov",
        "subcategories": [
            "Brave, cilindri i katanci",
            "Šarke, baglame i klizači",
            "Vezni limovi, uglovi i čepovi",
            "Točkovi i točkići",
        ],
    },
    {
        "id": "potrosni-materijal",
        "name": "Potrošni materijal i oprema",
        "imgKey": "cat-potrosni",
        "subcategories": [
            "Zavarivanje i lemljenje",
            "Lepkovi, silikoni i hemija",
            "Farbanje i pneumatika",
            "Zaštitna HTZ oprema",
            "Trake, vezice i šelne",
            "Baterije i osvetljenje",
            "Ostala oprema i domaćinstvo",
        ],
    },
    {
        "id": "sajle-lanci",
        "name": "Sajle, lanci i teretni pribor",
        "imgKey": "cat-sajle",
        "subcategories": [
            "Sajle i lanci",
            "Španeri i karabinjeri",
            "Žabice, škopci i kuke",
        ],
    },
]

# Synchronized with scripts/engineer_image_spec.json (subcategoryDefaultImgRecommendations)
SUBCAT_DEFAULT_IMG = {
    "Mašinski vijci": "prod-masinski-vijak",
    "Imbus vijci": "prod-imbus-vijak",
    "Vijci za lim": "prod-vijak-lim",
    "Vijci za drvo i ivericu": "prod-vijak-drvo",
    "Torban i hangar vijci": "prod-torban",
    "Matice i navrtke": "prod-matica",
    "Podloške": "prod-podloska",
    "Navojne šipke": "prod-navojna-sipka",
    "Specijalni vijci i rascjepke": "prod-rascjepka-ekser",
    "Ankeri za beton": "prod-anker",
    "Najlonski i udarni tiplovi": "prod-tipl",
    "Pop nitne i zakovice": "prod-pop-nitna",
    "Burgije, boreri i krune": "prod-burgija-metal",
    "Rezne i brusne ploče": "prod-rezna-ploca",
    "Ključevi i gedore": "prod-gedora-racna",
    "Kliješta, odvijači i čekići": "prod-klijesta",
    "Bitovi, ureznice i pribor": "prod-bitovi-set",
    "Brave, cilindri i katanci": "prod-brava-cilindar",
    "Šarke, baglame i klizači": "prod-sarka-vezni",
    "Vezni limovi, uglovi i čepovi": "prod-ugaonik-lim",
    "Točkovi i točkići": "prod-tockic",
    "Zavarivanje i lemljenje": "prod-elektroda",
    "Lepkovi, silikoni i hemija": "prod-silikon-lepak",
    "Farbanje i pneumatika": "prod-pistolj-lakiranje",
    "Zaštitna HTZ oprema": "prod-htz-rukavice",
    "Trake, vezice i šelne": "prod-trake-vezice",
    "Baterije i osvetljenje": "prod-lampa-led",
    "Ostala oprema i domaćinstvo": "prod-domacinstvo",
    "Sajle i lanci": "prod-sajla-lanac",
    "Španeri i karabinjeri": "prod-spaner-karabinjer",
    "Žabice, škopci i kuke": "prod-skopac-kuka",
}

METRIC_BOLT_FAMILIES = {
    "masinski-vijak-din-933-8-8",
    "masinski-vijak-din-933-10-9",
    "masinski-vijak-din-933-5-8",
    "masinski-vijak-din-933-a2",
    "masinski-vijak-din-933-a4",
    "masinski-vijak-din-931-8-8",
    "masinski-vijak-din-931-10-9",
    "masinski-vijak-din-931-a2",
    "masinski-vijak-din-960-10-9",
    "masinski-vijak-din-961-8-8",
    "masinski-vijak-din-961-10-9",
    "masinski-vijak-din-963",
    "masinski-vijak-din-965",
    "masinski-vijak-din-965-a2",
    "masinski-vijak-din-84",
    "masinski-vijak-din-7985",
    "masinski-vijak-za-rucke-okov-m4",
    "imbus-vijak-din-912-8-8",
    "imbus-vijak-din-912-12-9",
    "imbus-vijak-din-912-a2",
    "imbus-vijak-din-7991-10-9",
    "imbus-vijak-din-7991-12-9",
    "imbus-vijak-din-7991-a2",
    "imbus-vijak-bez-glave-din-914",
    "torban-vijak-din-603",
    "torban-vijak-din-603-8-8",
    "torban-vijak-din-603-a2",
    "hangar-vijak-drvo-metal",
    "hangar-vijak-a2",
    "lemes-vijak-8-8",
    "raonik-vijak",
    "vijak-lamel",
    "vijak-za-skelu",
}

METRIC_SINGLE_FAMILIES = {
    "matica-sestostrana-din-934",
    "matica-sestostrana-din-934-10-9",
    "matica-sestostrana-din-934-a2",
    "matica-sestostrana-din-934-a4",
    "samokociva-matica-din-985",
    "samokociva-matica-din-985-a2",
    "slijepa-matica-din-1587",
    "slijepa-matica-din-1587-a2",
    "leptir-matica-din-315",
    "leptir-matica-din-315-a2",
    "matica-sa-prirubnicom-din-6923",
    "produzena-matica-din-6334",
    "kandzasta-unit-navrtka-din-1624",
    "niska-matica-din-439",
    "matica-lamel",
    "matica-lijeva",
    "mesingana-matica-din-934",
    "podloska-ravna-din-125",
    "podloska-ravna-din-125-a2",
    "podloska-ravna-din-125-a4",
    "podloska-siroka-din-9021",
    "podloska-siroka-din-9021-a2",
    "opruzna-podloska-din-127",
    "opruzna-podloska-din-127-a2",
    "nazubljena-podloska-din-6798",
    "zaptivna-podloska-bakar",
    "u-vijak",
    "klin-sa-poprecnim-navojem",
}

THREADED_ROD_FAMILIES = {
    "navojna-sipka-din-975-4-8",
    "navojna-sipka-din-975-8-8",
    "navojna-sipka-din-975-10-9",
    "navojna-sipka-din-975-a2",
}

PLAIN_2D_FAMILIES = {
    "samobuseci-vijak-din-7504-k",
    "samobuseci-vijak-din-7504-k-a2",
    "samobuseci-krovni-farmer-vijak-ral",
    "samobuseci-vijak-din-7504-m",
    "samobuseci-vijak-din-7504-n",
    "samobuseci-vijak-din-7504-n-a2",
    "samobuseci-vijak-din-7504-o",
    "samobuseci-vijak-din-7504-o-a2",
    "samobuseci-vijak-din-7504-p",
    "vijak-za-lim-din-7981",
    "vijak-za-lim-din-7982",
    "samobuseci-vijak-siroka-glava",
    "vijak-za-lim-siroka-glava",
    "vijak-za-gips-samobuseci",
    "vijak-za-ivericu",
    "vijak-za-ivericu-inox-a2",
    "konstrukcijski-vijak-drvo-tx-upustena",
    "konstrukcijski-vijak-drvo-tx-tanjirasta",
    "vijak-za-drvo-sestougaoni-din-571",
    "vijak-za-drvo-sestougaoni-din-571-a2",
    "salonit-vijak",
    "salonit-vijak-a2",
    "konfirmat-vijak",
    "turbo-vijak-za-beton-stolariju",
    "vijak-za-gips-obicni",
    "vijak-sa-okom-drvo",
    "vijak-sa-okom-gips",
    "vijak-kuka-gips",
    "vijak-za-okov",
    "hangar-vijak-drvo-drvo",
    "ekofix-vijak",
    "elasticni-zatik-din-1481",
    "vijak-sa-kosuljom",
    "lijepljena-epdm-podloska-a2",
}


def ascii_fold(s: str) -> str:
    rep = str.maketrans({
        "š": "s", "đ": "dj", "č": "c", "ć": "c", "ž": "z",
        "Š": "S", "Đ": "Dj", "Č": "C", "Ć": "C", "Ž": "Z",
    })
    s = s.translate(rep)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    return s


def slugify(s: str) -> str:
    s = ascii_fold(s).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:64] or "artikal"


def fmt_num(num_val) -> str:
    val = float(num_val)
    if val.is_integer():
        return str(int(val))
    return f"{val:g}".replace(".", ",")


def sku_num_token(num_val) -> str:
    val = float(num_val)
    if val.is_integer():
        return str(int(val))
    return f"{val:g}".replace(".", "")


def sku_numeric_rank(sku: str) -> int:
    m = re.match(r"^SAR-(\d+)", sku)
    return int(m.group(1)) if m else 999999


def extract_excel_rows(xlsx_path: str):
    rows_out = []
    garbage_b = re.compile(
        r"^(NAZIV ARTIKLA|SVEGA|ZBIR|UKUPNO|PRENOS|Z-?\d+/\d+|TR\.\s*ŠARAF|Popisna|\(Naziv|Prodavnica|sve)\b",
        re.I,
    )
    with zipfile.ZipFile(xlsx_path) as z:
        ns = {"main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        wb_xml = ET.fromstring(z.read("xl/workbook.xml"))
        rels_xml = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        rid_to_target = {
            rel.attrib["Id"]: "xl/" + rel.attrib["Target"].lstrip("/")
            for rel in rels_xml
        }
        ss = []
        if "xl/sharedStrings.xml" in z.namelist():
            ss_xml = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in ss_xml.findall("main:si", ns):
                ss.append("".join(t.text or "" for t in si.findall(".//main:t", ns)))

        sheets = [
            (
                s.attrib["name"],
                rid_to_target[
                    s.attrib[
                        "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
                    ]
                ],
            )
            for s in wb_xml.findall(".//main:sheet", ns)
        ]

        for sname, spath in sheets:
            root = ET.fromstring(z.read(spath))
            for row in root.findall(".//main:sheetData/main:row", ns):
                vals = {}
                for c in row.findall("main:c", ns):
                    ref = c.attrib.get("r", "")
                    m_col = re.match(r"[A-Z]+", ref)
                    if not m_col:
                        continue
                    col = m_col.group(0)
                    t = c.attrib.get("t")
                    v = c.find("main:v", ns)
                    if v is not None and v.text is not None:
                        vals[col] = ss[int(v.text)] if t == "s" else v.text
                    else:
                        isel = c.find("main:is", ns)
                        if isel is not None:
                            vals[col] = "".join(
                                x.text or "" for x in isel.findall(".//main:t", ns)
                            )
                b = str(vals.get("B", "")).strip()
                e = str(vals.get("E", "")).strip()
                f = str(vals.get("F", "")).strip()
                a = str(vals.get("A", "")).strip()
                if (
                    not b
                    or garbage_b.match(b)
                    or re.match(r"^Z-?\d+/\d+", b, re.I)
                    or "POPIS" in b.upper()
                    or "ŠARAF" in b.upper()
                    or "KOMISIJA" in b.upper()
                    or _contains_forbidden_personal_name(b)
                ):
                    continue
                rows_out.append(
                    {
                        "sheet": sname,
                        "row": row.attrib.get("r", ""),
                        "a": a,
                        "raw_name": b,
                        "raw_code": e,
                        "raw_unit": f,
                    }
                )
    return rows_out


def norm_unit(u: str) -> str:
    u = u.strip().lower()
    if not u or u in ("kom", "kom."):
        return "kom"
    return u


def smart_title_case(s: str) -> str:
    words = s.split()
    if not words:
        return s
    out = []
    for i, w in enumerate(words):
        bare = re.sub(r"[^A-Za-z0-9čćšđžČĆŠĐŽ+/\-]", "", w).upper()
        if bare in KEEP_UPPER_TOKENS or re.match(r"^(?:M\d+|PH\d|PZ\d|T\d+|TX\d+|E\d+|A[24])$", bare):
            out.append(w.upper() if bare in KEEP_UPPER_TOKENS else w)
        elif i == 0:
            out.append(w[0].upper() + w[1:].lower())
        else:
            if w.isupper() and len(w) >= 2:
                out.append(w.lower())
            else:
                out.append(w)
    return " ".join(out)


def clean_and_parse(raw: str):
    s = re.sub(r"\s+", " ", raw.strip())
    s = re.sub(r"(?i)\bviyak\b", "Vijak", s)
    s = re.sub(r"(?i)\bsjlu\b", "sajlu", s)
    s = re.sub(r"(?i)\bm116\b", "M16", s)
    s = re.sub(r"(?i)\bmmmm\b", "mm", s)
    s = re.sub(r"(?i)\bsds\s*pus\b", "SDS Plus", s)
    s = re.sub(r"(?i)\b(lim\s*vij[^0-9]*7982\s*)48x50\b", r"\g<1>4,8x50", s)

    # Critical fix: DIN 84 Form A letter stripping BEFORE dimension parsing (SAR-1121, SAR-1220, SAR-2512)
    s = re.sub(r"(?i)\bdin[\.\s]*84\s*a(?=\d|\s|$)", "DIN 84 ", s)
    s = re.sub(r"(?i)^84\s*a(?=\s|\d)", "DIN 84 ", s)

    # Critical fix: SAM.P4.2X16 (SAR-2132) & SAMO.VIJ.PH 4.2X25 (SAR-2106) without swallowing leading digit
    s = re.sub(r"(?i)\b(?:vijak|vij\.?)\s+sam\.?\s*p(?=\d)", "Samobušeći vijak DIN 7504 P ", s)
    s = re.sub(r"(?i)\bsam\.?\s*vij(?:ak)?\.?\s*p(?=\d)", "Samobušeći vijak DIN 7504 P ", s)
    s = re.sub(r"(?i)\bsamo\.?\s*vij\.?\s*ph(?=\s*\d)", "Samobušeći vijak DIN 7504 P ", s)

    # Critical fix: VIJ.SAMOU.Š.GL.4.2X40 (SAR-2144) & Vijak sam,siroka gl,4,2x25 (SAR-1473)
    s = re.sub(r"(?i)\bvij\.?\s*samou\.?\s*[šs]\.?\s*gl\.?\s*(?=\d)", "Samobušeći vijak široka glava ", s)
    s = re.sub(r"(?i)\bvijak\s+sam\s*,\s*siroka\s+gl\s*,?\s*(?=\d)", "Samobušeći vijak široka glava ", s)

    # Critical fix: Hangar D-D vs D-M preservation (do NOT collapse D-D into D!)
    s = re.sub(r"(?i)\b(d-d)\s*(\d)", r"D-D \2", s)
    s = re.sub(r"(?i)\b(d-m)\s*(\d)", r"D-M \2", s)

    # Extract variant tags early (RAL colors, Braon roofing, PT heavy-profile, 2m threaded rods)
    variant_tag = ""
    ral_label = None
    is_rod_raw = bool(re.search(r"(?i)(?:navojna\s*[šs]ipk|nav\.?\s*[šs]ipk|^[šs]ipk)", s))
    is_2m_rod = False
    if is_rod_raw:
        m_2m = re.search(r"(?i)(?:[xX×]\s*2\s*m\b|\b2\s*m\b)", s)
        if m_2m:
            is_2m_rod = True
            variant_tag = "2m"
            s = (s[:m_2m.start()] + " " + s[m_2m.end():]).strip()
        else:
            variant_tag = "1m"

    if re.search(r"(?i)\bvij", s):
        m_ral = re.search(r"(?i)\bral\s*(\d{4})\b", s)
        if m_ral:
            ral_code = m_ral.group(1)
            ral_label = f"RAL {ral_code}"
            variant_tag = f"ral{ral_code}"
            s = (s[:m_ral.start()] + " " + s[m_ral.end():]).strip()
        elif re.search(r"(?i)7504\s*k\s*braon", s):
            ral_label = "Braon"
            variant_tag = "braon"
            s = re.sub(r"(?i)(7504\s*k)\s*braon", r"\1 ", s)
        elif re.search(r"(?i)\b7504\b", s) and re.search(r"(?i)\bpt\b", s):
            variant_tag = "pt"
            s = re.sub(r"(?i)\bpt\b", " ", s)

    # Separate glued tokens before DIN/dimension parsing
    s = re.sub(
        r"(?i)(busilic[aeu]|klijest[ae]|odvijac|vijak|vij\.?|matica|podlosk[ae]|podl\.?|kukom|sark[ae]|co2|cetk[ae]|tocak|komlet|komplet|pistolj|celicna|čelična|popnitna|braon|crna|bijela|zuta|iveric[au]|drvo|sam\.?|samou\.?|samour\.?)(\d)",
        r"\1 \2",
        s,
    )
    s = re.sub(r"(?i)\b(vij\.?|vijak|podlosk[ae]|podl\.?)(?=(?:din|jus|\d{3,4}))", r"\1 ", s)
    s = re.sub(r"(?i)\b(vijaksa)\b", "Vijak sa", s)
    s = re.sub(r"(?i)\b(vijakanker)\b", "Vijak anker", s)
    s = re.sub(r"(?i)\b(vijakdrvo|vij\.?drvo)\b", "Vijak za drvo", s)
    s = re.sub(r"(?i)\b(cekicgumeni)\b", "Čekić gumeni", s)
    s = re.sub(r"(?i)\b(podlo[šs]k[ae]\s*)(\d{3})\b", r"\1 DIN \2", s)
    s = re.sub(r"(?i)\b(pop\s*nitn[ae]|popnitna)\b", "Pop nitna", s)
    s = re.sub(r"(?i)\b(futer\s+samostezujuć[iae])(B\d+)\b", r"\1 \2", s)
    s = re.sub(r"(?i)(asfalt|beton)\s*fi\s*(\d+)", r"\1 fi \2", s)
    s = re.sub(r"(?i)\bst\.?(\d+\s*reda)\b", r"\1", s)
    s = re.sub(r"(?i)\b(7504\s*[kmnop]?)(?:t)?(?=\d|braon|crn|bijel|a2)", r"\1 ", s)
    s = re.sub(r"(?i)\b(7504\s*[kmnop])\s*(braon|crn[ae]?|bijel[ae]?|siv[ae]?)\s*(\d)", r"\1 \2 \3", s)
    s = re.sub(r"(?i)\b(Ivericua2|Ivericu\s*a2)\b", "ivericu A2", s)
    s = re.sub(r"(?i)(Tx\s*\d+)\s*(a2|a4)\b", r"\1 \2", s)
    s = re.sub(r"(?i)\b(7991|934|933|931|912|965|985|125|9021|7504\s*[kmnop]|571)\s*(a2|a4)\b", r"\1 \2", s)
    s = re.sub(r"(?i)\b(tx)\s*(\d+(?:\.\d+)?x\d+)", r"\1 \2", s)
    s = re.sub(r"(?i)\bsamobuseci\s+vijakph\b", "Samobušeći vijak DIN 7504 P", s)
    s = re.sub(r"(?i)\b(pu)\s*(?=\d)", r"\1 ", s)
    s = re.sub(r"(?i)\b(MATRIX|GEKO|AEG|SOMA|FALON-TECH|FREUD)(\d|fi)", r"\1 \2", s)
    s = re.sub(r"(?i)\b(jus)\s*(\d+)", r"JUS \2", s)
    s = re.sub(r"(?i)\baluminij\.?\b", "Aluminijum", s)

    replacements = [
        (r"(?i)\bma[šs]\.?\s*vijak\b|\bmas\.?\s*vijak\b|\bma[šs]\.?\s*vij\.?\b|\bmasinski\s+vijak\b", "Mašinski vijak"),
        (r"(?i)\bsam\.?\s*vij(?:ak)?\.?\b|\bsamour\.?\s*vij(?:ak)?\b|\bsamou\.?\s*vij(?:ak)?\b|\bsamo\.?\s*vij\.?\b", "Samobušeći vijak"),
        (r"(?i)\blim\s*vij(?:ak)?\.?\b", "Vijak za lim"),
        (r"(?i)\bvij\.?\s*za\b", "Vijak za"),
        (r"(?i)\bvij\.?\b", "Vijak"),
        (r"(?i)\biver\.?\s*vijak\b|\bvijak\s+iveric[au]\b|\bvijak\s+iver\b|\bvijak\s+za\s+iver\.?\b", "Vijak za ivericu"),
        (r"(?i)\bsamokociv[ae]\s*mat(?:ica)?\.?\b|\bnavrtk[ae]\s+samoko(?:civa)?\b", "Samokočiva matica"),
        (r"(?i)\bsa\s+podl\.?\b", "sa podloškom"),
        (r"(?i)\bpodl\.?\b|\bpodlosk[ae]\b", "Podloška"),
        (r"(?i)\bsiroka\s+pod\b", "Podloška široka"),
        (r"(?i)\bfeder\s+pod\b", "Opružna (feder) podloška"),
        (r"(?i)\blij\.?\s*pod(?:loška)?\b|\blijepljena\s+pod\b", "Lijepljena podloška"),
        (r"(?i)\bdijam\.?\s*tes\.?", "Dijamantska testera "),
        (r"(?i)\bdijam\.?\s*pl(?:oč[ae]|oc[ae]|\.)?", "Dijamantska ploča "),
        (r"(?i)\bdij\.?\s*rezn\.?\s*ploč[ae]?", "Dijamantska rezna ploča "),
        (r"(?i)\brezn\.?\s*ploča\b", "Rezna ploča"),
        (r"(?i)\btes\.?\s*freud", "Testera FREUD "),
        (r"(?i)\btest\.?\s*dijam\.?", "Dijamantska testera "),
        (r"(?i)\btest\.?\s*lanac\b", "Rezna ploča za lanac"),
        (r"(?i)\btest\s*,\s*dijam\.?", "Dijamantska testera "),
        (r"(?i)\btes\.?\b", "Testera"),
        (r"(?i)\bpist\.?\s*lakiranje\b", "Pištolj za lakiranje"),
        (r"(?i)\bpist\.?\s*za\b", "Pištolj za"),
        (r"(?i)\bpistolj\b", "Pištolj"),
        (r"(?i)\bljep\.?\s*za\b", "Lepak za"),
        (r"(?i)\bljepilo\b|\blijepak\b", "Lepak"),
        (r"(?i)\brukav\.?\s*mont\.?", "Rukavice montažne "),
        (r"(?i)\bnav\.?\s*[šs]ipk[ae]\b|\bnavojna\s*sipka\b", "Navojna šipka"),
        (r"(?i)\bklijes?\.?\s*za\b|\bklij\.?\s*za\b", "Kliješta za"),
        (r"(?i)\bklijesta\b", "Kliješta"),
        (r"(?i)\bkompl?\.?\s*za\b|\bkomlet\b", "Komplet"),
        (r"(?i)\bautom\.?\s*stega\b", "Automatska stega"),
        (r"(?i)\bstolarka\s+stega\b", "Stolarska stega"),
        (r"(?i)\belast\.?\s*zatik\b", "Elastični zatik"),
        (r"(?i)\bpurpjen[ae]\b|\bpurpen[ae]\b", "Pur pjena"),
        (r"(?i)\bpjena\b", "pjena"),
        (r"(?i)\bcistac\b", "čistač"),
        (r"(?i)\bnaocale\s+nagl\.?", "Naočare naglavne "),
        (r"(?i)\b(?:š\.?|s\.?)\s*gl\.?\b|\bsir\.?\s*gl\.?\b", "široka glava"),
        (r"(?i)\br\.?\s*gl\.?\b", "ravna glava"),
        (r"(?i)\bu\.?\s*gl\.?\b|\bupust\.?\s*gl\.?\b", "upuštena glava"),
        (r"(?i)\bcel\.?\b", "čelična"),
        (r"(?i)\bobic\.?\b", "obična"),
        (r"(?i)\brosvajn[ae]\b", "prohromska (INOX)"),
        (r"(?i)\bgusan[ae]\b", "gusana"),
        (r"(?i)\blustre\b", "Luster"),
        (r"(?i)\bšklopac\b", "Škopac"),
        (r"(?i)\bkljuc\b", "Ključ"),
        (r"(?i)\bodvijac\b", "Odvijač"),
        (r"(?i)\bcekic\b", "Čekić"),
        (r"(?i)\bsark[ae]\b", "Šarka"),
        (r"(?i)\btocak\b|\btockic\b", "Točak"),
        (r"(?i)\bploca\b", "ploča"),
        (r"(?i)\bsmirg\b|\bsmirgl\b", "Šmirgl"),
        (r"(?i)\bšpic\b|\bspic\b", "Špic"),
        (r"(?i)\bmajzlo\b", "Majzlo (dlijeto)"),
        (r"(?i)\bdleto\b", "Dlijeto"),
        (r"(?i)\bcekrk\b", "čekrk"),
        (r"(?i)\bbat\.?\s*set\b", "Baterijski set"),
        (r"(?i)\bkup\s*cetka\b", "Lončasta čelična četka"),
        (r"(?i)\bnavrtk[ae]\s+obi[čc]n[ae]?\b", "Matica šestostrana"),
        (r"(?i)\bnavrtk[ae]\s+slijep[ae]?\b", "Slijepa matica"),
        (r"(?i)\bnavrtk[ae]\s+produ[žz]en[ae]?\b", "Produžena matica"),
        (r"(?i)\bslijepa\s+navrtka\b", "Slijepa matica"),
        (r"(?i)\bprodu[žz]ena\s+navrtka\b", "Produžena matica"),
    ]
    for pat, rep in replacements:
        s = re.sub(pat, rep, s)

    s = re.sub(r"(?i)(glava|vijak|matica|kuka|traka|busilica|freud|plus|crijevo)(\d)", r"\1 \2", s)

    # Extract DIN / JUS standard FIRST (with all JUS M.B1 fixes + 965N fix)
    din_std = None
    explicit_din = False
    din_patterns = [
        (r"(?i)\b(?:din|jus)?[\.\s]*(7504)\s*([kmnop])(?:t)?\b", lambda m: f"DIN 7504 {m.group(2).upper()}"),
        (r"(?i)\b(?:din)[\.\s]*(\d{2,4})\s*([a-z])?\b", lambda m: f"DIN {m.group(1)}"),
        (r"(?i)\bjus[\.\s]*(571)\b", lambda m: "DIN 571"),
        (r"(?i)\bjus[\.\s]*(053)\b", lambda m: "DIN 933"),
        (r"(?i)\bjus[\.\s]*(103)\b", lambda m: "DIN 84"),
        (r"(?i)\bjus[\.\s]*(130)\b", lambda m: "DIN 963"),
        (r"(?i)\bjus[\.\s]*(051)\b", lambda m: "DIN 931"),
        (r"(?i)\bjus[\.\s]*(601)\b", lambda m: "DIN 934"),
        (r"(?i)\b(965)n\b", lambda m: "DIN 965"),
        (
            r"(?i)\b(931|933|912|7991|965|963|961|960|914|913|916|934|985|6923|6334|1624|6798|7603|125|127|128|9021|571|603|580|582|1480|1481|7504|7981|7982|7985|7995|439|975|976|315|471|472|988|1587|7337|1052)\b",
            lambda m: f"DIN {m.group(1)}",
        ),
        (r"(?i)^(84|85)[a-z]?\b", lambda m: f"DIN {m.group(1)}"),
    ]
    for pat, fn in din_patterns:
        m = re.search(pat, s)
        if m:
            matched_num = m.group(1) if m.lastindex else ""
            raw_hit = m.group(0)
            after = s[m.end():]
            before = s[:m.start()]
            is_dim_false_pos = False
            if matched_num in ("125", "127", "128", "315", "439", "471", "472", "571", "603", "988", "84", "85"):
                if "din" not in raw_hit.lower() and "jus" not in raw_hit.lower():
                    if re.match(r"^\s*[xX×/]\s*\d|^\s*mm\b", after, re.I):
                        is_dim_false_pos = True
                    elif matched_num in ("125", "127", "128", "315", "439", "471", "472", "988") and re.search(
                        r"(?i)(ploč|ploc|brusn|\bbrus\b|rezn|testera|pila|nastavak|disk|šmirgl|smirgl|kliješta|kljuc|kruna|\bfi\b|ø)",
                        before + after,
                    ):
                        is_dim_false_pos = True
                elif matched_num == "125" and re.search(r"(?i)\b(?:dijamant|brus|rezna)\b", before + after):
                    is_dim_false_pos = True
            if not is_dim_false_pos:
                din_std = fn(m)
                explicit_din = True
                s = (s[:m.start()] + " " + s[m.end():]).strip()
                break

    if din_std == "DIN 931" and re.search(r"\b\d+\s*[xX]\s*1(?:[.,]\d+)?\s*[xX]\s*\d+\b", s):
        din_std = "DIN 960"

    s = re.sub(r"(?i)\(\s*\)", " ", s)
    s = re.sub(r"(?i)\b(?:din|jus)\b\.?", " ", s)

    # Extract Strength Class SECOND (guarded against washer thickness/diameter & mm units)
    strength = None
    if not re.search(r"(?i)(podlo[šs]k|lijepljena|tipl|burgij|\bbrus|silikon|sprej|traka|bison|selna)", s):
        m_st = re.search(
            r"(?i)\b(?:kv\.?|kvalitet[a]?|kval\.?)?\s*(10[.,*]9|12[.,*]9|8[.,*]8|5[.,*]8|5[.,*]6|4[.,*]8)(?![\d.,]*\s*mm)(?=[.\s]|$|\d+x)",
            s,
        )
        if m_st:
            strength = re.sub(r"[.*]", ",", m_st.group(1))
            s = (s[:m_st.start()] + " " + s[m_st.end():]).strip()
            s = re.sub(r"^\s*\.", " ", s)
        else:
            m_88 = re.search(r"(?i)\b88\b", s)
            if m_88 and (
                din_std in ("DIN 931", "DIN 933", "DIN 961", "DIN 960", "DIN 603")
                or "vijak" in s.lower()
                or "šipka" in s.lower()
                or "sipka" in s.lower()
            ):
                strength = "8,8"
                s = (s[:m_88.start()] + " " + s[m_88.end():]).strip()

    s = re.sub(r"(?i)\b(?:kv|kvalitet[a]?)\b\.?", " ", s)

    # Extract Material / Coating ONLY when explicit and not hole-saw arbor code
    material = None
    is_arbor_a4 = bool(re.search(r"(?i)\bnosac\s+krune\s+a4\b", s))
    mat_rules = [
        (r"(?i)\bA4\b", "A4 (Prohrom)"),
        (r"(?i)\bA2\b", "A2 (Prohrom)"),
        (r"(?i)\b(inox|prohrom|prohromsk[ae]|nerđajuć[aei])\b", "Inox (Prohrom)"),
        (r"(?i)\b(hss-?co|kobalt|cobalt|cob\.?2st)\b", "HSS-Co (Kobalt)"),
        (r"(?i)\bhss\b", "HSS"),
        (r"(?i)\b(zn|pocinkovan[aei]?|poc\.?)\b", "Zn (Pocinkovan)"),
        (r"(?i)\b(crv|cr-?v)\b", "CrV"),
        (r"(?i)\b(crmo|cr-?mo)\b", "CrMo"),
        (r"(?i)\b(mesing(?:an[aei]?)?)\b", "Mesing"),
        (r"(?i)\b(bakren[ae]|bakar)\b", "Bakar"),
        (r"(?i)\b(al/fe)\b", "Al/Čelik"),
        (r"(?i)\b(aluminijum(?:sk[aei]?)?|aluminij)\b", "Aluminijum"),
    ]
    for pat, val in mat_rules:
        mm = re.search(pat, s)
        if mm:
            if val == "A4 (Prohrom)" and is_arbor_a4:
                continue
            material = val
            if mm.group(0).upper() in (
                "A2", "A4", "ZN", "AL/FE", "BAKAR", "BAKRENA", "BAKRENE", "ALUMINIJUM", "ALUMINIJ",
            ):
                if (
                    "brava za aluminijumsku" not in s.lower()
                    and "ulozak za bravu aluminijumsku" not in s.lower()
                    and "testera za aluminijum" not in s.lower()
                ):
                    s = (s[:mm.start()] + " " + s[mm.end():]).strip()
            break

    s = re.sub(r"\s+", " ", s).strip(" ,.-")

    # Extract Dimension (with fixes for Colovna 1/2", Klobna 30mmx10mm, Ekser F40, fine-pitch nuts & bolts)
    dim_label = None
    d_num = None
    l_num = None
    pitch_num = None
    s_parse = re.sub(r"(\d),(\d)", r"\1.\2", s)

    is_colovna = bool(re.search(r"(?i)\b(?:colovn|unc|whitworth)", s_parse))
    is_ekser = bool(re.search(r"(?i)\bekser\b", s_parse) and "ukrasni" not in s_parse.lower())
    is_klobna = bool(re.search(r"(?i)\bklobna\b", s_parse))
    is_nut_like = bool(
        re.search(r"(?i)\b(?:matic|navrtk)", s_parse)
        or din_std in ("DIN 934", "DIN 985", "DIN 6923", "DIN 439", "DIN 1587", "DIN 315", "DIN 6334", "DIN 1624")
    )

    m_colovna = re.search(r"(?i)\bM?\s*([1357]/[248])\b", s_parse) if is_colovna else None
    m_ekser_f = re.search(r"(?i)\bf(\d+(?:\.\d+)?)\b", s_parse) if is_ekser else None
    m_multi_slash = re.search(r"\b(\d+(?:\.\d+)?(?:/\d+(?:\.\d+)?){2,4})\b", s_parse)
    m_range = re.search(r"(?i)(?:(?:\bfi|[øØ])\s*|\b)(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*(mm|cm|m)?\b", s_parse)
    m_frac_inch = re.search(r"(?i)\b(\d+-)?([135]/[248])\b", s_parse)
    m_3d = re.search(
        r"\b(\d+(?:\.\d+)?)\s*[xX×*]\s*(\d+(?:\.\d+)?)\s*[xX×*]\s*(\d+(?:\.\d+)?)\s*(mm|cm|m)?\b",
        s_parse,
    )
    # Allow optional unit ('mm') before x for Klobna 30mmx10mm, Krep traka 25mmx50m, etc.
    m_2d = re.search(
        r"(?i)\b(?:M\s*)?(\d+(?:\.\d+)?)\s*(mm)?\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(mm|cm|m)?\b",
        s_parse,
    )
    m_slash = re.search(r"\b(\d+(?:\.\d+)?)\s*[/\\]\s*(\d{2,4})\b", s_parse)
    m_metric = re.search(r"(?i)\bM[\s\-]*(\d+(?:\.\d+)?)\b", s_parse)
    m_fi = re.search(r"(?i)(?:\bfi\s*|\b[øØ]\s*|\bf(?=\d{2,3}\b))(\d+(?:\.\d+)?)\s*(mm|cm|m)?\b", s_parse)
    m_unit = re.search(r"(?i)\b(\d+(?:\.\d+)?)\s*(mm|cm|m|ml|kg|g|l|w|v|ah)\b", s_parse)
    m_trail = re.search(r"\b(\d+(?:\.\d+)?)\s*$", s_parse)

    if m_colovna:
        dim_label = f'{m_colovna.group(1)}"'
        d_num = None
        l_num = 0.0
        s_clean = (s_parse[:m_colovna.start()] + " " + s_parse[m_colovna.end():]).strip()
    elif m_ekser_f:
        l_num = float(m_ekser_f.group(1))
        d_num = None
        dim_label = f"{fmt_num(l_num)} mm"
        s_clean = (s_parse[:m_ekser_f.start()] + " " + s_parse[m_ekser_f.end():]).strip()
    elif m_3d:
        a1, a2, a3, unit = m_3d.group(1), m_3d.group(2), m_3d.group(3), (m_3d.group(4) or "")
        v1, v2, v3 = float(a1), float(a2), float(a3)
        if v2 <= 3.0 and v3 > v2 and "podlo" not in s_parse.lower():
            # Fine-pitch bolt d x pitch x l
            d_num, pitch_num, l_num = v1, v2, v3
            dim_label = f"{fmt_num(v1)}x{fmt_num(v2)}x{fmt_num(v3)}" + (unit.lower() if unit else "")
        else:
            # 3D washer/bracket/plate (e.g. PODLOSKA AL 8x14x1)
            d_num, l_num = v1, v2
            dim_label = f"{fmt_num(v1)}x{fmt_num(v2)}x{fmt_num(v3)}" + (unit.lower() if unit else "")
        s_clean = (s_parse[:m_3d.start()] + " " + s_parse[m_3d.end():]).strip()
    elif m_2d and not re.search(r"(?i)(2-13|1-16|2-1|7\+1|25-10)", m_2d.group(0)) and "subler" not in ascii_fold(s_parse).lower():
        a1, u1, a2, u2 = m_2d.group(1), (m_2d.group(2) or ""), m_2d.group(3), (m_2d.group(4) or "")
        v1, v2 = float(a1), float(a2)
        if is_klobna:
            d_num, l_num = v1, v2
            dim_label = f"{fmt_num(v1)}x{fmt_num(v2)} mm"
        elif is_nut_like and v2 <= 3.5:
            # Fine-pitch nut M10x1, M10x1,25, M12x1,5, M14x1,5, M22x1,5, M24x1,5, M24x2
            d_num, pitch_num, l_num = v1, v2, 0.0
            dim_label = f"M{fmt_num(v1)}x{fmt_num(v2)}"
        elif u1 and u2 and u1.lower() != u2.lower():
            d_num, l_num = v1, v2
            dim_label = f"{fmt_num(v1)}{u1.lower()}x{fmt_num(v2)}{u2.lower()}"
        else:
            d_num, l_num = v1, v2
            prefix = "M" if m_2d.group(0).lower().startswith("m") else ""
            dim_label = f"{prefix}{fmt_num(v1)}x{fmt_num(v2)}" + (u2.lower() if u2 else "")
        s_clean = (s_parse[:m_2d.start()] + " " + s_parse[m_2d.end():]).strip()
    elif m_multi_slash:
        dim_label = m_multi_slash.group(1) + "mm"
        s_clean = (s_parse[:m_multi_slash.start()] + " " + s_parse[m_multi_slash.end():]).strip()
    elif m_frac_inch and (
        s_parse.endswith(m_frac_inch.group(0))
        or re.search(r"(?i)(borer|futer|priklj|zrak|nipl|ventil)", s_parse)
    ):
        dim_label = m_frac_inch.group(0).replace("-", " ") + '"'
        s_clean = (s_parse[:m_frac_inch.start()] + " " + s_parse[m_frac_inch.end():]).strip()
    elif (
        m_range
        and not re.search(r"(?i)(2-13|1-16|2-1|25-10|30-10|1,5-10|1\.5-10)", m_range.group(0))
        and (s_parse.endswith(m_range.group(0)) or re.search(r"(?i)\b(?:šeln|seln)", s_parse))
    ):
        a1, a2 = m_range.group(1), m_range.group(2)
        unit = (m_range.group(3) or "mm").lower()
        d_num = float(a1)
        dim_label = f"{fmt_num(a1)}-{fmt_num(a2)}{unit}"
        s_clean = (s_parse[:m_range.start()] + " " + s_parse[m_range.end():]).strip()
    elif m_slash and m_slash.group(1) not in ("1", "3", "5"):
        a1, a2 = m_slash.group(1), m_slash.group(2)
        d_num, l_num = float(a1), float(a2)
        dim_label = f"Ø{fmt_num(a1)}x{fmt_num(a2)}mm"
        s_clean = (s_parse[:m_slash.start()] + " " + s_parse[m_slash.end():]).strip()
    elif m_metric:
        a1 = m_metric.group(1)
        d_num, l_num = float(a1), 0.0
        dim_label = f"M{fmt_num(a1)}"
        s_clean = (s_parse[:m_metric.start()] + " " + s_parse[m_metric.end():]).strip()
    elif m_fi:
        a1, unit = m_fi.group(1), (m_fi.group(2) or "mm")
        d_num, l_num = float(a1), 0.0
        dim_label = f"Ø{fmt_num(a1)}{unit.lower()}"
        s_clean = (s_parse[:m_fi.start()] + " " + s_parse[m_fi.end():]).strip()
    elif m_unit and not re.search(r"(?i)(led|sskp|baterija)$", s_parse[:m_unit.start()].strip()):
        a1, unit = m_unit.group(1), m_unit.group(2).lower()
        d_num, l_num = float(a1), 0.0
        dim_label = f"{fmt_num(a1)}{unit}"
        s_clean = (s_parse[:m_unit.start()] + " " + s_parse[m_unit.end():]).strip()
    elif m_trail and not re.search(
        r"(?i)(1/2|1/4|3/8|3/4|6k|12k|e27r|b16|b18|b22|sds|co2|u1|a4|a43|a44|m500l|300c|1200c|tsp9103|senzor\d+|3477|3479|1389|1392|1393|1701|1501|1503|3901)$",
        s_parse,
    ):
        a1 = m_trail.group(1)
        d_num, l_num = float(a1), 0.0
        dim_label = fmt_num(a1)
        s_clean = (s_parse[:m_trail.start()] + " " + s_parse[m_trail.end():]).strip()
    else:
        s_clean = s_parse

    # Threaded rod length normalization (1m = 1000mm, 2m = 2000mm)
    if is_rod_raw and d_num is not None:
        l_num = 2000.0 if is_2m_rod else 1000.0
        dim_label = f"M{fmt_num(d_num)} (2 m)" if is_2m_rod else f"M{fmt_num(d_num)} (1 m)"

    s_clean = re.sub(r"(\d)\.(\d)", r"\1,\2", s_clean)
    s_clean = re.sub(r"\s+", " ", s_clean).strip(" ,.-/")

    din_nouns = {
        "DIN 931": "Mašinski vijak sa delimičnim navojem",
        "DIN 933": "Mašinski vijak sa punim navojem",
        "DIN 912": "Imbus vijak sa cilindričnom glavom",
        "DIN 7991": "Imbus vijak sa upuštenom glavom",
        "DIN 965": "Mašinski vijak sa upuštenom glavom",
        "DIN 963": "Mašinski vijak sa upuštenom ravnom glavom",
        "DIN 960": "Mašinski vijak sa sitnim navojem",
        "DIN 961": "Mašinski vijak sa sitnim navojem",
        "DIN 914": "Imbus vijak bez glave",
        "DIN 934": "Matica šestostrana",
        "DIN 985": "Samokočiva matica",
        "DIN 6923": "Matica sa prirubnicom",
        "DIN 6334": "Produžena (spojna) matica",
        "DIN 1624": "Kandžasta (UNIT) navrtka",
        "DIN 1587": "Slijepa (ukrasna) matica",
        "DIN 315": "Leptir matica",
        "DIN 439": "Niska (kontra) matica",
        "DIN 125": "Podloška ravna",
        "DIN 127": "Opružna (feder) podloška",
        "DIN 9021": "Podloška široka",
        "DIN 6798": "Nazubljena podloška",
        "DIN 571": "Vijak za drvo šestougaoni",
        "DIN 603": "Torban vijak",
        "DIN 580": "Okasti vijak",
        "DIN 582": "Okasta matica",
        "DIN 1480": "Španer za sajlu",
        "DIN 1481": "Elastični zatik",
        "DIN 7504 K": "Samobušeći vijak za lim šestougaona glava",
        "DIN 7504 M": "Samobušeći vijak za lim cilindrična glava",
        "DIN 7504 N": "Samobušeći vijak za lim sočivasta glava",
        "DIN 7504 O": "Samobušeći vijak za lim upuštena glava",
        "DIN 7504 P": "Samobušeći vijak za lim upuštena glava",
        "DIN 7981": "Vijak za lim cilindrična glava",
        "DIN 7982": "Vijak za lim upuštena glava",
        "DIN 7985": "Mašinski vijak cilindrični",
        "DIN 7995": "Vijak za drvo",
        "DIN 84": "Mašinski vijak cilindrični",
        "DIN 975": "Navojna šipka",
    }
    generic_merge_set = {
        "matica", "matica šestostrana", "navrtka", "navrtka sa podloškom",
        "podloška", "podloska", "podloška ravna", "vijak", "mašinski vijak",
        "imbus", "imbus vijak", "vijak za lim", "samobušeći vijak",
        "samobušeći vijak upuštena glava", "vijak za lim upuštena glava",
        "vijak za lim sočivasta glava", "vijak za drvo", "torban", "torban vijak",
    }
    if not s_clean or len(s_clean) <= 2:
        s_clean = din_nouns.get(din_std, raw)
    if din_std and din_std in din_nouns and (
        s_clean.lower() in generic_merge_set
        or din_std in (
            "DIN 933", "DIN 931", "DIN 912", "DIN 7991", "DIN 965", "DIN 963",
            "DIN 84", "DIN 7985", "DIN 985", "DIN 6923", "DIN 127", "DIN 9021", "DIN 603",
        )
    ):
        if din_std != "DIN 571" or s_clean.lower() in generic_merge_set:
            s_clean = din_nouns[din_std]

    base_polishes = [
        (r"(?i)^imbus$", "Imbus vijak"),
        (r"(?i)^imbus\s+vijak$", "Imbus vijak"),
        (r"(?i)^(?:šipka|sipka)\b", "Navojna šipka"),
        (r"(?i)^navojna\s+šipka$|^navojna\s+sipka$", "Navojna šipka"),
        (r"(?i)^(?:šelne|selne|selna)$", "Šelna"),
        (r"(?i)^matica$|^navrtka$", "Matica šestostrana"),
        (r"(?i)^podloška$", "Podloška ravna"),
        (r"(?i)^torban$", "Torban vijak"),
        (r"(?i)^salonit$", "Salonit vijak"),
        (r"(?i)^hangar$", "Hangar vijak"),
        (r"(?i)^speed$", "Vijak za drvo Speed"),
        (r"(?i)^tx$", "Vijak za drvo Torx (TX)"),
        (r"(?i)^kroner$", "Kruna za beton (Kroner)"),
        (r"(?i)^senker$", "Upuštač (Senker)"),
        (r"(?i)^borer\b", "Burgija"),
        (r"(?i)^racna\b", "Račna"),
        (r"(?i)^zrak kuplung", "Pneumatska spojnica (kuplung)"),
        (r"(?i)^prik\.?za vaz\.?.*", "Pneumatski priključak za vazduh"),
        (r"(?i)^prikljucak zraka", "Pneumatski priključak za vazduh"),
        (r"(?i)^3k kliješta", "Kliješta 3K"),
        (r"(?i)^brifer$", "Ispitivač napona (Brifer)"),
    ]
    for pat, rep in base_polishes:
        if re.search(pat, s_clean):
            s_clean = re.sub(pat, rep, s_clean)

    s_clean = smart_title_case(re.sub(r"\s+", " ", s_clean).strip(" ,.-/"))

    return {
        "base_name": s_clean,
        "din": din_std,
        "explicit_din": explicit_din,
        "strength": strength,
        "material": material,
        "dim_label": dim_label or "Standard",
        "d_num": d_num if d_num is not None else 9999.0,
        "l_num": l_num if l_num is not None else 0.0,
        "pitch_num": pitch_num,
        "variant_tag": variant_tag,
        "ral_label": ral_label,
    }


def classify_item(parsed: dict, raw_name: str):
    b = ascii_fold(parsed["base_name"] + " " + raw_name).lower()
    din = parsed["din"]

    # 1. Chemical sprays & hot-melt guns BEFORE tools ("odvijac") and paint guns
    if re.search(r"(?i)\bsprej\b", b) and "zavarivan" not in b:
        return ("potrosni-materijal", "Lepkovi, silikoni i hemija")
    if "pistolj za plast" in b:
        return ("potrosni-materijal", "Lepkovi, silikoni i hemija")

    # 2. Painting & Pneumatics BEFORE welding ("dizna") and BEFORE tools ("kljuc", "manometar", "pumpa")
    # Rescue spray gun nozzle repair kits (KOMP.ZA POPRAVKU 0.8/1/1.4/1.8) into Farbanje i pneumatika
    if re.search(r"(?i)\b(?:komplet\s+popravku|komp\.?\s*za\s+popravku)\b", b) and "navoj" not in b:
        return ("potrosni-materijal", "Farbanje i pneumatika")
    if any(
        k in b
        for k in [
            "pneumat", "vazduh", "vaz.", "zrak", "kompresor", "komp.regul", "crijevo", "crevo",
            "farb", "lakir", "lak.", "hvlp", "manometar", "pistolj za lak", "pistolj tvardy",
            "pistolj za gume", "pistolj za pumpanje", "pistolj za konzerv", "pistolj mlaznica",
            "komplet za pop dizni", "casa pist", "filter za vl", "valjak", "kist", "brza spojnica plast",
        ]
    ):
        return ("potrosni-materijal", "Farbanje i pneumatika")

    # 3. Welding & Soldering BEFORE HTZ ("maska") and BEFORE tools ("klijesta")
    if (
        re.search(r"(?i)\bmaska\b.*\bvar", b)
        or any(
            k in b
            for k in [
                "elektrod", "zica co2", "zica za co2", "co2 638", "co2vac", "zavarivan", "varenje", "vare.",
                "maska tsp9103", "autom.maska flame", "maska za var", "lemilic", "tinol", "kalaj",
                "brener", "reduktor gasa", "plinska boca", "filter zatam", "staklo za varenje",
                "magnetni ugaonik", "klijesta za masu", "klijesta mase", "klijesta za varenje", "klijesta varenje",
            ]
        )
        or re.search(r"(?i)\b(soba|dizna)\b", b)
    ):
        return ("potrosni-materijal", "Zavarivanje i lemljenje")

    # 4. Anchors BEFORE Lepkovi ("dvokomponenta za beton")
    if any(k in b for k in ["anker", "sidren", "fis p300", "mungo mit", "inekcioni malter", "dvokomponenta za beton"]):
        return ("ankeri-tiple-nitne", "Ankeri za beton")

    if any(k in b for k in ["set za wc", "set za lavabo", "tipl", "fischer", "ukucavajuci", "bx fix"]):
        return ("ankeri-tiple-nitne", "Najlonski i udarni tiplovi")

    # 5. HTZ Safety BEFORE Lepkovi ("mast" vs "master")
    if any(k in b for k in ["rukavic", "naocar", "maska", "slusalic", "antifon", "pojas", "htz", "kaciga", "cizm", "odijel"]):
        return ("potrosni-materijal", "Zaštitna HTZ oprema")

    # 5b. Rescue chainsaw cutting wheel (Test. lanac f125) BEFORE Sajle i lanci ("lanac")
    if re.search(r"(?i)(?:rezna\s+ploca\s+za\s+lanac|test\.?\s*lanac)", b):
        return ("alat-oprema", "Rezne i brusne ploče")

    # 6. Cargo & Wire Rope Rigging BEFORE Tapes ("spaner traka") and Screws ("stezaljka a43")
    if "spaner traka" in b or any(k in b for k in ["spaner", "karabinjer", "karabiner"]) or din == "DIN 1480":
        return ("sajle-lanci", "Španeri i karabinjeri")
    if "zabica za oplatu" in b:
        return ("okov-galanterija", "Vezni limovi, uglovi i čepovi")
    if any(
        k in b
        for k in [
            "zabica", "skopac", "okasti vijak", "okasta matica", "kuka ljulj", "luster kuka",
            "kuka sa", "kuka l", "kuka oko", "l-kuka", "uzengija", "stezaljka a4",
        ]
    ) or din in ("DIN 580", "DIN 582"):
        return ("sajle-lanci", "Žabice, škopci i kuke")
    if any(k in b for k in ["sajla", "lanac", "uze za teret", "cekrc", "cekrk"]):
        return ("sajle-lanci", "Sajle i lanci")

    # 7. Glues / Silicones vs Tapes / Clamps
    if "bison obostrana traka" in b:
        return ("potrosni-materijal", "Trake, vezice i šelne")
    if any(
        k in b
        for k in [
            "silikon", "lepak", "bison", "pur pjen", "pur pen", "pjena", "cistac", "tekasil",
            "tekapur", "wd", "ulje", "patrona", "epoxy", "hemij", "diht", "dvokompon", "dvokomp",
            "metal tecni", "pasta za", "pistolj za pjen", "pistolj za ljep", "pistolj za lepak",
        ]
    ) or re.search(r"(?i)\bmast\b", b):
        return ("potrosni-materijal", "Lepkovi, silikoni i hemija")

    # 8. Household, Valves & Pumps BEFORE tools
    if any(
        k in b
        for k in [
            "potopna pumpa", "pumpa za", "nipl h1 mazalica", "zubcanik za mjesalicu",
            "guma za pretis", "kuhalo", "pojilica", "ringla",
        ]
    ) or re.match(r"^mrezica\b", b):
        return ("potrosni-materijal", "Ostala oprema i domaćinstvo")

    # 9. Door Hardware BEFORE tool word matches ("makaze za krevet", "prihvatnik 215x30")
    if re.search(r"(?i)\bprihvatnik\b.*\b215x30\b", b):
        return ("okov-galanterija", "Brave, cilindri i katanci")
    if "makaze za krevet" in b or "spojka za tandem" in b:
        return ("okov-galanterija", "Šarke, baglame i klizači")
    if "tx 30 kapica" in b:
        return ("okov-galanterija", "Vezni limovi, uglovi i čepovi")

    # 10. TOOLS & ACCESSORIES
    if any(
        k in b
        for k in [
            "burgij", "borer", "kruna", "krunska pila", "kroner", "svrdlo", "senker", "upustac",
            "glava za busilic", "glava busilic", "futer", "vidija za ostrenje", "hss co", "hss 350",
            "freza za beton", "frezeri za drvo", "cepara za drvo", "glodalo", "stalak za busilic",
            "sestar za keramiku", "nosac krune",
        ]
    ):
        return ("alat-oprema", "Burgije, boreri i krune")

    if any(
        k in b
        for k in [
            "rezna", "rezn.", "brusna", "brusni", "dijamant", "dijam", "dij.", "testera",
            "tester za drvo", "test.lm", "bonsek", "smirgl", "smirg", "polir", "skoc disk",
            "scotch", "disk za", "disk cicak", "biax", "bijaks", "kruzna pila", "list testere",
            "list ubodna", "ubod5", "kamen za ostrenje", "piksna za testeru", "drzac za cicak",
            "stalak za brusilic", "brusilica",
        ]
    ):
        return ("alat-oprema", "Rezne i brusne ploče")

    if any(
        k in b
        for k in [
            "gedora", "racna", "nasadni", "nasadna", "tvardy 1/4", "poluga 1/2",
            "set tx", "klucevi", "imbus 1,5",
        ]
    ) or re.search(r"(?i)\bkljuc", b):
        return ("alat-oprema", "Ključevi i gedore")

    if any(
        k in b
        for k in [
            "klijest", "klij.", "klijes.", "kombinerke", "odvijac", "sarafciger", "ispitivac",
            "brifer", "cekic", "skalper", "skalpel", "makaze", "skare za lim", "libela", "vaservaga",
            "metar", "subler", "stega", "skrip mengele", "dlijeto", "majzlo", "spic", "izbijac",
            "izvlakac", "turpija", "noz za tapetare", "zumbe", "heftanje", "klamerica", "sablon",
            "olovka tesarska", "mazalica", "mjesaci", "letvica drzac", "tapacirung", "zidarski konac",
            "ugaonik stolarski",
        ]
    ):
        return ("alat-oprema", "Kliješta, odvijači i čekići")

    if any(
        k in b
        for k in [
            "bit ", "bitova", "bitovi", "zhiwei", "drzac", "nastavak", "ureznica", "nareznica",
            "trn ", "set za ostrenje", "set za zalomke", "komplet za poprav", "komplet poprav",
            "cetka", "cetkica", "adapter", "produzetak", "prelaz sds", "pr sds", "prihvatnik",
            "alat za odvrtanje", "municija za klamericu", "rapid municija", "caure za strug",
        ]
    ):
        return ("alat-oprema", "Bitovi, ureznice i pribor")

    # 11. Tapes, Zip-Ties, Clamps & Lighting
    if any(k in b for k in ["traka", "vezic", "selna", "selne", "obujmic", "izolir"]):
        return ("potrosni-materijal", "Trake, vezice i šelne")

    if any(k in b for k in ["baterij", "lampa", "reflektor", "sijalica", "punjac usb", "usb kabal"]):
        return ("potrosni-materijal", "Baterije i osvetljenje")

    # 12. Pop Rivets
    if any(k in b for k in ["pop nitn", "pop-nitn", "nitna sa navojem", "zakovic"]) or din == "DIN 7337":
        return ("ankeri-tiple-nitne", "Pop nitne i zakovice")

    # 13. Okov i galanterija
    if any(
        k in b
        for k in [
            "brava", "bravu", "cilindar", "cilindra", "elzet", "ulozak", "katanac", "lokot",
            "zasun", "rezica", "reza za vrata", "rajber", "kvaka", "rucke za bravu",
            "mehanizam za vrata", "odbojnik za vrata", "sild",
        ]
    ):
        return ("okov-galanterija", "Brave, cilindri i katanci")

    if any(k in b for k in ["sarka", "baglama", "klizac", "spojnica", "vodilica", "vodjic"]):
        return ("okov-galanterija", "Šarke, baglame i klizači")

    if any(k in b for k in ["tocak", "tockic", "tockovi", "kotur"]):
        return ("okov-galanterija", "Točkovi i točkići")

    # 14. Fasteners (Vijčana roba) BEFORE generic Okov
    if any(k in b for k in ["matica", "navrtka"]) or din in (
        "DIN 934", "DIN 985", "DIN 6923", "DIN 439", "DIN 1587", "DIN 315", "DIN 6334", "DIN 1624",
    ):
        return ("vijcana-roba", "Matice i navrtke")

    if any(k in b for k in ["podloska", "seger"]) or din in (
        "DIN 125", "DIN 127", "DIN 128", "DIN 9021", "DIN 471", "DIN 472", "DIN 988", "DIN 6798", "DIN 7603",
    ):
        return ("vijcana-roba", "Podloške")

    if any(k in b for k in ["navojna sipka", "navojna šipka", "šipka 2m", "sipka 2m"]) or re.search(
        r"(?i)\bsipka\b", b
    ) or din in ("DIN 975", "DIN 976"):
        return ("vijcana-roba", "Navojne šipke")

    if any(k in b for k in ["imbus"]) or din in ("DIN 912", "DIN 7991", "DIN 914", "DIN 913", "DIN 916"):
        return ("vijcana-roba", "Imbus vijci")

    if any(k in b for k in ["torban", "hangar"]) or din == "DIN 603":
        return ("vijcana-roba", "Torban i hangar vijci")

    # Rescue RAL roofing screws & self-drilling wafer-head screws directly into Vijci za lim
    if (
        parsed.get("ral_label")
        or any(k in b for k in ["samobuseci", "vijak za lim", "samorezac", "7504", "vijak sam"])
        or din in ("DIN 7504 K", "DIN 7504 M", "DIN 7504 N", "DIN 7504 O", "DIN 7504 P", "DIN 7981", "DIN 7982")
    ):
        return ("vijcana-roba", "Vijci za lim")

    if (
        any(
            k in b
            for k in [
                "iveric", "iver", "drvo", "konfirmat", "salonit", "gips", "regips", "turbo",
                "speed", "spid", "torx", "tx20", "tx40", "tx 20", "tx 30", "tx 40", "vijak za okov",
            ]
        )
        or re.search(r"(?i)\btx\b", b)
        or din in ("DIN 571", "DIN 7995")
    ):
        return ("vijcana-roba", "Vijci za drvo i ivericu")

    if (
        any(k in b for k in ["masinski", "931", "933", "960", "961", "965", "963", "7985", "vijak za rucku", "534"])
        or din in ("DIN 931", "DIN 933", "DIN 960", "DIN 961", "DIN 965", "DIN 963", "DIN 7985", "DIN 84", "DIN 85")
    ):
        return ("vijcana-roba", "Mašinski vijci")

    # Rescue generic metric hex bolts ('Vijak 10,9 18x60', 'Inox vijak 6x20', 'Vijak inox A2 8x30') into Mašinski vijci
    if "vijak" in b and not any(
        k in b
        for k in ["ekofix", "lemes", "raonik", "lamel", "u vijak", "u-vijak", "skel", "poklopac wc", "kosuljom"]
    ):
        if parsed.get("strength") in ("10,9", "8,8", "5,8") or parsed.get("material") in (
            "A2 (Prohrom)", "A4 (Prohrom)", "Inox (Prohrom)",
        ):
            return ("vijcana-roba", "Mašinski vijci")

    if any(k in b for k in ["rascjepka", "civija", "ekser", "zatik", "klobna", "nipl", "klin "]) or din == "DIN 1481":
        return ("vijcana-roba", "Specijalni vijci i rascjepke")

    if "vijak" in b:
        return ("vijcana-roba", "Specijalni vijci i rascjepke")

    # Generic Okov brackets/caps
    if any(
        k in b
        for k in [
            "l ugao", "vezni lim", "ugaonik", "ugaoni veznik", "nosac", "pokrivna kapa",
            "rucka", "nogica", "pvc cep",
        ]
    ) or re.search(r"(?i)\b(?:ugao|cep)\b", b):
        return ("okov-galanterija", "Vezni limovi, uglovi i čepovi")

    return ("potrosni-materijal", "Ostala oprema i domaćinstvo")


def resolve_vijcana_target_id(parsed: dict, raw_name: str, subcat: str) -> str:
    """Deterministically route every Vijčana roba record to one of the 109 canonical target families."""
    b = ascii_fold(parsed["base_name"] + " " + raw_name).lower()
    din = parsed["din"]
    st = parsed["strength"]
    mat = parsed["material"]
    is_a4 = mat == "A4 (Prohrom)"
    is_inox = mat in ("A2 (Prohrom)", "A4 (Prohrom)", "Inox (Prohrom)") or bool(
        re.search(r"\b(?:a2|a4|inox|prohrom)\b", b)
    )

    if subcat == "Mašinski vijci":
        if din == "DIN 931":
            if is_inox:
                return "masinski-vijak-din-931-a2"
            if st == "10,9":
                return "masinski-vijak-din-931-10-9"
            return "masinski-vijak-din-931-8-8"
        if din == "DIN 960":
            return "masinski-vijak-din-960-10-9"
        if din == "DIN 961":
            return "masinski-vijak-din-961-10-9" if st == "10,9" else "masinski-vijak-din-961-8-8"
        if din == "DIN 963":
            return "masinski-vijak-din-963"
        if din == "DIN 965":
            return "masinski-vijak-din-965-a2" if is_inox else "masinski-vijak-din-965"
        if din == "DIN 84":
            return "masinski-vijak-din-84"
        if din == "DIN 7985":
            return "masinski-vijak-din-7985"
        if "534" in b or "rucku" in b:
            return "masinski-vijak-za-rucke-okov-m4"
        if is_a4:
            return "masinski-vijak-din-933-a4"
        if is_inox:
            return "masinski-vijak-din-933-a2"
        if st == "10,9":
            return "masinski-vijak-din-933-10-9"
        if st == "5,8":
            return "masinski-vijak-din-933-5-8"
        return "masinski-vijak-din-933-8-8"

    if subcat == "Imbus vijci":
        if din == "DIN 914" or "bez glave" in b:
            return "imbus-vijak-bez-glave-din-914"
        if din == "DIN 7991" or "upust" in b:
            if is_inox:
                return "imbus-vijak-din-7991-a2"
            if st == "12,9":
                return "imbus-vijak-din-7991-12-9"
            return "imbus-vijak-din-7991-10-9"
        if is_inox:
            return "imbus-vijak-din-912-a2"
        if st == "12,9":
            return "imbus-vijak-din-912-12-9"
        return "imbus-vijak-din-912-8-8"

    if subcat == "Matice i navrtke":
        if "colovn" in b:
            return "colovna-matica"
        if "lamel" in b:
            return "matica-lamel"
        if "lijev" in b:
            return "matica-lijeva"
        if mat == "Mesing" or "mesing" in b:
            return "mesingana-matica-din-934"
        if din == "DIN 439" or "niska" in b:
            return "niska-matica-din-439"
        if din == "DIN 1624" or re.search(r"\bunit\b", b):
            return "kandzasta-unit-navrtka-din-1624"
        if din == "DIN 6334" or "produz" in b:
            return "produzena-matica-din-6334"
        if din == "DIN 6923" or "prirubnic" in b or "sa podl" in b:
            return "matica-sa-prirubnicom-din-6923"
        if din == "DIN 315" or "leptir" in b:
            return "leptir-matica-din-315-a2" if is_inox else "leptir-matica-din-315"
        if din == "DIN 1587" or "slijep" in b or "slep" in b or "ukrasn" in b:
            return "slijepa-matica-din-1587-a2" if is_inox else "slijepa-matica-din-1587"
        if din == "DIN 985" or "samokoc" in b:
            return "samokociva-matica-din-985-a2" if is_inox else "samokociva-matica-din-985"
        if is_a4:
            return "matica-sestostrana-din-934-a4"
        if is_inox:
            return "matica-sestostrana-din-934-a2"
        if st == "10,9":
            return "matica-sestostrana-din-934-10-9"
        return "matica-sestostrana-din-934"

    if subcat == "Podloške":
        if "krovna" in b and "gumen" in b:
            return "krovna-podloska-gumena"
        if "krovna" in b and "metaln" in b:
            return "krovna-podloska-metalna"
        if any(k in b for k in ["lijepljen", "lij.", "gumic", "epdm"]):
            return "lijepljena-epdm-podloska-a2" if is_inox else "lijepljena-epdm-podloska"
        if mat == "Aluminijum" or re.search(r"\bpodl\w*\s+al\b", b):
            return "zaptivna-podloska-aluminijum"
        if mat == "Bakar" or "bakar" in b:
            return "zaptivna-podloska-bakar"
        if din == "DIN 6798" or "nazub" in b:
            return "nazubljena-podloska-din-6798"
        if din in ("DIN 127", "DIN 128") or any(k in b for k in ["feder", "opruzn", "elasticn"]):
            return "opruzna-podloska-din-127-a2" if is_inox else "opruzna-podloska-din-127"
        if din == "DIN 9021" or "sirok" in b:
            return "podloska-siroka-din-9021-a2" if is_inox else "podloska-siroka-din-9021"
        if is_a4:
            return "podloska-ravna-din-125-a4"
        if is_inox:
            return "podloska-ravna-din-125-a2"
        return "podloska-ravna-din-125"

    if subcat == "Navojne šipke":
        if is_inox:
            return "navojna-sipka-din-975-a2"
        if st == "10,9":
            return "navojna-sipka-din-975-10-9"
        if st == "8,8":
            return "navojna-sipka-din-975-8-8"
        return "navojna-sipka-din-975-4-8"

    if subcat == "Vijci za lim":
        if parsed.get("ral_label"):
            return "samobuseci-krovni-farmer-vijak-ral"
        if "gips" in b or "regips" in b:
            return "vijak-za-gips-samobuseci"
        if din == "DIN 7504 K" or (din == "DIN 7504" and parsed.get("variant_tag") == "pt"):
            return "samobuseci-vijak-din-7504-k-a2" if is_inox else "samobuseci-vijak-din-7504-k"
        if din == "DIN 7504 M":
            return "samobuseci-vijak-din-7504-m"
        if din == "DIN 7504 N":
            return "samobuseci-vijak-din-7504-n-a2" if is_inox else "samobuseci-vijak-din-7504-n"
        if din == "DIN 7504 O":
            return "samobuseci-vijak-din-7504-o-a2" if is_inox else "samobuseci-vijak-din-7504-o"
        if din == "DIN 7504 P":
            return "samobuseci-vijak-din-7504-p"
        if din == "DIN 7981" or "ravna glava" in b or "r.gl" in b:
            return "vijak-za-lim-din-7981"
        if din == "DIN 7982" or "upust" in b or "u.gl" in b:
            return "vijak-za-lim-din-7982"
        if "siroka glava" in b or "s.g" in b or "siroka gl" in b:
            if any(k in b for k in ["samobuseci", "samorezac", "samou", "vijak sam"]):
                return "samobuseci-vijak-siroka-glava"
            return "vijak-za-lim-siroka-glava"
        return "samobuseci-vijak-din-7504-k"

    if subcat == "Vijci za drvo i ivericu":
        if din == "DIN 571":
            return "vijak-za-drvo-sestougaoni-din-571-a2" if is_inox else "vijak-za-drvo-sestougaoni-din-571"
        if "salonit" in b:
            return "salonit-vijak-a2" if is_inox else "salonit-vijak"
        if "konfirmat" in b:
            return "konfirmat-vijak"
        if "turbo" in b:
            return "turbo-vijak-za-beton-stolariju"
        if "kuka" in b and "gips" in b:
            return "vijak-kuka-gips"
        if "oko" in b and "gips" in b:
            return "vijak-sa-okom-gips"
        if "oko" in b and "drvo" in b:
            return "vijak-sa-okom-drvo"
        if "gips" in b or "regips" in b:
            return "vijak-za-gips-obicni"
        if "za okov" in b:
            return "vijak-za-okov"
        if is_inox or din == "DIN 7995":
            return "vijak-za-ivericu-inox-a2"
        if any(k in b for k in ["sa pod", "siroka glava", "s.g."]):
            return "konstrukcijski-vijak-drvo-tx-tanjirasta"
        if any(k in b for k in ["speed", "spid", "torx", "tx20", "tx30", "tx40", "ivericutx"]) or re.search(
            r"\btx\b", b
        ):
            return "konstrukcijski-vijak-drvo-tx-upustena"
        return "vijak-za-ivericu"

    if subcat == "Torban i hangar vijci":
        if "hangar" in b:
            if is_inox:
                return "hangar-vijak-a2"
            if "d-d" in b:
                return "hangar-vijak-drvo-drvo"
            return "hangar-vijak-drvo-metal"
        if is_inox:
            return "torban-vijak-din-603-a2"
        if st == "8,8":
            return "torban-vijak-din-603-8-8"
        return "torban-vijak-din-603"

    if subcat == "Specijalni vijci i rascjepke":
        if "ekofix" in b:
            return "ekofix-vijak"
        if din == "DIN 1481" or "zatik" in b:
            return "elasticni-zatik-din-1481"
        if "rascjepk" in b:
            return "rascjepka-celicna-din-94"
        if "ukrasni" in b and "ekser" in b:
            return "ukrasni-ekser"
        if "ekser" in b:
            return "ekser-celicni"
        if "klin" in b and "poprecn" in b:
            return "klin-sa-poprecnim-navojem"
        if "klobna" in b:
            return "klobna"
        if "lemes" in b:
            return "lemes-vijak-8-8"
        if "raonik" in b:
            return "raonik-vijak"
        if "lamel" in b:
            return "vijak-lamel"
        if "u vijak" in b or "u-vijak" in b:
            return "u-vijak"
        if "skel" in b:
            return "vijak-za-skelu"
        if "poklopac wc" in b or "wc poklopac" in b:
            return "vijak-za-poklopac-wc"
        if "kosuljom" in b:
            return "vijak-sa-kosuljom"

    raise ValueError(f"Unmapped vijcana-roba item: subcat={subcat!r}, raw={raw_name!r}, parsed={parsed!r}")


def format_vijcana_label(target_id: str, parsed: dict) -> str:
    """Enforce strict commercial label formatting rules from warehouse_catalog_plan.json."""
    d = None if parsed["d_num"] >= 9999 else parsed["d_num"]
    l = parsed["l_num"]
    p = parsed["pitch_num"]
    vtag = parsed["variant_tag"]
    ral = parsed["ral_label"]

    if target_id == "colovna-matica":
        return '1/2"'
    if target_id == "klobna" and d is not None and l > 0:
        return f"{fmt_num(d)}x{fmt_num(l)} mm"
    if target_id == "ekser-celicni" and l > 0:
        return f"{fmt_num(l)} mm"
    if target_id == "lijepljena-epdm-podloska":
        if d is not None and l > 0:
            return f"{fmt_num(d)}x{fmt_num(l)}"
        if d is not None:
            return f"{fmt_num(d)} mm"
    if target_id == "rascjepka-celicna-din-94":
        if d is not None and l > 0:
            return f"{fmt_num(d)}x{fmt_num(l)}"
        if d is not None:
            return f"{fmt_num(d)} mm"
    if target_id == "zaptivna-podloska-aluminijum":
        return parsed["dim_label"]

    if target_id in THREADED_ROD_FAMILIES and d is not None:
        return f"M{fmt_num(d)} (2 m)" if vtag == "2m" else f"M{fmt_num(d)} (1 m)"

    if target_id in METRIC_BOLT_FAMILIES:
        if d is not None and l > 0:
            if p is not None:
                return f"M{fmt_num(d)}x{fmt_num(p)}x{fmt_num(l)}"
            return f"M{fmt_num(d)}x{fmt_num(l)}"
        if d is not None:
            return f"M{fmt_num(d)}"
        return parsed["dim_label"]

    if target_id in METRIC_SINGLE_FAMILIES:
        if d is not None:
            if p is not None:
                return f"M{fmt_num(d)}x{fmt_num(p)}"
            return f"M{fmt_num(d)}"
        return parsed["dim_label"]

    if target_id in PLAIN_2D_FAMILIES:
        if d is not None and l > 0:
            base = f"{fmt_num(d)}x{fmt_num(l)}"
            if ral:
                return f"{base} {ral}"
            if vtag == "pt":
                return f"{base} (PT)"
            return base
        return parsed["dim_label"]

    return parsed["dim_label"]


def eval_image_rule(rule: dict, b: str, din: str, is_inox: bool) -> bool:
    if rule.get("default"):
        return True
    if rule.get("excludeRegex") and re.search(rule["excludeRegex"], b):
        return False
    has_din = "din" in rule
    has_rx = "regex" in rule
    req_inox = bool(rule.get("requireInox"))
    if req_inox and not is_inox:
        return False
    if has_din or has_rx:
        m_din = (din in rule["din"]) if has_din else False
        m_rx = bool(re.search(rule["regex"], b)) if has_rx else False
        return m_din or m_rx
    return req_inox


def assign_product_image_from_spec(
    product_name: str,
    subcat: str,
    standard: str,
    material: str,
    sample_raw_names: list,
    image_spec: dict,
    subcat_defaults: dict,
) -> str:
    """Apply deterministic image mapping rules strictly from scripts/engineer_image_spec.json."""
    b = ascii_fold(product_name + " " + " ".join(sample_raw_names[:6])).lower()
    din = standard or ""
    mat = material or ""
    is_inox = bool(
        mat in ("A2 (Prohrom)", "A4 (Prohrom)", "Inox (Prohrom)")
        or re.search(r"\b(?:a2|a4|inox|prohrom)\b", b)
    )
    dmr = image_spec["deterministicMappingRules"]

    # 1. Cross-category rescue rules first
    for rule in sorted(dmr["crossCategoryRescueRules"], key=lambda x: x["priority"]):
        if eval_image_rule(rule, b, din, is_inox):
            return rule["imgKey"]

    # 2. Subcategory rules in ascending priority order
    for rule in sorted(dmr["subcategoryRules"].get(subcat, []), key=lambda x: x["priority"]):
        if eval_image_rule(rule, b, din, is_inox):
            return rule["imgKey"]

    return subcat_defaults.get(subcat, "prod-domacinstvo")


def build_parent_title(parsed: dict) -> str:
    parts = [parsed["base_name"]]
    if parsed["din"] and parsed["din"].lower() not in parsed["base_name"].lower():
        parts.append(parsed["din"])
    if parsed["strength"] and parsed["strength"] not in parsed["base_name"]:
        parts.append(parsed["strength"])
    if parsed["material"]:
        short_mat = parsed["material"].split()[0]
        base_low = parsed["base_name"].lower()
        mat_root = short_mat.lower()[:5]
        if short_mat.lower() not in base_low and mat_root not in base_low:
            parts.append(short_mat)
    return re.sub(r"\s+", " ", " ".join(parts)).strip()


def build_short_desc(
    pid: str,
    prod_name: str,
    subcat: str,
    standard: str,
    strength: str,
    material: str,
    plan: dict,
) -> str:
    """Generate concise, genuinely helpful 1-sentence Serbian hardware descriptions (zero tautologies)."""
    rules = plan["shortDescriptionRules"]
    overrides = rules["byTargetIdOverride"]
    by_std = rules["byStandardOrFamily"]
    mat_notes = rules["materialSuffixNotes"]

    if pid in overrides:
        return overrides[pid]

    if standard and standard in by_std:
        base = by_std[standard]
        # Append concise material/strength functional note when not redundant
        extra = None
        if material in mat_notes and not any(tok in base.lower() for tok in ["prohrom", "mesing"]):
            extra = mat_notes[material]
        elif strength in mat_notes and strength not in base:
            extra = mat_notes[strength]
        if extra:
            return f"{base} {extra}"
        return base

    # Functional, non-tautological descriptions for all non-Vijčana roba categories
    b = ascii_fold(prod_name).lower()

    if subcat == "Ankeri za beton":
        if any(k in b for k in ["fis p300", "mungo mit", "inekcioni", "dvokomponent"]):
            return "Dvokomponentna hemijska masa za sidrenje bez naprezanja u puni i šuplji beton, ciglu i blok."
        if "kosulj" in b or "caur" in b:
            return "Čelični anker sa ekspanzionom košuljicom za pouzdana pričvršćivanja u beton i puni zid."
        if "kuka" in b or "oko" in b:
            return "Ekspanzioni anker sa kukom ili okom za bezbjedno vješanje opterećenja u betonsku podlogu."
        if material in ("A2 (Prohrom)", "A4 (Prohrom)", "Inox (Prohrom)"):
            return "Prohromski ekspanzioni anker za teška spoljašnja pričvršćivanja u puni beton bez rizika od rđe."
        return "Čelični ekspanzioni anker za teška i nosiva pričvršćivanja konstrukcija u puni beton."

    if subcat == "Najlonski i udarni tiplovi":
        if "wc" in b or "lavabo" in b:
            return "Komplet tiplova, vijaka i zaštitnih čaura za čvrstu i bezbjednu montažu sanitarija na zid ili pod."
        if "ukucavajuci" in b or "udarni" in b:
            return "Brzomontažni udarni tipl sa predmontiranim ekser-vijkom za letve, profile i podkonstrukcije."
        if "gips" in b or "puz" in b:
            return "Specijalni tipl za gips-kartonske ploče koji obezbjeđuje čvrst oslonac u šupljem zidu."
        if "fischer" in b:
            return "Originalni Fischer najlonski tipl sa četvorostrukim širenjem za pouzdano držanje u betonu i opeci."
        return "Najlonski građevinski tipl za sigurno sidrenje vijaka za drvo i ivericu u zid, beton i blok."

    if subcat == "Pop nitne i zakovice":
        if "navoj" in b:
            return "Zakovica sa unutrašnjim metričkim navojem za formiranje čvrstog navojnog spoja u tankom limu."
        if "bakar" in b or material == "Bakar":
            return "Bakarna slijepa nitna za nerđajuće i elektroprovodljive spojeve bakarnih limova i oluka."
        if "inox" in b or material in ("A2 (Prohrom)", "Inox (Prohrom)"):
            return "Prohromska slijepa pop-nitna za trajno spajanje limova u vlažnim i spoljnim uslovima."
        return "Slijepa pop-nitna za brzo i čvrsto jednostrano spajanje limova, profila i plastike."

    if subcat == "Burgije, boreri i krune":
        if any(k in b for k in ["krun", "kroner", "freza za beton", "sestar"]):
            return "Izdržljiva kruna za precizno isijecanje otvora većeg prečnika za kutije, cijevi i instalacije."
        if any(k in b for k in ["futer", "glava za busilic", "glava busilic", "stalak"]):
            return "Stezna glava i pribor za stabilno prihvatanje burgija na ručnim i stubnim bušilicama."
        if any(k in b for k in ["senker", "upustac"]):
            return "Konični upuštač za uredno obaranje ivica i pripremu ležišta za upuštene glave vijaka."
        if any(k in b for k in ["sds", "beton", "zid", "hilti"]):
            return "Udarna burgija sa karbidnim vrhom za brzo i čisto bušenje betona, kamena i zida."
        if any(k in b for k in ["konfirmat"]):
            return "Stepenasta burgija koja u jednom prolazu buši rupu i upuštanje za konfirmat namještajne vijke."
        if any(k in b for k in ["drvo", "svrdlo", "sarka", "frezer", "glodalo", "cepara"]):
            return "Oštro svrdlo za čisto bušenje masivnog drveta, iverice i greda bez krzanja ivica."
        if material == "HSS-Co (Kobalt)" or "cob" in b or "kobalt" in b:
            return "Brzorezna kobaltna burgija (HSS-Co) za bušenje prohroma, tvrdih i legiranih čelika."
        return "Precizna brzorezna burgija (HSS) za čisto bušenje čelika, obojenih metala i plastike."

    if subcat == "Rezne i brusne ploče":
        if any(k in b for k in ["dijam", "dij.", "keramik"]):
            return "Dijamantski rezni disk za čisto i brzo sječenje betona, keramike, kamena i asfalta."
        if any(k in b for k in ["testera", "kruzna pila", "freud", "bonsek", "list ", "ubod", "lanac"]):
            return "Oštar list testere sa preciznim zubima za pravolinijsko sječenje drveta, metala ili aluminijuma."
        if any(k in b for k in ["smirg", "skoc", "scotch", "polir", "lamel", "cicak"]):
            return "Brusni i lamelni disk za skidanje varova, rđe i finu završnu obradu metala i drveta."
        if "brusn" in b:
            return "Ojačana brusna ploča za grubu obradu varova, ivica i čeličnih površina ugaonom brusilicom."
        return "Tanka i precizna rezna ploča za brzo sječenje čeličnih profila, cijevi i prohroma."

    if subcat == "Ključevi i gedore":
        if any(k in b for k in ["imbus", "torx", "toreks", "set tx"]) and "nasadn" not in b:
            return "Kaljeni set L-ključeva od legiranog čelika za pouzdano zatezanje imbus i Torx vijaka."
        if any(k in b for k in ["gedor", "racn", "nasadn", "tvardy", "poluga"]):
            return "Nasadni alat i račna od hrom-vanadijum čelika za brz rad i visok obrtni moment."
        return "Kovani radionički ključ od legiranog čelika za pouzdano pritezanje matica i vijaka."

    if subcat == "Kliješta, odvijači i čekići":
        if any(k in b for k in ["brifer", "ispitivac"]):
            return "Izolovani ispitivač napona za brzu i bezbjednu provjeru faze u elektroinstalacijama."
        if any(k in b for k in ["odvijac", "sarafciger"]):
            return "Ergonomski odvijač sa kaljenim vrhom za precizan zahvat bez proklizavanja u glavi vijka."
        if any(k in b for k in ["cekic"]):
            return "Izbalansirani radionički čekić sa čvrstom drškom za bravarske, stolarske i montažne radove."
        if any(k in b for k in ["dlijeto", "majzlo", "spic", "izbijac"]):
            return "Kaljeno čelično dlijeto i izbijač za štemovanje betona, sječenje i izbijanje zatika."
        if any(k in b for k in ["metar", "libela", "vaservaga", "subler", "sablon", "ugaonik", "olovka", "konac"]):
            return "Precizan mjerni i obilježivački pribor za tačno nivelisanje i uzimanje mjera na terenu."
        if any(k in b for k in ["stega", "skrip"]):
            return "Čvrsta stega za stabilno fiksiranje radnih komada pri bušenju, lijepljenju i zavarivanju."
        if any(k in b for k in ["makaze", "skare", "skalp", "noz"]):
            return "Oštar ručni rezač za čisto krojenje lima, kablova, folija i građevinskih materijala."
        return "Izdržljiv ručni alat od kaljenog čelika za svakodnevne bravarske i servisne zahvate."

    if subcat == "Bitovi, ureznice i pribor":
        if "cetk" in b:
            return "Žičana čelična četka za brzo uklanjanje rđe, stare boje i šljake sa metalnih površina."
        if any(k in b for k in ["ureznic", "nareznic", "popravak nav", "zalomk", "odvrtanje"]):
            return "Alat za precizno rezanje, obnovu metričkih navoja i bezbjedno vađenje zalomljenih vijaka."
        if any(k in b for k in ["adapter", "prelaz", "produzetak", "trn", "nastavak", "drzac", "caur"]):
            return "Čelični prihvat i nastavak za siguran prenos momenta između bušilice, bitova i kruna."
        if "municija" in b:
            return "Čelične municije (klamerice) za pouzdano tapetarsko, stolarsko i montažno spajanje."
        return "Ojačani bitovi za aku-odvijače sa preciznom geometrijom vrha za dug radni vijek."

    if subcat == "Brave, cilindri i katanci":
        if any(k in b for k in ["katanac", "lokot"]):
            return "Sigurnosni katanac sa ojačanom alkom za pouzdano obezbjeđenje kapija, magacina i ostava."
        if any(k in b for k in ["kvaka", "reza", "zasun", "rajber", "rucke", "sild", "odbojnik"]):
            return "Čvrst vratni okov za uredno otvaranje, zaključavanje i zaštitu krila vrata i kapija."
        if any(k in b for k in ["cilind", "ulozak"]):
            return "Cilindar uložak preciznog mehanizma za zamjenu i osiguranje ulaznih, sobnih i ALU vrata."
        return "Ugradna brava za pouzdano zatvaranje drvenih, metalnih i aluminijskih vrata ili kapija."

    if subcat == "Šarke, baglame i klizači":
        if any(k in b for k in ["klizac", "vodilic", "vodjic", "tandem"]):
            return "Metalni klizač i vođica za lagano, tiho i stabilno izvlačenje ladica ili kliznih kapija."
        return "Čelična šarka i baglama visoke nosivosti za precizno vješanje vrata, kapija i namještaja."

    if subcat == "Vezni limovi, uglovi i čepovi":
        if any(k in b for k in ["cep", "kapic", "pokrivna kapa", "nogica"]):
            return "Izdržljivi PVC čep i zaštitna kapa za uredno zatvaranje čeličnih cijevi i glava vijaka."
        return "Pocinkovani vezni lim i ugaonik za čvrsto i pravougaono spajanje drvenih greda i okvira."

    if subcat == "Točkovi i točkići":
        return "Nosivi transportni točak sa glatkim kotrljanjem za kolica, radioničke stolove, kapije i namještaj."

    if subcat == "Zavarivanje i lemljenje":
        if "elektrod" in b and "drzac" not in b:
            return "Obložena elektroda sa stabilnim lukom i lakim skidanjem šljake za čiste čelične varove."
        if "zica" in b or "co2" in b:
            return "Pobakrena CO2 žica za MIG/MAG zavarivanje sa ujednačenim topljenjem i minimalnim prskanjem."
        if any(k in b for k in ["maska", "naocar", "staklo", "filter zatam"]):
            return "Zaštitna oprema za zavarivanje koja štiti oči i lice od UV/IR zračenja i varnica."
        if any(k in b for k in ["lemilic", "tinol", "kalaj"]):
            return "Oprema i potrošni materijal za precizno meko lemljenje elektro-spojeva i kablova."
        if "sprej" in b:
            return "Zaštitni sprej protiv lijepljenja kapljica metala na šobu i radni komad pri zavarivanju."
        if "magnetni" in b:
            return "Magnetni ugaonik koji precizno drži profile pod uglom od 45°, 90° i 135° tokom varenja."
        if any(k in b for k in ["klijest", "drzac elektrode", "soba", "dizna"]):
            return "Radionički pribor i potrošni dijelovi gorionika za stabilan prenos struje pri zavarivanju."
        if any(k in b for k in ["plinsk", "boca", "brener", "reduktor"]):
            return "Gasni pribor i regulacija protoka za lemljenje, zagrijavanje i zaštitne gasove pri varenju."
        return "Provjereni pribor i potrošni materijal za pouzdano elektro i MIG/MAG zavarivanje."

    if subcat == "Lepkovi, silikoni i hemija":
        if "pistolj za pjen" in b:
            return "Metalni pištolj za precizno doziranje i čistu aplikaciju pištoljske pur pjene."
        if "cistac" in b or re.search(r"\bwd\b", b):
            return "Tehnički sprej i čistač za odmašćivanje, ispiranje svježe pur pjene i zaštitu mehanizama."
        if "pistolj" in b:
            return "Čvrst ručni aplikator za ravnomjerno istiskivanje silikona, ljepila i termo-patrona."
        if any(k in b for k in ["pur", "pjena", "tekapur"]):
            return "Poliuretanska montažna pjena visokog prinosa za zaptivanje i toplotnu izolaciju stolarije."
        if "sprej" in b:
            return "Tehnički aerosol sprej za podmazivanje, odvijanje zapeklih spojeva i antikorozivnu zaštitu."
        if any(k in b for k in ["silikon", "diht", "tekasil", "masa", "1250c", "sofersajbna"]):
            return "Elastična zaptivna masa otporna na vlagu i temperaturne razlike za građevinske i auto spojeve."
        return "Snažno montažno i servisno ljepilo za trajno spajanje metala, drveta, plastike i keramike."

    if subcat == "Farbanje i pneumatika":
        if any(k in b for k in ["pistolj za lak", "pistolj za far", "hvlp", "tvardy", "konzerv", "casa pist", "komplet", "valjak", "kist"]):
            return "Alat i pribor za ravnomjerno nanošenje boja, lakova i zaštitnih premaza u radionici."
        if any(k in b for k in ["crijevo", "crevo"]):
            return "Fleksibilno pneumatsko crijevo otporno na pritisak i savijanje za kompresorske alate."
        if any(k in b for k in ["manometar", "gume", "pumpanje", "sklopka", "filter", "mlaznica", "pneumatski"]):
            return "Pneumatski uređaj sa preciznom kontrolom pritiska za kompresorske instalacije i servis."
        return "Brza pneumatska spojnica i priključak za nepropusno spajanje kompresorskih crijeva i alata."

    if subcat == "Zaštitna HTZ oprema":
        if any(k in b for k in ["naocar", "vizir"]):
            return "Lagane zaštitne naočare otporne na udarce za bezbjedan rad pri brušenju, bušenju i sječenju."
        return "Izdržljive radne rukavice sa sigurnim hvatom za mehaničku zaštitu ruku u radionici i na terenu."

    if subcat == "Trake, vezice i šelne":
        if any(k in b for k in ["seln", "obujmic"]):
            return "Pužna čelična obujmica za nepropusno stezanje gumenih crijeva i cijevi pod pritiskom."
        if "vezic" in b:
            return "Čvrste najlonske vezice za uredno grupisanje kablova, crijeva i instalacionih vodova."
        if "perforirana" in b:
            return "Perforirana čelična montažna traka za vješanje i fiksiranje ventilacionih i vodovodnih cijevi."
        return "Pouzdana ljepljiva i izolir traka za elektro-izolaciju, zaštitu pri farbanju i brze popravke."

    if subcat == "Baterije i osvetljenje":
        if "reflektor" in b:
            return "Snažan prenosni LED reflektor sa širokim snopom svjetla za radilišta i radionice."
        return "Praktična LED radna lampa i pribor sa niskom potrošnjom za pouzdano osvjetljenje na terenu."

    if subcat == "Ostala oprema i domaćinstvo":
        if "pumpa" in b:
            return "Pouzdan pumpni uređaj za efikasno pretakanje i crpljenje vode ili tehničkih tečnosti."
        return "Praktičan rezervni dio i tehnička oprema za domaćinstvo, radionicu i poljoprivredu."

    if subcat == "Sajle i lanci":
        if "cekrk" in b or "cekrc" in b:
            return "Ručni čekrk sa kočnicom za kontrolisano povlačenje i podizanje tereta u radionici i na terenu."
        return "Čelično uže i oprema visoke zatezne čvrstoće za bezbjedno vezivanje i podizanje tereta."

    if subcat == "Španeri i karabinjeri":
        if "traka" in b:
            return "Zatezna gurtna sa čegrtaljkom za bezbjedno osiguranje tereta pri transportu."
        if "karabinjer" in b:
            return "Čelični karabinjer sa opružnom kopčom za brzo i sigurno spajanje lanaca, sajli i užadi."
        return "Čelični španer za precizno zatezanje sajli, ograda, žice i teretnih veza."

    if subcat == "Žabice, škopci i kuke":
        if "zabica" in b:
            return "Stezaljka (žabica) za formiranje čvrste i sigurne omče na čeličnim sajlama."
        if "skopac" in b:
            return "Čelični škopac sa svornjakom za bezbjedno spajanje lanaca, sajli i privezaka."
        if "okast" in b or standard in ("DIN 580", "DIN 582"):
            return "Kovani okasti element za bezbjedno kačenje i podizanje mašina, motora i tereta."
        return "Čelična montažna kuka za sigurno vješanje rasvjete, sajli i opreme u drvo, beton ili zid."

    return "Kvalitetan radionički i montažni element iz redovnog asortimana TR. Šaraf Bijeljina."


def complete_standard_dimensions(products_by_id: dict, plan: dict):
    """Instantiate missing standard INOX families & append missing commercial SAR-STD-* sizes."""
    families_by_id = {f["targetId"]: f for f in plan["consolidationRules"]["families"]}
    tables = plan["commercialCompletionTables"]["tables"]

    added_std_count = 0
    for fam in plan["consolidationRules"]["families"]:
        tid = fam["targetId"]
        ckey = fam.get("completionKey")

        # Ensure standard-only families (e.g. DIN 933 A4, DIN 931 A2, DIN 934 A4, etc.) exist
        if tid not in products_by_id:
            if not ckey:
                continue
            products_by_id[tid] = {
                "id": tid,
                "name": fam["targetName"],
                "catId": fam["catId"],
                "subcat": fam["subcat"],
                "standard": fam.get("standard"),
                "dinDraw": fam.get("dinDraw"),
                "strength": fam.get("strength"),
                "material": fam.get("material"),
                "featured": bool(fam.get("featured")),
                "variations": [],
                "sample_raw_names": [],
            }

        if not ckey:
            continue

        prod = products_by_id[tid]
        table = tables[ckey]
        mode = table["labelMode"]
        unit = table["unit"]
        std_tok = table["stdToken"]
        spec_tok = table["specToken"]

        # Build set of normalized existing Excel variation keys so we NEVER overwrite/duplicate Excel SKUs
        existing_keys = set()
        for v in prod["variations"]:
            vd = round(float(v["d"]), 3) if v["d"] is not None else None
            vl = round(float(v["l"]), 3)
            vp = round(float(v["_pitch"]), 3) if v.get("_pitch") is not None else None
            vt = v.get("_vtag", "")
            existing_keys.add((vd, vl, vp, vt))

        if mode in ("metric_bolt", "plain_2d"):
            for d_str, lengths in table["dimensionsByDiameter"].items():
                d_val = float(d_str)
                for l_raw in lengths:
                    l_val = float(l_raw)
                    norm_key = (round(d_val, 3), round(l_val, 3), None, "")
                    if norm_key in existing_keys:
                        continue
                    prefix = "M" if mode == "metric_bolt" else ""
                    label = f"{prefix}{fmt_num(d_val)}x{fmt_num(l_val)}"
                    dim_tok = f"{prefix}{sku_num_token(d_val)}X{sku_num_token(l_val)}"
                    sku = f"SAR-STD-{std_tok}-{spec_tok}-{dim_tok}"
                    prod["variations"].append(
                        {
                            "sku": sku,
                            "label": label,
                            "d": d_val,
                            "l": l_val,
                            "unit": unit,
                            "source": "standard",
                            "_pitch": None,
                            "_vtag": "",
                        }
                    )
                    existing_keys.add(norm_key)
                    added_std_count += 1
        elif mode == "metric_single":
            for d_raw in table["diameters"]:
                d_val = float(d_raw)
                norm_key = (round(d_val, 3), 0.0, None, "")
                if norm_key in existing_keys:
                    continue
                label = f"M{fmt_num(d_val)}"
                dim_tok = f"M{sku_num_token(d_val)}"
                sku = f"SAR-STD-{std_tok}-{spec_tok}-{dim_tok}"
                prod["variations"].append(
                    {
                        "sku": sku,
                        "label": label,
                        "d": d_val,
                        "l": 0.0,
                        "unit": unit,
                        "source": "standard",
                        "_pitch": None,
                        "_vtag": "",
                    }
                )
                existing_keys.add(norm_key)
                added_std_count += 1
        elif mode == "threaded_rod_1m":
            rod_len = float(table.get("lengthMm", 1000))
            for d_raw in table["diameters"]:
                d_val = float(d_raw)
                norm_key = (round(d_val, 3), round(rod_len, 3), None, "1m")
                if norm_key in existing_keys:
                    continue
                label = f"M{fmt_num(d_val)} (1 m)"
                dim_tok = f"M{sku_num_token(d_val)}"
                sku = f"SAR-STD-{std_tok}-{spec_tok}-{dim_tok}"
                prod["variations"].append(
                    {
                        "sku": sku,
                        "label": label,
                        "d": d_val,
                        "l": rod_len,
                        "unit": unit,
                        "source": "standard",
                        "_pitch": None,
                        "_vtag": "1m",
                    }
                )
                existing_keys.add(norm_key)
                added_std_count += 1

    return added_std_count


def assign_precision_cross_sells(products: list, plan: dict):
    """Assign exact material/strength/diameter-band/drive-tool cross-sells from warehouse_catalog_plan.json."""
    valid_ids = {p["id"] for p in products}
    rules = plan["precisionCrossSellMatrix"]["rules"]

    # Verified complementary pairings for non-Vijčana subcategories
    non_vij_fallback = {
        "Burgije, boreri i krune": lambda p: (
            ["anker-vijak", "fischer-plus", "turbo-vijak-za-beton-stolariju"]
            if any(k in ascii_fold(p["name"]).lower() for k in ["sds", "beton", "zid", "hilti", "kroner", "krun"])
            else (
                ["vijak-za-ivericu", "konstrukcijski-vijak-drvo-tx-upustena", "kandzasta-unit-navrtka-din-1624"]
                if any(k in ascii_fold(p["name"]).lower() for k in ["drvo", "svrdlo", "konfirmat", "sarka", "frezer"])
                else ["vijak-za-lim-din-7981", "pop-nitna", "ureznica"]
            )
        ),
        "Rezne i brusne ploče": lambda p: ["naocare-eco-light-pro", "rukavica", "elektroda-e27r"],
        "Ključevi i gedore": lambda p: (
            ["imbus-vijak-din-912-8-8", "imbus-vijak-din-7991-10-9", "konstrukcijski-vijak-drvo-tx-upustena"]
            if any(k in ascii_fold(p["name"]).lower() for k in ["imbus", "torx", "toreks", "tx"])
            else ["masinski-vijak-din-933-8-8", "matica-sestostrana-din-934", "podloska-ravna-din-125"]
        ),
        "Kliješta, odvijači i čekići": lambda p: (
            ["vijak-za-ivericu", "masinski-vijak-din-965", "set-bitova-box"]
            if any(k in ascii_fold(p["name"]).lower() for k in ["odvijac", "sarafciger"])
            else ["pop-nitna", "vezica", "masinski-vijak-din-933-8-8"]
        ),
        "Bitovi, ureznice i pribor": lambda p: (
            ["masinski-vijak-din-933-8-8", "matica-sestostrana-din-934", "burgija-hss-co"]
            if any(k in ascii_fold(p["name"]).lower() for k in ["ureznic", "nareznic"])
            else ["samobuseci-vijak-din-7504-k", "vijak-za-ivericu", "konstrukcijski-vijak-drvo-tx-upustena"]
        ),
        "Brave, cilindri i katanci": lambda p: ["masinski-vijak-za-rucke-okov-m4", "vijak-za-okov", "odvijac-pz2"],
        "Šarke, baglame i klizači": lambda p: ["vijak-za-ivericu", "vijak-za-okov", "burgija-za-drvo"],
        "Vezni limovi, uglovi i čepovi": lambda p: ["vijak-za-ivericu", "konstrukcijski-vijak-drvo-tx-upustena", "vijak-za-drvo-sestougaoni-din-571"],
        "Točkovi i točkići": lambda p: ["masinski-vijak-din-933-8-8", "samokociva-matica-din-985", "podloska-siroka-din-9021"],
        "Zavarivanje i lemljenje": lambda p: (
            ["elektroda-e27r", "zica-co2", "rukavica"]
            if "maska" in ascii_fold(p["name"]).lower()
            else ["aut-maska-varenje", "rezna-ploca-za-metal", "rukavica"]
        ),
        "Lepkovi, silikoni i hemija": lambda p: (
            ["pistolj-za-pjenu", "pu-cistac-za-pistolj", "rukavica"]
            if any(k in ascii_fold(p["name"]).lower() for k in ["pur", "pjena", "tekapur"]) and "pistolj" not in ascii_fold(p["name"]).lower()
            else (
                ["pur-pjena", "pu-cistac-za-pistolj"]
                if "pistolj za pjen" in ascii_fold(p["name"]).lower()
                else ["pistolj-za-silikon", "rukavica"]
            )
        ),
        "Farbanje i pneumatika": lambda p: (
            ["crijevo-vazduh-pu", "pneumatska-spojnica-kuplung"]
            if "pistolj" in ascii_fold(p["name"]).lower()
            else ["pistolj-za-lakiranje-hvlp", "pneumatska-spojnica-kuplung", "crijevo-vazduh-pu"]
        ),
        "Zaštitna HTZ oprema": lambda p: ["rezna-ploca-tanka", "naocare-eco-light-pro", "elektroda-e27r"],
        "Trake, vezice i šelne": lambda p: ["odvijac-ravni", "klijesta-komb-3k", "crijevo-vazduh-pu"],
        "Baterije i osvetljenje": lambda p: ["rukavica", "metar-tesarski"],
        "Ostala oprema i domaćinstvo": lambda p: ["selna", "traka-teflon" if "traka-teflon" in valid_ids else "izolir-traka"],
        "Ankeri za beton": lambda p: ["burgija-za-beton-sds-plus", "kljuc-o-v", "podloska-ravna-din-125"] if "kljuc-o-v" in valid_ids else ["burgija-za-beton-sds-plus", "okasto-vilasti-kljuc", "podloska-ravna-din-125"],
        "Najlonski i udarni tiplovi": lambda p: ["burgija-za-beton-sds-plus", "vijak-za-drvo-sestougaoni-din-571", "odvijac-pz2"],
        "Pop nitne i zakovice": lambda p: ["klijesta-za-pop-nitne-i-pop-matice", "burgija-hss-co", "naocare-eco-light-pro"],
        "Sajle i lanci": lambda p: ["zabica-za-sajlu-pocinkovana-inox-a2", "spaner-zatezac-za-sajlu-i-zicu-din-1480", "karabinjer"],
        "Španeri i karabinjeri": lambda p: ["celicna-sajla-inox", "zabica-za-sajlu-pocinkovana-inox-a2", "skopac-za-lanac-i-sajlu"],
        "Žabice, škopci i kuke": lambda p: ["celicna-sajla-inox", "spaner-zatezac-za-sajlu-i-zicu-din-1480", "karabinjer"],
    }

    for p in products:
        ds = [float(v["d"]) for v in p["variations"] if v["d"] is not None]
        median_d = statistics.median(ds) if ds else None

        matched_pair_list = None
        for rule in rules:
            cond = rule["match"]
            ok = True
            if "targetIds" in cond and p["id"] not in cond["targetIds"]:
                ok = False
            if ok and "standards" in cond and p["standard"] not in cond["standards"]:
                ok = False
            if ok and "materials" in cond and p["material"] not in cond["materials"]:
                ok = False
            if ok and "strengths" in cond and p["strength"] not in cond["strengths"]:
                ok = False
            if ok and "subcats" in cond and p["subcat"] not in cond["subcats"]:
                ok = False
            if ok:
                matched_pair_list = rule["pairWith"]
                break

        resolved = []
        if matched_pair_list is not None:
            for entry in matched_pair_list:
                cand = None
                if isinstance(entry, str):
                    cand = entry
                elif isinstance(entry, dict) and "byDiameterBand" in entry:
                    if median_d is not None:
                        for band in entry["byDiameterBand"]:
                            lo = band.get("minD", -1e9)
                            hi = band.get("maxD", 1e9)
                            if lo <= median_d <= hi:
                                cand = band["targetId"]
                                break
                    if not cand:
                        cand = entry.get("fallback")
                if cand:
                    cand = NON_FASTENER_ALIAS_HINTS.get(cand, cand)
                if cand and cand != p["id"] and cand in valid_ids and cand not in resolved:
                    resolved.append(cand)
        if len(resolved) < 2:
            fn = non_vij_fallback.get(p["subcat"])
            if fn:
                for cand in fn(p):
                    cand = NON_FASTENER_ALIAS_HINTS.get(cand, cand)
                    if cand != p["id"] and cand in valid_ids and cand not in resolved:
                        resolved.append(cand)

        p["crossSells"] = resolved[:3]


def main():
    with open(PLAN_PATH, "r", encoding="utf-8") as pf:
        plan = json.load(pf)
    with open(IMAGE_SPEC_PATH, "r", encoding="utf-8") as isf:
        image_spec = json.load(isf)
    with open(MANIFEST_PATH, "r", encoding="utf-8") as mf:
        manifest = json.load(mf)

    # Sync subcategory default image keys from engineer_image_spec.json
    subcat_defaults = dict(SUBCAT_DEFAULT_IMG)
    for rec in image_spec.get("subcategoryDefaultImgRecommendations", []):
        subcat_defaults[rec["subcat"]] = rec["recommendedDefaultImgKey"]

    families_by_id = {f["targetId"]: f for f in plan["consolidationRules"]["families"]}

    raw_rows = extract_excel_rows(EXCEL_PATH)
    used_skus = set()
    cleaned_records = []

    for idx, r in enumerate(raw_rows, start=1):
        code = re.sub(r"\s+", "", r["raw_code"])
        if code and code.isdigit():
            base_sku = f"SAR-{int(code):04d}"
        elif code:
            base_sku = f"SAR-{slugify(code).upper()}"
        else:
            base_sku = f"SAR-X{idx:04d}"

        sku = base_sku
        suffix = 2
        while sku in used_skus:
            sku = f"{base_sku}-{suffix}"
            suffix += 1
        used_skus.add(sku)

        parsed = clean_and_parse(r["raw_name"])
        cat_id, subcat = classify_item(parsed, r["raw_name"])
        unit = norm_unit(r["raw_unit"])

        if cat_id == "vijcana-roba":
            target_id = resolve_vijcana_target_id(parsed, r["raw_name"], subcat)
            fam = families_by_id[target_id]
            # Canonical family metadata overrides raw noisy fields
            subcat = fam["subcat"]
            parent_title = fam["targetName"]
            dim_label = format_vijcana_label(target_id, parsed)
            # Ensure threaded rod l_num is 1000.0 / 2000.0 and variant_tag is '1m'/'2m'
            if target_id in THREADED_ROD_FAMILIES and parsed["d_num"] < 9999:
                if parsed["variant_tag"] != "2m":
                    parsed["variant_tag"] = "1m"
                    parsed["l_num"] = 1000.0
                else:
                    parsed["l_num"] = 2000.0
        else:
            target_id = None
            raw_base = parsed.get("base_name") or build_parent_title(parsed)
            c_title, c_subcat, c_var = consolidate_non_fastener(
                cat_id, subcat, raw_base, parsed["dim_label"], r["raw_name"]
            )
            subcat = c_subcat
            parent_title = c_title
            dim_label = c_var

        cleaned_records.append(
            {
                "sku": sku,
                "raw_name": r["raw_name"],
                "raw_code": r["raw_code"],
                "unit": unit,
                "cat_id": cat_id,
                "subcat": subcat,
                "target_id": target_id,
                "parent_title": parent_title,
                "din": parsed["din"],
                "explicit_din": parsed["explicit_din"],
                "strength": parsed["strength"],
                "material": parsed["material"],
                "dim_label": dim_label,
                "d_num": parsed["d_num"],
                "l_num": parsed["l_num"],
                "pitch_num": parsed["pitch_num"],
                "variant_tag": parsed["variant_tag"],
            }
        )

    # Variant-preserving deduplication with explicit metadata/SKU precedence
    def record_priority(rec: dict):
        """Lower tuple = higher priority to keep when deduplicating identical Excel items."""
        # Prefer explicit DIN + box unit ('1/100') when merging generic 'inox' / 'kom' into explicit DIN A2
        if rec["cat_id"] == "vijcana-roba" and rec["target_id"] == "podloska-ravna-din-125-a2":
            return (0 if rec["explicit_din"] else 1, 0 if rec["unit"] == "1/100" else 1, sku_numeric_rank(rec["sku"]))
        return (0, 0, sku_numeric_rank(rec["sku"]))

    dedup_map = {}
    merged_dups = []
    for rec in cleaned_records:
        if rec["cat_id"] == "vijcana-roba":
            d_norm = None if rec["d_num"] >= 9999 else round(float(rec["d_num"]), 3)
            l_norm = round(float(rec["l_num"]), 3)
            p_norm = round(float(rec["pitch_num"]), 3) if rec["pitch_num"] is not None else None
            vtag = rec["variant_tag"]
            # If dimension is unlabeled/non-numeric (e.g. Standard vs 12x65), include normalized label
            extra_lbl = "" if d_norm is not None or l_norm > 0 else re.sub(
                r"[^a-z0-9,]", "", ascii_fold(rec["dim_label"]).lower().replace(".", ",")
            )
            dedup_key = ("vij", rec["target_id"], d_norm, l_norm, p_norm, vtag, extra_lbl)
        else:
            dedup_key = (
                "other",
                re.sub(r"[^a-z0-9]", "", ascii_fold(rec["parent_title"]).lower()),
                re.sub(r"[^a-z0-9,]", "", ascii_fold(rec["dim_label"]).lower().replace(".", ",")),
                rec["variant_tag"],
            )

        if dedup_key in dedup_map:
            prev = dedup_map[dedup_key]
            if record_priority(rec) < record_priority(prev):
                merged_dups.append((rec["sku"], prev["sku"], prev["raw_name"], rec["raw_name"]))
                dedup_map[dedup_key] = rec
            else:
                merged_dups.append((prev["sku"], rec["sku"], rec["raw_name"], prev["raw_name"]))
        else:
            dedup_map[dedup_key] = rec

    unique_records = list(dedup_map.values())

    # Group into consolidated Vijčana roba families + non-Vijčana products
    products_by_id = {}
    other_groups = collections.defaultdict(list)
    for rec in unique_records:
        if rec["cat_id"] == "vijcana-roba":
            tid = rec["target_id"]
            fam = families_by_id[tid]
            if tid not in products_by_id:
                products_by_id[tid] = {
                    "id": tid,
                    "name": fam["targetName"],
                    "catId": fam["catId"],
                    "subcat": fam["subcat"],
                    "standard": fam.get("standard"),
                    "dinDraw": fam.get("dinDraw"),
                    "strength": fam.get("strength"),
                    "material": fam.get("material"),
                    "featured": bool(fam.get("featured")),
                    "variations": [],
                    "sample_raw_names": [],
                }
            products_by_id[tid]["variations"].append(
                {
                    "sku": rec["sku"],
                    "label": rec["dim_label"],
                    "d": None if rec["d_num"] >= 9999 else rec["d_num"],
                    "l": rec["l_num"],
                    "unit": rec["unit"],
                    "source": "popis",
                    "_pitch": rec["pitch_num"],
                    "_vtag": rec["variant_tag"],
                }
            )
            products_by_id[tid]["sample_raw_names"].append(rec["raw_name"])
        else:
            g_key = (
                rec["cat_id"],
                rec["subcat"],
                re.sub(r"[^a-z0-9]", "", ascii_fold(rec["parent_title"]).lower()),
            )
            other_groups[g_key].append(rec)

    # Complete all commercial standard dimensions (SAR-STD-*) and brand-new standard INOX A2/A4 families
    std_added_count = complete_standard_dimensions(products_by_id, plan)

    products = []
    used_parent_ids = set(products_by_id.keys())

    # Finalize Vijčana roba products
    for tid, p in products_by_id.items():
        p["variations"].sort(
            key=lambda v: (
                v["d"] if v["d"] is not None else 9999.0,
                v.get("_pitch") or 0.0,
                v["l"],
                v.get("_vtag", ""),
                v["label"],
            )
        )
        # Strip internal sort/dedup helper fields
        clean_vars = []
        seen_labels = {}
        for v in p["variations"]:
            lbl = v["label"]
            if lbl in seen_labels:
                seen_labels[lbl] += 1
                lbl = f"{lbl} ({v['sku']})"
            else:
                seen_labels[lbl] = 1
            clean_vars.append(
                {
                    "sku": v["sku"],
                    "label": lbl,
                    "d": v["d"],
                    "l": v["l"],
                    "unit": v["unit"],
                    "source": v["source"],
                }
            )

        img_key = assign_product_image_from_spec(
            p["name"], p["subcat"], p["standard"], p["material"], p["sample_raw_names"], image_spec, subcat_defaults
        )
        din_draw = p["dinDraw"] if p["dinDraw"] in VERIFIED_DIN_DRAW else None
        products.append(
            {
                "id": tid,
                "name": p["name"],
                "catId": p["catId"],
                "subcat": p["subcat"],
                "imgKey": img_key,
                "standard": p["standard"],
                "dinDraw": din_draw,
                "strength": p["strength"],
                "material": p["material"],
                "shortDesc": build_short_desc(
                    tid, p["name"], p["subcat"], p["standard"], p["strength"], p["material"], plan
                ),
                "featured": p["featured"],
                "variations": clean_vars,
                "crossSells": [],
            }
        )

    # Finalize non-Vijčana roba products
    for _, recs in other_groups.items():
        recs.sort(key=lambda x: (x["d_num"], x["l_num"], x["dim_label"]))
        rep = recs[0]
        base_id = slugify(rep["parent_title"])
        pid = base_id
        n_suf = 2
        while pid in used_parent_ids:
            pid = f"{base_id}-{n_suf}"
            n_suf += 1
        used_parent_ids.add(pid)

        din_draw = rep["din"] if rep["din"] in VERIFIED_DIN_DRAW else None
        variations = [
            {
                "sku": x["sku"],
                "label": x["dim_label"],
                "d": None if x["d_num"] >= 9999 else x["d_num"],
                "l": x["l_num"],
                "unit": x["unit"],
                "source": "popis",
            }
            for x in recs
        ]
        seen_labels = {}
        for v in variations:
            lbl = v["label"]
            if lbl in seen_labels:
                seen_labels[lbl] += 1
                v["label"] = f"{lbl} ({v['sku']})"
            else:
                seen_labels[lbl] = 1

        is_featured = any(
            kw in rep["parent_title"].lower()
            for kw in ["sds plus", "rezna ploča", "katanac", "elektroda", "španer", "anker vijak", "pištolj za lakiranje"]
        ) and (len(variations) >= 2 or "pištolj za lakiranje" in rep["parent_title"].lower())

        sample_raws = [x["raw_name"] for x in recs[:6]]
        img_key = assign_product_image_from_spec(
            rep["parent_title"], rep["subcat"], rep["din"], rep["material"], sample_raws, image_spec, subcat_defaults
        )
        products.append(
            {
                "id": pid,
                "name": rep["parent_title"],
                "catId": rep["cat_id"],
                "subcat": rep["subcat"],
                "imgKey": img_key,
                "standard": rep["din"],
                "dinDraw": din_draw,
                "strength": rep["strength"],
                "material": rep["material"],
                "shortDesc": build_short_desc(
                    pid, rep["parent_title"], rep["subcat"], rep["din"], rep["strength"], rep["material"], plan
                ),
                "featured": is_featured,
                "variations": variations,
                "crossSells": [],
            }
        )

    # Apply persistent user image overrides (split-group rules + per-product ID overrides)
    if os.path.exists(OVERRIDES_PATH):
        with open(OVERRIDES_PATH, "r", encoding="utf-8") as ovf:
            user_overrides = json.load(ovf)
        by_group_rules = user_overrides.get("byGroupRules", [])
        by_product_id = user_overrides.get("byProductId", {})
        for rule in by_group_rules:
            r_key = rule.get("imgKey")
            if not r_key:
                continue
            r_cat = rule.get("catId")
            r_pids = set(rule.get("productIds") or [])
            r_pat = re.compile(rule["pattern"], re.IGNORECASE) if rule.get("pattern") else None
            for p in products:
                if r_cat and p["catId"] != r_cat:
                    continue
                if p["id"] in r_pids or (r_pat and r_pat.search(p["name"])):
                    p["imgKey"] = r_key
        for p in products:
            if p["id"] in by_product_id and by_product_id[p["id"]]:
                p["imgKey"] = by_product_id[p["id"]]

    cat_order = {c["id"]: i for i, c in enumerate(CATEGORIES)}
    products.sort(key=lambda p: (cat_order.get(p["catId"], 99), -len(p["variations"]), p["name"]))

    # Precision cross-sells across the entire catalog
    assign_precision_cross_sells(products, plan)

    # Build clean imageMap exclusively from approved manifest keys (ZERO deprecated keys)
    deprecated_keys = set(image_spec["metadata"]["deprecatedRemovedKeys"])
    approved_keys = (
        set(image_spec["metadata"]["keptApprovedKeys"])
        | set(image_spec["metadata"]["newOrReplacedApprovedKeys"])
        | (set(manifest.keys()) - deprecated_keys)
    )

    image_map = {
        "hero": "assets/hero-fasteners.webp",
        "cat-vijcana": "assets/cat-vijcana.webp",
        "cat-ankeri": "assets/cat-ankeri.webp",
        "cat-alat": "assets/cat-alat.webp",
        "cat-okov": "assets/cat-okov.webp",
        "cat-potrosni": "assets/cat-potrosni.webp",
        "cat-sajle": "assets/cat-sajle.webp",
    }
    for mk, mval in manifest.items():
        assert mk not in deprecated_keys, f"Deprecated key {mk} still in asset_manifest.json!"
        image_map[mk] = mval["path"]

    cat_stats = []
    for c in CATEGORIES:
        c_prods = [p for p in products if p["catId"] == c["id"]]
        subs_out = []
        for sname in c["subcategories"]:
            s_prods = [p for p in c_prods if p["subcat"] == sname]
            if s_prods:
                default_k = subcat_defaults[sname]
                assert default_k in approved_keys, f"Subcategory default {default_k} not in 93 approved keys!"
                subs_out.append(
                    {
                        "name": sname,
                        "productCount": len(s_prods),
                        "skuCount": sum(len(p["variations"]) for p in s_prods),
                        "imgKey": default_k,
                        "defaultImgKey": default_k,
                    }
                )
        cat_stats.append(
            {
                "id": c["id"],
                "name": c["name"],
                "imgKey": c["imgKey"],
                "productCount": len(c_prods),
                "skuCount": sum(len(p["variations"]) for p in c_prods),
                "subcategories": subs_out,
            }
        )

    # =========================================================================
    # STRICT BUILD-TIME QA ASSERTIONS
    # =========================================================================
    all_vars = [v for p in products for v in p["variations"]]
    all_skus = [v["sku"] for v in all_vars]
    popis_skus = [v["sku"] for v in all_vars if v["source"] == "popis"]
    std_skus = [v["sku"] for v in all_vars if v["source"] == "standard"]
    prod_by_id = {p["id"]: p for p in products}
    sku_to_prod_and_var = {v["sku"]: (p, v) for p in products for v in p["variations"]}

    # 1. Zero duplicate SKUs in catalog.json
    assert len(all_skus) == len(set(all_skus)), "Duplicate variation SKU found in catalog.json!"

    # 2. All Excel SAR- SKUs accounted for (either present as popis or explicitly logged in merged_dups)
    dropped_skus = {drop_sku for _, drop_sku, _, _ in merged_dups}
    raw_sku_set = {rec["sku"] for rec in cleaned_records}
    assert set(popis_skus) | dropped_skus == raw_sku_set, "Mismatch between Excel SKUs and popis + merged_dups!"
    assert len(std_skus) > 0 and all(s.startswith("SAR-STD-") for s in std_skus), "Missing or malformed SAR-STD-* SKUs!"

    # 3. Zero references to deprecated prod-bitovi-ureznica
    assert "prod-bitovi-ureznica" not in image_map, "Deprecated prod-bitovi-ureznica in imageMap!"
    assert not any(p["imgKey"] == "prod-bitovi-ureznica" for p in products), "Deprecated prod-bitovi-ureznica on product!"
    assert not any(
        sc["imgKey"] == "prod-bitovi-ureznica" or sc["defaultImgKey"] == "prod-bitovi-ureznica"
        for c in cat_stats
        for sc in c["subcategories"]
    ), "Deprecated prod-bitovi-ureznica on subcategory!"
    assert not os.path.exists(os.path.join(OUT_DIR, "assets", "prod-bitovi-ureznica.webp")), (
        "Deprecated file assets/prod-bitovi-ureznica.webp still exists on disk!"
    )

    # 4. Every product imgKey and subcategory defaultImgKey is in 93 approved keys & exists on disk
    assert not any(v.endswith(".svg") for v in image_map.values()), "Legacy SVG found in imageMap!"
    for k, rel in image_map.items():
        fp = os.path.join(OUT_DIR, rel)
        assert os.path.exists(fp) and os.path.getsize(fp) > 200, f"Missing/corrupt asset: {fp}"
    for p in products:
        assert p["imgKey"] in approved_keys, f"Unapproved imgKey {p['imgKey']} on {p['id']}"
        assert p["imgKey"] in image_map, f"Missing imgKey {p['imgKey']} in imageMap for {p['id']}"
        assert os.path.exists(os.path.join(OUT_DIR, f"assets/{p['imgKey']}.webp")), f"Missing webp for {p['imgKey']}"
        assert not (p.get("standard") == "DIN 931" and p["imgKey"] == "prod-masinski-vijak"), f"DIN 931 wrong image on {p['id']}"
        assert not ("pištolj" in p["name"].lower() and p["imgKey"] in ("prod-silikon-lepak", "prod-elektroda")), f"Pistol wrong image on {p['id']}"
        assert not (any(w in p["name"].lower() for w in ["maska", "naočare", "plinska boca"]) and p["imgKey"] == "prod-elektroda"), f"Welding gear has electrode image on {p['id']}"
        assert not ("šestougaon" in p["name"].lower() and p["catId"] == "okov-galanterija"), f"Hex screw misclassified to Okov: {p['id']}"
        assert not ("rukavic" in p["name"].lower() and p["subcat"] == "Lepkovi, silikoni i hemija"), f"Glove misclassified to Lepkovi: {p['id']}"
        assert " — " not in p["shortDesc"] or p["subcat"] not in p["shortDesc"], f"Lazy subcat echo in shortDesc on {p['id']}: {p['shortDesc']}"
        assert "Dostupno u " not in p["shortDesc"], f"Forbidden 'Dostupno u X dimenzija' in shortDesc on {p['id']}"
    for c in cat_stats:
        for sc in c["subcategories"]:
            assert sc["defaultImgKey"] in approved_keys, f"Unapproved subcat defaultImgKey {sc['defaultImgKey']}"
            assert os.path.exists(os.path.join(OUT_DIR, f"assets/{sc['defaultImgKey']}.webp"))

    # 5. Every crossSell ID resolves to an existing product and never points to self
    for p in products:
        for cid in p["crossSells"]:
            assert cid in prod_by_id, f"Broken crossSell ID {cid} on {p['id']}"
            assert cid != p["id"], f"Self-referencing crossSell on {p['id']}"

    # 6. Exact Vijčana roba family count & critical bug-fix assertions
    vij_prods = [p for p in products if p["catId"] == "vijcana-roba"]
    assert len(vij_prods) == len(plan["consolidationRules"]["families"]), (
        f"Expected {len(plan['consolidationRules']['families'])} vijcana-roba families, got {len(vij_prods)}"
    )
    din933_88_labels = {v["label"] for v in prod_by_id["masinski-vijak-din-933-8-8"]["variations"]}
    for req_lbl in ("M6x50", "M6x60", "M6x70", "M6x80"):
        assert req_lbl in din933_88_labels, f"DIN 933 8,8 missing commercial size {req_lbl}!"
    assert sku_to_prod_and_var["SAR-1121"][0]["id"] == "masinski-vijak-din-84" and sku_to_prod_and_var["SAR-1121"][1]["label"] == "M5x8"
    assert sku_to_prod_and_var["SAR-2132"][0]["id"] == "samobuseci-vijak-din-7504-p" and sku_to_prod_and_var["SAR-2132"][1]["label"] == "4,2x16"
    assert sku_to_prod_and_var["SAR-1351"][0]["id"] == "colovna-matica" and sku_to_prod_and_var["SAR-1351"][1]["label"] == '1/2"' and sku_to_prod_and_var["SAR-1351"][1]["d"] is None
    assert sku_to_prod_and_var["SAR-2549"][0]["id"] == "klobna" and sku_to_prod_and_var["SAR-2549"][1]["label"] == "30x10 mm"
    assert sku_to_prod_and_var["SAR-2554"][0]["id"] == "ekser-celicni" and sku_to_prod_and_var["SAR-2554"][1]["label"] == "40 mm"
    assert sku_to_prod_and_var["SAR-0655"][0]["id"] == "hangar-vijak-drvo-drvo"
    assert sku_to_prod_and_var["SAR-0658"][0]["id"] == "hangar-vijak-drvo-metal"
    assert sku_to_prod_and_var["SAR-1973"][0]["id"] == "masinski-vijak-din-965-a2" and sku_to_prod_and_var["SAR-1973"][1]["label"] == "M6x30"
    assert sku_to_prod_and_var["SAR-0692"][0]["id"] == "masinski-vijak-din-84"
    assert sku_to_prod_and_var["SAR-0670"][0]["id"] == "masinski-vijak-din-963"
    assert sku_to_prod_and_var["SAR-1303"][0]["id"] == "navojna-sipka-din-975-4-8" and sku_to_prod_and_var["SAR-1303"][1]["label"] == "M12 (2 m)"
    assert "SAR-2207" in dropped_skus, "Duplicate 2m M12 rod SAR-2207 should merge into SAR-1303!"
    assert sku_to_prod_and_var["SAR-0333"][1]["label"] == "M12 (1 m)"
    assert len(prod_by_id["samobuseci-krovni-farmer-vijak-ral"]["variations"]) == 17
    assert sku_to_prod_and_var["SAR-1257"][1]["label"] == "6,3x60 (PT)"
    assert "SAR-1337" in sku_to_prod_and_var and "SAR-1322" in sku_to_prod_and_var, "15mm vs 1,5mm erroneous merge detected!"
    assert not any(re.search(r"Z-?\d+/\d+|SVEGA|ZBIR", p["name"], re.I) for p in products), "Garbage row leaked!"
    assert not any("mmmm" in p["name"].lower() for p in products), "mmmm bug leaked!"
    assert not any(p["dinDraw"] and p["dinDraw"] not in VERIFIED_DIN_DRAW for p in products), "Unverified DIN draw!"

    # Write catalog.json
    os.makedirs(os.path.dirname(JSON_OUT), exist_ok=True)
    catalog_payload = {
        "store": {
            "name": "TR. Šaraf Bijeljina",
            "brandCyr": "ШАРАФ",
            "brandLat": "TR. Šaraf",
            "address": 'ATC Hala "A" br. 58, Stefana Dečanskog, 76300 Bijeljina',
            "hoursWeek": "Pon–Pet: 07:30 – 16:30",
            "hoursSat": "Sub: 08:00 – 14:00",
        },
        "stats": {
            "rawExcelRows": len(raw_rows),
            "duplicatesMerged": len(merged_dups),
            "totalProducts": len(products),
            "totalSkus": len(all_skus),
            "popisSkus": len(popis_skus),
            "standardSkus": len(std_skus),
        },
        "imageMap": image_map,
        "categories": cat_stats,
        "products": products,
    }
    json_str = json.dumps(catalog_payload, ensure_ascii=False, separators=(",", ":"))
    assert not _contains_forbidden_personal_name(json_str), "Forbidden personal name found in catalog.json!"
    with open(JSON_OUT, "w", encoding="utf-8") as jf:
        jf.write(json_str)

    # Write WooCommerce Clean CSV (both data/Katalog_Saraf_WooCommerce_Clean.csv and legacy root copy)
    csv_cols = [
        "Type", "SKU", "Name", "Categories",
        "Attribute 1 name", "Attribute 1 value(s)", "Attribute 1 visible", "Attribute 1 global", "Attribute 1 variation",
        "Parent", "Published", "Visibility in catalog", "Short description",
    ]
    cat_name_by_id = {c["id"]: c["name"] for c in CATEGORIES}
    csv_rows = []
    seen_csv_skus = set()
    used_parent_skus = set()

    for p in products:
        cat_path = f"{cat_name_by_id[p['catId']]} > {p['subcat']}"
        if len(p["variations"]) == 1:
            v = p["variations"][0]
            full_name = p["name"] if v["label"] == "Standard" or v["label"] in p["name"] else f"{p['name']} {v['label']}"
            assert v["sku"] not in seen_csv_skus, f"Duplicate CSV SKU: {v['sku']}"
            seen_csv_skus.add(v["sku"])
            csv_rows.append({
                "Type": "simple", "SKU": v["sku"], "Name": full_name, "Categories": cat_path,
                "Attribute 1 name": "", "Attribute 1 value(s)": "", "Attribute 1 visible": "", "Attribute 1 global": "", "Attribute 1 variation": "",
                "Parent": "", "Published": "1", "Visibility in catalog": "visible", "Short description": p["shortDesc"],
            })
        else:
            base_parent_sku = f"VAR-{p['id'].upper()[:48]}"
            parent_sku = base_parent_sku
            psuf = 2
            while parent_sku in used_parent_skus or parent_sku in seen_csv_skus:
                parent_sku = f"{base_parent_sku[:45]}-{psuf}"
                psuf += 1
            used_parent_skus.add(parent_sku)
            seen_csv_skus.add(parent_sku)

            attr_vals = ", ".join(v["label"].replace(",", r"\,") for v in p["variations"])
            csv_rows.append({
                "Type": "variable", "SKU": parent_sku, "Name": p["name"], "Categories": cat_path,
                "Attribute 1 name": "Dimenzija", "Attribute 1 value(s)": attr_vals, "Attribute 1 visible": "1", "Attribute 1 global": "1", "Attribute 1 variation": "1",
                "Parent": "", "Published": "1", "Visibility in catalog": "visible", "Short description": p["shortDesc"],
            })
            for v in p["variations"]:
                assert v["sku"] not in seen_csv_skus, f"Duplicate CSV SKU: {v['sku']}"
                seen_csv_skus.add(v["sku"])
                csv_rows.append({
                    "Type": "variation", "SKU": v["sku"], "Name": f"{p['name']} - {v['label']}", "Categories": "",
                    "Attribute 1 name": "Dimenzija", "Attribute 1 value(s)": v["label"], "Attribute 1 visible": "1", "Attribute 1 global": "1", "Attribute 1 variation": "1",
                    "Parent": parent_sku, "Published": "1", "Visibility in catalog": "visible", "Short description": "",
                })

    for csv_target in (CSV_OUT_DATA, CSV_OUT_LEGACY):
        os.makedirs(os.path.dirname(csv_target), exist_ok=True)
        with open(csv_target, "w", encoding="utf-8-sig", newline="") as cf:
            writer = csv.DictWriter(cf, fieldnames=csv_cols)
            writer.writeheader()
            writer.writerows(csv_rows)
        with open(csv_target, "r", encoding="utf-8-sig") as rf_chk:
            csv_text = rf_chk.read()
            assert not _contains_forbidden_personal_name(csv_text), f"Forbidden personal name found in {csv_target}!"

    # Write QA_REPORT.md
    with open(REPORT_OUT, "w", encoding="utf-8") as rf:
        rf.write("# TR. Šaraf Bijeljina — Izveštaj čišćenja i kontrole kvaliteta kataloga (v4)\n\n")
        rf.write(f"- **Izvorni Excel redovi (očišćeni od zaglavlja i zbirova):** {len(raw_rows)}\n")
        rf.write(f"- **Spojeni globalni duplikati (popis):** {len(merged_dups)}\n")
        rf.write(f"- **Ukupno grupisanih proizvoda (roditelji + pojedinačni):** {len(products)}\n")
        rf.write(f"- **Vijčana roba — konsolidovane porodice:** {len(vij_prods)}\n")
        rf.write(f"- **Ukupno jedinstvenih šifri / varijacija (SKU):** {len(all_skus)} (`{len(popis_skus)}` popis `SAR-` + `{len(std_skus)}` dopunjeni komercijalni standard `SAR-STD-`)\n")
        rf.write(f"- **Jedinstvenih studijskih slika u upotrebi:** {len({p['imgKey'] for p in products})} / {len(approved_keys)} odobrenih\n")
        rf.write(f"- **Proizvoda sa preciznim preporukama (cross-sell):** {sum(1 for p in products if p['crossSells'])} / {len(products)}\n\n")
        rf.write("## Raspodela po kategorijama\n\n| Kategorija | Proizvoda | Varijacija (SKU) |\n| :--- | ---: | ---: |\n")
        for c in cat_stats:
            rf.write(f"| {c['name']} | {c['productCount']} | {c['skuCount']} |\n")
        rf.write("\n## Spojeni Excel duplikati\n\n")
        for keep_sku, drop_sku, drop_name, keep_name in merged_dups:
            rf.write(f"- `{drop_sku}` (*{drop_name}*) → spojeno u `{keep_sku}` (*{keep_name}*)\n")

    with open(REPORT_OUT, "r", encoding="utf-8") as rf_chk:
        assert not _contains_forbidden_personal_name(rf_chk.read()), "Forbidden personal name found in QA_REPORT.md!"

    unique_imgs = {p["imgKey"] for p in products}
    cs_covered = sum(1 for p in products if p["crossSells"])
    print(f"DONE: {len(raw_rows)} raw -> {len(merged_dups)} dups merged -> {len(products)} products")
    print(f"SKUs: {len(all_skus)} total ({len(popis_skus)} popis SAR- + {len(std_skus)} standard SAR-STD-)")
    print(f"Vijčana roba families: {len(vij_prods)} | Unique imgKeys used: {len(unique_imgs)}/{len(approved_keys)} | Cross-sell coverage: {cs_covered}/{len(products)}")
    print(f"WooCommerce CSV rows: {len(csv_rows)} (0 duplicate SKUs across {len(seen_csv_skus)} unique CSV SKUs)")
    for c in cat_stats:
        print(f"  {c['name']:32s} | {c['productCount']:4d} prods | {c['skuCount']:4d} SKUs")
        for sc in c["subcategories"]:
            print(f"      - {sc['name']:30s} | {sc['productCount']:3d} prods | {sc['skuCount']:4d} SKUs | img={sc['imgKey']}")
    print(f"catalog.json size: {os.path.getsize(JSON_OUT)/1024:.1f} KB")
    print(f"CSV size: {os.path.getsize(CSV_OUT_DATA)/1024:.1f} KB")
    print("ALL QA ASSERTIONS PASSED!")


if __name__ == "__main__":
    main()
