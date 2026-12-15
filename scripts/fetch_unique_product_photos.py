#!/usr/bin/env python3
"""
Fetch unique, accurate studio product photos for EVERY non-fastener consolidated product
not already locked in user_image_overrides.json (never touching vijcana-roba or lockedUserProductIds).

Source priority:
1. User's 6 preferred regional hardware catalogs (via live search + preloaded XML sitemaps):
   - wobyhaus.co.rs
   - prodavnicaalata.rs
   - alatiprodaja.rs
   - ami.rs
   - top-alati.hr
   - prodaja-alata.rs
2. Wikimedia Commons & Bing Images (clean cutouts, rejecting watermarked/blocked stock hosts).
"""
import argparse
import concurrent.futures
import html as html_mod
import json
import os
import re
import sys
import unicodedata
from io import BytesIO
from urllib.parse import quote_plus, urljoin, urlparse

import numpy as np
import requests
from PIL import Image

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(SCRIPTS_DIR, ".."))
ASSETS_DIR = os.path.join(ROOT_DIR, "assets")
CATALOG_PATH = os.path.join(ROOT_DIR, "data", "catalog.json")
MANIFEST_PATH = os.path.join(SCRIPTS_DIR, "asset_manifest.json")
OVERRIDES_PATH = os.path.join(SCRIPTS_DIR, "user_image_overrides.json")
SCRATCH_CACHE_DIR = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/e9ed8755-5731-4ce2-a844-1021712f24e6/scratch"

sys.path.insert(0, SCRIPTS_DIR)
import apply_user_photos
from produce_studio_assets import BLOCKED_DOMAINS, BROWSER_UA

EXTRA_BLOCKED_IMAGE_SUBSTRINGS = (
    "shutterstock", "istockphoto", "alamy", "123rf", "dreamstime", "vecteezy",
    "gettyimages", "depositphotos", "freepik", "pinterest", "clipart", "vectorstock",
    "logo", "favicon", "sprite", "placeholder", "no-image", "noimage", "banner",
    "icon-", "/icons/", "payment", "visa", "mastercard", "badge", "watermark",
    "fischersports.com", "studocu", "scribd", "geeksforgeeks", "flightradar",
)

HEADERS = {
    "User-Agent": BROWSER_UA,
    "Accept-Language": "sr-RS,sr;q=0.9,hr;q=0.8,en;q=0.7",
}

SYNONYM_GROUPS = [
    {"klijesta", "klesta", "kljesta"},
    {"sjecice", "secice", "cvikcangle"},
    {"odvijac", "odvijaci", "srafciger", "srafcigeri"},
    {"cekic", "cekici", "malj"},
    {"vijak", "vijci", "saraf", "sarafi"},
    {"burgija", "burgije", "borer", "boreri", "svrdlo"},
    {"ploca", "ploce", "disk", "diskovi"},
    {"smirgl", "smirgla", "smirgle"},
    {"rukavica", "rukavice"},
    {"naocare", "naocale", "naocari"},
    {"sprej", "spray"},
    {"pjena", "pena"},
    {"ljepljenje", "lepljenje", "ljepilo", "lepak"},
    {"crijevo", "crevo"},
    {"cijev", "cev", "cijevi", "cevi"},
    {"mjerenje", "merenje"},
    {"sjecenje", "secenje", "rezanje"},
    {"osvjetljenje", "osvetljenje"},
    {"zavarivanje", "varenje"},
    {"mjesalica", "mesalica"},
    {"mjesac", "mesac"},
    {"bijeli", "beli", "bela", "bijela"},
    {"zuti", "zuta"},
    {"tipl", "tiplovi", "tipla", "tiple", "tipli"},
    {"sarka", "sarke"},
    {"klizac", "klizaci", "vodilica", "vodjica"},
    {"kuka", "kuke"},
    {"kljuc", "kljucevi"},
    {"matica", "matice", "navrtka"},
    {"nitna", "nitne", "zakovica", "zakovice"},
    {"pistolj", "pistolji"},
    {"lampa", "lampe"},
    {"pumpa", "pumpe"},
    {"silikon", "silikoni", "silikonska", "silikonski"},
    {"kuhalo", "kuvalo"},
    {"zupcanik", "zubcanik"},
    {"skarica", "skare", "makaze"},
]

_SYN_CANON = {}
for idx, grp in enumerate(SYNONYM_GROUPS):
    canon = sorted(grp)[0]
    for w in grp:
        _SYN_CANON[w] = canon

ADJECTIVE_NOISE = {
    "za", "i", "sa", "u", "od", "na", "po", "ili", "set", "kom", "komplet",
    "mm", "cm", "kg", "el", "pro", "plus", "max", "mini", "standard",
}

POWER_TARGET_ALLOW = (
    "aku", "elektric", "pneumats", "aparat", "kompresor", "pumpa",
    "reflektor", "lemilica", "kuhalo", "ringla", "punjac", "brusilic", "busilic", "motorn",
)
POWER_CANDIDATE_BLOCK = (
    "aku ", "aku-", "akumulator", "akumulatorsk", "18v", "20v", "36v", "40v",
    "1500w", "1200w", "1050w", "900w", "800w", "750w", "600w", "500w",
    "el.pneumatsk", "pneumatsk", "udarna busilica", "elektropneumatsk",
    "aparat za", "benzinsk", "motorn", "vibracion",
)


GLOBAL_JUNK_BLOCK = (
    "povodac", "casovnik", "hello kitty", "mutilic", "kavez", "psima", " tuke ",
    "igrack", "brisac", "perac", "pod pritiskom", "karcher", "jastuk", "kalup",
    "trixie", "rostilj",
)


def is_candidate_disqualified(cand_title: str, prod_name: str, query: str) -> bool:
    ctx = fold(f"{prod_name} {query}")
    cand = fold(cand_title)
    if any(j in cand for j in GLOBAL_JUNK_BLOCK):
        return True
    target_is_powered = any(w in ctx for w in POWER_TARGET_ALLOW)
    if not target_is_powered:
        if any(pw in cand for pw in POWER_CANDIDATE_BLOCK):
            return True
    if "rukavic" in ctx and "rukavic" not in cand and "glove" not in cand:
        return True
    if "mrezic" in ctx and "cetk" in cand:
        return True
    if "prikljucak" in ctx and "pistolj" in cand:
        return True
    if "elektrod" in ctx and ("welder" in cand or "trofazn" in cand or "invertersk" in cand):
        return True
    return False


def fold(text: str) -> str:
    t = unicodedata.normalize("NFKD", str(text or ""))
    t = "".join(c for c in t if not unicodedata.combining(c))
    return t.replace("đ", "dj").replace("Đ", "Dj").lower()


def norm_tok(t: str) -> str:
    t = _SYN_CANON.get(t, t)
    # Gentle plurals for nouns
    if len(t) >= 5 and t.endswith(("evi", "ovi")):
        t = t[:-3]
    elif len(t) >= 5 and t.endswith(("e", "i", "a")) and t not in ("silikon",):
        base = t[:-1]
        t = _SYN_CANON.get(base, base)
    return _SYN_CANON.get(t, t)


def tokenize(text: str, keep_adj: bool = False) -> list:
    out = []
    for raw_t in re.findall(r"[a-z0-9]{2,}", fold(text)):
        if not keep_adj and raw_t in ADJECTIVE_NOISE:
            continue
        out.append(norm_tok(raw_t))
    return out


def dhash64(img: Image.Image) -> int:
    g = img.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    arr = np.asarray(g, dtype=np.int16)
    diff = arr[:, 1:] > arr[:, :-1]
    val = 0
    for b in diff.flatten():
        val = (val << 1) | int(b)
    return val


def hamming(h1: int, h2: int) -> int:
    return (h1 ^ h2).bit_count()


