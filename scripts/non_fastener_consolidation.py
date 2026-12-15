#!/usr/bin/env python3
"""
Consolidates fragmented non-fastener products (Alat, Ankeri, Okov, Potrošni materijal, Sajle)
into clean parent/variation product families while preserving ALL Excel SAR- SKUs
and remapping user-supplied overrides onto surviving consolidated product IDs.
"""
import re
import unicodedata


def fold(text: str) -> str:
    t = unicodedata.normalize("NFKD", str(text or ""))
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = t.replace("đ", "dj").replace("Đ", "Dj")
    return t


def slugify_simple(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", fold(text).lower()).strip("-")
    return s or "artikal"


# Typos & abbreviations cleanup before any display/variation label creation
ABBREV_REPLACEMENTS = [
    (r"\bmet\.?(?=\s|$)", "metal"),
    (r"\bdij\.?(?=\s|$)", "dijamantska"),
    (r"\bburg\.?(?=\s|$)", "burgija"),
    (r"\bklij\.?(?=\s|$)", "kliješta"),
    (r"\btest\.?(?=\s|$)", "testera"),
    (r"\bkompl\.?(?=\s|$)", "komplet"),
    (r"\bvl\.?\s*vazd\.?(?=\s|$)", "vlagu i vazduh"),
    (r"\bpist\.?(?=\s|$)", "pištolj"),
    (r"\bfar\.?(?=\s|$)", "farbanje"),
    (r"\baut\.?(?=\s|$)", "automatska"),
    (r"\bttransportni\b", "transportni"),
    (r"\bantislim\b", "anti-slip"),
    (r"\bzeger\b", "seger"),
    (r"\bskare\b", "makaze"),
    (r"\bsarafciger\b", "odvijač"),
    (r"\bsubler\b", "šubler"),
    (r"\bskalpel\b", "skalpel"),
    (r"\bvaservaga\b", "libela (vaservaga)"),
    (r"\bborfer\b", "brifer"),
    (r"\bsaraf\b", "vijak"),
]


def expand_non_fastener_text(text: str) -> str:
    t = str(text or "").strip()
    if not t:
        return t
    # Expand common jammed tokens before regex word-boundaries
    t = re.sub(r"(?i)ttransportni", "transportni", t)
    t = re.sub(r"(?i)\bmet\.\s*vrata", "metalna vrata", t)
    t = re.sub(r"(?i)\bmet\.\s*kompl\.?", "metal komplet", t)
    t = re.sub(r"(?i)\bvl\.vazd\.?", "vlagu i vazduh ", t)
    t = re.sub(r"(?i)\bpist\.LAK\.MAT", "pištolj za lakiranje (mat)", t)
    t = re.sub(r"(?i)\bpist\.LAK\.NAV", "pištolj za lakiranje (navoj)", t)
    t = re.sub(r"(?i)\bmoler\.akril", "molerski akril", t)
    t = re.sub(r"(?i)\bsrednj\.cvrs", "srednje čvrstoće", t)
    t = re.sub(r"(?i)\bunijerz\.?", "univerzalne ", t)
    t = re.sub(r"(?i)\bskid\.?\s*izolac\w*", "skidanje izolacije", t)
    t = re.sub(r"(?i)\bskid\.?\s*lezaja?", "skidanje ležajeva", t)
    t = re.sub(r"(?i)\bskid\.?\s*brisaca?", "skidanje brisača", t)
    t = re.sub(r"(?i)\bpopnitn\.?", "pop-nitne ", t)
    t = re.sub(r"(?i)\bpopklij\.?", "pop-kliješta ", t)
    t = re.sub(r"(?i)\bpneumats\b", "pneumatska", t)
    t = re.sub(r"(?i)\bkomb\.?", "kombinovana ", t)
    t = re.sub(r"(?i)\bcelicna4reda\b", "čelična 4 reda", t)
    t = re.sub(r"(?i)\bobic\b", "obična", t)
    t = re.sub(r"(?i)\bpremiju?\b", "premium", t)
    t = re.sub(r"(?i)\bduga\b", "duga", t)
    t = re.sub(r"(?i)\baluminij\.?(?=\s|$|\d)", "Aluminijum", t)
    t = re.sub(r"(\d)\.(\d)", r"\1,\2", t)
    for pat, repl in ABBREV_REPLACEMENTS:
        t = re.sub(pat, repl, t, flags=re.IGNORECASE)
    # Insert missing spaces between letters and numbers (except standards/model tokens like PH2, TX20, SDS, E27R, H1, A2, A4)
    t = re.sub(r"([a-zčćšžđ]{3,})(\d)", r"\1 \2", t, flags=re.IGNORECASE)
    t = re.sub(r"(\d)[xX](\d)", r"\1x\2", t)
    t = re.sub(r"\.\s*(\d+[x,]\d+)", r" \1", t)
    t = re.sub(r"\s{2,}", " ", t).strip(" .,;-")
    return t


def _var_label(raw_name: str, parsed_dim: str, prefix: str = "") -> str:
    clean_raw = expand_non_fastener_text(raw_name)
    d = str(parsed_dim or "").strip()
    if prefix:
        if d and d.lower() not in ("standard", "komad", "standardno", prefix.lower()):
            return f"{prefix} ({d})"
        return prefix
    if d and d.lower() not in ("standard", "komad", "standardno"):
        has_dim_already = bool(
            re.search(r"(\d+[x×,]\d+|\d+\s*mm\b|\bfi\s*\d+|ø\s*\d+|\d{1,4}\s*x\s*\d{1,4})", clean_raw, re.IGNORECASE)
        )
        d_digits = re.findall(r"\d+", d)
        digits_present = bool(d_digits) and all(dig in clean_raw for dig in d_digits)
        if not has_dim_already and not digits_present and d.lower() not in clean_raw.lower():
            return f"{clean_raw} — {d}"
    return clean_raw


def consolidate_non_fastener(cat_id: str, subcat: str, old_base_name: str, parsed_dim: str, raw_name: str):
    """
    Returns (canonical_parent_title, canonical_subcat, variation_label)
    for any non-fastener SKU.
    """
    bn = fold(old_base_name or raw_name).lower().strip()
    rn = fold(raw_name or old_base_name).lower().strip()
    old_slug = slugify_simple(old_base_name or raw_name)
    clean_base = expand_non_fastener_text(old_base_name or raw_name)
    text = f"{bn} {rn}"

    extra_exact = {
        "drzac vodjice": "Držač vođice i nastavka",
        "set za ostrenje": "Set za oštrenje alata",
        "caure za strug komplet": "Čaure za strug (komplet)",
        "granicnik za borer 6,8": "Graničnik dubine za burgiju (borer)",
        "stalak za busilicu": "Stalak za bušilicu",
        "udarni kljuc vilasti": "Udarni vilasti ključ",
        "poluga 1/2 zglob": "Zglobna poluga 1/2\"",
        "l ugao": "L-ugaonik za drvo i konstrukcije",
        "brava za vrata isea": "Brava za vrata ISEA",
        "elzet kodirani": "Cilindar brava Elzet kodirani",
        "prihvatnik": "Prihvatnik za bravu",
        "lemilica drv.drska 6el": "Lemilica električna sa drvenom drškom (6 el.)",
        "naocare naglavne za varenje": "Naočare naglavne za zavarivanje",
        "reduktor gasa co2/argon": "Reduktor pritiska gasa CO2/Argon",
    }
    if bn in extra_exact:
        return extra_exact[bn], subcat, _var_label(raw_name, parsed_dim)

    # ------------------------------------------------------------------
    # 1. ANKERI, TIPLE I POP NITNE
    # ------------------------------------------------------------------
    if cat_id == "ankeri-tiple-nitne":
        if subcat == "Ankeri za beton" or "anker" in bn or "malter" in bn or "dvokomponenta" in bn or "mungo mit" in bn or "fis p300" in bn:
            if "kosulj" in bn:
                m = re.search(r"([co]?\s*\d+x\d+(?:x\d+)?)", rn, re.I)
                v = m.group(1).upper().replace(" ", "") if m else _var_label(raw_name, parsed_dim)
                return "Anker sa košuljom", "Ankeri za beton", v
            if any(x in text for x in ("dvokomponenta", "p300t", "inekcioni", "mungo mit")):
                return "Hemijski anker — injekcioni malter za beton", "Ankeri za beton", _var_label(raw_name, parsed_dim)
            if "ukucavajuci" in bn:
                return "Ukucavajući anker za beton", "Ankeri za beton", _var_label(raw_name, parsed_dim)
            if "gips" in bn:
                return "Anker vijak za gips", "Ankeri za beton", _var_label(raw_name, parsed_dim)
            if "kuka" in bn:
                return "Anker vijak sa kukom", "Ankeri za beton", _var_label(raw_name, parsed_dim)
            if "inox" in text or "a4" in text:
                return "Anker vijak INOX (A4)", "Ankeri za beton", _var_label(raw_name, parsed_dim)
            return "Anker vijak za beton (pocinkovani)", "Ankeri za beton", _var_label(raw_name, parsed_dim)

        if subcat == "Pop nitne i zakovice" or "nitn" in bn or "zakovica" in bn:
            if "navoj" in bn:
                return "Nitna sa navojem (pop-matica)", "Pop nitne i zakovice", _var_label(raw_name, parsed_dim)
            if "bakar" in bn:
                return "Pop nitna bakar", "Pop nitne i zakovice", _var_label(raw_name, parsed_dim)
            if "a2" in bn or "inox" in bn:
                return "Pop nitna INOX (A2)", "Pop nitne i zakovice", _var_label(raw_name, parsed_dim)
            if "sirok" in bn:
                return "Pop nitna sa širokom glavom", "Pop nitne i zakovice", _var_label(raw_name, parsed_dim)
            if "celic" in bn or "zakovica" in bn:
                return "Čelična zakovica i pop nitna", "Pop nitne i zakovice", _var_label(raw_name, parsed_dim)
            return "Pop nitna (Aluminijum / Al-Čelik)", "Pop nitne i zakovice", _var_label(raw_name, parsed_dim)

        # Tiplovi
        if "wc" in bn:
            return "Pričvrsni set za WC šolju", "Najlonski i udarni tiplovi", _var_label(raw_name, parsed_dim)
        if "lavabo" in bn:
            return "Pričvrsni set za lavabo", "Najlonski i udarni tiplovi", _var_label(raw_name, parsed_dim)
        if "bx fix" in bn:
            return "BX-Fix pričvrsni set", "Najlonski i udarni tiplovi", _var_label(raw_name, parsed_dim)
        if "celicni" in bn:
            return "Čelični tipl za beton", "Najlonski i udarni tiplovi", _var_label(raw_name, parsed_dim)
        if any(x in bn for x in ("gips", "regips", "rigips", "puz", "isodril")):
            if "metal" in bn or "puz" in bn:
                return "Tipl za gips-karton — metalni puž", "Najlonski i udarni tiplovi", _var_label(raw_name, parsed_dim)
            return "Tipl za gips-karton i izolaciju (PVC / Isodril)", "Najlonski i udarni tiplovi", _var_label(raw_name, parsed_dim)
        if any(x in bn for x in ("kuka sa tiplom", "vijak l sa tiplom")):
            return "Vijak kuka sa tiplom (L / O)", "Najlonski i udarni tiplovi", _var_label(raw_name, parsed_dim)
        if "ukucavajuci" in bn or bn == "vijak sa tiplom":
            return "Ukucavajući tipl sa vijkom", "Najlonski i udarni tiplovi", _var_label(raw_name, parsed_dim)
        if "fischer" in bn:
            return "Fischer najlonski tipl (SX / Plus)", "Najlonski i udarni tiplovi", _var_label(raw_name, parsed_dim)
        return "Univerzalni PVC / najlonski tipl", "Najlonski i udarni tiplovi", _var_label(raw_name, parsed_dim)

    # ------------------------------------------------------------------
    # 2. SAJLE, LANCI I TERETNI PRIBOR
    # ------------------------------------------------------------------
    if cat_id == "sajle-lanci":
        if "karabin" in bn:
            return "Karabinjer", "Španeri i karabinjeri", _var_label(raw_name, parsed_dim)
        if "spaner" in bn:
            if "traka" in bn:
                return "Španer traka za teret (5m)", "Španeri i karabinjeri", _var_label(raw_name, parsed_dim)
            return "Španer (zatezač) za sajlu i žicu DIN 1480", "Španeri i karabinjeri", _var_label(raw_name, parsed_dim)
        if "zabica" in bn:
            return "Žabica za sajlu (pocinkovana / INOX A2)", "Žabice, škopci i kuke", _var_label(raw_name, parsed_dim)
        if "stezaljka" in bn:
            return "Stezaljka za sajlu (A43 / A44)", "Žabice, škopci i kuke", _var_label(raw_name, parsed_dim)
        if any(x in bn for x in ("luster", "ljulj")):
            return "Kuka za luster i ljuljašku (C / O)", "Žabice, škopci i kuke", _var_label(raw_name, parsed_dim)
        if any(x in bn for x in ("kuka sa navojem", "kuka oko navoj", "kuka l", "l-kuka")):
            return "Vijak kuka sa navojem (L / O)", "Žabice, škopci i kuke", _var_label(raw_name, parsed_dim)
        if "okasta matica" in bn:
            return "Okasta matica DIN 582", "Žabice, škopci i kuke", _var_label(raw_name, parsed_dim)
        if "okasti vijak" in bn:
            return "Okasti vijak DIN 580", "Žabice, škopci i kuke", _var_label(raw_name, parsed_dim)
        if "skopac" in bn:
            return "Škopac za lanac i sajlu", "Žabice, škopci i kuke", _var_label(raw_name, parsed_dim)
        if "uzengija" in bn:
            return "Uzengija (U-obujmica)", "Žabice, škopci i kuke", _var_label(raw_name, parsed_dim)
        if "cekrk" in bn:
            return "Ručni čekrk za podizanje tereta", "Sajle i lanci", _var_label(raw_name, parsed_dim)
        if "uze" in bn:
            return "Uže za podizanje tereta", "Sajle i lanci", _var_label(raw_name, parsed_dim)
        if "sajla" in bn:
            return "Čelična sajla INOX", "Sajle i lanci", _var_label(raw_name, parsed_dim)
        return clean_base, subcat, _var_label(raw_name, parsed_dim)

    # ------------------------------------------------------------------
    # 3. OKOV I GALANTERIJA
    # ------------------------------------------------------------------
    if cat_id == "okov-galanterija":
        # Točkovi i točkići
        if subcat == "Točkovi i točkići":
            if "kosac" in bn:
                return "Točak za kosačicu", "Točkovi i točkići", _var_label(raw_name, parsed_dim)
            if "kolica" in bn:
                return "Točak za građevinska kolica", "Točkovi i točkići", _var_label(raw_name, parsed_dim)
            if "dupli" in bn:
                return "Dupli transportni točak", "Točkovi i točkići", _var_label(raw_name, parsed_dim)
            if "plasticni tocak" in bn:
                return "Plastični točkić za namještaj", "Točkovi i točkići", _var_label(raw_name, parsed_dim)
            if "kotur 314008" in bn:
                return "Kotur točkić 314008-2", "Točkovi i točkići", _var_label(raw_name, parsed_dim)
            if "314006" in bn:
                return "Točak 314006/1 Ø50", "Točkovi i točkići", _var_label(raw_name, parsed_dim)
            if "montazni tocak" == bn:
                return "Montažni točak", "Točkovi i točkići", _var_label(raw_name, parsed_dim)
            if "sa nosacem" in bn or "za kapiju fi60" in bn or "za kapiju mali" in bn:
                return "Točak za kliznu kapiju sa nosačem", "Točkovi i točkići", _var_label(raw_name, parsed_dim)
            if "60 y" in bn or "60y" in bn or "70 y" in bn:
                return "Točak za kliznu kapiju (Y žlijeb)", "Točkovi i točkići", _var_label(raw_name, parsed_dim)
            if "60 u" in bn or "70 u" in bn or "klizni met" in bn:
                return "Točak za kliznu kapiju (U žlijeb)", "Točkovi i točkići", _var_label(raw_name, parsed_dim)
            if any(x in bn for x in ("tocak fix", "2,5f", "3f", "4f", "5f")):
                return "Transportni točak fiksni", "Točkovi i točkići", _var_label(raw_name, parsed_dim)
            if any(x in bn for x in ("tocak koc", "2,5k", "3k", "4k", "5k", "160 k", "ttransportni")):
                return "Transportni točak sa kočnicom", "Točkovi i točkići", _var_label(raw_name, parsed_dim)
            if any(x in bn for x in ("tocak okretni", "tocak o", "2,5o", "3o", "4o", "5o", "tocak transportni")):
                return "Transportni točak okretni", "Točkovi i točkići", _var_label(raw_name, parsed_dim)
            return clean_base, subcat, _var_label(raw_name, parsed_dim)

        # Brave, cilindri i katanci
        if subcat == "Brave, cilindri i katanci":
            if "brava za met" in bn:
                return "Brava za metalna vrata", "Brave, cilindri i katanci", _var_label(raw_name, parsed_dim)
            if bn in ("cilindar", "cilindar 25-10", "cilindar 30-10"):
                return "Cilindar za bravu (standardni)", "Brave, cilindri i katanci", _var_label(raw_name, parsed_dim)
            if bn.startswith("ulozak za bravu"):
                return "Uložak za bravu (Alu / Elzet / standard)", "Brave, cilindri i katanci", _var_label(raw_name, parsed_dim)
            if bn.startswith("katanac"):
                return "Katanac sigurnosni", "Brave, cilindri i katanci", _var_label(raw_name, parsed_dim)
            if bn.startswith("rajber"):
                return "Rajber za vrata", "Brave, cilindri i katanci", _var_label(raw_name, parsed_dim)
            if bn.startswith("reza za vrata"):
                return "Reza (zasun) za vrata", "Brave, cilindri i katanci", _var_label(raw_name, parsed_dim)
            if "ceona ploca" in bn:
                return "Čeona ploča za bravu", "Brave, cilindri i katanci", _var_label(raw_name, parsed_dim)
            if "zastitnik cilindra" in bn:
                return "Zaštitnik cilindra", "Brave, cilindri i katanci", _var_label(raw_name, parsed_dim)
            if "rucke za bravu obicne" in bn:
                return "Ručke za bravu obične", "Brave, cilindri i katanci", _var_label(raw_name, parsed_dim)
            if "okrugle" in bn:
                return "Ručke za bravu okrugle (kugla)", "Brave, cilindri i katanci", _var_label(raw_name, parsed_dim)
            return clean_base, subcat, _var_label(raw_name, parsed_dim)

        # Šarke, baglame i klizači
        if subcat == "Šarke, baglame i klizači":
            if "spojka za tandem" in bn:
                return "Spojka za tandem klizač (lijeva / desna)", "Šarke, baglame i klizači", _var_label(raw_name, parsed_dim)
            if "klizac tandem" in bn:
                return "Tandem klizač za ladicu (duboko izvlačenje)", "Šarke, baglame i klizači", _var_label(raw_name, parsed_dim)
            if "vodilica set 2/1" in bn or "vodjica set 2/1" in bn:
                return "Gornja vodilica za kliznu kapiju (set 2/1)", "Šarke, baglame i klizači", _var_label(raw_name, parsed_dim)
            if any(x in bn for x in ("vodilica za klizna vrata", "vodilica za kliznu kapiju", "vodjice za kapiju")):
                return "Vodilica sa točkićima za klizna vrata i kapiju", "Šarke, baglame i klizači", _var_label(raw_name, parsed_dim)
            if "3477" in bn or "3479" in bn or "viseca vodjica" in bn:
                return "Kotur vodilica za viseću kapiju", "Šarke, baglame i klizači", _var_label(raw_name, parsed_dim)
            if bn in ("sarka", "sarka y", "sarka za drvo d"):
                return "Šarka za drvo i vrata (univerzalna)", "Šarke, baglame i klizači", _var_label(raw_name, parsed_dim)
            if "baglama sa plocicom" in bn:
                return "Šarka (baglama) za namještaj sa pločicom", "Šarke, baglame i klizači", _var_label(raw_name, parsed_dim)
            return clean_base, subcat, _var_label(raw_name, parsed_dim)

        # Vezni limovi, uglovi i čepovi
        if subcat == "Vezni limovi, uglovi i čepovi":
            if bn in ("pvc cep za cijev", "pvc cep za cijev /4", "cep"):
                return "PVC čep za cijevi", "Vezni limovi, uglovi i čepovi", _var_label(raw_name, parsed_dim)
            if "plasticna nogica" in bn:
                return "Plastična nogica za namještaj", "Vezni limovi, uglovi i čepovi", _var_label(raw_name, parsed_dim)
            if "nosac panela" in bn:
                return "Nosač panela za ograde", "Vezni limovi, uglovi i čepovi", _var_label(raw_name, parsed_dim)
            if "rucka za drvenu kutiju" in bn:
                return "Ručka za drvenu kutiju", "Vezni limovi, uglovi i čepovi", _var_label(raw_name, parsed_dim)
            if "cep elipsa" in bn:
                return "PVC čep elipsa za cijevi", "Vezni limovi, uglovi i čepovi", _var_label(raw_name, parsed_dim)
            return clean_base, subcat, _var_label(raw_name, parsed_dim)

    # ------------------------------------------------------------------
    # 4. POTROŠNI MATERIJAL I OPREMA
    # ------------------------------------------------------------------
    if cat_id == "potrosni-materijal":
        if subcat == "Zaštitna HTZ oprema":
            if "naocare" in bn:
                return "Zaštitne radne naočare Eco Light PRO", "Zaštitna HTZ oprema", _var_label(raw_name, parsed_dim)
            if "mehanicars" in bn:
                return "Mehaničarske zaštitne rukavice (standard / LED)", "Zaštitna HTZ oprema", _var_label(raw_name, parsed_dim)
            if "anti-cut" in bn:
                return "Protivprorezne radne rukavice (Anti-Cut)", "Zaštitna HTZ oprema", _var_label(raw_name, parsed_dim)
            if "pekarska" in bn:
                return "Pekarske termo zaštitne rukavice", "Zaštitna HTZ oprema", _var_label(raw_name, parsed_dim)
            if "koza-platno" in bn:
                return "Radne rukavice koža–platno (građevinske)", "Zaštitna HTZ oprema", _var_label(raw_name, parsed_dim)
            if any(x in bn for x in ("kozna", "leder", "western", "velur")):
                return "Kožne radne i montažne rukavice", "Zaštitna HTZ oprema", _var_label(raw_name, parsed_dim)
            if any(x in bn for x in ("gumena", "pvc", "latex", "haushalt", "guma-platno")):
                return "Gumene i PVC zaštitne rukavice", "Zaštitna HTZ oprema", _var_label(raw_name, parsed_dim)
            return "Radne rukavice pletene (PU / Anti-Slip)", "Zaštitna HTZ oprema", _var_label(raw_name, parsed_dim)

        if subcat == "Baterije i osvetljenje":
            if any(x in bn for x in ("ceona", "glavu", "naglav")):
                return "Naglavna (čeona) LED lampa", "Baterije i osvetljenje", _var_label(raw_name, parsed_dim)
            if any(x in bn for x in ("mehanicarska", "lu9 slim")):
                return "Mehaničarska LED inspekcijska lampa", "Baterije i osvetljenje", _var_label(raw_name, parsed_dim)
            if "usb" in bn:
                return "USB punjač sa kablom za lampe", "Baterije i osvetljenje", _var_label(raw_name, parsed_dim)
            if "dzep" in bn or "laser" in bn:
                return "Džepna LED baterijska lampa sa laserom", "Baterije i osvetljenje", _var_label(raw_name, parsed_dim)
            if "reflektor" in bn:
                return "LED radni reflektor", "Baterije i osvetljenje", _var_label(raw_name, parsed_dim)
            return "Ručna LED radna lampa (7+1 / Delux)", "Baterije i osvetljenje", _var_label(raw_name, parsed_dim)

        if subcat == "Trake, vezice i šelne":
            if "vezic" in bn:
                return "Plastične vezice za kablove (bijele / crne)", "Trake, vezice i šelne", _var_label(raw_name, parsed_dim)
            if "selna" in bn:
                return "Šelna za crijevo (pocinkovana / INOX A2)", "Trake, vezice i šelne", _var_label(raw_name, parsed_dim)
            if "izolir" in bn:
                return "Izolir traka (PVC elektro)", "Trake, vezice i šelne", _var_label(raw_name, parsed_dim)
            if bn in ("krep traka", "papirna traka"):
                return "Krep (papirna) molerska traka", "Trake, vezice i šelne", _var_label(raw_name, parsed_dim)
            return clean_base, subcat, _var_label(raw_name, parsed_dim)

        if subcat == "Farbanje i pneumatika":
            if "filter za vl" in bn:
                return "Filter regulator za vlagu i vazduh", "Farbanje i pneumatika", _var_label(raw_name, parsed_dim)
            if "plasticna casa" in bn:
                return "Plastična čaša za pištolj za lakiranje", "Farbanje i pneumatika", _var_label(raw_name, parsed_dim)
            if any(x in bn for x in ("lak", "far.", "tvardy 1,3")):
                return "Pištolj za lakiranje i farbanje (HVLP)", "Farbanje i pneumatika", _var_label(raw_name, parsed_dim)
            if any(x in bn for x in ("mlaznica", "pistolj pneumatski")):
                return "Pištolj za izduvavanje vazduha", "Farbanje i pneumatika", _var_label(raw_name, parsed_dim)
            if any(x in bn for x in ("gume", "pumpanje", "manometar")):
                return "Pištolj za pumpanje guma sa manometrom", "Farbanje i pneumatika", _var_label(raw_name, parsed_dim)
            if "crijevo" in bn and "prik" not in bn:
                return "Pneumatsko crijevo za vazduh (PU)", "Farbanje i pneumatika", _var_label(raw_name, parsed_dim)
            if "spojnica" in bn or "kuplung" in bn:
                return "Pneumatska brza spojnica (kuplung)", "Farbanje i pneumatika", _var_label(raw_name, parsed_dim)
            if any(x in bn for x in ("priklj", "prik.", "zrak nipl")):
                return "Pneumatski priključak i nipl za vazduh", "Farbanje i pneumatika", _var_label(raw_name, parsed_dim)
            if "sklopka" in bn:
                return "Sklopka (presostat) sa regulatorom za kompresor", "Farbanje i pneumatika", _var_label(raw_name, parsed_dim)
            if "komplet" in bn:
                return "Komplet za popravku dizni pištolja", "Farbanje i pneumatika", _var_label(raw_name, parsed_dim)
            if "popklij" in bn:
                return "Pneumatska pop-kliješta za nitne", "Farbanje i pneumatika", _var_label(raw_name, parsed_dim)
            return clean_base, subcat, _var_label(raw_name, parsed_dim)

        if subcat == "Zavarivanje i lemljenje":
            if any(x in bn for x in ("aut.", "autom.", "senzor", "fotocelijom")):
                return "Automatska maska za zavarivanje (fotoćelija)", "Zavarivanje i lemljenje", _var_label(raw_name, parsed_dim)
            if "maska" in bn or "filter zatam" in bn or "staklo za varenje" in bn:
                if "filter" in bn or "staklo" in bn:
                    return "Zaštitno staklo i filter za masku za zavarivanje", "Zavarivanje i lemljenje", _var_label(raw_name, parsed_dim)
                return "Obična / naglavna maska za zavarivanje", "Zavarivanje i lemljenje", _var_label(raw_name, parsed_dim)
            if "gusana" in bn:
                return "Gusana elektroda za zavarivanje", "Zavarivanje i lemljenje", _var_label(raw_name, parsed_dim)
            if "inox" in bn or "prohrom" in bn:
                return "Prohromska (INOX) elektroda za zavarivanje", "Zavarivanje i lemljenje", _var_label(raw_name, parsed_dim)
            if "elektroda" in bn:
                return "Elektroda za zavarivanje (E27R / Jadran)", "Zavarivanje i lemljenje", _var_label(raw_name, parsed_dim)
            if "zica" in bn or "co2" in bn and "reduktor" not in bn:
                return "Žica za zavarivanje CO2 (0,6 / 0,8mm)", "Zavarivanje i lemljenje", _var_label(raw_name, parsed_dim)
            if "mase" in bn or "masu" in bn:
                return "Kliješta za masu (zavarivanje)", "Zavarivanje i lemljenje", _var_label(raw_name, parsed_dim)
            if "15ak" in bn or "24kd" in bn:
                return "Gorionik za CO2 zavarivanje (15AK / 24KD)", "Zavarivanje i lemljenje", _var_label(raw_name, parsed_dim)
            if "klijesta za varenje" in bn or "drzac elektrode" in bn:
                return "Kliješta (držač elektrode) za zavarivanje", "Zavarivanje i lemljenje", _var_label(raw_name, parsed_dim)
            return clean_base, subcat, _var_label(raw_name, parsed_dim)

        if subcat == "Lepkovi, silikoni i hemija":
            # Keep every distinct spray/chemical/glue type separate!
            if bn in ("pistolj za pjenu", "pistolj za pjenu geko", "pistolj za pjenu cv"):
                return "Pištolj za pur pjenu", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if bn in ("pistolj za silikon", "pistolj za silikon 1389", "bison pistolj hobby"):
                return "Pištolj za silikon", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if bn in ("pistolj za lepak", "pistolj za plastiku"):
                return "Pištolj za toplo lijepljenje (plastiku)", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "patrona" in bn:
                return "Patrone za pištolj za toplo lijepljenje", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "cistac" in bn and ("pu" in bn or "pjen" in bn):
                return "PU čistač za pištolj i pur pjenu", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "stiropor" in bn:
                return "Pur pjena / ljepilo za stiropor", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if any(x in bn for x in ("pur pjena", "tekapur", "pjena pistolj", "pjena sprej", "pjena zimska")):
                return "Pur pjena (pištoljska / ručna / zimska)", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "kamin" in bn or "1200" in bn or "1250" in bn:
                return "Vatrootporni kit za kamine i peći (1200–1250°C)", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "300c" in bn:
                return "Visokotemperaturni silikon 300°C (Bison)", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "moler" in bn or "akril" in bn:
                return "Akrilni molerski silikon", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "silikon pu" in bn or "bijeli pu" in bn:
                return "Poliuretanska (PU) zaptivna masa / silikon", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "sanitar" in bn or "neutral" in bn:
                return "Sanitarni i neutralni silikon", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "silikon" in bn and "sprej" not in bn:
                return "Univerzalni acetatni silikon (Tekasil / UKDM)", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "kocnice" in bn:
                return "Sprej čistač kočnica", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "sprej odvijac" in bn:
                return "Sprej odvijač (Ice / penetrant)", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "s-6+" in bn:
                return "Univerzalni sprej S-6+ (mazivo i zaštita)", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "bus i rezanje" in bn:
                return "Sprej za bušenje i rezanje metala", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "cis.inoxa" in bn:
                return "Sprej za čišćenje i zaštitu inoxa", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "navoj" in bn and "lepak" in bn or "vijke cvrsto" in bn or "srednj.cvrs" in bn:
                return "Lepak za osiguranje navoja (plavi / zeleni / čvrsti)", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if any(x in bn for x in ("epoxy", "fusion 2k", "metal tecni", "dvokomp")):
                return "Dvokomponentni epoksidni lepak / tečni metal", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "drvo" in bn or "drvofix" in bn:
                return "Bison lepak za drvo (Drvofix)", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "diht.nar" in bn:
                return "Silikon / lepak za dihtunge narandžasti", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "diht masa" in bn:
                return "Diht masa za motor crna", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "tekasil 300" in bn:
                return "Univerzalni acetatni silikon (Tekasil / UKDM)", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "grafitna" in bn:
                return "Grafitna tovatna mast", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "sofersajbn" in bn:
                return "Lepak za šoferšajbnu", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "lepak super" in bn:
                return "Super lepak", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "hidraul" in bn:
                return "Lepak za hidrauliku i navoje", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "pasta za ruke" in bn:
                return "Pasta za pranje ruku", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            if "montagekit" in bn:
                return "Montažni lepak Bison Montagekit", "Lepkovi, silikoni i hemija", _var_label(raw_name, parsed_dim)
            return clean_base, subcat, _var_label(raw_name, parsed_dim)

    if cat_id == "potrosni-materijal" and subcat == "Ostala oprema i domaćinstvo":
        house_map = {
            "mrezica": "Zaštitna mrežica",
            "ringla zuta": "Ringla električna (žuta)",
            "zubcanik za mjesalicu": "Zupčanik za građevinsku mješalicu",
            "nipl h1 mazalica": "Nipl mazalica H1",
        }
        if bn in house_map:
            return house_map[bn], subcat, _var_label(raw_name, parsed_dim)
        return clean_base, subcat, _var_label(raw_name, parsed_dim)

    # ------------------------------------------------------------------
    # 5. ALAT I OPREMA
    # ------------------------------------------------------------------
    if cat_id == "alat-oprema":
        # A. Burgije, boreri i krune
        if subcat == "Burgije, boreri i krune":
            if "futer" in bn or "glava" in bn or "borfuter" in bn:
                if "kljuc za futer" in bn:
                    return "Ključ za futer bušilice", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
                if "samostez" in bn or "samo1" in bn:
                    return "Samostežuća glava (futer) za bušilicu", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
                return "Glava (futer) za bušilicu na ključ", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
            if "vidija za ostrenje" in bn:
                return "Vidija noževi za oštrenje i obradu", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
            if "cepara" in bn:
                return "Čepara za drvo", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
            if "glodalo" in bn or "frezer" in bn:
                return "Glodalo (frezer) za drvo i utore", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
            if "senker" in bn or "upustac" in bn:
                return "Upuštač (senker) za metal i drvo", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
            if "sestar za keramiku" in bn:
                return "Šestar za kružno sječenje keramike", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
            if "keramik" in bn and ("krun" in bn or "kroner" in bn):
                return "Dijamantska kruna za keramiku i porculan", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
            if "dijam" in bn and "krun" in bn:
                return "Dijamantska kruna za keramiku i porculan", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
            if "kroner za sarke" in bn or "burgija sarka" in bn:
                return "Forstner burgija (kroner) za šarke", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
            if ("krun" in bn or "kroner" in bn or "freza za beton" in bn or "centralni borer" in bn or "nosac krune" in bn):
                if "bet" in bn or "sds" in bn or "freza" in bn:
                    return "Kroner (kruna) za beton SDS-Plus / SDS-Max", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
                return "Bimetalna krunska testera HSS (sa nosačem)", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
            if "konus" in bn or "stepen" in bn:
                return "Stepenasta (konusna) burgija za metal HSS", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
            if "leptir boreri" in bn:
                return "Pljosnati (leptir) borer za drvo", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
            if "konfirmat" in bn:
                return "Burgija za konfirmat vijke", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
            if "keramik" in bn:
                return "Burgija za keramiku i staklo", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
            if "spiralni" in bn or "svrdlo" in bn or "drvo" in bn:
                return "Burgija / spiralno svrdlo za drvo", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
            if "sds max" in bn:
                return "Burgija za beton SDS-Max", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
            if "sds plus" in bn or "quadro sdd" in bn:
                return "Burgija za beton SDS-Plus", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
            if "za beton obic" in bn:
                return "Burgija za beton sa cilindričnim prihvatom", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
            if "cob" in bn or "hss co" in bn or "hss-co" in bn or "dugi" in bn:
                return "Burgija za metal i inox kobalt (HSS-Co)", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
            if any(x in bn for x in ("burgija", "hss")):
                return "Burgija za metal HSS (pojedinačna i set)", "Burgije, boreri i krune", _var_label(raw_name, parsed_dim)
            return clean_base, subcat, _var_label(raw_name, parsed_dim)

        # B. Rezne i brusne ploče
        if subcat == "Rezne i brusne ploče":
            if "brusilica b+d" in bn or ("brusilica" in bn and "b+d" in rn):
                return "Ugaona brusilica Black+Decker (710W / 900W)", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if "biax" in bn or "bijaks" in bn:
                return "Rotaciono glodalo (biax) za metal", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if "stalak za brusilicu" in bn:
                return "Stalak za ugaonu brusilicu", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if "piksna za testeru" in bn:
                return "Redukcioni prsten (piksna) za kružnu testeru", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if "bonsek" in bn:
                return "List bonsek testere za metal", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if "ubod" in bn or "test za met" in bn or "lm040500" in bn:
                return "List za ubodnu testeru", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if "lisicarka" in bn or "list testere" in bn or "bimetal 20" in bn:
                return "List za sabljastu testeru (lisičarku)", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if any(x in bn for x in ("dijamantski brus", "dijamant brus")):
                return "Dijamantski lončasti brus za beton", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if ("keramik" in bn and any(x in bn for x in ("testera", "ploca", "dij"))) or "dij.rez" in bn or "dijamant test 2u1" in bn:
                if "keram" in bn:
                    return "Dijamantska rezna ploča za keramiku", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if "asf" in bn:
                return "Dijamantska rezna ploča za asfalt", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if any(x in bn for x in ("dijam", "dij.", "rezna dijamantska", "230 segment", "230 turbo", "115 pelm", "115 segm", "115 turb", "soma", "zhiwei", "ant tvardy", "matrix", "falon-tech", "testera dijam")) and "testera za al" not in bn:
                return "Dijamantska rezna ploča za beton i kamen", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if "aluminijum" in bn or "za al" in bn:
                if "rezna ploca" in bn:
                    return "Rezna ploča za aluminijum", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
                return "Kružna testera (cirkular) za aluminijum", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if "metal 54z" in bn or "metal 80z" in bn or "testera za metal" in bn:
                return "Kružna testera za metal", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if any(x in bn for x in ("kruzna pila", "freud", "vidija", "lu1", "lu2", "lu5", "lu6", "testera drvo", "testera za drvo", "tester za drvo", "vid.trimer")):
                return "Kružna testera (cirkular) za drvo", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if "rezna ploca za kamen" in bn:
                return "Rezna ploča za kamen", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if "rezna ploca za lanac" in bn:
                return "Brusna ploča za oštrenje lanca motorne pile", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if "rezna ploca" in bn:
                return "Rezna ploča za metal i inox (tanka)", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if "brusna ploca" in bn or "brusni disk" in bn:
                return "Brusna ploča za metal", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if "cicak" in bn and ("drzac" in bn or "adapter" in bn or "multidisk" in bn):
                return "Nosač za čičak brusni disk", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if "slag" in bn or "skoc disk" in bn:
                return "Lamelni (lepezasti) brusni disk (šmirgl)", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if "smirg" in bn or "disk za kamen" in bn:
                return "Okrugli brusni papir (šmirgl čičak)", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if "brusni kamen" in bn or "kamen za ostrenje" in bn or "ostrenje vidije" in bn:
                return "Brusni kamen za tocilo i oštrenje", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            if "filc" in bn or "polir" in bn or "scotch" in bn:
                return "Filc i nastavak za poliranje", "Rezne i brusne ploče", _var_label(raw_name, parsed_dim)
            return clean_base, subcat, _var_label(raw_name, parsed_dim)

        # C. Bitovi, ureznice i pribor
        if subcat == "Bitovi, ureznice i pribor":
            if "municija" in bn:
                return "Municija (klamerice) za heftalicu", "Bitovi, ureznice i pribor", _var_label(raw_name, parsed_dim)
            if "loncasta" in bn or "cetka za brusilicu" in bn or "zicana bocna" in bn:
                return "Žičana četka za brusilicu (lončasta / bočna)", "Bitovi, ureznice i pribor", _var_label(raw_name, parsed_dim)
            if "cetka" in bn:
                return "Ručna žičana četka (čelik / mesing)", "Bitovi, ureznice i pribor", _var_label(raw_name, parsed_dim)
            if "set bitova" in bn:
                return "Set bitova u kutiji", "Bitovi, ureznice i pribor", _var_label(raw_name, parsed_dim)
            if ("drzac" in bn and ("bit" in bn or "nastavka" in bn)) or ("mag" in bn and "nastavak" in bn) or "nastavak za zavrtanje" in bn:
                return "Magnetni držač bitova za bušilicu", "Bitovi, ureznice i pribor", _var_label(raw_name, parsed_dim)
            if "bit" in bn or "zhiwei ph2" in bn:
                return "Bit za zavrtanje (PH2 / TX)", "Bitovi, ureznice i pribor", _var_label(raw_name, parsed_dim)
            if "nareznic" in bn and "drzac" not in bn:
                return "Set ručnih nareznica za navoj", "Bitovi, ureznice i pribor", _var_label(raw_name, parsed_dim)
            if "drzac za nareznicu" in bn or "drzac za ureznicu" in bn:
                return "Držač (okretač) za nareznicu i ureznicu", "Bitovi, ureznice i pribor", _var_label(raw_name, parsed_dim)
            if "ureznica" in bn:
                return "Ureznica za unutrašnji navoj", "Bitovi, ureznice i pribor", _var_label(raw_name, parsed_dim)
            if "popravak nav" in bn or "zalomke" in bn or "odvrtanje vijaka" in bn:
                return "Set za popravku navoja i vađenje zalomaka", "Bitovi, ureznice i pribor", _var_label(raw_name, parsed_dim)
            if "kut.bus" in bn or "ugaoni adapter" in bn or "nastavak za busilicu" in bn:
                return "Ugaoni nastavak / adapter za bušilicu", "Bitovi, ureznice i pribor", _var_label(raw_name, parsed_dim)
            if "sds" in bn or "sdsmax" in bn:
                return "Adapter i produžetak SDS-Plus / SDS-Max", "Bitovi, ureznice i pribor", _var_label(raw_name, parsed_dim)
            if "trn" in bn:
                return "Konusni trn za futer bušilice (MK2 / MK3)", "Bitovi, ureznice i pribor", _var_label(raw_name, parsed_dim)
            return clean_base, subcat, _var_label(raw_name, parsed_dim)

        # D. Ključevi i gedore
        if subcat == "Ključevi i gedore":
            if "94el" in bn or "kompl.kljuceva 1/2" in bn or bn == "kompl.kljuceva":
                return "Komplet gedora i ključeva (set u koferu)", "Ključevi i gedore", _var_label(raw_name, parsed_dim)
            if "set kljuceva v-o" in bn or "set tvrdi kljucevi" in bn or "komb. kljucevi" in bn or "set kljuceva 8el" in bn:
                return "Komplet okasto-vilastih ključeva", "Ključevi i gedore", _var_label(raw_name, parsed_dim)
            if "torx" in bn or "toreks" in bn or "tx t9" in bn:
                return "Komplet Torx ključeva (T9–T50)", "Ključevi i gedore", _var_label(raw_name, parsed_dim)
            if "imbus" in bn and "nasadni" not in bn:
                return "Set imbus ključeva (1,5–10mm / T-ručka)", "Ključevi i gedore", _var_label(raw_name, parsed_dim)
            if "racna" in bn and "kljuc" not in bn:
                return "Račna (čegrtaljka) nasadni ključ (1/4\" / 1/2\")", "Ključevi i gedore", _var_label(raw_name, parsed_dim)
            if "kljuc racna" in bn or "kljuc o-v racna" in bn:
                return "Okasto-vilasti ključ sa račnom", "Ključevi i gedore", _var_label(raw_name, parsed_dim)
            if bn in ("o-v kljuc", "kljuc o-v"):
                return "Okasto-vilasti ključ", "Ključevi i gedore", _var_label(raw_name, parsed_dim)
            if "nasadni" in bn and ("zv" in bn or "imbus" in bn or "t30" in bn):
                return "Nasadni ključ (gedora) Torx / Imbus / Zvijezda 1/2\"", "Ključevi i gedore", _var_label(raw_name, parsed_dim)
            if "gedora duga" in bn or "tvardy 1/4 duga" in bn or "t30 duga" in bn:
                return "Dugi nasadni ključ (gedora 1/4\" i 1/2\")", "Ključevi i gedore", _var_label(raw_name, parsed_dim)
            if "gedora udarna" in bn or "gedora 1col" in bn or "6kt 3/4" in bn:
                return "Udarni nasadni ključ (gedora 3/4\" i 1\")", "Ključevi i gedore", _var_label(raw_name, parsed_dim)
            if "gedora" in bn:
                return "Kratki nasadni ključ (gedora 1/4\" i 1/2\")", "Ključevi i gedore", _var_label(raw_name, parsed_dim)
            if "t-kljuc" in bn or "t cvrs veza" in bn:
                return "T-ključ nasadni", "Ključevi i gedore", _var_label(raw_name, parsed_dim)
            return clean_base, subcat, _var_label(raw_name, parsed_dim)

        # E. Kliješta, odvijači i čekići
        if subcat == "Kliješta, odvijači i čekići":
            if "makaze" in bn or "skare" in bn:
                return "Makaze (škare) za lim (prave / lijeve / desne)", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "ispitivac" in bn or "brifer" in bn:
                return "Ispitivač napona (brifer)", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "vde" in bn and ("odvijac" in bn or "set" in bn) or "elektro.odvijac" in bn:
                return "VDE izolovani električarski odvijač (pojedinačni i set)", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "set odvijaca" in bn or "set sarafciger" in bn or "sarafcigeri kompl" in bn:
                return "Komplet odvijača (7 el. LS / PH / PZ)", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "t odvijac" in bn or "t-odvijac" in bn or "l odvijac" in bn or "6kt" in bn:
                return "T-odvijač i L-odvijač (TX / Imbus)", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "odvijac" in bn or "sarafciger" in bn:
                if "ph" in bn or "pz" in bn:
                    return "Odvijač krstasti (PH / PZ)", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
                return "Odvijač ravni (šarafciger)", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "subler" in bn:
                return "Šubler (pomično mjerilo 150mm / digitalni)", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "metar" in bn or "rolmetar" in bn:
                return "Metar za mjerenje (rolmetar / tesarski)", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "skalper" in bn or "skalpel" in bn or "tapetare" in bn:
                return "Skalpel za rezanje (metalni / trapez)", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "vaservaga" in bn:
                return "Libela (vaservaga)", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "klamerica" in bn or "heftanje" in bn:
                return "Klamerica (heftalica) ručna / udarna", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "pop" in bn or "nitn" in bn or "nitovanj" in bn:
                return "Kliješta za pop-nitne i pop-matice", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "stega" in bn:
                return "Stega za stezanje (stolarska / automatska)", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "dlijeto" in bn or "majzlo" in bn:
                return "Dlijeto (majzlo) za beton SDS-Plus / SDS-Max", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "spicasta" in bn or ("klijest" in bn and "spic" in bn):
                return "Špicasta kliješta", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "spic" in bn:
                return "Špic za beton SDS-Plus / SDS-Max", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "zumbe" in bn:
                return "Zumbe za probijanje rupa (set 6–15 el.)", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "turpija" in bn:
                return "Turpija (plosnata / za drvo / za motornu pilu)", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "mazalica" in bn:
                return "Ručna mazalica za podmazivanje", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "gumeni" in bn or "najlonski" in bn:
                return "Čekić gumeni i najlonski", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "macola" in bn:
                return "Čekić macola", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "varioce" in bn:
                return "Čekić za varioce (kuckalica)", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "cekic" in bn:
                if any(x in bn for x in ("stolarski", "tesarski", "zidarski")):
                    return "Čekić stolarski / tesarski / zidarski", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
                return "Čekić bravarski", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "izvlakac" in bn or "skid.lezaja" in bn or "skidanje lezaja" in bn or "skid.brisaca" in bn:
                return "Izvlakač (radapciger) za ležajeve i brisače", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "seger" in bn or "zeger" in bn:
                return "Seger kliješta za osigurače", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "vodu" in bn:
                return "Papagaj kliješta za cijevi i vodu", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "izolac" in bn or "kablovi" in bn:
                return "Kliješta za skidanje izolacije i kablova", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "bocna" in bn or "sjecice" in bn or "cvikcan" in bn:
                return "Bočna kliješta (sječice / cvikcangle)", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "spicasta" in bn:
                return "Špicasta kliješta", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "armatur" in bn:
                return "Kliješta za armaturu (armiračka)", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "rigips" in bn:
                return "Kliješta za rigips profile", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "qvatro" in bn or "stezanje" in bn:
                return "Grip (stezna) kliješta", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "vde" in bn and "klijesta" in bn:
                return "VDE izolovana električarska kliješta", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "klijesta" in bn or "klijest" in bn or "kombinerke" in bn:
                return "Kombinovana kliješta (kombinerke 3K)", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if bn == "izbijac":
                return "Izbijač za klinove", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "tapacir" in bn:
                return "Alat za skidanje tapacirunga (set)", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "letvica drzac" in bn:
                return "Magnetna letvica držač alata", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "mjesaci" in bn or "maasu" in bn:
                return "Mješač (mikser) za masu i ljepilo", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "sablon" in bn:
                return "Šablon za obilježavanje rupa", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "mengele" in bn or "skrip" in bn:
                return "Bravarski škrip (mengele)", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            if "zidarski konac" in bn:
                return "Zidarski konac za obilježavanje", "Kliješta, odvijači i čekići", _var_label(raw_name, parsed_dim)
            return clean_base, subcat, _var_label(raw_name, parsed_dim)

    return clean_base, subcat, _var_label(raw_name, parsed_dim)


# Old product IDs -> canonical surviving consolidated family IDs (plus override propagation helpers)
NON_FASTENER_ALIAS_HINTS = {
    "anker-vijak": "anker-vijak-za-beton-pocinkovani",
    "fischer-plus": "fischer-najlonski-tipl-sx-plus",
    "pop-nitna": "pop-nitna-aluminijum-al-celik",
    "ureznica": "ureznica-za-unutrasnji-navoj",
    "vezica": "plasticne-vezice-za-kablove-bijele-crne",
    "pur-pjena": "pur-pjena-pistoljska-rucna-zimska",
    "naocare-eco-light-pro": "zastitne-radne-naocare-eco-light-pro",
    "rukavica": "radne-rukavice-pletene-pu-anti-slip",
    "elektroda-e27r": "elektroda-za-zavarivanje-e27r-jadran",
    "odvijac-pz2": "odvijac-krstasti-ph-pz",
    "aut-maska-varenje": "automatska-maska-za-zavarivanje-fotocelija",
    "pistolj-za-pjenu": "pistolj-za-pur-pjenu",
    "pu-cistac-za-pistolj": "pu-cistac-za-pistolj-i-pur-pjenu",
    "pistolj-za-silikon": "pistolj-za-silikon",
    "crijevo-vazduh-pu": "pneumatsko-crijevo-za-vazduh-pu",
    "pneumatska-spojnica-kuplung": "pneumatska-brza-spojnica-kuplung",
    "pistolj-za-lakiranje-hvlp": "pistolj-za-lakiranje-i-farbanje-hvlp",
    "rezna-ploca-tanka": "rezna-ploca-za-metal-i-inox-tanka",
    "rezna-ploca-za-metal": "rezna-ploca-za-metal-i-inox-tanka",
    "odvijac-ravni": "odvijac-ravni-sarafciger",
    "klijesta-komb-3k": "kombinovana-klijesta-kombinerke-3k",
    "metar-tesarski": "metar-za-mjerenje-rolmetar-tesarski",
    "selna": "selna-za-crijevo-pocinkovana-inox-a2",
    "izolir-traka": "izolir-traka-pvc-elektro",
    "set-bitova-box": "set-bitova-u-kutiji",
    "zica-co2": "zica-za-zavarivanje-co2-0-6-0-8mm",
    "burgija-hss-co": "burgija-za-metal-i-inox-kobalt-hss-co",
    "burgija-za-drvo": "burgija-spiralno-svrdlo-za-drvo",
    "burgija-za-metal-hss": "burgija-za-metal-hss-pojedinacna-i-set",
}

# Only keep user MULTI-bucket overrides when the consolidated target actually belongs to that bucket!
BUCKET_KEY_ALLOWED_TOKENS = {
    "prod-klamerica": {"klamerica", "heftalica"},
    "prod-krep-traka": {"krep", "papirna", "izolir"},
    "prod-turpija-glodalo": {"glodalo", "frezer", "turpija"},
    "prod-makaze-lim": {"makaze", "skare"},
    "prod-okasti-vijak": {"okasti"},
    "prod-libela": {"libela", "vaservaga"},
    "prod-bonsek-testera": {"bonsek"},
    "prod-ceona-lampa": {"ceona", "naglavna", "glavu", "radna", "inspekcijska", "lampa"},
    "prod-lanac-cekic": {"cekrk"},
    "prod-kljuc-t": {"t-kljuc"},
    "prod-pistolj-izduvavanje": {"izduvavanje"},
    "prod-kuka-luster": {"luster", "ljuljasku"},
    "prod-turpija": {"turpija"},
}
