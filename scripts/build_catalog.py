#!/usr/bin/env python3
"""
TR. Šaraf (Bijeljina) — Full Excel Inventory ETL & Catalog Builder
Reads:  /home/antigravity/upload/Popis robe 2026 novi.xlsx
Writes: /home/antigravity/saraf-katalog/data/catalog.json
        /home/antigravity/saraf-katalog/Katalog_WooCommerce_v3_CLEAN.csv
        /home/antigravity/saraf-katalog/QA_REPORT.md
"""
import collections
import csv
import json
import os
import re
import unicodedata
import zipfile
import xml.etree.ElementTree as ET

EXCEL_PATH = "/home/antigravity/upload/Popis robe 2026 novi.xlsx"
OUT_DIR = "/home/antigravity/saraf-katalog"
JSON_OUT = os.path.join(OUT_DIR, "data", "catalog.json")
CSV_OUT = os.path.join(OUT_DIR, "Katalog_WooCommerce_v3_CLEAN.csv")
REPORT_OUT = os.path.join(OUT_DIR, "QA_REPORT.md")

VERIFIED_DIN_DRAW = {
    "DIN 933", "DIN 931", "DIN 912", "DIN 7991", "DIN 965",
    "DIN 934", "DIN 985", "DIN 125", "DIN 9021", "DIN 975",
}