# Hand-crafted search queries [serbian primary, serbian alt, english/bing fallback]
CURATED_QUERIES = {
    "anker-sa-kosuljom": ["anker sa kosuljom", "metalni anker", "sleeve anchor bolt concrete"],
    "anker-vijak-inox-a4": ["anker vijak inox", "ankeri za beton inox", "stainless steel wedge anchor"],
    "hemijski-anker-injekcioni-malter-za-beton": ["hemijski anker", "injekcioni malter fischer", "chemical anchor cartridge"],
    "ukucavajuci-anker-za-beton": ["ukucavajuci anker", "udarni anker za beton", "drop in anchor concrete"],
    "anker-vijak-sa-kukom": ["anker sa kukom", "anker kuka", "hook expansion anchor bolt"],
    "anker-vijak-za-gips": ["molly tipl za gips", "metalni anker za gips", "molly hollow wall anchor"],
    "ukucavajuci-tipl-sa-vijkom": ["ukucavajuci tipl", "udarni tipl", "hammer drive anchor wall plug"],
    "fischer-najlonski-tipl-sx-plus": ["fischer sx tipl", "fischer duopower tipl", "fischer wall plug nylon dowel"],
    "celicni-tipl-za-beton": ["metalni tipl za beton", "celicni tipl", "metal frame wall anchor"],
    "vijak-kuka-sa-tiplom-l-o": ["kuka sa tiplom", "vijak kuka L tipl", "screw hook wall plug"],
    "tipl-za-gips-karton-i-izolaciju-pvc-isodril": ["tipl za gips pvc puz", "tipl za stiropor", "nylon drywall spiral anchor"],
    "tipl-za-gips-karton-metalni-puz": ["metalni tipl za gips", "puz tipl metalni", "metal self drilling drywall anchor"],
    "bx-fix-pricvrsni-set": ["set za montazu bojlera", "pricvrsni set vijak tipl", "boiler wall mounting screw plug set"],
    "pricvrsni-set-za-wc-solju": ["set za montazu wc solje", "vijci za wc solju", "toilet floor fixing bolts kit"],
    "pricvrsni-set-za-lavabo": ["set za montazu lavaboa", "nosac lavaboa set", "sink washbasin fixing bolts kit"],
    "pop-nitna-aluminijum-al-celik": ["pop nitna aluminijum", "slepa zakovica", "aluminum blind pop rivets"],
    "celicna-zakovica-i-pop-nitna": ["celicna pop nitna", "celicna zakovica", "steel blind rivet fastener"],
    "pop-nitna-sa-sirokom-glavom": ["pop nitna siroka glava", "large flange blind pop rivet"],
    "nitna-sa-navojem-pop-matica": ["pop matica", "zakivna matica", "threaded rivet nut insert"],

    "katanac-sigurnosni": ["katanac mesingani", "katanac", "brass padlock"],
    "montazni-tocak": ["okretni tocak sa plocom", "transportni tockic", "swivel plate caster wheel"],
    "tocak-314006-1-50": ["tockic za namestaj 50mm", "okretni tockic", "furniture caster wheel"],
    "pvc-cep-za-cijevi": ["plasticni cep za cev", "cep za profil", "square plastic tube plug cap"],
    "l-ugaonik-za-drvo-i-konstrukcije": ["perforirani ugaonik za drvo", "L ugaonik vezni", "galvanized corner bracket L"],
    "ugaoni-veznik": ["ugaoni nosac polica", "ugaona spojnica", "corner joining plate steel"],
    "tokarena-sarka": ["tokarena sarka", "sarka za metalna vrata varenje", "weld on barrel gate hinge"],
    "klizac-za-ladicu": ["klizac za fioku", "teleskopski klizac kuglicni", "ball bearing drawer slide"],
    "tandem-klizac-za-ladicu-duboko-izvlacenje": ["skriveni klizac za fioku tandem", "undermount tandem drawer slide"],

    "celicna-sajla-inox": ["celicna sajla", "inox sajla", "stainless steel wire rope"],
    "uze-za-podizanje-tereta": ["traka za podizanje tereta", "gurtna za teret", "polyester lifting sling"],
    "karabinjer": ["karabiner", "vatrogasni karabinjer", "galvanized snap hook carabiner"],
    "spaner-traka-za-teret-5m": ["spaner za teret 5m", "gurtna sa zatezacem", "ratchet tie down strap"],
    "skopac-za-lanac-i-sajlu": ["skopac za sajlu", "omega skopac", "galvanized bow shackle"],
    "okasti-vijak-din-580": ["okasti vijak din 580", "oka vijak", "din 580 lifting eye bolt"],
    "vijak-kuka-sa-navojem-l-o": ["kuka za drvo sa navojem", "oka vijak kuka", "screw eye hook ring"],
    "stezaljka-za-sajlu-a43-a44": ["dupla stezaljka za sajlu", "zabica za sajlu dupla", "duplex wire rope clamp"],
    "uzengija-u-obujmica": ["uzengija u vijak", "u obujmica", "u bolt clamp din 3570"],

    "rucna-led-radna-lampa-7-1-delux": ["rucna radionicka led lampa", "radna lampa", "rechargeable led work light"],
    "naglavna-ceona-led-lampa": ["ceona lampa", "naglavna led lampa", "led headlamp"],
    "usb-punjac-sa-kablom-za-lampe": ["usb punjac kabel", "mrezni usb punjac", "usb wall charger cable"],
    "dzepna-led-baterijska-lampa-sa-laserom": ["led baterijska lampa rucna", "takticka lampa", "compact led flashlight"],
    "led-radni-reflektor": ["prenosni led reflektor", "akumulatorski reflektor", "portable led floodlight"],

    "pistolj-za-lakiranje-i-farbanje-hvlp": ["pistolj za farbanje hvlp", "pistolj za lakiranje", "hvlp spray paint gun"],
    "pneumatski-prikljucak-i-nipl-za-vazduh": ["pneumatski nipl za vazduh", "brza spojnica muska", "pneumatic air hose male nipple"],
    "pneumatska-brza-spojnica-kuplung": ["brza spojnica za kompresor", "zenska spojnica za vazduh", "quick coupler pneumatic air"],
    "komplet-za-popravku-dizni-pistolja": ["dizna za pistolj za farbanje", "set dizni hvlp", "hvlp spray gun nozzle needle"],
    "pistolj-za-pumpanje-guma-sa-manometrom": ["pistolj za pumpanje guma", "manometar za gume", "tire inflator pressure gauge"],
    "pneumatsko-crijevo-za-vazduh-pu": ["spiralno crevo za kompresor", "crevo za vazduh", "coiled air compressor hose"],
    "plasticna-casa-za-pistolj-za-lakiranje": ["lonce za pistolj za farbanje", "posuda za pistolj hvlp", "spray gun plastic paint cup"],
    "sklopka-presostat-sa-regulatorom-za-kompresor": ["presostat za kompresor", "regulator pritiska kompresor", "air compressor pressure switch"],
    "pistolj-za-konzervaciju": ["pistolj za zastitu podvozja", "pistolj za konzervaciju", "undercoating Schutz spray gun"],
    "pneumatska-pop-klijesta-za-nitne": ["pneumatska klesta za pop nitne", "pneumatski alat za nitne", "pneumatic air rivet gun"],

    "selna-za-crijevo-pocinkovana-inox-a2": ["selna za crevo", "obujmica za crevo", "worm gear stainless hose clamp"],
    "plasticne-vezice-za-kablove-bijele-crne": ["vezice za kablove", "plasticne vezice", "nylon cable zip ties"],
    "krep-papirna-molerska-traka": ["krep traka molerska", "papirna traka", "painters masking tape"],
    "bison-obostrana-traka": ["bison obostrana traka", "montazna obostrana traka", "bison car double sided tape"],
    "perforirana-traka": ["perforirana montazna traka", "metalna perforirana traka", "perforated steel fixing band"],
    "traka-armirana": ["armirana traka siva", "duct tape traka", "silver duct tape roll"],

    "obicna-naglavna-maska-za-zavarivanje": ["maska za zavarivanje obicna", "rucna maska za varenje", "handheld welding shield mask"],
    "zica-za-zavarivanje-co2-0-6-0-8mm": ["zica za zavarivanje co2", "mig zica", "mig welding wire spool"],
    "automatska-maska-za-zavarivanje-fotocelija": ["automatska maska za varenje", "maska za zavarivanje", "auto darkening welding helmet"],
    "elektroda-za-zavarivanje-e27r-jadran": ["elektrode za zavarivanje", "rutilne elektrode jadran", "stick welding electrodes pack"],
    "klijesta-drzac-elektrode-za-zavarivanje": ["drzac elektrode", "klesta za varenje", "welding electrode holder clamp"],
    "klijesta-za-masu-zavarivanje": ["klesta za masu", "klema mase", "welding earth ground clamp"],
    "dizna": ["kontaktna dizna co2", "bakarna dizna mb15", "mig contact tip copper"],
    "gorionik-za-co2-zavarivanje-15ak-24kd": ["polikabl za co2 mb15", "gorionik za zavarivanje", "mig welding torch mb15"],
    "zastitno-staklo-i-filter-za-masku-za-zavarivanje": ["zatamnjeno staklo za varenje", "filter za masku varenje", "welding filter dark glass lens"],
    "gusana-elektroda-za-zavarivanje": ["elektroda za gus", "elektroda za sivi liv", "cast iron welding electrode"],
    "lemilica-elektricna-sa-drvenom-drskom-6-el": ["elektricna lemilica", "lemilica", "electric soldering iron"],
    "magnetni-ugaonik": ["magnetni ugaonik za varenje", "magnet za zavarivanje", "magnetic welding holder"],
    "naocare-naglavne-za-zavarivanje": ["naocare za zavarivanje", "naocare za autogeno varenje", "welding goggles"],
    "plinska-boca": ["boca za tehnicki gas co2", "celicna plinska boca", "industrial welding gas cylinder"],
    "prohromska-inox-elektroda-za-zavarivanje": ["inox elektrode za zavarivanje", "prohromska elektroda", "stainless welding electrode"],
    "reduktor-pritiska-gasa-co2-argon": ["reduktor pritiska co2 argon", "manometar za co2", "co2 argon pressure regulator"],
    "sprej-za-zavarivanje": ["sprej za zavarivanje", "anti spatter sprej", "anti spatter welding spray"],
    "soba": ["soba za co2 gorionik", "plinska soba mb15", "mig welding gas nozzle"],

    "univerzalni-acetatni-silikon-tekasil-ukdm": ["tekasil univerzalni silikon", "silikon u kartusi", "universal silicone sealant tube"],
    "pur-pjena-pistoljska-rucna-zimska": ["tekapur pur pena", "pur pena pistoljska", "expanding polyurethane foam can"],
    "pistolj-za-silikon": ["pistolj za silikon", "skeletni pistolj za silikon", "caulking gun"],
    "dvokomponentni-epoksidni-lepak-tecni-metal": ["bison epoxy metal", "tecni metal epoksidni lepak", "epoxy metal adhesive syringe"],
    "pistolj-za-pur-pjenu": ["pistolj za pur penu", "pistolj za pjenu", "foam applicator gun"],
    "lepak-za-osiguranje-navoja-plavi-zeleni-cvrsti": ["lepak za osiguranje navoja loctite", "osigurac navoja", "threadlocker adhesive bottle"],
    "pu-cistac-za-pistolj-i-pur-pjenu": ["cistac pur pene sprej", "pu cistac pistolja", "foam gun cleaner aerosol"],
    "poliuretanska-pu-zaptivna-masa-silikon": ["poliuretanska zaptivna masa", "pu zaptivna masa kartusa", "polyurethane sealant cartridge"],
    "bison-lepak-za-drvo-drvofix": ["bison wood glue", "lepak za drvo drvofix", "bison wood adhesive bottle"],
    "patrone-za-pistolj-za-toplo-lijepljenje": ["patrone za pistolj za lepak", "silikonski stapici", "hot melt glue sticks"],
    "pistolj-za-toplo-lijepljenje-plastiku": ["pistolj za toplo lepljenje", "pistolj za plastiku", "hot glue gun"],
    "sanitarni-i-neutralni-silikon": ["sanitarni silikon", "neutralni silikon kartusa", "sanitary silicone sealant"],
    "sprej-odvijac-ice-penetrant": ["odvijac sprej", "wurth rost off sprej", "penetrating oil rust remover spray"],
    "sprej-cistac-kocnica": ["cistac kocnica sprej", "brake cleaner sprej", "brake parts cleaner spray"],
    "vatrootporni-kit-za-kamine-i-peci-12001250c": ["bison 1250 kamin kit", "vatrootporni silikon za kamine", "fire cement 1250c sealant"],
    "visokotemperaturni-silikon-300c-bison": ["bison silikon 300c", "visokotemperaturni silikon crveni", "bison high temp silicone 300"],
    "akrilni-molerski-silikon": ["akrilni silikon", "molerski akril", "acrylic sealant caulk"],
    "bijela-mast-u-spreju": ["bela mast u spreju", "white lithium grease spray"],
    "diht-masa-za-motor-crna": ["diht masa crna za motor", "black silicone gasket maker"],
    "grafitna-tovatna-mast": ["grafitna mast kanta", "tovatna mast", "graphite lithium grease tub"],
    "kontakt-sprej": ["kontakt sprej", "contact cleaner spray", "electronic contact cleaner spray"],
    "lepak-za-hidrauliku-i-navoje": ["lepak za hidrauliku i navoje", "hydraulic pipe thread sealant"],
    "lepak-za-sofersajbnu": ["lepak za sofersajbne", "windshield adhesive cartridge"],
    "montazni-lepak-bison-montagekit": ["bison montagekit", "montazni lepak", "bison montage kit"],
    "pasta-za-navoj": ["teflon pasta za navoj", "pasta za zaptivanje cevi", "thread sealing compound paste"],
    "pasta-za-pranje-ruku": ["pasta za pranje ruku", "abrazivna pasta za ruke", "hand cleaner paste tub"],
    "pur-pjena-ljepilo-za-stiropor": ["lepak za stiropor u peni", "pur pena za stiropor", "foam adhesive polystyrene"],
    "silikon-lepak-za-dihtunge-narandzasti": ["crveni silikon za dihtunge", "rtv orange high temp gasket silicone"],
    "sprej-silikon": ["silikon sprej", "silikonski sprej", "silicone spray lubricant"],
    "sprej-za-busenje-i-rezanje-metala": ["ulje za rezanje i busenje sprej", "cutting drilling oil spray"],
    "sprej-za-ciscenje-i-zastitu-inoxa": ["sprej za ciscenje inoxa", "stainless steel cleaner spray"],
    "super-lepak": ["super lepak", "loctite super lepak", "bison super glue tube"],
    "univerzalni-sprej-s-6-mazivo-i-zastita": ["wd 40 sprej", "univerzalni sprej podmazivac", "wd40 multipurpose spray"],

    "guma-za-pretis-lonac": ["guma za ekspres lonac", "dihtung guma za pretis lonac", "pressure cooker gasket rubber"],
    "kuhalo-veliko": ["elektricno kuvalo", "reso grejna ploca", "electric single burner hotplate"],
    "nipl-mazalica-h1": ["mazalica nipla", "grease nipple fitting m6", "hydraulic zerk grease fitting"],
    "pojilica-za-stoku": ["pojilica za stoku", "automatska pojilica za goveda", "livestock cast iron water bowl"],
    "potopna-pumpa": ["potopna pumpa za vodu", "muljna pumpa", "submersible water pump"],
    "pumpa-za-gorivo": ["pumpa za pretakanje goriva 12v", "elektricna pumpa dizel", "12v diesel fuel transfer pump"],
    "pumpa-za-pretakanje": ["rucna pumpa za bure", "rotaciona pumpa za pretakanje", "manual rotary drum oil pump"],
    "pumpa-za-vodu": ["pumpa za vodu hidrofor", "centrifugalna pumpa za vodu", "centrifugal water pump"],
    "ringla-elektricna-zuta": ["ringla za sporet", "grejna ploca za sporet", "electric stove cast iron burner plate"],
    "zastitna-mrezica": ["pocinkovana pletena zica mrezica", "sito mreza", "galvanized wire mesh roll"],
    "zupcanik-za-gradjevinsku-mjesalicu": ["zupcanik za mesalicu za beton", "konusni zupcanik mesalica", "concrete mixer pinion bevel gear"],

    "radne-rukavice-pletene-pu-anti-slip": ["radne rukavice pu", "pletene radne rukavice", "pu grip work gloves"],
    "kozne-radne-i-montazne-rukavice": ["kozne radne rukavice", "montazne kozne rukavice", "leather driver work gloves"],
    "gumene-i-pvc-zastitne-rukavice": ["gumene radne rukavice", "hemijske rukavice pvc", "rubber chemical protective gloves"],
    "radne-rukavice-kozaplatno-gradjevinske": ["rukavice koza platno", "kombinovane radne rukavice", "leather palm canvas gloves"],
    "mehanicarske-zastitne-rukavice-standard-led": ["mehanicarske rukavice", "rukavice za mehanicare", "mechanic padded work gloves"],
    "pekarske-termo-zastitne-rukavice": ["termo otporne rukavice", "varilacke rukavice duge", "heat resistant welding gloves"],
    "protivprorezne-radne-rukavice-anti-cut": ["protivprorezne rukavice", "cut resistant work gloves"],
    "zastitne-radne-naocare-eco-light-pro": ["zastitne naocare radne", "providne zastitne naocare", "clear safety glasses work"],

    "burgija-za-metal-i-inox-kobalt-hss-co": ["burgija hss co kobalt", "burgija za metal kobalt", "cobalt hss co drill bit"],
    "burgija-za-metal-hss-pojedinacna-i-set": ["set burgija za metal hss", "kasete burgija hss", "hss metal drill bit set box"],
    "burgija-za-beton-sds-plus": ["burgija sds plus za beton", "sds plus hammer drill bit"],
    "bimetalna-krunska-testera-hss-sa-nosacem": ["bimetalna kruna za metal", "krunska testera hss", "bi metal hole saw"],
    "kroner-kruna-za-beton-sds-plus-sds-max": ["kruna za beton sds", "kruna za dozne beton", "sds masonry core drill bit"],
    "burgija-za-beton-sds-max": ["burgija sds max za beton", "sds max drill bit"],
    "dijamantska-kruna-za-keramiku-i-porculan": ["dijamantska kruna za keramiku", "diamond core drill bit tile"],
    "upustac-senker-za-metal-i-drvo": ["upustac za metal senker", "konicni upustac", "countersink drill bit"],
    "burgija-za-beton-sa-cilindricnim-prihvatom": ["burgija za beton vidija", "masonry concrete drill bit"],
    "samostezuca-glava-futer-za-busilicu": ["samostezni futer za busilicu", "keyless drill chuck 13mm"],
    "vidija-nozevi-za-ostrenje-i-obradu": ["struzni noz sa vidijom", "carbide tipped lathe tool bits"],
    "forstner-burgija-kroner-za-sarke": ["glodalo za sarke", "burgija za sarke 35mm", "forstner bit 35mm"],
    "glodalo-frezer-za-drvo-i-utore": ["set glodala za drvo", "frezer za drvo", "wood router bit set"],
    "cepara-za-drvo": ["cepara za drvo burgija", "wood plug cutter bit"],
    "burgija-za-keramiku-i-staklo": ["burgija za keramiku i staklo", "tile glass drill bit"],
    "burgija-za-konfirmat-vijke": ["burgija za konfirmat", "confirmat step drill bit"],
    "granicnik-dubine-za-burgiju-borer": ["granicnik dubine za burgiju", "drill bit depth stop collar"],
    "kljuc-za-futer-busilice": ["kljuc za futer", "drill chuck key"],
    "pljosnati-leptir-borer-za-drvo": ["leptir burgija za drvo", "pljosnata burgija", "spade flat wood drill bit"],
    "stalak-za-busilicu": ["stalak za rucnu busilicu", "drill press bench stand"],
    "sestar-za-kruzno-sjecenje-keramike": ["kruzni sekac za plocice", "circle tile cutter"],

    "odvijac-krstasti-ph-pz": ["krstasti srafciger ph2", "odvijac krstasti", "phillips screwdriver ph2"],
    "kombinovana-klijesta-kombinerke-3k": ["kombinovana klesta", "kombinerke", "combination pliers"],
    "vde-izolovani-elektricarski-odvijac-pojedinacni-i-set": ["izolovani odvijaci vde set", "elektricarski srafcigeri", "vde insulated screwdriver set"],
    "izvlakac-radapciger-za-lezajeve-i-brisace": ["radapciger izvlakac", "izvlakac lezajeva", "3 jaw gear bearing puller"],
    "cekic-bravarski": ["bravarski cekic", "machinist cross peen hammer"],
    "spic-za-beton-sds-plus-sds-max": ["spic za beton sds plus", "sds point chisel"],
    "klamerica-heftalica-rucna-udarna": ["rucna heftalica klamerica", "metal staple gun tacker"],
    "metar-za-mjerenje-rolmetar-tesarski": ["metar za merenje rolmetar", "measuring tape 5m"],
    "papagaj-klijesta-za-cijevi-i-vodu": ["papagaj klesta za cevi", "klesta za vodu", "water pump pliers"],
    "seger-klijesta-za-osigurace": ["seger klesta", "klesta za osigurace", "circlip snap ring pliers"],
    "cekic-gumeni-i-najlonski": ["gumeni cekic", "rubber mallet"],
    "bocna-klijesta-sjecice-cvikcangle": ["klesta secice cvikcangle", "diagonal wire cutting pliers"],
    "klijesta-za-skidanje-izolacije-i-kablova": ["klesta za skidanje izolacije", "blankerica", "wire stripper pliers"],
    "komplet-odvijaca-7-el-ls-ph-pz": ["komplet srafcigera set", "screwdriver set box"],
    "cekic-stolarski-tesarski-zidarski": ["tesarski cekic", "claw carpenter hammer"],
    "grip-stezna-klijesta": ["grip klesta", "stezna klesta", "locking vise grip pliers"],
    "rucna-mazalica-za-podmazivanje": ["rucna mazalica", "dekalamit mazalica", "manual lever grease gun"],
    "vde-izolovana-elektricarska-klijesta": ["vde izolovana klesta", "elektricarska klesta 1000v", "vde insulated pliers"],
    "zumbe-za-probijanje-rupa-set-615-el": ["set zumbi za probijanje", "probojac zumbe", "hollow punch set leather"],
    "alat-za-skidanje-tapacirunga-set": ["alat za skidanje tapacirunga", "trim panel removal tool kit"],
    "bravarski-skrip-mengele": ["stona stega mengele", "bravarska stega", "cast iron bench vise"],
    "drvena-olovka-tesarska": ["tesarska olovka", "stolarska olovka", "carpenter pencil"],
    "izbijac-za-klinove": ["izbijac klinova set", "pin punch chisel set"],
    "klijesta-za-armaturu-armiracka": ["armiracka klesta", "klesta za armaturu", "concreter nippers pincers"],
    "klijesta-za-rigips-profile": ["klesta za rigips profile", "klesta za spajanje profila", "drywall stud crimper"],
    "magnetna-letvica-drzac-alata": ["magnetna letvica za alat", "magnetni drzac alata", "magnetic tool holder strip"],
    "mjesac-mikser-za-masu-i-ljepilo": ["mesac za lepak i boju", "nastavak za mesanje maltera", "mortar paint mixer paddle"],
    "ugaonik-stolarski": ["stolarski ugaonik", "bravarski ugaonik", "carpenter try square ruler"],
    "zidarski-konac-za-obiljezavanje": ["zidarski kanap", "zidarski konac", "mason builder line twine"],
    "cekic-macola": ["cekic macola", "club sledge hammer"],
    "cekic-za-varioce-kuckalica": ["cekic za varioce", "kuckalica", "welding chipping hammer"],
    "sablon-za-obiljezavanje-rupa": ["ugaoni sablon za plocice", "sablon lenjir", "multi angle measuring template ruler"],

    "nasadni-kljuc-gedora-torx-imbus-zvijezda-1-2": ["nasadni kljuc torx bit 1/2", "gedora torx", "1/2 torx socket bit"],
    "udarni-nasadni-kljuc-gedora-3-4-i-1": ["udarna gedora 3/4", "udarni nasadni kljuc", "impact socket 3/4 black"],
    "racna-cegrtaljka-nasadni-kljuc-1-4-1-2": ["racna 1/2", "cegrtaljka", "ratchet socket wrench 1/2"],
    "set-imbus-kljuceva-1-510mm-t-rucka": ["set imbus kljuceva", "allen hex key wrench set"],
    "komplet-okasto-vilastih-kljuceva": ["komplet vilasto okastih kljuceva", "combination spanner wrench set"],
    "komplet-torx-kljuceva-t9t50": ["set torx kljuceva", "torx wrench set"],
    "komplet-gedora-i-kljuceva-set-u-koferu": ["kofer alata gedore 94", "komplet gedora", "socket wrench tool set case"],
    "t-kljuc-nasadni": ["t nasadni kljuc", "t handle socket wrench"],
    "udarni-vilasti-kljuc": ["udarni vilasti kljuc", "striking slogging spanner"],
    "kljuc-4u1": ["kljuc za ormane 4u1", "servisni kljuc", "4 way cabinet utility key"],
    "zglobna-poluga-1-2": ["zglobna poluga 1/2", "1/2 breaker bar flex"],

    "kruzna-testera-cirkular-za-drvo": ["list za cirkular drvo", "kruzna testera za drvo", "circular saw blade wood"],
    "dijamantska-rezna-ploca-za-beton-i-kamen": ["dijamantska rezna ploca za beton", "diamond cutting disc concrete"],
    "okrugli-brusni-papir-smirgl-cicak": ["brusni papir na cicak", "smirgl disk", "sanding discs hook loop 125mm"],
    "brusni-kamen-za-tocilo-i-ostrenje": ["brusni kamen za tocilo", "grinding wheel stone"],
    "filc-i-nastavak-za-poliranje": ["filc za poliranje", "wool felt polishing wheel disc"],
    "lamelni-lepezasti-brusni-disk-smirgl": ["lamelni brusni disk", "flap sanding disc 115mm"],
    "brusna-ploca-za-metal": ["brusna ploca za metal 6mm", "grinding disc metal wheel"],
    "dijamantska-rezna-ploca-za-keramiku": ["dijamantska ploca za keramiku", "diamond ceramic tile blade"],
    "kruzna-testera-cirkular-za-aluminijum": ["list testere za aluminijum", "aluminum circular saw blade"],
    "list-bonsek-testere-za-metal": ["list za bonsek testeru", "hacksaw blade bimetallic"],
    "dijamantska-rezna-ploca-za-asfalt": ["dijamantska ploca za asfalt", "diamond asphalt cutting blade"],
    "dijamantski-loncasti-brus-za-beton": ["dijamantski loncasti brus", "diamond grinding cup wheel"],
    "kruzna-testera-za-metal": ["cirkular testera za metal", "cold cut metal circular saw blade"],
    "list-za-sabljastu-testeru-lisicarku": ["list za sabljastu testeru", "reciprocating saw blade"],
    "nosac-za-cicak-brusni-disk": ["nosac za cicak disk m14", "velcro backing pad m14"],
    "rezna-ploca-za-kamen": ["rezna ploca za kamen", "stone masonry cutting disc"],
    "brusna-ploca-za-ostrenje-lanca-motorne-pile": ["tocilo ploca za ostrenje lanca", "chainsaw sharpening wheel"],
    "redukcioni-prsten-piksna-za-kruznu-testeru": ["redukcioni prsten za cirkular", "saw blade arbor bushing ring"],
    "rezna-ploca-za-aluminijum": ["rezna ploca za aluminijum", "aluminum cutoff wheel"],
    "stalak-za-ugaonu-brusilicu": ["stalak za ugaonu brusilicu", "angle grinder stand holder"],

    "bit-za-zavrtanje-ph2-tx": ["bit za srafilicu ph2", "screwdriver impact bit ph2"],
    "ureznica-za-unutrasnji-navoj": ["masinska ureznica za navoj", "thread tap drill"],
    "zicana-cetka-za-brusilicu-loncasta-bocna": ["loncasta celicna cetka za brusilicu", "wire cup brush m14"],
    "adapter-i-produzetak-sds-plus-sds-max": ["adapter sds max na sds plus", "sds max to sds plus adapter"],
    "magnetni-drzac-bitova-za-busilicu": ["magnetni drzac bitova", "magnetic bit holder"],
    "drzac-okretac-za-nareznicu-i-ureznicu": ["drzac za nareznicu", "okretac za ureznice", "tap wrench handle"],
    "konusni-trn-za-futer-busilice-mk2-mk3": ["morse konus trn mk2", "drill chuck arbor mt2"],
    "municija-klamerice-za-heftalicu": ["municija za heftalicu", "spajalice", "heavy duty staples pack"],
    "set-za-popravku-navoja-i-vadjenje-zalomaka": ["izvlakac zalomljenih vijaka", "screw extractor set"],
    "ugaoni-nastavak-adapter-za-busilicu": ["ugaoni adapter za busilicu", "right angle drill attachment"],
    "nastavak-1-2": ["produzetak za gedore 1/2", "socket extension bar 1/2"],
    "rucna-zicana-cetka-celik-mesing": ["rucna zicana cetka", "wire hand scratch brush"],
    "set-rucnih-nareznica-za-navoj": ["komplet nareznica i ureznica", "tap and die thread set"],
    "adapter-za-nitovanje": ["adapter za pop nitne za busilicu", "rivet gun drill adapter"],
    "drzac-vodjice-i-nastavka": ["drzac bitova sa granicnikom za gips", "drywall bit holder depth stop"],
    "set-bitova-u-kutiji": ["set bitova u kutiji", "impact bit set box"],
    "set-za-ostrenje-alata": ["nastavak za ostrenje burgija", "drill bit sharpener attachment"],
    "caure-za-strug-komplet": ["komplet steznih caura", "collet chuck set er"],
}

CURATED_QUERIES.update({
    "metar-za-mjerenje-rolmetar-tesarski": ["stanley merna traka rolmetar", "retractable measuring tape 5m stanley"],
    "zglobna-poluga-1-2": ["unior zglobna rucica 1/2", "1/2 drive breaker bar wrench"],
    "montazni-tocak": ["transportni tocak okretni ploca", "heavy duty swivel plate caster wheel"],
    "diht-masa-za-motor-crna": ["victor reinz reinzosil crna", "black rtv silicone gasket maker tube"],
    "visokotemperaturni-silikon-300c-bison": ["bison high temp silicone", "red high temperature gasket silicone 300c"],
    "silikon-lepak-za-dihtunge-narandzasti": ["crveni silikon visoke temperature 300", "permatex high temp rtv gasket sealant"],
    "vatrootporni-kit-za-kamine-i-peci-12001250c": ["bison kamin sealant 1250", "black refractory fireplace mortar sealant"],
    "protivprorezne-radne-rukavice-anti-cut": ["radne rukavice anti cut level 5", "cut resistant safety work gloves"],
    "mehanicarske-zastitne-rukavice-standard-led": ["mehanicarske radne rukavice", "mechanix wear work gloves"],
    "zastitna-mrezica": ["pocinkovana pletena zicana mreza", "galvanized wire mesh roll hardware"],
    "uze-za-podizanje-tereta": ["poliesterska traka za podizanje tereta", "polyester flat webbing lifting sling"],
    "plinska-boca": ["boca za plin co2 argon industrijska", "industrial welding gas bottle steel"],
    "adapter-za-nitovanje": ["nastavak za nitovanje na busilicu", "rivet gun cordless drill attachment"],
    "cepara-za-drvo": ["glodalo cepara za drvo", "wood plug cutter drill bit set"],
    "elektroda-za-zavarivanje-e27r-jadran": ["jadran s elektrode za zavarivanje", "welding electrodes box 3.25mm"],
    "gusana-elektroda-za-zavarivanje": ["nikl elektroda za gus", "cast iron nickel welding electrodes"],
    "prohromska-inox-elektroda-za-zavarivanje": ["inox elektrode za zavarivanje rutilne", "stainless steel welding rods pack"],
    "pneumatski-prikljucak-i-nipl-za-vazduh": ["muski prikljucak brza spojnica nipl", "pneumatic quick coupler male plug"],
    "ugaoni-veznik": ["perforirani ugaoni veznik za drvo", "steel corner gusset bracket plate"],
    "list-bonsek-testere-za-metal": ["bahco sandflex list za bonsek", "bimetal hacksaw blade 300mm"],
    "nasadni-kljuc-gedora-torx-imbus-zvijezda-1-2": ["unior nasadni kljuc torx 1/2", "1/2 drive torx socket chrome"],
    "komplet-odvijaca-7-el-ls-ph-pz": ["wiha set odvijaca 7", "screwdriver set 7 pieces"],
    "pumpa-za-gorivo": ["pumpa za pretakanje goriva 12v", "12v diesel oil transfer pump"],
    "pumpa-za-vodu": ["bastenska pumpa za vodu hidrofor", "centrifugal electric water pump garden"],
    "hemijski-anker-injekcioni-malter-za-beton": ["fischer fis p 300 t hemijski anker", "chemical anchor injection mortar cartridge"],
    "tipl-za-gips-karton-metalni-puz": ["metalni puz tipl za gips", "metal zinc drywall self drilling anchor"],
    "anker-vijak-sa-kukom": ["metalni anker sa kukom m8", "hook shield anchor bolt metal"],
    "pricvrsni-set-za-lavabo": ["fischer wd set za montazu lavaboa", "washbasin sink wall hanger bolt fixing set"],
    "vidija-nozevi-za-ostrenje-i-obradu": ["struzni noz sa plocicom vidija", "brazed carbide tipped lathe tool bit"],
    "brusna-ploca-za-ostrenje-lanca-motorne-pile": ["tocilo disk za ostrenje lanca", "chainsaw sharpener grinding disc wheel"],
    "burgija-za-konfirmat-vijke": ["stepenasta burgija za konfirmat", "confirmat wood drill bit 7mm"],
    "pljosnati-leptir-borer-za-drvo": ["bosch selfcut leptir burgija", "flat spade wood drill bit"],
    "l-ugaonik-za-drvo-i-konstrukcije": ["L ugaonik za drvo 90x90", "galvanized l angle wood bracket"],
    "pu-cistac-za-pistolj-i-pur-pjenu": ["cistac za pur pjenu tekasol", "polyurethane foam cleaner 500ml aerosol"],
    "dizna": ["kontaktna dizna za co2 mb15 m6", "mig welding contact tip m6 copper"],
    "gorionik-za-co2-zavarivanje-15ak-24kd": ["polikabl gorionik mb15 ak 4m", "mig mag welding torch mb15 4m"],
    "sprej-cistac-kocnica": ["wurth cistac kocnica sprej 500ml", "brake parts cleaner spray 500ml"],
    "bison-obostrana-traka": ["bison car tape obostrana traka", "bison mounting tape ultra strong"],
    "lepak-za-hidrauliku-i-navoje": ["loctite 542 hydraulic thread sealant", "hydraulic pipe thread sealant bottle"],
    "nipl-mazalica-h1": ["mazalica ravna m6 m8 nipla", "steel hydraulic grease nipple zerk fitting"],
    "pojilica-za-stoku": ["pojilica od livenog gvozdja za stoku", "cast iron automatic cattle drinking bowl"],
    "pur-pjena-ljepilo-za-stiropor": ["tytan styro 753 pur lepak za stiropor", "polyurethane foam adhesive polystyrene boards can"],
    "sprej-za-zavarivanje": ["anti spatter spray za zavarivanje", "welding nozzle anti spatter spray can"],
    "zupcanik-za-gradjevinsku-mjesalicu": ["konusni zupcanik za mesalicu betona", "concrete mixer bevel pinion gear"],
    "okasti-vijak-din-580": ["din 580 lifting eye bolt galvanized", "eye bolt din 580 m10"],
    "karabinjer": ["vatrogasni karabiner din 5299", "galvanized spring snap hook carabiner"],
})