KEEP_UPPER_TOKENS = {
    "DIN", "ISO", "JUS", "SDS", "HSS", "HVLP", "LED", "USB", "CO2", "WC",
    "A2", "A4", "PU", "PVC", "AL", "FE", "CRV", "CRMO", "HTZ", "AEG",
    "GEKO", "FREUD", "PROTECH", "TVARDY", "ZHIWEI", "BERNER", "FISCHER",
    "B+D", "B16", "B22", "MK2", "PH1", "PH2", "PH3", "PZ1", "PZ2", "PZ3",
    "TX", "T20", "T25", "T30", "T40", "3K", "E27R", "E6013", "ZN", "INOX",
    "MAX", "PLUS", "PRO", "SX", "HM", "AT", "FIS", "MIT", "BX", "2U1", "SSK-P",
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

SUBCAT_DEFAULT_IMG = {
    "Mašinski vijci": "prod-masinski-vijak",
    "Imbus vijci": "prod-imbus-vijak",
    "Vijci za lim": "prod-vijak-lim",
    "Vijci za drvo i ivericu": "prod-vijak-drvo",
    "Torban i hangar vijci": "prod-torban-hangar",
    "Matice i navrtke": "prod-matica",
    "Podloške": "prod-podloska",
    "Navojne šipke": "prod-navojna-sipka",
    "Specijalni vijci i rascjepke": "prod-masinski-vijak",
    "Ankeri za beton": "prod-anker",
    "Najlonski i udarni tiplovi": "prod-tipl",
    "Pop nitne i zakovice": "prod-pop-nitna",
    "Burgije, boreri i krune": "prod-burgija-metal",
    "Rezne i brusne ploče": "prod-rezna-ploca",
    "Ključevi i gedore": "prod-kljuc-gedora",
    "Kliješta, odvijači i čekići": "prod-klijesta-odvijac",
    "Bitovi, ureznice i pribor": "prod-bitovi-ureznica",
    "Brave, cilindri i katanci": "prod-brava-katanac",
    "Šarke, baglame i klizači": "prod-sarka-vezni",
    "Vezni limovi, uglovi i čepovi": "prod-sarka-vezni",
    "Točkovi i točkići": "prod-tockic",
    "Zavarivanje i lemljenje": "prod-elektroda",
    "Lepkovi, silikoni i hemija": "prod-silikon-lepak",
    "Farbanje i pneumatika": "prod-farbanje-pneumatika",
    "Zaštitna HTZ oprema": "prod-htz-rukavice",
    "Trake, vezice i šelne": "prod-trake-vezice",
    "Baterije i osvetljenje": "prod-baterija-lampa",
    "Ostala oprema i domaćinstvo": "prod-sarka-vezni",
    "Sajle i lanci": "prod-sajla-lanac",
    "Španeri i karabinjeri": "prod-spaner-karabinjer",
    "Žabice, škopci i kuke": "prod-skopac-kuka",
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
            # preserve mixed-case brand tokens, lowercase shouting ALL-CAPS words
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
    s = re.sub(r"(?i)(busilic[aeu]|klijest[ae]|odvijac|vijak|matica|podlosk[ae]|kukom|sark[ae]|co2)(\d)", r"\1 \2", s)
    s = re.sub(r"(?i)\b(7504\s*[kmnop]?)(?=\d)", r"\1 ", s)
    s = re.sub(r"(?i)(Ivericua2|Ivericu\s*a2)\b", "ivericu A2", s)
    s = re.sub(r"(?i)(Tx\s*\d+)\s*(a2|a4)\b", r"\1 \2", s)
    s = re.sub(r"(?i)\b(MATRIX|GEKO|AEG|SOMA|FALON-TECH|FREUD)(\d|fi)", r"\1 \2", s)
    s = re.sub(r"(?i)\b(jus)\s*(\d+)", r"JUS \2", s)

    replacements = [
        (r"(?i)\bmaš\.?\s*vijak\b", "Mašinski vijak"),
        (r"(?i)\bmas\.?\s*vijak\b", "Mašinski vijak"),
        (r"(?i)\bmaš\.?\s*vij\.?\b", "Mašinski vijak"),
        (r"(?i)\bsam\.?\s*vij(?:ak)?\.?\b", "Samobušeći vijak"),
        (r"(?i)\bsamour\.?\s*vijak\b", "Samobušeći vijak"),
        (r"(?i)\bsamo\.?\s*vij\.?\b", "Samobušeći vijak"),
        (r"(?i)\blim\s*vij(?:ak)?\.?\b", "Vijak za lim"),
        (r"(?i)\bvij\.?\s*za\b", "Vijak za"),
        (r"(?i)\bvij\.?\b", "Vijak"),
        (r"(?i)\biver\.?\s*vijak\b", "Vijak za ivericu"),
        (r"(?i)\bvijak\s+ivericu\b", "Vijak za ivericu"),
        (r"(?i)\bvijak\s+iver\b", "Vijak za ivericu"),
        (r"(?i)\bpop[\-\s]*nitn[ae]\b", "Pop nitna"),
        (r"(?i)\bsamokociv[ae]\s*mat(?:ica)?\.?\b", "Samokočiva matica"),
        (r"(?i)\bsa\s+podl\.?\b", "sa podloškom"),
        (r"(?i)\bpodl\.?\b", "podloška"),
        (r"(?i)\bsiroka\s+pod\b", "Široka podloška"),
        (r"(?i)\bfeder\s+pod\b", "Opružna (feder) podloška"),
        (r"(?i)\blijepljena\s+pod\b", "Podloška"),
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
        (r"(?i)\bljepilo\b", "Lepak"),
        (r"(?i)\blijepak\b", "Lepak"),
        (r"(?i)\brukav\.?\s*mont\.?", "Rukavice montažne "),
        (r"(?i)\bnav\.?\s*šipka\b", "Navojna šipka"),
        (r"(?i)\bklijes?\.?\s*za\b", "Kliješta za"),
        (r"(?i)\bklij\.?\s*za\b", "Kliješta za"),
        (r"(?i)\bklijesta\b", "Kliješta"),
        (r"(?i)\bkompl?\.?\s*za\b", "Komplet za"),
        (r"(?i)\bautom\.?\s*stega\b", "Automatska stega"),
        (r"(?i)\bstolarka\s+stega\b", "Stolarska stega"),
        (r"(?i)\belast\.?\s*zatik\b", "Elastični zatik"),
        (r"(?i)\bpurpjen[ae]\b|\bpurpen[ae]\b", "Pur pjena"),
        (r"(?i)\bpjena\b", "pjena"),
        (r"(?i)\bcistac\b", "čistač"),
        (r"(?i)\bnaocale\s+nagl\.?", "Naočare naglavne "),
        (r"(?i)\bs\.?\s*g\.?\b", "široka glava"),
        (r"(?i)\br\.?\s*gl\.?\b", "ravna glava"),
        (r"(?i)\bu\.?\s*gl\.?\b", "upuštena glava"),
        (r"(?i)\bš\.?\s*gl\.?\b", "široka glava"),
        (r"(?i)\bcel\.?\b", "čelična"),
        (r"(?i)\bobic\.?\b", "obična"),
        (r"(?i)\brosvajn[ae]\b", "prohromska (inox)"),
        (r"(?i)\bgusan[ae]\b", "gusana"),
        (r"(?i)\blustre\b", "Luster"),
        (r"(?i)\bskare\b", "Škare"),
        (r"(?i)\bšklopac\b", "Škopac"),
        (r"(?i)\bkljuc\b", "Ključ"),
        (r"(?i)\bodvijac\b", "Odvijač"),
        (r"(?i)\bcekic\b", "Čekić"),
        (r"(?i)\bpodlosk[ae]\b", "Podloška"),
        (r"(?i)\bsark[ae]\b", "Šarka"),
        (r"(?i)\btocak\b", "Točak"),
        (r"(?i)\bsipka\b", "šipka"),
        (r"(?i)\bkruzna\b", "Kružna"),
        (r"(?i)\bploca\b", "ploča"),
        (r"(?i)\bsmirg\b|\bsmirgl\b", "Šmirgl"),
        (r"(?i)\bšpic\b|\bspic\b", "Špic"),
        (r"(?i)\bmajzlo\b", "Majzlo (dlijeto)"),
        (r"(?i)\bdleto\b", "Dlijeto"),
        (r"(?i)\bcekrk\b", "čekrk"),
        (r"(?i)\bbat\.?\s*set\b", "Baterijski set"),
        (r"(?i)\bkup\s*cetka\b", "Lončasta čelična četka"),
    ]
    for pat, rep in replacements:
        s = re.sub(pat, rep, s)

    s = re.sub(r"(?i)(glava|vijak|matica|kuka|traka|busilica|freud|plus)(\d)", r"\1 \2", s)

    # Extract DIN / JUS standard FIRST
    din_std = None
    din_patterns = [
        (r"(?i)\b(?:din|jus)?[\.\s]*(7504)\s*([kmnop])(?:t)?\b", lambda m: f"DIN 7504 {m.group(2).upper()}"),
        (r"(?i)\b(?:din)[\.\s]*(\d{2,4})\s*([a-z])?\b", lambda m: f"DIN {m.group(1)}"),
        (r"(?i)\bjus[\.\s]*(571)\b", lambda m: "DIN 571"),
        (r"(?i)\bjus[\.\s]*(053|103)\b", lambda m: "DIN 933"),
        (r"(?i)\bjus[\.\s]*(051)\b", lambda m: "DIN 931"),
        (r"(?i)\bjus[\.\s]*(601)\b", lambda m: "DIN 934"),
        (r"(?i)\b(931|933|912|7991|965|961|960|914|913|916|934|985|6923|125|127|128|9021|571|603|580|582|1480|1481|7504|7981|7982|7985|7995|439|975|976|315|471|472|988|1587|7337|1052)\b", lambda m: f"DIN {m.group(1)}"),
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
                        r"(?i)(ploč|ploc|brusn|rezn|testera|pila|nastavak|disk|šmirgl|kliješta|kljuc|kruna|fi|ø)",
                        before + after,
                    ):
                        is_dim_false_pos = True
            if not is_dim_false_pos:
                din_std = fn(m)
                s = (s[:m.start()] + " " + s[m.end():]).strip()
                break

    s = re.sub(r"(?i)\(\s*\)", " ", s)
    s = re.sub(r"(?i)\b(?:din|jus)\b\.?", " ", s)

    # Extract Strength Class SECOND
    strength = None
    m_st = re.search(r"(?i)\b(?:kv\.?|kvalitet[a]?|kval\.?)?\s*(10[.,*]9|12[.,*]9|8[.,*]8|5[.,*]8|5[.,*]6|4[.,*]8)(?=[.\s]|$|\d+x)", s)
    if m_st:
        strength = re.sub(r"[.*]", ",", m_st.group(1))
        s = (s[:m_st.start()] + " " + s[m_st.end():]).strip()
        s = re.sub(r"^\s*\.", " ", s)
    else:
        m_88 = re.search(r"(?i)\b88\b", s)
        if m_88 and (din_std in ("DIN 931", "DIN 933", "DIN 961", "DIN 960") or "vijak" in s.lower() or "šipka" in s.lower()):
            strength = "8,8"
            s = (s[:m_88.start()] + " " + s[m_88.end():]).strip()

    s = re.sub(r"(?i)\b(?:kv|kvalitet[a]?)\b\.?", " ", s)

    # Extract Material / Coating ONLY when explicit in raw Excel
    material = None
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
            material = val(mm) if callable(val) else val
            if mm.group(0).upper() in ("A2", "A4", "ZN"):
                s = (s[:mm.start()] + " " + s[mm.end():]).strip()
            break

    s = re.sub(r"\s+", " ", s).strip(" ,.-")

    # Extract Dimension
    dim_label = None
    d_num = None
    l_num = None
    s_parse = re.sub(r"(\d),(\d)", r"\1.\2", s)

    m_3d = re.search(r"\b(\d+(?:\.\d+)?)\s*[xX×*]\s*(\d+(?:\.\d+)?)\s*[xX×*]\s*(\d+(?:\.\d+)?)\s*(mm|cm|m)?\b", s_parse)
    m_2d = re.search(r"(?i)\b(?:M\s*)?(\d+(?:\.\d+)?)\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(mm|cm|m)?\b", s_parse)
    m_slash = re.search(r"\b(\d+(?:\.\d+)?)\s*[/\\]\s*(\d{2,4})\b", s_parse)
    m_metric = re.search(r"(?i)\bM[\s\-]*(\d+(?:\.\d+)?)\b", s_parse)
    m_fi = re.search(r"(?i)(?:\bfi\s*|\b[øØ]\s*|\bf(?=\d{2,3}\b))(\d+(?:\.\d+)?)\s*(mm|cm|m)?\b", s_parse)
    m_unit = re.search(r"(?i)\b(\d+(?:\.\d+)?)\s*(mm|cm|m|ml|kg|g|l|w|v|ah)\b", s_parse)
    m_trail = re.search(r"\b(\d+(?:\.\d+)?)\s*$", s_parse)

    def fmt_num(num_str: str) -> str:
        val = float(num_str)
        if val.is_integer():
            return str(int(val))
        return f"{val:g}".replace(".", ",")

    if m_3d:
        a1, a2, a3, unit = m_3d.group(1), m_3d.group(2), m_3d.group(3), (m_3d.group(4) or "")
        d_num, l_num = float(a1), float(a3)
        dim_label = f"{fmt_num(a1)}x{fmt_num(a2)}x{fmt_num(a3)}" + (unit.lower() if unit else "")
        s_clean = (s_parse[:m_3d.start()] + " " + s_parse[m_3d.end():]).strip()
    elif m_2d and not re.search(r"(?i)(2-13|1-16|2-1|7\+1|25-10)", m_2d.group(0)):
        a1, a2, unit = m_2d.group(1), m_2d.group(2), (m_2d.group(3) or "")
        d_num, l_num = float(a1), float(a2)
        prefix = "M" if m_2d.group(0).lower().startswith("m") else ""
        dim_label = f"{prefix}{fmt_num(a1)}x{fmt_num(a2)}" + (unit.lower() if unit else "")
        s_clean = (s_parse[:m_2d.start()] + " " + s_parse[m_2d.end():]).strip()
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
    elif m_trail and not re.search(r"(?i)(1/2|1/4|3/8|3/4|6k|12k|e27r|b16|b22|sds|co2|u1|a43|a44|m500l|300c|1200c)$", s_parse):
        a1 = m_trail.group(1)
        d_num, l_num = float(a1), 0.0
        dim_label = fmt_num(a1)
        s_clean = (s_parse[:m_trail.start()] + " " + s_parse[m_trail.end():]).strip()
    else:
        s_clean = s_parse

    s_clean = re.sub(r"(\d)\.(\d)", r"\1,\2", s_clean)
    s_clean = re.sub(r"\s+", " ", s_clean).strip(" ,.-/")

    din_nouns = {
        "DIN 931": "Mašinski vijak sa delimičnim navojem",
        "DIN 933": "Mašinski vijak sa punim navojem",
        "DIN 912": "Imbus vijak sa cilindričnom glavom",
        "DIN 7991": "Imbus vijak sa upuštenom glavom",
        "DIN 965": "Mašinski vijak sa upuštenom glavom",
        "DIN 960": "Mašinski vijak sa sitnim navojem",
        "DIN 961": "Mašinski vijak sa sitnim navojem",
        "DIN 914": "Imbus vijak bez glave",
        "DIN 934": "Matica šestostrana",
        "DIN 985": "Samokočiva matica",
        "DIN 6923": "Matica sa prirubnicom",
        "DIN 125": "Podloška ravna",
        "DIN 127": "Opružna (feder) podloška",
        "DIN 9021": "Podloška široka",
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
        "DIN 7995": "Vijak za drvo",
        "DIN 84": "Mašinski vijak cilindrični",
        "DIN 975": "Navojna šipka",
    }
    if not s_clean or len(s_clean) <= 2:
        s_clean = din_nouns.get(din_std, raw)
    if din_std and s_clean.lower() in ("matica", "navrtka", "podloška", "podloska", "podloška ravna", "vijak") and din_std in din_nouns:
        s_clean = din_nouns[din_std]

    base_polishes = [
        (r"(?i)^imbus$", "Imbus vijak"),
        (r"(?i)^imbus\s+vijak$", "Imbus vijak"),
        (r"(?i)^šipka$|^sipka$", "Navojna šipka"),
        (r"(?i)^navojna\s+šipka$|^navojna\s+sipka$", "Navojna šipka"),
        (r"(?i)^matica$", "Matica šestostrana"),
        (r"(?i)^podloška$", "Podloška ravna"),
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

    s_clean = smart_title_case(s_clean)

    return {
        "base_name": s_clean,
        "din": din_std,
        "strength": strength,
        "material": material,
        "dim_label": dim_label or "Standard",
        "d_num": d_num if d_num is not None else 9999.0,
        "l_num": l_num if l_num is not None else 0.0,
    }


def classify_item(parsed: dict, raw_name: str):
    b = ascii_fold(parsed["base_name"] + " " + raw_name).lower()
    din = parsed["din"]

    # 1. TOOLS & ACCESSORIES (strictly before fasteners)
    if any(k in b for k in ["burgij", "borer", "kruna", "krunska pila", "kroner", "svrdlo", "senker", "upustac", "glava za busilic", "glava busilic", "futer", "vidija za ostrenje", "hss co", "hss 350", "freza za beton", "glodalo", "stalak za busilic", "sestar za keramiku"]):
        if any(k in b for k in ["kruna", "krunska", "kroner", "kruzna pila", "freza"]):
            return ("alat-oprema", "Burgije, boreri i krune", "prod-kruna-testera")
        if any(k in b for k in ["sds", "beton", "zid", "hilti"]):
            return ("alat-oprema", "Burgije, boreri i krune", "prod-burgija-beton")
        return ("alat-oprema", "Burgije, boreri i krune", "prod-burgija-metal")

    if any(k in b for k in ["rezna", "rezn.", "brusna", "brusni", "dijamantska", "dijamant", "dijam", "dij.", "testera", "bonsek", "smirgl", "smirg", "polir", "skoc disk", "disk za", "disk cicak", "biax", "bijaks", "kruzna pila", "list testere", "list ubodna", "ubod5", "test.lm", "test,dijam", "kamen za ostrenje", "piksna za testeru", "drzac za cicak", "stalak za brusilic", "brusilica"]):
        if any(k in b for k in ["testera", "freud", "kruzna pila", "bonsek", "biax", "bijaks", "ubod", "list "]):
            return ("alat-oprema", "Rezne i brusne ploče", "prod-kruna-testera")
        return ("alat-oprema", "Rezne i brusne ploče", "prod-rezna-ploca")

    if any(k in b for k in ["kljuc", "klucevi", "gedora", "racna", "nasadni", "nasadna", "tvardy 1/4", "poluga 1/2"]):
        return ("alat-oprema", "Ključevi i gedore", "prod-kljuc-gedora")

    if any(k in b for k in ["klijest", "klij.", "klijes.", "kombinerke", "odvijac", "sarafciger", "ispitivac", "brifer", "cekic", "skalper", "skalpel", "makaze", "skare za lim", "libela", "vaservaga", "metar", "subler", "pumpa za", "potopna pumpa", "stega", "skrip mengele", "dlijeto", "majzlo", "spic", "izbijac", "izvlakac", "turpija", "noz za tapetare", "zumbe", "heftanje", "sablon", "olovka tesarska", "mazalica", "mjesaci", "letvica drzac", "tapacirung"]):
        if any(k in b for k in ["cekic", "dlijeto", "majzlo", "spic", "izbijac"]):
            return ("alat-oprema", "Kliješta, odvijači i čekići", "prod-cekic")
        return ("alat-oprema", "Kliješta, odvijači i čekići", "prod-klijesta-odvijac")

    if any(k in b for k in ["bit ", "bitova", "bitovi", "zhiwei", "drzac bit", "drzac vodjice", "nastavak", "ureznica", "nareznica", "drzac za ureznic", "drzac za nareznic", "trn ", "set za ostrenje", "set za zalomke", "komplet za poprav", "cetka", "cetkica", "adapter", "produzetak", "prelaz sds", "pr sds", "prihvatnik"]):
        return ("alat-oprema", "Bitovi, ureznice i pribor", "prod-bitovi-ureznica")

    # 2. POTROŠNI MATERIJAL, ZAVARIVANJE, HEMIJA, PNEUMATIKA, HTZ
    if any(k in b for k in ["elektrod", "zica co2", "zica za co2", "co2 638", "maska var", "maske varenje", "zavarivan", "varenje", "lemilic", "tinol", "kalaj", "brener", "dizna", "dizni", "reduktor gasa", "plinska boca", "filter zatam"]):
        return ("potrosni-materijal", "Zavarivanje i lemljenje", "prod-elektroda")

    if any(k in b for k in ["silikon", "lepak", "bison", "pur pjen", "pur pen", "pjena", "cistac", "tekasil", "tekapur", "sprej", "wd", "mast", "ulje", "patrona", "epoxy", "hemij", "diht", "dvokompon", "dvokomp", "metal tecni", "pasta za", "pistolj za pjen", "pistolj za ljep", "pistolj za lepak"]):
        return ("potrosni-materijal", "Lepkovi, silikoni i hemija", "prod-silikon-lepak")

    if any(k in b for k in ["pneumat", "vazduh", "vaz.", "zrak", "kompresor", "komp.regul", "crijevo pu", "crevo", "farb", "lakir", "lak.", "pistolj za lak", "hvlp", "valjak", "kist", "manometar", "pistolj za gume", "pistolj mlaznica", "pistolj za konzerv", "pistolj za plast", "pistolj tvardy", "casa pist", "filter za vl", "soba"]):
        return ("potrosni-materijal", "Farbanje i pneumatika", "prod-farbanje-pneumatika")

    if any(k in b for k in ["rukavic", "naocar", "maska", "slusalic", "antifon", "pojas", "htz", "kaciga", "cizm", "odijel"]):
        return ("potrosni-materijal", "Zaštitna HTZ oprema", "prod-htz-rukavice")

    if any(k in b for k in ["traka", "vezic", "selna", "selne", "obujmic", "scotch", "izolir", "municija za klamericu", "rapid municija", "zidarski konac"]):
        return ("potrosni-materijal", "Trake, vezice i šelne", "prod-trake-vezice")

    if any(k in b for k in ["baterij", "lampa", "reflektor", "sijalica", "punjac usb", "usb kabal"]):
        return ("potrosni-materijal", "Baterije i osvetljenje", "prod-baterija-lampa")

    # 3. SAJLE, LANCI I TERETNI PRIBOR
    if any(k in b for k in ["sajla", "lanac", "uze za teret", "cekrc", "cekrk"]):
        return ("sajle-lanci", "Sajle i lanci", "prod-sajla-lanac")

    if any(k in b for k in ["spaner", "karabinjer", "karabiner"]) or din == "DIN 1480":
        return ("sajle-lanci", "Španeri i karabinjeri", "prod-spaner-karabinjer")

    if any(k in b for k in ["zabica", "skopac", "okasti vijak", "okasta matica", "kuka ljulj", "luster kuka", "kuka sa", "kuka l", "kuka oko", "l-kuka", "uzengija"]) or din in ("DIN 580", "DIN 582"):
        return ("sajle-lanci", "Žabice, škopci i kuke", "prod-skopac-kuka")

    # 4. ANKERI, TIPLE I NITNE
    if any(k in b for k in ["anker", "sidren", "fis p300", "mungo mit", "inekcioni malter", "dvokomponenta za beton"]):
        return ("ankeri-tiple-nitne", "Ankeri za beton", "prod-anker")

    if any(k in b for k in ["tipl", "fischer", "ukucavajuci", "bx fix"]):
        return ("ankeri-tiple-nitne", "Najlonski i udarni tiplovi", "prod-tipl")

    if any(k in b for k in ["pop nitn", "nitna sa navojem", "zakovic"]) or din == "DIN 7337":
        return ("ankeri-tiple-nitne", "Pop nitne i zakovice", "prod-pop-nitna")

    # 5. OKOV I GALANTERIJA
    if any(k in b for k in ["brava", "bravu", "cilindar", "cilindra", "elzet", "ulozak", "katanac", "lokot", "zasun", "rezica", "reza za vrata", "rajber", "kvaka", "rucke za bravu", "mehanizam za vrata", "odbojnik za vrata", "sild"]):
        return ("okov-galanterija", "Brave, cilindri i katanci", "prod-brava-katanac")

    if any(k in b for k in ["sarka", "baglama", "klizac", "makaze za krevet", "spojnica", "vodilica", "vodjic", "spojka za tandem"]):
        return ("okov-galanterija", "Šarke, baglame i klizači", "prod-sarka-vezni")

    if any(k in b for k in ["tocak", "tockic", "tockovi", "kotur"]):
        return ("okov-galanterija", "Točkovi i točkići", "prod-tockic")

    if any(k in b for k in ["l ugao", "vezni lim", "ugao", "nosac", "cep ", "pokrivna kapa", "rucka", "nogica", "caure za strug", "zubcanik"]):
        return ("okov-galanterija", "Vezni limovi, uglovi i čepovi", "prod-sarka-vezni")

    # 6. VIJČANA ROBA
    if any(k in b for k in ["matica", "navrtka"]) or din in ("DIN 934", "DIN 985", "DIN 6923", "DIN 439", "DIN 1587", "DIN 315"):
        return ("vijcana-roba", "Matice i navrtke", "prod-matica")

    if any(k in b for k in ["podloska", "seger"]) or din in ("DIN 125", "DIN 127", "DIN 128", "DIN 9021", "DIN 471", "DIN 472", "DIN 988"):
        return ("vijcana-roba", "Podloške", "prod-podloska")

    if any(k in b for k in ["navojna sipka", "navojna šipka", "šipka 2m", "sipka 2m"]) or din in ("DIN 975", "DIN 976"):
        return ("vijcana-roba", "Navojne šipke", "prod-navojna-sipka")

    if any(k in b for k in ["imbus"]) or din in ("DIN 912", "DIN 7991", "DIN 914", "DIN 913", "DIN 916"):
        if din == "DIN 7991" or "upusten" in b:
            return ("vijcana-roba", "Imbus vijci", "prod-imbus-upusteni")
        return ("vijcana-roba", "Imbus vijci", "prod-imbus-vijak")

    if any(k in b for k in ["torban", "hangar"]) or din == "DIN 603":
        return ("vijcana-roba", "Torban i hangar vijci", "prod-torban-hangar")

    if any(k in b for k in ["samobuseci", "vijak za lim", "samorezac", "7504"]) or din in ("DIN 7504 K", "DIN 7504 M", "DIN 7504 N", "DIN 7504 O", "DIN 7504 P", "DIN 7981", "DIN 7982", "DIN 7985"):
        return ("vijcana-roba", "Vijci za lim", "prod-vijak-lim")

    if any(k in b for k in ["iveric", "drvo", "konfirmat", "salonit", "gips", "turbo", "speed", "torx", "tx "]) or din in ("DIN 571", "DIN 7995"):
        return ("vijcana-roba", "Vijci za drvo i ivericu", "prod-vijak-drvo")

    if any(k in b for k in ["masinski", "zavrtanj", "931", "933", "960", "961", "965"]) or din in ("DIN 931", "DIN 933", "DIN 960", "DIN 961", "DIN 965", "DIN 84", "DIN 85"):
        return ("vijcana-roba", "Mašinski vijci", "prod-masinski-vijak")

    if any(k in b for k in ["rascjepka", "civija", "klamerica", "ekser", "zatik", "klobna", "stezaljka", "nipl", "klin "]) or din == "DIN 1481":
        return ("vijcana-roba", "Specijalni vijci i rascjepke", "prod-masinski-vijak")

    if "vijak" in b:
        return ("vijcana-roba", "Specijalni vijci i rascjepke", "prod-masinski-vijak")

    return ("potrosni-materijal", "Ostala oprema i domaćinstvo", "prod-sarka-vezni")


def build_parent_title(parsed: dict) -> str:
    parts = [parsed["base_name"]]
    if parsed["din"] and parsed["din"].lower() not in parsed["base_name"].lower():
        parts.append(parsed["din"])
    if parsed["strength"] and parsed["strength"] not in parsed["base_name"]:
        parts.append(parsed["strength"])
    if parsed["material"] and parsed["material"].split()[0].lower() not in parsed["base_name"].lower():
        short_mat = parsed["material"].split()[0]
        parts.append(short_mat)
    return re.sub(r"\s+", " ", " ".join(parts)).strip()


def build_short_desc(prod_name: str, subcat: str, standard: str, strength: str, material: str, var_count: int) -> str:
    bits = []
    if standard:
        bits.append(f"standard {standard}")
    if strength:
        bits.append(f"klasa čvrstoće {strength}")
    if material:
        bits.append(f"izrada {material}")
    detail = f" ({', '.join(bits)})" if bits else ""
    dim_info = f" Dostupno u {var_count} dimenzija." if var_count > 1 else ""
    return f"{prod_name}{detail} — {subcat}.{dim_info}"


def main():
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
        cat_id, subcat, img_key = classify_item(parsed, r["raw_name"])
        parent_title = build_parent_title(parsed)
        unit = norm_unit(r["raw_unit"])

        cleaned_records.append(
            {
                "sku": sku,
                "raw_name": r["raw_name"],
                "raw_code": r["raw_code"],
                "unit": unit,
                "cat_id": cat_id,
                "subcat": subcat,
                "img_key": img_key,
                "parent_title": parent_title,
                "din": parsed["din"],
                "strength": parsed["strength"],
                "material": parsed["material"],
                "dim_label": parsed["dim_label"],
                "d_num": parsed["d_num"],
                "l_num": parsed["l_num"],
            }
        )

    dedup_map = {}
    merged_dups = []
    for rec in cleaned_records:
        dedup_key = (
            re.sub(r"[^a-z0-9]", "", ascii_fold(rec["parent_title"]).lower()),
            re.sub(r"[^a-z0-9]", "", ascii_fold(rec["dim_label"]).lower()),
        )
        if dedup_key in dedup_map:
            merged_dups.append((dedup_map[dedup_key]["sku"], rec["sku"], rec["raw_name"], dedup_map[dedup_key]["raw_name"]))
        else:
            dedup_map[dedup_key] = rec

    unique_records = list(dedup_map.values())

    groups = collections.defaultdict(list)
    for rec in unique_records:
        g_key = (
            rec["cat_id"],
            rec["subcat"],
            re.sub(r"[^a-z0-9]", "", ascii_fold(rec["parent_title"]).lower()),
        )
        groups[g_key].append(rec)

    products = []
    used_parent_ids = set()
    for _, recs in groups.items():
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
            for kw in ["din 933", "din 912", "din 934", "din 7504 k", "sds plus", "rezna ploča", "katanac", "elektroda", "španer", "imbus vijak", "anker vijak"]
        ) and len(variations) >= 2

        products.append(
            {
                "id": pid,
                "name": rep["parent_title"],
                "catId": rep["cat_id"],
                "subcat": rep["subcat"],
                "imgKey": rep["img_key"],
                "standard": rep["din"],
                "dinDraw": din_draw,
                "strength": rep["strength"],
                "material": rep["material"],
                "shortDesc": build_short_desc(
                    rep["parent_title"],
                    rep["subcat"],
                    rep["din"],
                    rep["strength"],
                    rep["material"],
                    len(variations),
                ),
                "featured": is_featured,
                "variations": variations,
                "crossSells": [],
            }
        )

    cat_order = {c["id"]: i for i, c in enumerate(CATEGORIES)}
    products.sort(key=lambda p: (cat_order.get(p["catId"], 99), -len(p["variations"]), p["name"]))

    by_sub = collections.defaultdict(list)
    for p in products:
        by_sub[(p["catId"], p["subcat"])].append(p["id"])

    cross_map = {
        "Mašinski vijci": [("vijcana-roba", "Matice i navrtke"), ("vijcana-roba", "Podloške"), ("alat-oprema", "Ključevi i gedore")],
        "Imbus vijci": [("vijcana-roba", "Matice i navrtke"), ("vijcana-roba", "Podloške"), ("alat-oprema", "Ključevi i gedore")],
        "Matice i navrtke": [("vijcana-roba", "Mašinski vijci"), ("vijcana-roba", "Podloške"), ("vijcana-roba", "Navojne šipke")],
        "Podloške": [("vijcana-roba", "Mašinski vijci"), ("vijcana-roba", "Matice i navrtke")],
        "Ankeri za beton": [("alat-oprema", "Burgije, boreri i krune"), ("vijcana-roba", "Matice i navrtke")],
        "Najlonski i udarni tiplovi": [("vijcana-roba", "Vijci za drvo i ivericu"), ("alat-oprema", "Burgije, boreri i krune")],
        "Burgije, boreri i krune": [("ankeri-tiple-nitne", "Ankeri za beton"), ("vijcana-roba", "Vijci za lim")],
        "Rezne i brusne ploče": [("potrosni-materijal", "Zavarivanje i lemljenje"), ("potrosni-materijal", "Zaštitna HTZ oprema")],
        "Sajle i lanci": [("sajle-lanci", "Španeri i karabinjeri"), ("sajle-lanci", "Žabice, škopci i kuke")],
        "Španeri i karabinjeri": [("sajle-lanci", "Sajle i lanci"), ("sajle-lanci", "Žabice, škopci i kuke")],
        "Žabice, škopci i kuke": [("sajle-lanci", "Sajle i lanci"), ("sajle-lanci", "Španeri i karabinjeri")],
    }
    for p in products:
        targets = cross_map.get(p["subcat"], [])
        cs = []
        for tcat, tsub in targets:
            candidates = by_sub.get((tcat, tsub), [])
            for cid in candidates:
                if cid != p["id"] and cid not in cs:
                    cs.append(cid)
                    break
        p["crossSells"] = cs[:3]

    cat_stats = []
    for c in CATEGORIES:
        c_prods = [p for p in products if p["catId"] == c["id"]]
        subs_out = []
        for sname in c["subcategories"]:
            s_prods = [p for p in c_prods if p["subcat"] == sname]
            if s_prods:
                img_counts = collections.Counter(p["imgKey"] for p in s_prods)
                subs_out.append({
                    "name": sname,
                    "productCount": len(s_prods),
                    "skuCount": sum(len(p["variations"]) for p in s_prods),
                    "imgKey": img_counts.most_common(1)[0][0] if img_counts else SUBCAT_DEFAULT_IMG.get(sname, c["imgKey"]),
                })
        cat_stats.append({
            "id": c["id"],
            "name": c["name"],
            "imgKey": c["imgKey"],
            "productCount": len(c_prods),
            "skuCount": sum(len(p["variations"]) for p in c_prods),
            "subcategories": subs_out,
        })

    os.makedirs(os.path.dirname(JSON_OUT), exist_ok=True)
    catalog_payload = {
        "store": {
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
            "totalSkus": sum(len(p["variations"]) for p in products),
        },
        "categories": cat_stats,
        "products": products,
    }
    with open(JSON_OUT, "w", encoding="utf-8") as jf:
        json.dump(catalog_payload, jf, ensure_ascii=False, separators=(",", ":"))

    csv_cols = [
        "Type", "SKU", "Name", "Categories",
        "Attribute 1 name", "Attribute 1 value(s)", "Attribute 1 visible", "Attribute 1 global", "Attribute 1 variation",
        "Parent", "Published", "Visibility in catalog", "Short description",
    ]
    cat_name_by_id = {c["id"]: c["name"] for c in CATEGORIES}
    with open(CSV_OUT, "w", encoding="utf-8-sig", newline="") as cf:
        writer = csv.DictWriter(cf, fieldnames=csv_cols)
        writer.writeheader()
        for p in products:
            cat_path = f"{cat_name_by_id[p['catId']]} > {p['subcat']}"
            if len(p["variations"]) == 1:
                v = p["variations"][0]
                full_name = p["name"] if v["label"] == "Standard" or v["label"] in p["name"] else f"{p['name']} {v['label']}"
                writer.writerow({
                    "Type": "simple", "SKU": v["sku"], "Name": full_name, "Categories": cat_path,
                    "Attribute 1 name": "", "Attribute 1 value(s)": "", "Attribute 1 visible": "", "Attribute 1 global": "", "Attribute 1 variation": "",
                    "Parent": "", "Published": "1", "Visibility in catalog": "visible", "Short description": p["shortDesc"],
                })
            else:
                parent_sku = f"VAR-{p['id'].upper()[:48]}"
                attr_vals = ", ".join(v["label"].replace(",", r"\,") for v in p["variations"])
                writer.writerow({
                    "Type": "variable", "SKU": parent_sku, "Name": p["name"], "Categories": cat_path,
                    "Attribute 1 name": "Dimenzija", "Attribute 1 value(s)": attr_vals, "Attribute 1 visible": "1", "Attribute 1 global": "1", "Attribute 1 variation": "1",
                    "Parent": "", "Published": "1", "Visibility in catalog": "visible", "Short description": p["shortDesc"],
                })
                for v in p["variations"]:
                    writer.writerow({
                        "Type": "variation", "SKU": v["sku"], "Name": f"{p['name']} - {v['label']}", "Categories": "",
                        "Attribute 1 name": "Dimenzija", "Attribute 1 value(s)": v["label"], "Attribute 1 visible": "1", "Attribute 1 global": "1", "Attribute 1 variation": "1",
                        "Parent": parent_sku, "Published": "1", "Visibility in catalog": "visible", "Short description": "",
                    })

    all_skus = [v["sku"] for p in products for v in p["variations"]]
    assert len(all_skus) == len(set(all_skus)), "Duplicate variation SKU found!"
    assert not any(re.search(r"Z-?\d+/\d+|SVEGA|ZBIR", p["name"], re.I) for p in products), "Garbage row leaked!"
    assert not any("mmmm" in p["name"].lower() for p in products), "mmmm bug leaked!"
    assert not any(p["dinDraw"] and p["dinDraw"] not in VERIFIED_DIN_DRAW for p in products), "Unverified DIN draw!"

    with open(REPORT_OUT, "w", encoding="utf-8") as rf:
        rf.write("# TR. Šaraf — Izveštaj čišćenja i kontrole kvaliteta kataloga\n\n")
        rf.write(f"- **Izvorni Excel redovi (očišćeni od zaglavlja i zbirova):** {len(raw_rows)}\n")
        rf.write(f"- **Spojeni globalni duplikati:** {len(merged_dups)}\n")
        rf.write(f"- **Ukupno grupisanih proizvoda (roditelji + pojedinačni):** {len(products)}\n")
        rf.write(f"- **Ukupno jedinstvenih šifri / varijacija (SKU):** {len(all_skus)}\n\n")
        rf.write("## Raspodela po kategorijama\n\n| Kategorija | Proizvoda | Varijacija (SKU) |\n| :--- | ---: | ---: |\n")
        for c in cat_stats:
            rf.write(f"| {c['name']} | {c['productCount']} | {c['skuCount']} |\n")
        rf.write("\n## Primeri spojenih duplikata\n\n")
        for keep_sku, drop_sku, drop_name, keep_name in merged_dups[:25]:
            rf.write(f"- `{drop_sku}` (*{drop_name}*) → spojeno u `{keep_sku}` (*{keep_name}*)\n")

    print(f"DONE: {len(raw_rows)} raw -> {len(merged_dups)} dups merged -> {len(products)} products ({len(all_skus)} SKUs)")
    for c in cat_stats:
        print(f"  {c['name']:32s} | {c['productCount']:4d} prods | {c['skuCount']:4d} SKUs")
        for sc in c["subcategories"]:
            print(f"      - {sc['name']:30s} | {sc['productCount']:3d} prods | {sc['skuCount']:4d} SKUs | img={sc['imgKey']}")
    print(f"catalog.json size: {os.path.getsize(JSON_OUT)/1024:.1f} KB")


if __name__ == "__main__":
    main()