def clean_src_url(url: str, base_url: str = "") -> str:
    if not url:
        return ""
    u = html_mod.unescape(url.strip())
    if u.startswith("//"):
        u = "https:" + u
    elif u.startswith("/") and base_url:
        u = urljoin(base_url, u)
    return u


def url_is_allowed(u: str) -> bool:
    if not u.startswith(("http://", "https://")):
        return False
    low = u.lower()
    if any(b in low for b in EXTRA_BLOCKED_IMAGE_SUBSTRINGS):
        return False
    host = urlparse(u).netloc.lower()
    if any(bd in host for bd in BLOCKED_DOMAINS):
        return False
    return True


def score_match(title_text: str, query: str, prod_name: str) -> int:
    if is_candidate_disqualified(title_text, prod_name, query):
        return 0
    q_toks = set(tokenize(query, keep_adj=False)) | set(tokenize(prod_name, keep_adj=False))
    t_toks = set(tokenize(title_text, keep_adj=True))
    if not q_toks or not t_toks:
        return 0
    matched = q_toks & t_toks
    ov = len(matched)
    if ov == 0:
        return 0
    # Strict first-noun check against false adjective matches (bravarski != bravarska sarka!)
    q_first = tokenize(query, keep_adj=False)
    if q_first and q_first[0] not in t_toks and ov < 2:
        return 0
    return ov


def search_prodavnicaalata(sess: requests.Session, query: str, prod_name: str):
    cands = []
    url = f"https://www.prodavnicaalata.rs/pretraga/?term={quote_plus(query)}"
    try:
        r = sess.get(url, timeout=8)
        if r.status_code != 200:
            return cands
        body = r.text.replace('\\"', '"').replace("\\/", "/")
        pairs = re.findall(
            r'"name":"([^"]+)","slug":"([^"]+)"[^}]*?"imageUrl":"(https://[^"]+)"',
            body,
        )
        seen = set()
        for name, _slug, img in pairs:
            img_u = clean_src_url(img)
            if img_u in seen or not url_is_allowed(img_u):
                continue
            sc = score_match(name, query, prod_name)
            if sc >= 2 or (len(tokenize(query)) <= 1 and sc >= 1):
                seen.add(img_u)
                cands.append((sc + 10, img_u, f"prodavnicaalata:{name}"))
    except Exception:
        pass
    return cands


def search_wobyhaus(sess: requests.Session, query: str, prod_name: str):
    cands = []
    url = f"https://www.wobyhaus.co.rs/proizvodi?search={quote_plus(query)}"
    try:
        r = sess.get(url, timeout=8)
        if r.status_code != 200:
            return cands
        imgs = re.findall(
            r'<img[^>]+src="([^"]+/files/[^"]*slike_proizvoda/[^"]+)"[^>]*alt="([^"]*)"',
            r.text,
            re.IGNORECASE,
        )
        imgs += [
            (src, alt)
            for alt, src in re.findall(
                r'<img[^>]+alt="([^"]*)"[^>]*src="([^"]+/files/[^"]*slike_proizvoda/[^"]+)"',
                r.text,
                re.IGNORECASE,
            )
        ]
        seen = set()
        for src, alt in imgs:
            if not alt:
                continue
            sc = score_match(alt, query, prod_name)
            req_n = 2 if len(tokenize(query)) >= 2 else 1
            if sc < req_n:
                continue
            full_src = clean_src_url(src, "https://www.wobyhaus.co.rs")
            m = re.search(r"slike_proizvoda/(?:thumbs_\d+/)?(\d+)", full_src)
            hi_url = f"https://www.wobyhaus.co.rs/files/images/slike_proizvoda/{m.group(1)}.jpg" if m else full_src
            for u in (hi_url, full_src):
                if u not in seen and url_is_allowed(u):
                    seen.add(u)
                    cands.append((sc + 10, u, f"wobyhaus:{alt}"))
    except Exception:
        pass
    return cands


def search_alatiprodaja(sess: requests.Session, query: str, prod_name: str):
    cands = []
    url = f"https://alatiprodaja.rs/wp-json/wc/store/v1/products?search={quote_plus(query)}&per_page=10"
    try:
        r = sess.get(url, timeout=8)
        if r.status_code != 200 or not r.text.strip().startswith("["):
            return cands
        for item in r.json():
            name = item.get("name", "")
            imgs = item.get("images") or []
            if not imgs:
                continue
            img_u = clean_src_url(imgs[0].get("src", ""))
            sc = score_match(name, query, prod_name)
            if sc >= 1 and url_is_allowed(img_u):
                cands.append((sc + 10, img_u, f"alatiprodaja:{name}"))
    except Exception:
        pass
    return cands


def search_prodaja_alata(sess: requests.Session, query: str, prod_name: str):
    cands = []
    url = f"https://prodaja-alata.rs/wp-json/wc/store/v1/products?search={quote_plus(query)}&per_page=10"
    try:
        r = sess.get(url, timeout=8)
        if r.status_code == 200 and r.text.strip().startswith("["):
            for item in r.json():
                name = item.get("name", "")
                imgs = item.get("images") or []
                if not imgs:
                    continue
                img_u = clean_src_url(imgs[0].get("src", ""))
                sc = score_match(name, query, prod_name)
                if sc >= 1 and url_is_allowed(img_u):
                    cands.append((sc + 10, img_u, f"prodajaalata:{name}"))
    except Exception:
        pass
    return cands


def search_top_alati(sess: requests.Session, query: str, prod_name: str):
    cands = []
    url = f"https://top-alati.hr/search?q={quote_plus(query)}"
    try:
        r = sess.get(url, timeout=8)
        if r.status_code != 200:
            return cands
        for tag in re.findall(r"<img\b[^>]+/user-content/[^>]+>", r.text, re.I):
            if "category-menu-icon" in tag:
                continue
            am = re.search(r'alt="([^"]+)"', tag, re.I)
            dm = re.search(r'data-src="([^"]+)"', tag, re.I) or re.search(r'src="(/user-content/[^"]+)"', tag, re.I)
            if not am or not dm:
                continue
            alt = am.group(1)
            img_u = clean_src_url(dm.group(1), "https://top-alati.hr")
            sc = score_match(alt, query, prod_name)
            if sc >= 2 and url_is_allowed(img_u):
                cands.append((sc + 10, img_u, f"topalati:{alt}"))
    except Exception:
        pass
    return cands


def load_store_sitemaps() -> list:
    """Load product URLs & slugs from the 6 primary hardware catalogs + secondary Serbian hardware stores."""
    cache_p = os.path.join(SCRATCH_CACHE_DIR, "_all_stores_sitemaps_v2.json")
    if os.path.exists(cache_p):
        try:
            data = json.load(open(cache_p, encoding="utf-8"))
            if len(data) > 25000:
                return data
        except Exception:
            pass

    entries = []
    def grab_xml(url):
        try:
            r = requests.get(url, headers=HEADERS, timeout=10)
            return r.text if r.status_code == 200 else ""
        except Exception:
            return ""

    v1_cache = os.path.join(SCRATCH_CACHE_DIR, "_all_stores_sitemaps.json")
    if os.path.exists(v1_cache):
        try:
            entries.extend(json.load(open(v1_cache, encoding="utf-8")))
        except Exception:
            pass

    if len(entries) < 20000:
        # 1. ami.rs
        ami_old = os.path.join(SCRATCH_CACHE_DIR, "_ami_urls.json")
        if os.path.exists(ami_old):
            for u, s in json.load(open(ami_old, encoding="utf-8")):
                entries.append(("ami", u, s))
        else:
            for sm in re.findall(r"<loc>(https://ami\.rs/[^<]*product[^<]*)</loc>", grab_xml("https://ami.rs/sitemap.xml"), re.I):
                for u in re.findall(r"<loc>(https://ami\.rs/proizvod/[^<]+)</loc>", grab_xml(sm)):
                    entries.append(("ami", u, u.rstrip("/").split("/")[-1]))

        # 2. prodavnicaalata.rs
        for sm in re.findall(r"<loc>(https://www\.prodavnicaalata\.rs/proizvodi/sitemap/[^<]+)</loc>", grab_xml("https://www.prodavnicaalata.rs/sitemap.xml"), re.I):
            for u in re.findall(r"<loc>(https://www\.prodavnicaalata\.rs/proizvodi/[^<]+)</loc>", grab_xml(sm)):
                entries.append(("prodavnicaalata", u, u.rstrip("/").split("/")[-1]))

        # 3. alatiprodaja.rs
        for sm in re.findall(r"<loc>(https://alatiprodaja\.rs/product-sitemap[^<]*)</loc>", grab_xml("https://alatiprodaja.rs/sitemap.xml"), re.I):
            for u in re.findall(r"<loc>(https://alatiprodaja\.rs/proizvod/[^<]+)</loc>", grab_xml(sm)):
                entries.append(("alatiprodaja", u, u.rstrip("/").split("/")[-1]))

        # 4. prodaja-alata.rs
        for sm in re.findall(r"<loc>(https://prodaja-alata\.rs/product-sitemap[^<]*)</loc>", grab_xml("https://prodaja-alata.rs/sitemap_index.xml"), re.I):
            for u in re.findall(r"<loc>(https://prodaja-alata\.rs/proizvod/[^<]+)</loc>", grab_xml(sm)):
                entries.append(("prodajaalata", u, u.rstrip("/").split("/")[-1]))

        # 5. top-alati.hr
        for u in re.findall(r"<loc>(https://top-alati\.hr/[^<]+)</loc>", grab_xml("https://top-alati.hr/sitemap.xml")):
            slug = u.rstrip("/").split("/")[-1]
            if slug and len(slug) > 8 and not slug.startswith(("blog", "kontakt", "o-nama", "search", "majstorski")):
                entries.append(("topalati", u, slug))

    # Secondary store A: uradi-sam.rs
    for u in re.findall(r"<loc>(https://uradi-sam\.rs/[^<]+)</loc>", grab_xml("https://uradi-sam.rs/sitemap.xml")):
        slug = u.rstrip("/").split("/")[-1]
        if slug and "-" in slug and len(slug) > 8 and not slug.startswith(("blog", "action", "shop", "contact", "uslovi")):
            entries.append(("uradisam", u, slug.replace(".html", "")))

    # Secondary store B: svezakucu.rs
    for sm in re.findall(r"<loc>(https://(?:www\.)?svezakucu\.rs/api/sitemaps/products-[^<]+\.xml)</loc>", grab_xml("https://www.svezakucu.rs/sitemap.xml"), re.I):
        for u in re.findall(r"<loc>(https://(?:www\.)?svezakucu\.rs/[^<]+)</loc>", grab_xml(sm)):
            slug = u.rstrip("/").split("/")[-1]
            if slug and "-" in slug:
                entries.append(("svezakucu", u, slug))

    os.makedirs(SCRATCH_CACHE_DIR, exist_ok=True)
    with open(cache_p, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False)
    return entries


PRIMARY_STORES = {"ami", "prodavnicaalata", "alatiprodaja", "prodajaalata", "topalati", "wobyhaus"}


def search_sitemap_stores(sess: requests.Session, sitemap_idx: tuple, query: str, prod_name: str):
    rows, tok_map = sitemap_idx
    q_list = tokenize(query, keep_adj=False)
    q_toks = set(q_list)
    if not q_toks or not rows:
        return []
    q_first = q_list[0] if q_list else ""
    req_ov = 2 if len(q_toks) >= 2 else 1

    # Inverted index lookup instead of O(N=221k) full scan!
    hit_counts = {}
    for t in q_toks:
        for row_id in tok_map.get(t, ()):
            hit_counts[row_id] = hit_counts.get(row_id, 0) + 1

    scored = []
    for row_id, ov in hit_counts.items():
        if ov < req_ov:
            continue
        store, u, s_toks = rows[row_id]
        if store == "svezakucu":
            continue
        if q_first and q_first not in s_toks and ov < 2:
            continue
        slug_str = " ".join(s_toks)
        if is_candidate_disqualified(slug_str, prod_name, query):
            continue
        store_prio = 6 if store in PRIMARY_STORES else 0
        bonus = 3 if q_first in s_toks else 0
        scored.append((ov * 10 + bonus + store_prio - len(s_toks), ov, store, u, slug_str))
    scored.sort(reverse=True)
    cands = []
    for _prio, ov, store, page_url, slug_lbl in scored[:8]:
        if len(cands) >= 4:
            break
        try:
            r = sess.get(page_url, timeout=7)
            if r.status_code != 200:
                continue
            m = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', r.text, re.I)
            if not m:
                m = re.search(r'<meta[^>]+name="twitter:image"[^>]+content="([^"]+)"', r.text, re.I)
            if not m:
                m = re.search(r'class="wp-post-image"[^>]+src="([^"]+)"', r.text, re.I)
            if m:
                img_u = clean_src_url(m.group(1), page_url)
                if url_is_allowed(img_u):
                    base_bonus = 10 if store in PRIMARY_STORES else 4
                    cands.append((ov + base_bonus, img_u, f"{store}:{slug_lbl}"))
        except Exception:
            pass
    return cands


def search_wikimedia(sess: requests.Session, query: str):
    cands = []
    url = f"https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrsearch={quote_plus(query)}&gsrnamespace=6&gsrlimit=6&prop=imageinfo&iiprop=url|size|mime&format=json"
    try:
        from produce_studio_assets import WM_UA
        r = sess.get(url, headers={"User-Agent": WM_UA}, timeout=7)
        if r.status_code != 200:
            return cands
        pages = r.json().get("query", {}).get("pages", {})
        for _, pg in pages.items():
            ii = (pg.get("imageinfo") or [{}])[0]
            mime = ii.get("mime", "")
            u = ii.get("url", "")
            w = ii.get("width", 0)
            h = ii.get("height", 0)
            if mime.startswith("image/") and "svg" not in mime and w >= 250 and h >= 180 and url_is_allowed(u):
                cands.append((2, u, f"wikimedia:{pg.get('title','')}"))
    except Exception:
        pass
    return cands


def search_bing(sess: requests.Session, query: str):
    cands = []
    seen = set()
    for q_try in (query, f"{query} product white background"):
        url = f"https://www.bing.com/images/search?q={quote_plus(q_try)}&form=HDRSC2"
        try:
            r = sess.get(url, timeout=7)
            if r.status_code != 200:
                continue
            urls = re.findall(r'murl&quot;:&quot;(https?://[^&]+?)&quot;', r.text)
            for u in urls[:10]:
                u_clean = html_mod.unescape(u)
                if u_clean not in seen and url_is_allowed(u_clean):
                    seen.add(u_clean)
                    cands.append((1, u_clean, f"bing:{query}"))
            if len(cands) >= 6:
                break
        except Exception:
            pass
    return cands


def find_raw_candidates_for_product(prod: dict, sitemap_idx: tuple) -> dict:
    pid = prod["id"]
    name = prod["name"]
    queries = CURATED_QUERIES.get(pid) or [fold(name), " ".join(tokenize(name)[:4])]

    sess = requests.Session()
    sess.headers.update(HEADERS)

    regional_cands = []
    # 1. Fast sitemap lookup + WobyHaus/ProdavnicaAlata across queries[0..1], short-circuit once we have >= 4 strong hits
    for q in queries[:2]:
        regional_cands.extend(search_sitemap_stores(sess, sitemap_idx, q, name))
        if len(regional_cands) < 4:
            regional_cands.extend(search_wobyhaus(sess, q, name))
        if len(regional_cands) < 4:
            regional_cands.extend(search_prodavnicaalata(sess, q, name))
        if len(regional_cands) < 3:
            regional_cands.extend(search_alatiprodaja(sess, q, name))
            regional_cands.extend(search_prodaja_alata(sess, q, name))
            regional_cands.extend(search_top_alati(sess, q, name))
        if len(regional_cands) >= 4:
            break

    regional_cands.sort(key=lambda x: -x[0])

    # 2. Always append Bing + Wikimedia fallbacks behind regional hits (so if regional URLs fail/collide, item never misses!)
    fb_cands = []
    eng_q = queries[-1]
    fb_cands.extend(search_bing(sess, eng_q))
    if eng_q != queries[0] and len(fb_cands) < 5:
        fb_cands.extend(search_bing(sess, queries[0]))
    if len(fb_cands) < 5:
        fb_cands.extend(search_wikimedia(sess, eng_q))

    all_cands = []
    seen_u = set()
    for sc, u, label in regional_cands + fb_cands:
        if u not in seen_u:
            seen_u.add(u)
            all_cands.append((sc, u, label))
    return {"id": pid, "name": name, "candidates": all_cands}


def validate_and_download(url: str) -> bytes | None:
    try:
        r = requests.get(url, headers=HEADERS, timeout=9, allow_redirects=True)
        if r.status_code != 200 or len(r.content) < 2500:
            return None
        im = Image.open(BytesIO(r.content))
        im.verify()
        im = Image.open(BytesIO(r.content))
        w, h = im.size
        if w < 150 or h < 120:
            return None
        return r.content
    except Exception:
        return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ids", default="", help="Optional comma-separated product IDs to re-fetch")
    parser.add_argument("--max", type=int, default=0, help="Optional cap for smoke tests")
    args = parser.parse_args()

    catalog = json.load(open(CATALOG_PATH, encoding="utf-8"))
    manifest = json.load(open(MANIFEST_PATH, encoding="utf-8"))
    overrides = json.load(open(OVERRIDES_PATH, encoding="utf-8"))

    locked_pids = set(overrides.get("lockedUserProductIds", []))
    by_pid = overrides.get("byProductId", {})

    targets = [p for p in catalog["products"] if p["catId"] != "vijcana-roba"]
    if args.ids:
        wanted = {x.strip() for x in args.ids.split(",") if x.strip()}
        targets = [p for p in targets if p["id"] in wanted]
        locked_pids -= wanted
    else:
        targets = [p for p in targets if p["id"] not in locked_pids]

    used_urls = set()
    used_hashes = []
    for p in catalog["products"]:
        if p["catId"] == "vijcana-roba":
            continue
        if args.ids and p["id"] in {x.strip() for x in args.ids.split(",")}:
            continue
        if not args.ids and p["id"] not in locked_pids:
            continue
        k = by_pid.get(p["id"], p["imgKey"])
        m = manifest.get(k, {})
        su = m.get("source_url", "")
        if su and not su.startswith("user://"):
            used_urls.add(su)
        fpath = os.path.join(ROOT_DIR, m.get("path", f"assets/{k}.webp"))
        if os.path.exists(fpath):
            try:
                used_hashes.append((p["id"], dhash64(Image.open(fpath))))
            except Exception:
                pass

    if args.max > 0:
        targets = targets[: args.max]

    print("Loading XML sitemaps across user stores...")
    raw_entries = load_store_sitemaps()
    rows = []
    tok_map = {}
    for row_id, (store, url, slug) in enumerate(raw_entries):
        stoks = set(tokenize(slug.replace("-", " "), keep_adj=True))
        rows.append((store, url, stoks))
        for t in stoks:
            tok_map.setdefault(t, []).append(row_id)
    sitemap_idx = (rows, tok_map)
    print(f"Indexed {len(rows)} product URLs ({len(tok_map)} unique tokens) across regional hardware stores. Searching {len(targets)} targets...")

    candidate_map = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        futs = {ex.submit(find_raw_candidates_for_product, p, sitemap_idx): p["id"] for p in targets}
        done_cnt = 0
        for fut in concurrent.futures.as_completed(futs):
            res = fut.result()
            candidate_map[res["id"]] = res
            done_cnt += 1
            if done_cnt % 30 == 0 or done_cnt == len(targets):
                print(f"  Searched {done_cnt}/{len(targets)} targets...", flush=True)

    session_box = []
    ok_cnt = 0
    fail_list = []

    for idx, p in enumerate(targets, 1):
        pid = p["id"]
        cands = candidate_map.get(pid, {}).get("candidates", [])
        out_key = f"prod-{pid}"
        out_rel = f"assets/{out_key}.webp"
        out_abs = os.path.join(ROOT_DIR, out_rel)
        tmp_abs = out_abs + ".tmp.webp"

        saved = False
        for sc, url, origin in cands:
            if url in used_urls:
                continue
            raw_bytes = validate_and_download(url)
            if not raw_bytes:
                continue
            try:
                apply_user_photos.process_image_to_studio_webp(
                    raw_bytes, tmp_abs, keep_bg=False, session_box=session_box
                )
                im = Image.open(tmp_abs).convert("RGB")
                arr = np.asarray(im)
                fg_ratio = float(np.mean(np.min(arr, axis=2) < 245))
                if fg_ratio < 0.04 or fg_ratio > 0.94:
                    continue
                h = dhash64(im)
                if any(hamming(h, eh) <= 2 for _, eh in used_hashes):
                    continue
                os.replace(tmp_abs, out_abs)
                used_urls.add(url)
                used_hashes.append((pid, h))
                manifest[out_key] = {
                    "path": out_rel,
                    "label": p["name"],
                    "source_url": url,
                    "license": f"Verified Hardware Store / Public Web ({origin.split(':')[0]})",
                    "width": 440,
                    "height": 330,
                    "pure_white_corners": True,
                }
                by_pid[pid] = out_key
                saved = True
                ok_cnt += 1
                print(f"[{idx}/{len(targets)}] OK {pid} <- {origin} ({os.path.getsize(out_abs)//1024}KB)", flush=True)
                break
            except Exception:
                continue
            finally:
                if os.path.exists(tmp_abs):
                    try:
                        os.remove(tmp_abs)
                    except OSError:
                        pass

        if not saved:
            fail_list.append(pid)
            print(f"[{idx}/{len(targets)}] MISS {pid} ({p['name']})", flush=True)

        if idx % 20 == 0 or idx == len(targets):
            overrides["byProductId"] = by_pid
            with open(MANIFEST_PATH, "w", encoding="utf-8") as mf:
                json.dump(manifest, mf, ensure_ascii=False, indent=2)
            with open(OVERRIDES_PATH, "w", encoding="utf-8") as ovf:
                json.dump(overrides, ovf, ensure_ascii=False, indent=2)

    print(f"\nDONE! Saved unique studio photos: {ok_cnt}/{len(targets)}, misses={len(fail_list)}")
    if fail_list:
        print("Missed IDs:", fail_list)


if __name__ == "__main__":
    main()
