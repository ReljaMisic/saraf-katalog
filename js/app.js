(() => {
  "use strict";

  const STORAGE_KEY = "saraf_inquiry_v1";
  const CUSTOMER_STORAGE_KEY = "saraf_inquiry_customer_v1";
  const ASSET_VERSION = "20261215v4";
  const PER_PAGE = 24;
  const MAX_SEARCH_LEN = 120;
  const MAX_HASH_LEN = 256;
  const MAX_INQUIRY_ITEMS = 100;
  const MAX_ITEM_QTY = 99999;
  const SEARCH_DEBOUNCE_MS = 130;
  const BLANK_IMG_URI = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7";
  const SAFE_IMG_PATH_RE = /^assets\/[a-zA-Z0-9._-]+\.(?:webp|png|jpe?g)(?:\?v=[a-zA-Z0-9._-]+)?$/i;
  const ALLOWED_FACETS = new Set(["diams", "lenRanges", "standards", "strengths", "materials"]);
  const SR_COLLATOR = new Intl.Collator("sr", { sensitivity: "base", numeric: true });
  const SHOP_CONTACT = {
    phoneDisplay: "+381 61 73 16 178",
    phoneHref: "+381617316178",
    whatsappNumber: "381617316178",
    viberNumber: "+381617316178",
    email: "relja.ftn@gmail.com",
  };
  const VERIFIED_DIN_SET = new Set([
    "DIN 933", "DIN 931", "DIN 912", "DIN 7991", "DIN 965",
    "DIN 934", "DIN 985", "DIN 125", "DIN 9021", "DIN 975",
  ]);

  const HEX_DRIVE_STANDARDS = new Set([
    "DIN 933", "DIN 931", "DIN 934", "DIN 985", "DIN 1587",
    "DIN 6923", "DIN 439", "DIN 6334", "DIN 571", "DIN 961", "DIN 960",
  ]);

  const LENGTH_BUCKETS = [
    "≤ 20 mm",
    "25–40 mm",
    "45–60 mm",
    "70–100 mm",
    "110–160 mm",
    "> 160 mm",
  ];

  // Verified Official DIN Lookup Tables (strictly DIN, not ISO on M10/M12/M14/M22; mm)
  const DIN_WRENCH_HEX = {
    3: 5.5, 4: 7, 5: 8, 6: 10, 7: 11, 8: 13, 10: 17, 12: 19,
    14: 22, 16: 24, 18: 27, 20: 30, 22: 32, 24: 36, 27: 41, 30: 46,
  };
  const DIN_HEX_HEAD_K = {
    3: 2, 4: 2.8, 5: 3.5, 6: 4, 7: 4.8, 8: 5.3, 10: 6.4, 12: 7.5,
    14: 8.8, 16: 10, 18: 11.5, 20: 12.5, 22: 14, 24: 15, 27: 17, 30: 18.7,
  };
  const DIN_ALLEN_912 = {
    3: { s: 2.5, dk: 5.5, k: 3 }, 4: { s: 3, dk: 7, k: 4 }, 5: { s: 4, dk: 8.5, k: 5 }, 6: { s: 5, dk: 10, k: 6 },
    8: { s: 6, dk: 13, k: 8 }, 10: { s: 8, dk: 16, k: 10 }, 12: { s: 10, dk: 18, k: 12 }, 14: { s: 12, dk: 21, k: 14 },
    16: { s: 14, dk: 24, k: 16 }, 18: { s: 14, dk: 27, k: 18 }, 20: { s: 17, dk: 30, k: 20 }, 22: { s: 17, dk: 33, k: 22 },
    24: { s: 19, dk: 36, k: 24 }, 27: { s: 19, dk: 40, k: 27 }, 30: { s: 22, dk: 45, k: 30 },
  };
  const DIN_ALLEN_7991 = {
    3: { s: 2, dk: 6, k: 1.7 }, 4: { s: 2.5, dk: 8, k: 2.3 }, 5: { s: 3, dk: 10, k: 2.8 },
    6: { s: 4, dk: 12, k: 3.3 }, 8: { s: 5, dk: 16, k: 4.4 }, 10: { s: 6, dk: 20, k: 5.5 },
    12: { s: 8, dk: 24, k: 6.5 }, 16: { s: 10, dk: 30, k: 7.5 }, 20: { s: 12, dk: 36, k: 8.5 },
  };
  const DIN_PH_965 = {
    3: { ph: "PH1", dk: 5.6, k: 1.65 }, 4: { ph: "PH2", dk: 7.5, k: 2.2 }, 5: { ph: "PH2", dk: 9.2, k: 2.5 },
    6: { ph: "PH3", dk: 11, k: 3.0 }, 8: { ph: "PH4", dk: 14.5, k: 4.0 }, 10: { ph: "PH4", dk: 18, k: 5.0 },
  };
  const DIN_NUT_934 = {
    3: 2.4, 4: 3.2, 5: 4, 6: 5, 7: 5.5, 8: 6.5, 10: 8, 12: 10,
    14: 11, 16: 13, 18: 15, 20: 16, 22: 18, 24: 19, 27: 22, 30: 24,
  };
  const DIN_NUT_985 = {
    3: { h: 4, m: 2.4 }, 4: { h: 5, m: 2.9 }, 5: { h: 5, m: 3.2 }, 6: { h: 6, m: 4.5 },
    8: { h: 8, m: 6 }, 10: { h: 10, m: 7 }, 12: { h: 12, m: 9 }, 14: { h: 14, m: 10 },
    16: { h: 16, m: 11 }, 18: { h: 18.5, m: 14 }, 20: { h: 20, m: 15 }, 22: { h: 22, m: 15 },
    24: { h: 24, m: 16 },
  };
  const DIN_WASHER_125 = {
    3: { d1: 3.2, d2: 7, h: 0.5 }, 4: { d1: 4.3, d2: 9, h: 0.8 }, 5: { d1: 5.3, d2: 10, h: 1.0 },
    6: { d1: 6.4, d2: 12, h: 1.6 }, 8: { d1: 8.4, d2: 16, h: 1.6 }, 10: { d1: 10.5, d2: 20, h: 2.0 },
    12: { d1: 13, d2: 24, h: 2.5 }, 14: { d1: 15, d2: 28, h: 2.5 }, 16: { d1: 17, d2: 30, h: 3.0 },
    18: { d1: 19, d2: 34, h: 3.0 }, 20: { d1: 21, d2: 37, h: 3.0 }, 22: { d1: 23, d2: 39, h: 3.0 },
    24: { d1: 25, d2: 44, h: 4.0 }, 27: { d1: 28, d2: 50, h: 4.0 }, 30: { d1: 31, d2: 56, h: 4.0 },
  };
  const DIN_WASHER_9021 = {
    3: { d1: 3.2, d2: 9, h: 0.8 }, 4: { d1: 4.3, d2: 12, h: 1.0 }, 5: { d1: 5.3, d2: 15, h: 1.2 },
    6: { d1: 6.4, d2: 18, h: 1.6 }, 8: { d1: 8.4, d2: 24, h: 2.0 }, 10: { d1: 10.5, d2: 30, h: 2.5 },
    12: { d1: 13, d2: 37, h: 3.0 }, 14: { d1: 15, d2: 44, h: 3.0 }, 16: { d1: 17, d2: 50, h: 3.0 },
    18: { d1: 20, d2: 56, h: 4.0 }, 20: { d1: 22, d2: 60, h: 4.0 }, 24: { d1: 26, d2: 72, h: 5.0 },
  };

  /* ==================== DIN & INOX NAVIGATOR DEFINITION (7 FAMILIES) ==================== */
  const DIN_NAV_FAMILIES = [
    {
      id: "masinski",
      label: "Mašinski vijci",
      shortLabel: "Mašinski",
      imgKey: "prod-masinski-vijak",
      tabs: [
        {
          id: "din-933",
          label: "DIN 933",
          title: "Mašinski vijak sa punim navojem DIN 933 / ISO 4017",
          summary: "Šestougaona glava sa punim metričkim navojem do glave — klase 5,8 · 8,8 · 10,9 · INOX A2/A4.",
          imgKey: "prod-masinski-vijak",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 933",
        },
        {
          id: "din-931",
          label: "DIN 931",
          title: "Mašinski vijak sa delimičnim navojem DIN 931 / ISO 4014",
          summary: "Šestougaona glava sa glatkim stablom za veća smična opterećenja u čeličnim konstrukcijama.",
          imgKey: "prod-vijak-din931",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 931",
        },
        {
          id: "din-912",
          label: "DIN 912",
          title: "Imbus vijak sa cilindričnom glavom DIN 912 / ISO 4762",
          summary: "Unutrašnji šestougaoni prihvat (imbus) za precizne mašinske i alatne spojeve (8,8 · 12,9 · A2).",
          imgKey: "prod-imbus-vijak",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 912",
        },
        {
          id: "din-7991",
          label: "DIN 7991",
          title: "Imbus vijak sa upuštenom glavom DIN 7991 / ISO 10642",
          summary: "Upuštena konusna glava 90° sa imbus prihvatom — ravna površina bez ispupčenja (10,9 · 12,9 · A2).",
          imgKey: "prod-imbus-upusteni",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 7991",
        },
        {
          id: "din-965",
          label: "DIN 965",
          title: "Mašinski vijak upuštena glava krstasti DIN 965 / ISO 7046",
          summary: "Upuštena glava 90° sa krstastim (PH) urezom za lim, bravariju i okove.",
          imgKey: "prod-vijak-upusteni",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 965",
        },
        {
          id: "din-963",
          label: "DIN 963",
          title: "Mašinski vijak upuštena glava sa ravnim urezom DIN 963 / ISO 2009",
          summary: "Klasični mašinski vijak sa upuštenom glavom i ravnim prorezom za šrafciger.",
          imgKey: "prod-vijak-upusteni",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 963",
        },
        {
          id: "din-84",
          label: "DIN 84",
          title: "Mašinski vijak cilindrična glava sa prorezom DIN 84 / ISO 1207",
          summary: "Cilindrična glava sa ravnim prorezom za elektro i fine mehaničke sklopove.",
          imgKey: "prod-vijak-cilindricni",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 84",
        },
        {
          id: "din-7985",
          label: "DIN 7985",
          title: "Mašinski vijak sočivasta/zaobljena glava DIN 7985 / ISO 7045",
          summary: "Zaobljena (pan) glava sa krstastim prihvatom za elektro-ormare, limove i kućišta.",
          imgKey: "prod-vijak-cilindricni",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 7985",
        },
        {
          id: "din-914",
          label: "DIN 914",
          title: "Imbus vijak bez glave (crv) DIN 914 / ISO 4027",
          summary: "Uvrtni vijak sa šiljastim vrhom za osiguranje remenica, prstenova i osovina.",
          imgKey: "prod-imbus-crv",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 914",
        },
        {
          id: "din-975",
          label: "DIN 975",
          title: "Navojna šipka 1 m DIN 975 / DIN 976",
          summary: "Kontinuirani metrički navoj dužine 1000 mm za ankerisanje, vešanje i skraćivanje po mjeri.",
          imgKey: "prod-navojna-sipka",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 975",
        },
      ],
    },
    {
      id: "navrtke",
      label: "Navrtke i matice",
      shortLabel: "Navrtke",
      imgKey: "prod-matica",
      tabs: [
        {
          id: "din-934",
          label: "DIN 934",
          title: "Šestostrana navrtka DIN 934 / ISO 4032",
          summary: "Standardna šestostrana matica za metričke vijke i navojne šipke (Zn · 10,9 · A2 · A4 · mesing).",
          imgKey: "prod-matica",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 934",
        },
        {
          id: "din-985",
          label: "DIN 985",
          title: "Samokočiva navrtka sa poliamidnim prstenom DIN 985",
          summary: "Sigurnosna matica otporna na odvrtanje pri vibracijama i dinamičkim opterećenjima.",
          imgKey: "prod-matica-samokociva",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 985",
        },
        {
          id: "din-1587",
          label: "DIN 1587",
          title: "Slijepa (ukrasna) matica DIN 1587",
          summary: "Zatvorena kupolasta navrtka za zaštitu kraja navoja i uredan završni izgled spoja.",
          imgKey: "prod-matica-slepa",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 1587",
        },
        {
          id: "din-6923",
          label: "DIN 6923",
          title: "Matica sa prirubnicom DIN 6923",
          summary: "Integrisana široka podloška sa nazubljenim osloncem ravnomjerno raspoređuje pritisak.",
          imgKey: "prod-matica-prirubnica",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 6923",
        },
        {
          id: "din-315",
          label: "DIN 315",
          title: "Leptir matica DIN 315",
          summary: "Brzo ručno pritezanje i otpuštanje bez upotrebe alata (pocinkovana i INOX A2).",
          imgKey: "prod-matica-leptir",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 315",
        },
        {
          id: "din-6334",
          label: "DIN 6334",
          title: "Produžena (spojna) matica DIN 6334",
          summary: "Visoka navrtka visine 3×d za nastavljanje navojnih šipki i distancer spojeve.",
          imgKey: "prod-matica-produzena",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 6334",
        },
        {
          id: "din-1624",
          label: "DIN 1624",
          title: "Kandžasta (UNIT) navrtka za drvo DIN 1624",
          summary: "Udarna navrtka sa četiri kandže za čvrst metrički navoj u drvetu, iverici i namještaju.",
          imgKey: "prod-matica-unit",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 1624",
        },
        {
          id: "din-439",
          label: "DIN 439",
          title: "Niska (kontra) matica DIN 439 / ISO 4035",
          summary: "Plitka šestostrana matica za kontriranje i mjesta sa ograničenim prostorom.",
          imgKey: "prod-matica-niska",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 439",
        },
      ],
    },
    {
      id: "podloske",
      label: "Podloške",
      shortLabel: "Podloške",
      imgKey: "prod-podloska",
      tabs: [
        {
          id: "din-125",
          label: "DIN 125",
          title: "Ravna podloška DIN 125 / ISO 7089",
          summary: "Standardna ravna podloška za ravnomjeran oslonac vijaka i navrtki (Zn · A2 · A4).",
          imgKey: "prod-podloska",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 125",
        },
        {
          id: "din-9021",
          label: "DIN 9021",
          title: "Široka (karoserijska) podloška DIN 9021 / ISO 7093",
          summary: "Spoljašnji prečnik 3×d za drvo, limove, plastiku i mekše podloge (Zn · INOX A2).",
          imgKey: "prod-podloska-siroka",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 9021",
        },
        {
          id: "din-127",
          label: "DIN 127",
          title: "Opružna (feder) podloška DIN 127",
          summary: "Rasječena elastična podloška protiv samoodvrtanja pri vibracijama (Zn · INOX A2).",
          imgKey: "prod-podloska-feder",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 127",
        },
        {
          id: "din-6798",
          label: "DIN 6798",
          title: "Nazubljena osiguravajuća podloška DIN 6798",
          summary: "Podloška sa spoljnim/unutrašnjim zupcima za sigurno osiguranje i elektro-uzemljenje.",
          imgKey: "prod-podloska-nazubljena",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 6798",
        },
        {
          id: "epdm",
          label: "EPDM",
          title: "Zaptivne EPDM i krovne podloške",
          summary: "Lijepljene metal–EPDM podloške (Zn i A2) i krovne zaptivke za vodonepropusnu montažu limova.",
          imgKey: "prod-podloska-epdm",
          match: (p) => p.catId === "vijcana-roba" && p.subcat === "Podloške" && /epdm|krovna/i.test(p.name),
        },
      ],
    },
    {
      id: "lim",
      label: "Vijci za lim",
      shortLabel: "Za lim",
      imgKey: "prod-vijak-lim",
      tabs: [
        {
          id: "din-7504-k",
          label: "DIN 7504 K",
          title: "Samobušeći vijak za lim šestougaona glava DIN 7504 K",
          summary: "Buši i urezuje navoj u jednom potezu — idealan za čelične profile, panele i limariju.",
          imgKey: "prod-vijak-lim",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 7504 K",
        },
        {
          id: "din-7504-n",
          label: "DIN 7504 N",
          title: "Samobušeći vijak za lim sočivasta glava DIN 7504 N",
          summary: "Samobušeći vrh sa zaobljenom krstastom glavom za limove i lake profile (Zn i A2).",
          imgKey: "prod-vijak-lim-krstasti",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 7504 N",
        },
        {
          id: "din-7504-p",
          label: "DIN 7504 P",
          title: "Samobušeći vijak za lim upuštena glava DIN 7504 P",
          summary: "Upuštena krstasta glava sa burgija-vrhom za ravnu montažu limova na metal.",
          imgKey: "prod-vijak-lim-krstasti",
          match: (p) => p.catId === "vijcana-roba" && (p.standard === "DIN 7504 P" || p.standard === "DIN 7504 O"),
        },
        {
          id: "din-7981",
          label: "DIN 7981",
          title: "Samorežući vijak za lim cilindrična glava DIN 7981 / ISO 7049",
          summary: "Oštri navoj za prethodno izbušene otvore u limu i plastici — zaobljena krstasta glava.",
          imgKey: "prod-vijak-lim-krstasti",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 7981",
        },
        {
          id: "din-7982",
          label: "DIN 7982",
          title: "Samorežući vijak za lim upuštena glava DIN 7982 / ISO 7050",
          summary: "Upuštena krstasta glava 90° za glatku površinu lima bez ispupčenja.",
          imgKey: "prod-vijak-lim-krstasti",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 7982",
        },
        {
          id: "krovni-ral",
          label: "Krovni RAL",
          title: "Krovni (farmer) samobušeći vijak sa EPDM podloškom (RAL)",
          summary: "Plastificirana glava u RAL tonovima sa vulkaniziranom EPDM zaptivkom za limene krovove.",
          imgKey: "prod-vijak-farmer-ral",
          match: (p) => p.catId === "vijcana-roba" && /farmer|ral/i.test(p.name),
        },
      ],
    },
    {
      id: "drvo",
      label: "Vijci za drvo i gips",
      shortLabel: "Za drvo",
      imgKey: "prod-vijak-drvo",
      tabs: [
        {
          id: "iverica-pz",
          label: "Iverica PZ",
          title: "Univerzalni vijak za ivericu i drvo (PZ)",
          summary: "Upuštena glava sa PZ prihvatom za stolariju, namještaj i opštu ugradnju u drvo (Zn i INOX A2).",
          imgKey: "prod-vijak-drvo",
          match: (p) => p.catId === "vijcana-roba" && /iveric/i.test(p.name),
        },
        {
          id: "torx-tx",
          label: "Torx TX",
          title: "Konstrukcijski vijak za drvo Torx (TX)",
          summary: "Upuštena i tanjirasta glava sa TX prihvatom za krovne grede, pergole i teške drvene spojeve.",
          imgKey: "prod-vijak-torx-drvo",
          match: (p) => p.catId === "vijcana-roba" && /\btx\b|torx|konstrukcijski|turbo/i.test(p.name),
        },
        {
          id: "din-571",
          label: "DIN 571",
          title: "Vijak za drvo sa šestougaonom glavom (tirfon) DIN 571",
          summary: "Krupni navoj za drvo i najlonske tiple — za teže nosače, ograde i krovišta (Zn i A2).",
          imgKey: "prod-vijak-drvo-571",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 571",
        },
        {
          id: "din-603",
          label: "DIN 603",
          title: "Torban vijak za drvo DIN 603",
          summary: "Poluloptasta glava sa četvorouglim vratom protiv okretanja — za ograde, klupe i konstrukcije.",
          imgKey: "prod-torban",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 603",
        },
        {
          id: "hangar-drvo",
          label: "Hangar",
          title: "Hangar vijak (dvostruki navoj drvo–metal)",
          summary: "Kombinovani navoj za drvo/tipl sa jedne i metrički navoj sa druge strane (Zn i INOX A2).",
          imgKey: "prod-hangar",
          match: (p) => p.catId === "vijcana-roba" && /hangar/i.test(p.name),
        },
        {
          id: "gips",
          label: "Gips",
          title: "Vijci za gips-kartonske ploče (regips)",
          summary: "Fini i samobušeći fosfatirani vijci za montažu gips ploča na drvenu i CD/UD metalnu potkonstrukciju.",
          imgKey: "prod-vijak-gips",
          match: (p) => p.catId === "vijcana-roba" && /gips/i.test(p.name),
        },
      ],
    },
    {
      id: "inox",
      label: "INOX vijčana roba (A2 / A4)",
      shortLabel: "INOX A2/A4",
      isInox: true,
      imgKey: "prod-vijak-inox",
      tabs: [
        {
          id: "inox-933",
          label: "DIN 933 A2/A4",
          title: "INOX mašinski vijak puni navoj DIN 933 (A2 & A4)",
          summary: "Nerđajući čelik A2 (AISI 304) i kiselo-otporni A4 (AISI 316) za spoljašnje i vlažne uslove.",
          imgKey: "prod-vijak-inox",
          match: (p) => p.catId === "vijcana-roba" && p._isInox && p.standard === "DIN 933",
        },
        {
          id: "inox-931",
          label: "DIN 931 A2",
          title: "INOX mašinski vijak delimični navoj DIN 931 A2",
          summary: "Nerđajući šestougaoni vijak sa glatkim stablom za ograde, nadstrešnice i prehrambenu industriju.",
          imgKey: "prod-vijak-din931",
          match: (p) => p.catId === "vijcana-roba" && p._isInox && p.standard === "DIN 931",
        },
        {
          id: "inox-912",
          label: "DIN 912 A2",
          title: "INOX imbus vijak cilindrična glava DIN 912 A2",
          summary: "Nerđajući imbus vijak za precizne spoljašnje i industrijske konstrukcije.",
          imgKey: "prod-imbus-vijak",
          match: (p) => p.catId === "vijcana-roba" && p._isInox && p.standard === "DIN 912",
        },
        {
          id: "inox-7991",
          label: "DIN 7991 A2",
          title: "INOX imbus vijak upuštena glava DIN 7991 A2",
          summary: "Nerđajući upušteni imbus 90° za ravne spojeve otporne na koroziju.",
          imgKey: "prod-imbus-upusteni",
          match: (p) => p.catId === "vijcana-roba" && p._isInox && p.standard === "DIN 7991",
        },
        {
          id: "inox-965",
          label: "DIN 965 A2",
          title: "INOX mašinski vijak upušteni krstasti DIN 965 A2",
          summary: "Prohromski vijak sa upuštenom krstastom glavom za okove, bravariju i eksterijer.",
          imgKey: "prod-vijak-upusteni",
          match: (p) => p.catId === "vijcana-roba" && p._isInox && p.standard === "DIN 965",
        },
        {
          id: "inox-934",
          label: "DIN 934 A2/A4",
          title: "INOX šestostrana matica DIN 934 (A2 & A4)",
          summary: "Prohromska standardna navrtka u A2 i A4 kvalitetu za kompletne nerđajuće spojeve.",
          imgKey: "prod-matica",
          match: (p) => p.catId === "vijcana-roba" && p._isInox && p.standard === "DIN 934",
        },
        {
          id: "inox-985",
          label: "DIN 985 A2",
          title: "INOX samokočiva matica DIN 985 A2",
          summary: "Nerđajuća sigurnosna matica sa poliamidnim prstenom protiv odvrtanja.",
          imgKey: "prod-matica-samokociva",
          match: (p) => p.catId === "vijcana-roba" && p._isInox && p.standard === "DIN 985",
        },
        {
          id: "inox-125-9021",
          label: "DIN 125 / 9021 A2",
          title: "INOX ravna (DIN 125) i široka (DIN 9021) podloška A2/A4",
          summary: "Prohromske podloške za standardne i proširene oslonce bez rizika od rđanja.",
          imgKey: "prod-podloska",
          match: (p) => p.catId === "vijcana-roba" && p._isInox && (p.standard === "DIN 125" || p.standard === "DIN 9021"),
        },
        {
          id: "inox-127",
          label: "DIN 127 A2",
          title: "INOX opružna (feder) podloška DIN 127 A2",
          summary: "Nerđajuća elastična podloška za osiguranje prohromskih vijčanih spojeva.",
          imgKey: "prod-podloska-feder",
          match: (p) => p.catId === "vijcana-roba" && p._isInox && p.standard === "DIN 127",
        },
        {
          id: "inox-603-571",
          label: "DIN 603 / 571 A2",
          title: "INOX Torban DIN 603 i vijak za drvo DIN 571 A2",
          summary: "Nerđajući vijci za spoljašnje drvene konstrukcije, ograde, terase i dvorišni mobilijar.",
          imgKey: "prod-torban",
          match: (p) => p.catId === "vijcana-roba" && p._isInox && (p.standard === "DIN 603" || p.standard === "DIN 571"),
        },
        {
          id: "inox-iverica",
          label: "Iverica A2",
          title: "Vijak za ivericu i terase INOX A2",
          summary: "Nerđajući vijak za drvo i spoljašnje obloge koji ne ostavlja tamne tragove korozije.",
          imgKey: "prod-vijak-inox",
          match: (p) => p.catId === "vijcana-roba" && p._isInox && /iveric/i.test(p.name),
        },
        {
          id: "inox-975",
          label: "DIN 975 A2",
          title: "INOX navojna šipka DIN 975 A2 (1 m)",
          summary: "Nerđajuća navojna šipka dužine 1000 mm za hemijske ankere, ograde i vlažne prostore.",
          imgKey: "prod-navojna-sipka",
          match: (p) => p.catId === "vijcana-roba" && p._isInox && p.standard === "DIN 975",
        },
      ],
    },
    {
      id: "specijalni",
      label: "Vezivni i specijalni elementi",
      shortLabel: "Specijalni",
      imgKey: "prod-rascjepka-ekser",
      tabs: [
        {
          id: "din-94",
          label: "DIN 94 Rascjepke",
          title: "Čelične rascjepke DIN 94 i elastični zatici DIN 1481",
          summary: "Sigurnosni osigurači za svornjake, osovine, poljoprivredne i radne mašine.",
          imgKey: "prod-rascjepka-ekser",
          match: (p) => p.catId === "vijcana-roba" && (p.standard === "DIN 94" || p.standard === "DIN 1481"),
        },
        {
          id: "spec-603",
          label: "DIN 603 Torban",
          title: "Torban vijci DIN 603 (Zn · 8,8 · INOX A2)",
          summary: "Zaobljena glava bez proreza sa kvadratnim vratom protiv okretanja pri pritezanju.",
          imgKey: "prod-torban",
          match: (p) => p.catId === "vijcana-roba" && p.standard === "DIN 603",
        },
        {
          id: "spec-hangar",
          label: "Hangar vijci",
          title: "Hangar vijci (drvo–metal, drvo–drvo i A2)",
          summary: "Dvostrani vijci za montažu sanitarija, solarnih nosača, šelni i drvenih elemenata.",
          imgKey: "prod-hangar",
          match: (p) => p.catId === "vijcana-roba" && /hangar/i.test(p.name),
        },
        {
          id: "u-vijci-kuke",
          label: "U-vijci i kuke",
          title: "U-vijci (uzengije), vijci sa okom, kuke i poljoprivredni vijci",
          summary: "Specijalni vezivni elementi: U-uzengije, vijci sa okom i kukom, klobne, raonik i lemeš vijci.",
          imgKey: "prod-skopac-kuka",
          match: (p) =>
            p.catId === "vijcana-roba" &&
            /u-vijak|sa okom|kuka|klobna|raonik|lemeš|lemes|skelu/i.test(`${p.name} ${p.id}`),
        },
      ],
    },
  ];

  let catalog = null;
  const catMap = new Map();
  const productMap = new Map();
  const dinTabLookup = new Map(); // tabId -> { family, tab }

  const state = {
    view: "pocetna",
    catId: null,
    subcat: null,
    search: "",
    diams: new Set(),
    lenRanges: new Set(),
    standards: new Set(),
    strengths: new Set(),
    materials: new Set(),
    matrixFamily: "masinski",
    matrixTab: null,
    matrixActiveFilter: null, // { familyId, tabId, label }
    navigatorOpen: true,
    navigatorMode: "tabs", // "tabs" | "all"
    sort: "featured",
    viewMode: "grid",
    page: 1,
  };

  // Per-family active preview tab (used cleanly in both "tabs" and "all" views)
  const matrixRowTabs = {};

  let modalState = {
    productId: null,
    varIndex: 0,
    diamFilter: "all",
    mediaTab: "photo",
  };

  let lightboxState = {
    open: false,
    zoomed: false,
  };

  let inquiryItems = loadInquiry();
  let toastTimer = null;
  let searchDebounceTimer = null;
  let lightboxPanRaf = 0;
  let lightboxPendingPan = null;

  const $ = (sel) => document.querySelector(sel);

  function esc(str) {
    if (str == null) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;")
      .replace(/`/g, "&#96;");
  }

  const escapeAttr = esc;

  function sanitizeText(val, maxLen) {
    if (val == null) return "";
    return String(val)
      .replace(/[\u0000-\u001F\u007F]/g, " ")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, maxLen);
  }

  function safeDecode(segment, maxLen = MAX_SEARCH_LEN) {
    if (!segment) return "";
    try {
      return sanitizeText(decodeURIComponent(segment), maxLen);
    } catch {
      return "";
    }
  }

  function getFacetSet(name) {
    return ALLOWED_FACETS.has(name) && state[name] instanceof Set ? state[name] : null;
  }

  function fmtNum(val) {
    if (val == null) return "";
    return Number.isInteger(val) ? String(val) : String(val).replace(".", ",");
  }

  function norm(str) {
    if (!str) return "";
    return String(str)
      .toLowerCase()
      .replace(/č|ć/g, "c")
      .replace(/š/g, "s")
      .replace(/ž/g, "z")
      .replace(/đ/g, "dj")
      .replace(/[\s,.\-_/()"]+/g, " ")
      .trim();
  }

  function compactNorm(str) {
    return norm(str).replace(/\s+/g, "");
  }

  function loadInquiry() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw || raw.length > 65536) return [];
      const parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) return [];

      const clean = [];
      const seenSkus = new Set();
      for (const item of parsed) {
        if (clean.length >= MAX_INQUIRY_ITEMS) break;
        if (!item || typeof item !== "object" || Array.isArray(item)) continue;

        const sku = sanitizeText(item.sku, 64);
        const name = sanitizeText(item.name, 160);
        const label = sanitizeText(item.label, 80) || "Standard";
        const unit = sanitizeText(item.unit, 24) || "kom";
        const numQty = Number(item.qty);

        if (!sku || !name || seenSkus.has(sku) || !Number.isFinite(numQty)) continue;
        const qty = Math.min(MAX_ITEM_QTY, Math.max(1, Math.floor(numQty)));

        seenSkus.add(sku);
        clean.push({ sku, name, label, unit, qty });
      }
      return clean;
    } catch {
      return [];
    }
  }

  function saveInquiry() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(inquiryItems));
    } catch {
      // Ignore storage quota errors in private contexts
    }
    updateInquiryBadge();
  }

  function showToast(msg) {
    const el = $("#toast");
    if (!el) return;
    el.textContent = msg;
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      el.hidden = true;
    }, 2600);
  }

  function getImgSrc(imgKey) {
    const raw = (catalog && catalog.imageMap && catalog.imageMap[imgKey]) || "";
    if (typeof raw === "string" && SAFE_IMG_PATH_RE.test(raw)) {
      return raw.includes("?") ? raw : `${raw}?v=${ASSET_VERSION}`;
    }
    return `assets/prod-masinski-vijak.webp?v=${ASSET_VERSION}`;
  }

  function isInoxProduct(p) {
    return /\b(a2|a4|inox|prohrom)\b/i.test(`${p.material || ""} ${p.name || ""}`);
  }

  function getVarDiamLabel(product, v) {
    if (!v || v.d == null || v.d <= 0 || v.d > 60) return null;
    const lbl = String(v.label || "").trim();
    const num = fmtNum(v.d);
    if (/^M\d/i.test(lbl)) return `M${num}`;
    if (
      product.catId === "vijcana-roba" &&
      !/drvo|iver|lim|gips|salonit|konfirmat|7504|571|7981|7982|7995|epdm|krovna|colovn/i.test(
        `${product.name} ${product.standard || ""}`
      ) &&
      Number.isInteger(v.d) &&
      v.d >= 3 &&
      v.d <= 30
    ) {
      return `M${num}`;
    }
    return `Ø${num}`;
  }

  function formatDiamLabel(product, d) {
    if (d == null) return "Ostalo";
    const num = fmtNum(d);
    if (
      product.catId === "vijcana-roba" &&
      !/drvo|iver|lim|gips|salonit|konfirmat|7504|571|7981|7982|7995|epdm|krovna|colovn/i.test(
        `${product.name} ${product.standard || ""}`
      )
    ) {
      return `M${num}`;
    }
    return `Ø${num}`;
  }

  function getLengthBucket(l) {
    if (l == null || l <= 0) return null;
    if (l <= 20) return "≤ 20 mm";
    if (l <= 40) return "25–40 mm";
    if (l <= 60) return "45–60 mm";
    if (l <= 100) return "70–100 mm";
    if (l <= 160) return "110–160 mm";
    return "> 160 mm";
  }

  function parseDiamSortKey(label) {
    const isMetric = label.startsWith("M");
    const num = parseFloat(label.slice(1).replace(",", ".")) || 0;
    return [isMetric ? 0 : 1, num];
  }

  function sortDiamLabels(list) {
    return list.slice().sort((a, b) => {
      const [ta, na] = parseDiamSortKey(a);
      const [tb, nb] = parseDiamSortKey(b);
      if (ta !== tb) return ta - tb;
      return na - nb;
    });
  }

  function getDriveSpec(product, variation) {
    const dVal = variation && variation.d != null ? Number(variation.d) : null;
    if (!dVal) return null;
    const std = product.standard || "";

    if (HEX_DRIVE_STANDARDS.has(std)) {
      const sw = DIN_WRENCH_HEX[dVal];
      if (sw) {
        return {
          type: "hex",
          label: "Ključ (SW)",
          value: `${fmtNum(sw)} mm`,
          sw,
        };
      }
    }
    if (std === "DIN 912") {
      const spec = DIN_ALLEN_912[dVal];
      if (spec) {
        return {
          type: "allen",
          label: "Imbus ključ",
          value: `${fmtNum(spec.s)} mm`,
          sw: spec.s,
        };
      }
    }
    if (std === "DIN 7991") {
      const spec = DIN_ALLEN_7991[dVal];
      if (spec) {
        return {
          type: "allen",
          label: "Imbus ključ",
          value: `${fmtNum(spec.s)} mm`,
          sw: spec.s,
        };
      }
    }
    if (std === "DIN 965") {
      const spec = DIN_PH_965[dVal];
      if (spec) {
        return {
          type: "ph",
          label: "Odvijač / Bit",
          value: spec.ph,
          sw: null,
        };
      }
    }
    return null;
  }

  function getCrossSellMatch(parentProduct, variation, driveSpec, cp) {
    if (!cp || !variation) return null;

    // Socket / wrench tool match by SW wrench size (never falsely match bolt diameter on a socket)
    const isWrenchTool =
      cp.catId === "alat-oprema" &&
      /gedora|kljuc/i.test(`${cp.id} ${cp.name}`) &&
      !/set|komplet/i.test(`${cp.id} ${cp.name}`);

    if (isWrenchTool) {
      if (driveSpec && driveSpec.type === "hex" && driveSpec.sw) {
        const hasSw = cp._diamNums
          ? cp._diamNums.has(Number(driveSpec.sw))
          : cp.variations.some((vr) => vr.d != null && Number(vr.d) === Number(driveSpec.sw));
        if (hasSw) {
          return {
            badge: `✓ Ključ ${fmtNum(driveSpec.sw)} mm`,
            preselectD: driveSpec.sw,
          };
        }
      }
      return null;
    }

    // Generic tool sets / consumables shouldn't claim exact diameter matches unless clearly sized
    if (cp.catId === "potrosni-materijal") return null;
    if (cp.catId === "alat-oprema" && /set|komplet|odvijac|drzac|magnetni|upustac/i.test(`${cp.id} ${cp.name}`)) {
      return null;
    }

    const dVal = variation.d != null ? Number(variation.d) : null;
    if (!dVal || dVal <= 0) return null;

    const hasMatch = cp._diamNums
      ? cp._diamNums.has(dVal)
      : cp.variations.some((vr) => vr.d != null && Number(vr.d) === dVal);
    if (!hasMatch) return null;

    const matchLabel = formatDiamLabel(cp, dVal);
    return {
      badge: `✓ Dostupno u ${matchLabel}`,
      preselectD: dVal,
    };
  }

  /* ==================== INIT & DATA LOAD ==================== */
  function renderLoadErrorFallback() {
    const errHtml = `
      <div class="empty-state">
        <strong>Greška pri učitavanju kataloga proizvoda.</strong>
        <p>Provjerite internet konekciju i pokušajte ponovo za nekoliko sekundi.</p>
        <button type="button" class="btn btn-primary" data-catalog-retry="1">Pokušaj ponovo</button>
      </div>`;
    const homeGrid = $("#home-cat-grid");
    if (homeGrid) homeGrid.innerHTML = errHtml;
    const catGrid = $("#catalog-results");
    if (catGrid) catGrid.innerHTML = errHtml;
    const counter = $("#results-counter");
    if (counter) counter.textContent = "Katalog trenutno nije dostupan";
  }

  async function init() {
    bindGlobalEvents();
    updateInquiryBadge();
    hydrateInquiryCustomer();

    try {
      const res = await fetch(`data/catalog.json?v=${ASSET_VERSION}`, { cache: "no-store" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const parsed = await res.json();
      if (!parsed || !Array.isArray(parsed.categories) || !Array.isArray(parsed.products)) {
        throw new Error("Invalid catalog schema");
      }
      catalog = parsed;

      catalog.categories.forEach((c) => catMap.set(c.id, c));
      catalog.products.forEach((p) => {
        p._normText = norm([p.name, p.subcat, p.standard, p.strength, p.material, p.shortDesc].filter(Boolean).join(" "));
        p._compactText = compactNorm([p.name, p.standard, p.subcat].filter(Boolean).join(""));
        p._varCompact = p.variations.map((v) => compactNorm(`${v.sku} ${v.label}`)).join("|");
        p._searchStr = `${p._normText} ${p._compactText} ${p._varCompact}`;
        p._isInox = isInoxProduct(p);
        p._diams = new Set();
        p._diamNums = new Set();
        p._lenRanges = new Set();
        p.variations.forEach((v) => {
          if (v.d != null && Number.isFinite(Number(v.d))) {
            p._diamNums.add(Number(v.d));
          }
          const dl = getVarDiamLabel(p, v);
          if (dl) p._diams.add(dl);
          const lb = getLengthBucket(v.l);
          if (lb) p._lenRanges.add(lb);
        });
        p._diamList = sortDiamLabels([...p._diams]);
        p._distinctDiams = [...p._diamNums].sort((a, b) => a - b);
        productMap.set(p.id, p);
      });

      // Pre-compute Serbian locale sort rank once so interactive sorting is pure integer comparison
      catalog.products
        .slice()
        .sort((a, b) => SR_COLLATOR.compare(a.name, b.name))
        .forEach((p, idx) => {
          p._srOrder = idx;
        });

      // Pre-compute DIN & INOX Navigator live product matches (Zero-Empty-Tab Guarantee)
      indexDinNavigator();

      const statsEl = $("#footer-catalog-stats");
      if (statsEl && catalog.stats) {
        statsEl.textContent = `Online katalog: ${catalog.stats.totalProducts.toLocaleString("sr-RS")} grupisanih artikala · ${catalog.stats.totalSkus.toLocaleString("sr-RS")} dimenzija`;
      }

      buildNavigationAndFooter();
      renderHomeCategories();
      renderHomeFeatured();
      buildSidebarCategories();
      applyRouteFromHash();
    } catch (err) {
      renderLoadErrorFallback();
      console.error("Catalog load failed:", err);
    }
  }

  function indexDinNavigator() {
    dinTabLookup.clear();
    DIN_NAV_FAMILIES.forEach((fam) => {
      fam._tabs = [];
      const famProdIds = new Set();

      fam.tabs.forEach((tab) => {
        const matched = catalog.products.filter((p) => tab.match(p));
        if (matched.length === 0) return; // Zero-Empty-Tab Guarantee

        const varTotal = matched.reduce((s, p) => s + p.variations.length, 0);
        const diamSet = new Set();
        const badgeSet = new Set();
        matched.forEach((p) => {
          p._diams.forEach((d) => diamSet.add(d));
          if (p.strength) badgeSet.add(p.strength);
          if (p.material) badgeSet.add(p.material);
          famProdIds.add(p.id);
        });

        const enriched = {
          ...tab,
          products: matched,
          productIds: new Set(matched.map((p) => p.id)),
          count: matched.length,
          varTotal,
          diams: sortDiamLabels([...diamSet]),
          badges: [...badgeSet].slice(0, 5),
          previewImgKey: matched[0]?.imgKey || tab.imgKey || fam.imgKey,
        };
        fam._tabs.push(enriched);
        dinTabLookup.set(tab.id, { family: fam, tab: enriched });
      });

      fam._totalProducts = famProdIds.size;
      if (fam._tabs.length > 0 && !matrixRowTabs[fam.id]) {
        matrixRowTabs[fam.id] = fam._tabs[0].id;
      }
    });

    const defaultFam = DIN_NAV_FAMILIES.find((f) => f.id === state.matrixFamily && f._tabs.length > 0) || DIN_NAV_FAMILIES[0];
    if (defaultFam && defaultFam._tabs.length > 0) {
      state.matrixFamily = defaultFam.id;
      state.matrixTab = matrixRowTabs[defaultFam.id] || defaultFam._tabs[0].id;
    }
  }

  /* ==================== NAVIGATION & DROPDOWNS ==================== */
  function closeAllDropdowns() {
    document.querySelectorAll(".cat-dropdown-wrap.is-open").forEach((el) => {
      el.classList.remove("is-open");
    });
  }

  function buildNavigationAndFooter() {
    const navContainer = $("#nav-category-items");
    const mobileList = $("#mobile-nav-list");
    const footerList = $("#footer-categories");

    if (navContainer) {
      const navShort = {
        "vijcana-roba": "Vijčana roba",
        "ankeri-tiple-nitne": "Ankeri i tiple",
        "alat-oprema": "Alat i oprema",
        "okov-galanterija": "Okov",
        "potrosni-materijal": "Potrošni materijal",
        "sajle-lanci": "Sajle i lanci",
      };
      navContainer.innerHTML = catalog.categories
        .map((c) => {
          const subs = c.subcategories
            .map(
              (sc) => `
              <button type="button" class="cat-dropdown-link" data-cat="${esc(c.id)}" data-subcat="${esc(sc.name)}">
                <span>${esc(sc.name)}</span>
                <span class="cat-dropdown-count">${sc.productCount}</span>
              </button>`
            )
            .join("");

          return `
            <div class="cat-dropdown-wrap" data-cat-wrap="${esc(c.id)}">
              <button type="button" class="cat-nav-item" data-cat="${esc(c.id)}">
                ${esc(navShort[c.id] || c.name)}
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><polyline points="6 9 12 15 18 9"/></svg>
              </button>
              <div class="cat-dropdown-panel">
                ${subs}
                <button type="button" class="cat-dropdown-link cat-dropdown-all" data-cat="${esc(c.id)}">
                  <span>Sve u kategoriji</span>
                  <span>→</span>
                </button>
              </div>
            </div>`;
        })
        .join("");

      navContainer.querySelectorAll(".cat-dropdown-wrap").forEach((wrap) => {
        wrap.addEventListener("mouseenter", () => {
          closeAllDropdowns();
          wrap.classList.add("is-open");
        });
        wrap.addEventListener("mouseleave", () => {
          wrap.classList.remove("is-open");
        });
      });
    }

    if (mobileList) {
      let html = `
        <button type="button" class="mobile-nav-link" data-nav="pocetna">Početna</button>
        <button type="button" class="mobile-nav-link" data-nav="katalog-all">Kompletan katalog (${catalog.products.length})</button>`;
      catalog.categories.forEach((c) => {
        html += `<button type="button" class="mobile-nav-link" data-cat="${esc(c.id)}"><span>${esc(c.name)}</span><span>(${c.productCount})</span></button>`;
        c.subcategories.forEach((sc) => {
          html += `<button type="button" class="mobile-nav-link mobile-nav-sub" data-cat="${esc(c.id)}" data-subcat="${esc(sc.name)}"><span>↳ ${esc(sc.name)}</span><span>${sc.productCount}</span></button>`;
        });
      });
      html += `<button type="button" class="mobile-nav-link" data-nav="kontakt">Kontakt i lokacija</button>`;
      mobileList.innerHTML = html;
    }

    if (footerList) {
      footerList.innerHTML = catalog.categories
        .map((c) => `<li><button type="button" data-cat="${esc(c.id)}">${esc(c.name)} (${c.productCount})</button></li>`)
        .join("");
    }
  }

  function setView(viewName, options = {}) {
    state.view = viewName;
    document.querySelectorAll(".page-view").forEach((v) => v.classList.remove("is-active"));

    if (viewName === "pocetna") {
      $("#view-home").classList.add("is-active");
    } else if (viewName === "katalog") {
      $("#view-catalog").classList.add("is-active");
      renderCatalogView();
    } else if (viewName === "kontakt") {
      $("#view-kontakt").classList.add("is-active");
    }

    updateActiveNavHighlight();
    if (!options.keepScroll) {
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
    closeAllDropdowns();
    closeMobileNav();
  }

  function updateActiveNavHighlight() {
    document.querySelectorAll(".cat-nav-item").forEach((btn) => btn.classList.remove("is-active"));
    if (state.view === "pocetna") {
      document.querySelector('[data-nav="pocetna"]')?.classList.add("is-active");
    } else if (state.view === "kontakt") {
      document.querySelector('[data-nav="kontakt"]')?.classList.add("is-active");
    } else if (state.view === "katalog") {
      if (state.catId && catMap.has(state.catId)) {
        document.querySelectorAll("#nav-category-items .cat-nav-item").forEach((btn) => {
          if (btn.dataset.cat === state.catId) btn.classList.add("is-active");
        });
      } else {
        document.querySelector('[data-nav="katalog-all"]')?.classList.add("is-active");
      }
    }
  }

  function clearAllFacets() {
    state.diams.clear();
    state.lenRanges.clear();
    state.standards.clear();
    state.strengths.clear();
    state.materials.clear();
    state.matrixActiveFilter = null;
  }

  function openCategory(catId, subcat = null) {
    const validCat = catId && catMap.has(catId) ? catId : null;
    const cat = validCat ? catMap.get(validCat) : null;
    const validSubcat =
      cat && subcat && cat.subcategories.some((sc) => sc.name === subcat) ? subcat : null;

    state.catId = validCat;
    state.subcat = validSubcat;
    clearAllFacets();
    state.page = 1;
    setView("katalog");
  }

  function parseHash(rawHash) {
    const cleaned = String(rawHash || "").replace(/^#/, "");
    if (!cleaned || cleaned.length > MAX_HASH_LEN) {
      return { view: "pocetna" };
    }

    const qIdx = cleaned.indexOf("?");
    const pathPart = qIdx >= 0 ? cleaned.slice(0, qIdx) : cleaned;
    const queryPart = qIdx >= 0 ? cleaned.slice(qIdx + 1) : "";
    const segments = pathPart.split("/").filter(Boolean);
    const root = safeDecode(segments[0] || "", 32).toLowerCase();

    if (!root || root === "pocetna") {
      return { view: "pocetna" };
    }
    if (root === "kontakt") {
      return { view: "kontakt" };
    }
    if (root === "katalog") {
      const rawCat = segments[1] ? safeDecode(segments[1], 64) : "";
      const catId = rawCat && catMap.has(rawCat) ? rawCat : null;
      let subcat = null;
      if (catId && segments[2]) {
        const rawSub = safeDecode(segments[2], 80);
        const cat = catMap.get(catId);
        if (cat && cat.subcategories.some((sc) => sc.name === rawSub)) {
          subcat = rawSub;
        }
      }

      let search = "";
      if (queryPart) {
        try {
          const params = new URLSearchParams(queryPart);
          const q = params.get("q");
          if (q) search = sanitizeText(q, MAX_SEARCH_LEN);
        } catch {
          search = "";
        }
      }
      return { view: "katalog", catId, subcat, search };
    }

    return { view: "pocetna" };
  }

  function applyRouteFromHash() {
    if (!catalog) return;
    const route = parseHash(location.hash);
    if (route.view === "pocetna") {
      setView("pocetna", { keepScroll: true });
    } else if (route.view === "kontakt") {
      setView("kontakt", { keepScroll: true });
    } else if (route.view === "katalog") {
      state.search = route.search || "";
      const searchEl = $("#global-search");
      if (searchEl) searchEl.value = state.search;
      const clearEl = $("#search-clear");
      if (clearEl) clearEl.hidden = !state.search;
      openCategory(route.catId, route.subcat);
    }
  }

  /* ==================== HOME RENDER ==================== */
  function renderHomeCategories() {
    const grid = $("#home-cat-grid");
    if (!grid || !catalog) return;

    grid.innerHTML = catalog.categories
      .map((c) => `
          <button type="button" class="cat-card" data-cat="${escapeAttr(c.id)}">
            <div class="cat-card-img-wrap">
              <img src="${escapeAttr(getImgSrc(c.imgKey))}" alt="${escapeAttr(c.name)}" width="440" height="330" loading="lazy" decoding="async" />
            </div>
            <div class="cat-card-body">
              <h3 class="cat-card-title">${esc(c.name)}</h3>
            </div>
          </button>`)
      .join("");
  }

  function renderHomeFeatured() {
    const grid = $("#home-featured-grid");
    if (!grid || !catalog) return;

    // Select 8 diverse representative products across categories
    const picked = [];
    const seenImgs = new Set();
    for (const p of catalog.products) {
      if (p.featured && !seenImgs.has(p.imgKey)) {
        picked.push(p);
        seenImgs.add(p.imgKey);
        if (picked.length === 8) break;
      }
    }
    if (picked.length < 8) {
      for (const p of catalog.products) {
        if (!picked.includes(p)) {
          picked.push(p);
          if (picked.length === 8) break;
        }
      }
    }
    grid.innerHTML = picked.map((p) => renderProductCard(p)).join("");
  }

  function runGlobalSearch(val) {
    clearTimeout(searchDebounceTimer);
    state.catId = null;
    state.subcat = null;
    clearAllFacets();
    state.search = sanitizeText(val, MAX_SEARCH_LEN);
    state.page = 1;
    const dd = $("#search-dropdown");
    if (dd) dd.hidden = true;
    setView("katalog");
  }

  /* ==================== PRODUCT CARD ==================== */
  function renderProductCard(p) {
    const varCount = p.variations.length;
    const varText = varCount > 1 ? `${varCount} dimenzija` : (p.variations[0]?.sku || "1 artikl");
    const stdBadge = p.standard ? `<span class="spec-badge is-std">${esc(p.standard)}</span>` : "";
    const strBadge = p.strength ? `<span class="spec-badge is-str">${esc(p.strength)}</span>` : "";
    const matBadge = p.material
      ? `<span class="spec-badge ${p._isInox ? "is-inox" : ""}">${esc(p.material)}</span>`
      : "";

    return `
      <article class="product-card">
        <div class="product-thumb-col">
          <button type="button" class="product-thumb-btn" data-product-id="${escapeAttr(p.id)}" aria-label="Detalji za ${escapeAttr(p.name)}">
            <img src="${escapeAttr(getImgSrc(p.imgKey))}" alt="${escapeAttr(p.name)}" width="440" height="330" loading="lazy" decoding="async" />
          </button>
          <div class="card-img-note">Slika je informativnog karaktera · za proizvođača i cijenu pošaljite upit ili nas pozovite</div>
        </div>
        <div class="product-body">
          <div class="product-main-col">
            <div class="product-cat-tag">${esc(p.subcat)}</div>
            <button type="button" class="product-title-btn" data-product-id="${esc(p.id)}">${esc(p.name)}</button>
            <div class="product-badges">${stdBadge}${strBadge}${matBadge}</div>
            <p class="product-desc">${esc(p.shortDesc)}</p>
          </div>
          <div class="product-foot">
            <span class="product-var-info">${esc(varText)}</span>
            <button type="button" class="btn btn-sm btn-outline" data-product-id="${esc(p.id)}">Pogledaj</button>
          </div>
        </div>
      </article>`;
  }

  /* ==================== INTERACTIVE DIN & INOX NAVIGATOR ==================== */
  function renderDinTabPreview(fam, activeTab) {
    if (!activeTab) return "";

    const isApplied = state.matrixActiveFilter && state.matrixActiveFilter.tabId === activeTab.id;
    const shownDiams = activeTab.diams.slice(0, 14);
    const extraDiamsCount = Math.max(0, activeTab.diams.length - shownDiams.length);

    const diamPillsHtml =
      shownDiams.length > 0
        ? `<div class="din-preview-diams">
            <span class="din-diams-label">Dostupni prečnici:</span>
            <div class="din-diams-list">
              ${shownDiams
                .map(
                  (d) => `
                  <button type="button" class="din-diam-pill ${
                    isApplied && state.diams.has(d) ? "is-active" : ""
                  }" data-nav-diam="${esc(d)}" data-nav-tab-id="${esc(activeTab.id)}" title="Filtriraj ${esc(activeTab.label)} u prečniku ${esc(d)}">
                    ${esc(d)}
                  </button>`
                )
                .join("")}
              ${extraDiamsCount > 0 ? `<span class="din-diam-more">+${extraDiamsCount}</span>` : ""}
            </div>
          </div>`
        : "";

    const specsHtml =
      activeTab.badges.length > 0
        ? `<div class="din-preview-specs">
            ${activeTab.badges
              .map((b) => `<span class="din-spec-chip ${/\b(a2|a4|prohrom)\b/i.test(b) ? "is-inox" : ""}">${esc(b)}</span>`)
              .join("")}
          </div>`
        : "";

    return `
      <div class="din-preview-panel ${fam.isInox ? "is-inox-panel" : ""}">
        <div class="din-preview-media">
          <span class="din-preview-code ${fam.isInox ? "is-inox" : ""}">${esc(activeTab.label)}</span>
          <img src="${escapeAttr(getImgSrc(activeTab.previewImgKey))}" alt="${escapeAttr(activeTab.title)}" width="440" height="330" loading="lazy" decoding="async" />
          <span class="din-preview-img-note">Slika informativnog karaktera</span>
        </div>
        <div class="din-preview-info">
          <div class="din-preview-top">
            <h3 class="din-preview-title">${esc(activeTab.title)}</h3>
            <p class="din-preview-summary">${esc(activeTab.summary)}</p>
          </div>
          ${specsHtml}
          ${diamPillsHtml}
        </div>
        <div class="din-preview-cta">
          <div class="din-preview-stats">
            <strong>${activeTab.count}</strong> ${activeTab.count === 1 ? "artikl" : activeTab.count < 5 ? "artikla" : "artikala"}
            <span>${activeTab.varTotal} dimenzija</span>
          </div>
          <button type="button" class="btn ${isApplied ? "btn-outline" : "btn-primary"} btn-sm din-apply-btn" data-nav-apply="${esc(activeTab.id)}">
            ${isApplied ? "Aktivno u katalogu ✓" : `Prikaži artikle (${activeTab.count}) →`}
          </button>
          ${
            isApplied
              ? `<button type="button" class="din-clear-inline" data-clear="matrix">Poništi izbor ×</button>`
              : ""
          }
        </div>
      </div>`;
  }

  function renderDinNavigator() {
    const mount = $("#din-navigator");
    if (!mount || !catalog) return;

    if (state.catId !== "vijcana-roba") {
      mount.hidden = true;
      return;
    }

    const activeFamilies = DIN_NAV_FAMILIES.filter((f) => f._tabs && f._tabs.length > 0);
    if (activeFamilies.length === 0) {
      mount.hidden = true;
      return;
    }
    mount.hidden = false;

    const modeBtnLabel = state.navigatorMode === "all" ? "Kompaktan prikaz" : "Prikaži sve kategorije (7)";
    const toggleLabel = state.navigatorOpen ? "Sakrij navigator" : "Otvori DIN & INOX navigator";

    let bodyHtml = "";
    if (state.navigatorOpen) {
      if (state.navigatorMode === "tabs") {
        const currentFam = activeFamilies.find((f) => f.id === state.matrixFamily) || activeFamilies[0];
        const currentTabId = matrixRowTabs[currentFam.id] || currentFam._tabs[0]?.id;
        const currentTab = currentFam._tabs.find((t) => t.id === currentTabId) || currentFam._tabs[0];

        const familyPillsHtml = activeFamilies
          .map((f) => {
            const isActive = f.id === currentFam.id;
            const hasAppliedInFam = state.matrixActiveFilter && state.matrixActiveFilter.familyId === f.id;
            return `
              <button type="button" class="din-fam-pill ${isActive ? "is-active" : ""} ${f.isInox ? "is-inox" : ""} ${hasAppliedInFam ? "has-filter" : ""}" data-nav-family="${esc(f.id)}" role="tab" aria-selected="${isActive}">
                <span>${esc(f.shortLabel)}</span>
                ${f.isInox ? `<span class="inox-mini-tag">A2/A4</span>` : `<span class="din-fam-cnt">${f._totalProducts}</span>`}
              </button>`;
          })
          .join("");

        const dinTabsHtml = currentFam._tabs
          .map((t) => {
            const isSel = t.id === currentTab.id;
            const isApplied = state.matrixActiveFilter && state.matrixActiveFilter.tabId === t.id;
            return `
              <button type="button" class="din-std-tab ${isSel ? "is-active" : ""} ${isApplied ? "is-applied" : ""}" data-nav-tab="${esc(t.id)}" data-nav-fam="${esc(currentFam.id)}">
                <span>${esc(t.label)}</span>
                <small>${t.count}</small>
              </button>`;
          })
          .join("");

        bodyHtml = `
          <div class="din-nav-body">
            <div class="din-family-bar" role="tablist" aria-label="Kategorije vijčane robe">
              ${familyPillsHtml}
            </div>
            <div class="din-strip-card ${currentFam.isInox ? "is-inox-strip" : ""}">
              <div class="din-strip-tabs-row">
                <div class="din-strip-title-badge">
                  <span>${esc(currentFam.label)}</span>
                  ${currentFam.isInox ? `<span class="inox-badge">A2 / A4</span>` : ""}
                </div>
                <div class="din-std-tabs" role="tablist" aria-label="DIN standardi za ${esc(currentFam.label)}">
                  ${dinTabsHtml}
                </div>
              </div>
              ${renderDinTabPreview(currentFam, currentTab)}
            </div>
          </div>`;
      } else {
        // Multi-row image_7.png-inspired matrix showing all 7 stacked families cleanly
        const rowsHtml = activeFamilies
          .map((fam) => {
            const currentTabId = matrixRowTabs[fam.id] || fam._tabs[0]?.id;
            const currentTab = fam._tabs.find((t) => t.id === currentTabId) || fam._tabs[0];
            const dinTabsHtml = fam._tabs
              .map((t) => {
                const isSel = t.id === currentTab.id;
                const isApplied = state.matrixActiveFilter && state.matrixActiveFilter.tabId === t.id;
                return `
                  <button type="button" class="din-std-tab ${isSel ? "is-active" : ""} ${isApplied ? "is-applied" : ""}" data-nav-tab="${esc(t.id)}" data-nav-fam="${esc(fam.id)}">
                    <span>${esc(t.label)}</span>
                    <small>${t.count}</small>
                  </button>`;
              })
              .join("");

            return `
              <div class="din-strip-card ${fam.isInox ? "is-inox-strip" : ""}">
                <div class="din-strip-tabs-row">
                  <div class="din-strip-title-badge">
                    <span>${esc(fam.label)}</span>
                    ${fam.isInox ? `<span class="inox-badge">A2 / A4</span>` : `<span class="din-fam-cnt-inline">${fam._totalProducts} art.</span>`}
                  </div>
                  <div class="din-std-tabs" role="tablist" aria-label="Standardi za ${esc(fam.label)}">
                    ${dinTabsHtml}
                  </div>
                </div>
                ${renderDinTabPreview(fam, currentTab)}
              </div>`;
          })
          .join("");

        bodyHtml = `<div class="din-nav-body din-nav-matrix-rows">${rowsHtml}</div>`;
      }
    }

    mount.innerHTML = `
      <div class="din-nav-header">
        <div class="din-nav-heading">
          <span class="din-nav-eyebrow">Brzi izbor po standardu</span>
          <h2 class="din-nav-title">DIN &amp; INOX Navigator</h2>
        </div>
        <div class="din-nav-actions">
          ${
            state.navigatorOpen
              ? `<button type="button" class="din-ctrl-btn" id="din-mode-toggle">
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" aria-hidden="true"><rect x="3" y="3" width="18" height="7" rx="1"/><rect x="3" y="14" width="18" height="7" rx="1"/></svg>
                  ${esc(modeBtnLabel)}
                </button>`
              : ""
          }
          <button type="button" class="din-ctrl-btn is-toggle" id="din-collapse-toggle" aria-expanded="${state.navigatorOpen}">
            <span>${esc(toggleLabel)}</span>
            <svg class="din-toggle-chevron ${state.navigatorOpen ? "is-open" : ""}" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true"><polyline points="6 9 12 15 18 9"/></svg>
          </button>
        </div>
      </div>
      ${bodyHtml}
    `;
  }

  function applyDinNavigatorTab(tabId, optionalDiam = null) {
    const entry = dinTabLookup.get(tabId);
    if (!entry) return;
    const { family, tab } = entry;

    state.catId = "vijcana-roba";
    state.subcat = null;
    state.standards.clear();
    state.strengths.clear();
    state.materials.clear();
    state.lenRanges.clear();
    state.diams.clear();
    if (optionalDiam) {
      state.diams.add(optionalDiam);
    }
    state.matrixFamily = family.id;
    state.matrixTab = tab.id;
    matrixRowTabs[family.id] = tab.id;
    state.matrixActiveFilter = {
      familyId: family.id,
      tabId: tab.id,
      label: tab.label,
    };
    state.page = 1;
    renderCatalogView();

    const resultsEl = $("#catalog-results");
    if (resultsEl) {
      const y = resultsEl.getBoundingClientRect().top + window.scrollY - 140;
      window.scrollTo({ top: Math.max(0, y), behavior: "smooth" });
    }
  }

  /* ==================== CATALOG FILTERING & RENDER ==================== */
  function getBaseFilteredProducts() {
    const qNorm = norm(state.search);
    const qCompact = compactNorm(state.search);
    const matrixEntry = state.matrixActiveFilter ? dinTabLookup.get(state.matrixActiveFilter.tabId) : null;
    const matrixIds = matrixEntry ? matrixEntry.tab.productIds : null;

    return catalog.products.filter((p) => {
      if (state.catId && p.catId !== state.catId) return false;
      if (state.subcat && p.subcat !== state.subcat) return false;
      if (matrixIds && !matrixIds.has(p.id)) return false;

      if (qNorm) {
        const hitText =
          p._normText.includes(qNorm) ||
          p._compactText.includes(qCompact) ||
          p._varCompact.includes(qCompact);
        if (!hitText) return false;
      }
      return true;
    });
  }

  function applyFacetFilters(list) {
    const hasDiams = state.diams.size > 0;
    const hasLens = state.lenRanges.size > 0;
    const hasStds = state.standards.size > 0;
    const hasStrs = state.strengths.size > 0;
    const hasMats = state.materials.size > 0;

    if (!hasDiams && !hasLens && !hasStds && !hasStrs && !hasMats) {
      return list;
    }

    return list.filter((p) => {
      if (hasDiams) {
        let hit = false;
        for (const d of state.diams) {
          if (p._diams.has(d)) {
            hit = true;
            break;
          }
        }
        if (!hit) return false;
      }
      if (hasLens) {
        let hit = false;
        for (const lr of state.lenRanges) {
          if (p._lenRanges.has(lr)) {
            hit = true;
            break;
          }
        }
        if (!hit) return false;
      }
      if (hasStds && !state.standards.has(p.standard)) return false;
      if (hasStrs && !state.strengths.has(p.strength)) return false;
      if (hasMats && !state.materials.has(p.material)) return false;
      return true;
    });
  }

  function sortProducts(list) {
    const arr = list.slice();
    if (state.sort === "name-asc") {
      arr.sort((a, b) => a._srOrder - b._srOrder);
    } else if (state.sort === "name-desc") {
      arr.sort((a, b) => b._srOrder - a._srOrder);
    } else if (state.sort === "vars-desc") {
      arr.sort((a, b) => b.variations.length - a.variations.length || a._srOrder - b._srOrder);
    } else {
      arr.sort(
        (a, b) =>
          (b.featured ? 1 : 0) - (a.featured ? 1 : 0) ||
          b.variations.length - a.variations.length ||
          a._srOrder - b._srOrder
      );
    }
    return arr;
  }

  function buildSidebarCategories() {
    const container = $("#filter-categories");
    if (!container || !catalog) return;

    const allActive = !state.catId ? "is-active" : "";
    let html = `<button type="button" class="filter-cat-btn ${allActive}" data-sidebar-cat=""><span>Sve kategorije</span><span class="filter-cat-count">${catalog.products.length}</span></button>`;
    catalog.categories.forEach((c) => {
      const act = state.catId === c.id ? "is-active" : "";
      html += `<button type="button" class="filter-cat-btn ${act}" data-sidebar-cat="${esc(c.id)}"><span>${esc(c.name)}</span><span class="filter-cat-count">${c.productCount}</span></button>`;
    });
    container.innerHTML = html;
  }

  function renderSubcatControls() {
    const tilesWrap = $("#subcat-tiles-wrap");
    const tilesEl = $("#subcat-tiles");
    const sideBlock = $("#filter-subcat-block");
    const sideList = $("#filter-subcategories");

    const cat = state.catId ? catMap.get(state.catId) : null;
    if (!cat) {
      if (tilesWrap) tilesWrap.hidden = true;
      if (sideBlock) sideBlock.hidden = true;
      return;
    }

    // For vijcana-roba, the dedicated DIN & INOX Navigator replaces the redundant visual tile strip
    if (tilesWrap && tilesEl) {
      if (state.catId === "vijcana-roba") {
        tilesWrap.hidden = true;
      } else {
        tilesWrap.hidden = false;
        let html = `
          <button type="button" class="subcat-tile ${!state.subcat ? "is-active" : ""}" data-subcat-pick="">
            <div class="subcat-tile-img"><img src="${escapeAttr(getImgSrc(cat.imgKey))}" alt="${escapeAttr(cat.name)}" width="440" height="330" loading="lazy" decoding="async" /></div>
            <span class="subcat-tile-name">Sve u kategoriji</span>
            <span class="subcat-tile-count">${Number(cat.productCount) || 0} art.</span>
          </button>`;
        cat.subcategories.forEach((sc) => {
          const act = state.subcat === sc.name ? "is-active" : "";
          html += `
            <button type="button" class="subcat-tile ${act}" data-subcat-pick="${escapeAttr(sc.name)}">
              <div class="subcat-tile-img"><img src="${escapeAttr(getImgSrc(sc.imgKey))}" alt="${escapeAttr(sc.name)}" width="440" height="330" loading="lazy" decoding="async" /></div>
              <span class="subcat-tile-name">${esc(sc.name)}</span>
              <span class="subcat-tile-count">${Number(sc.productCount) || 0} art.</span>
            </button>`;
        });
        tilesEl.innerHTML = html;
      }
    }

    if (sideBlock && sideList) {
      sideBlock.hidden = false;
      let sHtml = `<button type="button" class="filter-cat-btn ${!state.subcat ? "is-active" : ""}" data-subcat-pick=""><span>Sve podkategorije</span><span class="filter-cat-count">${cat.productCount}</span></button>`;
      cat.subcategories.forEach((sc) => {
        const act = state.subcat === sc.name ? "is-active" : "";
        sHtml += `<button type="button" class="filter-cat-btn ${act}" data-subcat-pick="${esc(sc.name)}"><span>${esc(sc.name)}</span><span class="filter-cat-count">${sc.productCount}</span></button>`;
      });
      sideList.innerHTML = sHtml;
    }
  }

  function getAllowedFacetsForContext() {
    const cat = state.catId;
    const sub = state.subcat;

    if (cat === "vijcana-roba") {
      return {
        diams: true,
        diamTitle: "Prečnik / Navoj",
        lengths: sub !== "Matice i navrtke" && sub !== "Podloške",
        standards: true,
        strengths: true,
        materials: true,
      };
    }
    if (cat === "ankeri-tiple-nitne") {
      return {
        diams: true,
        diamTitle: "Prečnik",
        lengths: true,
        standards: false,
        strengths: false,
        materials: true,
      };
    }
    if (cat === "sajle-lanci") {
      return {
        diams: true,
        diamTitle: "Prečnik / Veličina",
        lengths: false,
        standards: true,
        strengths: false,
        materials: true,
      };
    }
    if (cat === "alat-oprema") {
      return {
        diams: sub === "Burgije, boreri i krune",
        diamTitle: "Prečnik burgije",
        lengths: false,
        standards: false,
        strengths: false,
        materials: false,
      };
    }
    if (cat === "okov-galanterija" || cat === "potrosni-materijal") {
      return {
        diams: false,
        diamTitle: "Prečnik / Navoj",
        lengths: false,
        standards: false,
        strengths: false,
        materials: false,
      };
    }

    // "Sve kategorije" (root catalog or global search)
    return {
      diams: false,
      diamTitle: "Prečnik / Navoj",
      lengths: false,
      standards: true,
      strengths: true,
      materials: true,
    };
  }

  function pruneDisallowedFacets(allowed) {
    if (!allowed.diams) state.diams.clear();
    if (!allowed.lengths) state.lenRanges.clear();
    if (!allowed.standards) state.standards.clear();
    if (!allowed.strengths) state.strengths.clear();
    if (!allowed.materials) state.materials.clear();
  }

  function renderSidebarFacets(baseList, allowed = getAllowedFacetsForContext()) {
    const diamCounts = new Map();
    const lenCounts = new Map();
    const stdCounts = new Map();
    const strCounts = new Map();
    const matCounts = new Map();

    baseList.forEach((p) => {
      if (allowed.diams) {
        p._diams.forEach((d) => diamCounts.set(d, (diamCounts.get(d) || 0) + 1));
      }
      if (allowed.lengths) {
        p._lenRanges.forEach((lr) => lenCounts.set(lr, (lenCounts.get(lr) || 0) + 1));
      }
      if (allowed.standards && p.standard) {
        stdCounts.set(p.standard, (stdCounts.get(p.standard) || 0) + 1);
      }
      if (allowed.strengths && p.strength) {
        strCounts.set(p.strength, (strCounts.get(p.strength) || 0) + 1);
      }
      if (allowed.materials && p.material) {
        matCounts.set(p.material, (matCounts.get(p.material) || 0) + 1);
      }
    });

    // 1. Prečnik / Navoj pill grid (context-aware)
    const diamBlock = $("#filter-diam-block");
    const diamContainer = $("#filter-diams");
    const diamHint = $("#filter-diam-hint");
    const diamTitle = $("#filter-diam-title");
    if (diamTitle) {
      diamTitle.textContent = allowed.diamTitle || "Prečnik / Navoj";
    }
    if (diamBlock && diamContainer) {
      const sortedDiams = allowed.diams ? sortDiamLabels([...diamCounts.keys()]) : [];
      if (!allowed.diams || sortedDiams.length === 0) {
        diamBlock.hidden = true;
        diamContainer.innerHTML = "";
        if (diamHint) diamHint.textContent = "";
      } else {
        diamBlock.hidden = false;
        if (diamHint) {
          diamHint.textContent = state.diams.size > 0 ? `${state.diams.size} izabrano` : "";
        }
        diamContainer.innerHTML = sortedDiams
          .map((d) => {
            const cnt = diamCounts.get(d) || 0;
            const act = state.diams.has(d) ? "is-active" : "";
            return `
              <button type="button" class="filter-pill-btn ${act}" data-pill-facet="diams" data-val="${esc(d)}" aria-pressed="${state.diams.has(d)}">
                <span>${esc(d)}</span>
                <small>${cnt}</small>
              </button>`;
          })
          .join("");
      }
    }

    // 2. Dužina pill grid (context-aware)
    const lenBlock = $("#filter-len-block");
    const lenContainer = $("#filter-lengths");
    if (lenBlock && lenContainer) {
      const activeBuckets = allowed.lengths
        ? LENGTH_BUCKETS.filter((b) => (lenCounts.get(b) || 0) > 0)
        : [];
      if (!allowed.lengths || activeBuckets.length === 0) {
        lenBlock.hidden = true;
        lenContainer.innerHTML = "";
      } else {
        lenBlock.hidden = false;
        lenContainer.innerHTML = activeBuckets
          .map((b) => {
            const cnt = lenCounts.get(b) || 0;
            const act = state.lenRanges.has(b) ? "is-active" : "";
            return `
              <button type="button" class="filter-pill-btn is-len ${act}" data-pill-facet="lenRanges" data-val="${esc(b)}" aria-pressed="${state.lenRanges.has(b)}">
                <span>${esc(b)}</span>
                <small>${cnt}</small>
              </button>`;
          })
          .join("");
      }
    }

    // 3. Checkbox groups: Standard, Klasa čvrstoće, Materijal
    const renderCheckGroup = (blockSel, listSel, isAllowed, countsMap, selectedSet, facetType) => {
      const block = $(blockSel);
      const container = $(listSel);
      if (!block || !container) return;
      if (!isAllowed) {
        block.hidden = true;
        container.innerHTML = "";
        return;
      }
      const entries = [...countsMap.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
      if (entries.length === 0) {
        block.hidden = true;
        container.innerHTML = "";
        return;
      }
      block.hidden = false;
      container.innerHTML = entries
        .map(([val, cnt]) => {
          const checked = selectedSet.has(val) ? "checked" : "";
          return `
            <label class="filter-check-item">
              <input type="checkbox" data-facet="${escapeAttr(facetType)}" value="${escapeAttr(val)}" ${checked} />
              <span>${esc(val)} <small class="filter-cat-count">(${cnt})</small></span>
            </label>`;
        })
        .join("");
    };

    renderCheckGroup("#filter-std-block", "#filter-standards", allowed.standards, stdCounts, state.standards, "standards");
    renderCheckGroup("#filter-str-block", "#filter-strengths", allowed.strengths, strCounts, state.strengths, "strengths");
    renderCheckGroup("#filter-mat-block", "#filter-materials", allowed.materials, matCounts, state.materials, "materials");
  }

  function renderCatalogView() {
    if (!catalog) return;

    const allowedFacets = getAllowedFacetsForContext();
    pruneDisallowedFacets(allowedFacets);

    const cat = state.catId ? catMap.get(state.catId) : null;
    const bc = $("#catalog-breadcrumbs");
    const titleEl = $("#catalog-title");
    const subEl = $("#catalog-subtitle");

    if (bc) {
      let bcHtml = `<button type="button" data-nav="pocetna">Početna</button> / <button type="button" data-nav="katalog-all">Katalog</button>`;
      if (cat) bcHtml += ` / <button type="button" data-cat="${esc(cat.id)}">${esc(cat.name)}</button>`;
      if (state.subcat) bcHtml += ` / <span>${esc(state.subcat)}</span>`;
      if (state.matrixActiveFilter) bcHtml += ` / <span>${esc(state.matrixActiveFilter.label)}</span>`;
      bc.innerHTML = bcHtml;
    }

    if (titleEl) {
      if (state.search) titleEl.textContent = `Pretraga: „${state.search}“`;
      else if (state.matrixActiveFilter) titleEl.textContent = `${cat ? cat.name : "Vijčana roba"} — ${state.matrixActiveFilter.label}`;
      else if (state.subcat) titleEl.textContent = state.subcat;
      else if (cat) titleEl.textContent = cat.name;
      else titleEl.textContent = "Kompletan katalog proizvoda";
    }

    if (subEl) {
      subEl.textContent = cat
        ? `Pregled artikala i dimenzija iz kategorije ${cat.name}.`
        : "Svi artikli iz ponude TR. Šaraf Bijeljina na jednom mjestu.";
    }

    renderDinNavigator();
    buildSidebarCategories();
    renderSubcatControls();

    const baseList = getBaseFilteredProducts();
    renderSidebarFacets(baseList, allowedFacets);

    const filtered = sortProducts(applyFacetFilters(baseList));
    const total = filtered.length;
    const totalPages = Math.max(1, Math.ceil(total / PER_PAGE));
    if (state.page > totalPages) state.page = totalPages;

    const startIdx = (state.page - 1) * PER_PAGE;
    const pageItems = filtered.slice(startIdx, startIdx + PER_PAGE);

    const counter = $("#results-counter");
    if (counter) {
      const fromN = total === 0 ? 0 : startIdx + 1;
      const toN = Math.min(total, startIdx + PER_PAGE);
      counter.textContent = `Prikazano ${fromN}–${toN} od ${total} artikala`;
    }

    const chips = $("#active-filter-chips");
    if (chips) {
      const chipArr = [];
      if (state.search) chipArr.push(`<button type="button" class="filter-chip" data-clear="search">Pretraga: ${esc(state.search)} ×</button>`);
      if (state.subcat) chipArr.push(`<button type="button" class="filter-chip" data-clear="subcat">${esc(state.subcat)} ×</button>`);
      if (state.matrixActiveFilter) {
        chipArr.push(`<button type="button" class="filter-chip is-nav-chip" data-clear="matrix">Standard: ${esc(state.matrixActiveFilter.label)} ×</button>`);
      }
      state.diams.forEach((v) => chipArr.push(`<button type="button" class="filter-chip" data-clear-facet="diams" data-val="${esc(v)}">Prečnik ${esc(v)} ×</button>`));
      state.lenRanges.forEach((v) => chipArr.push(`<button type="button" class="filter-chip" data-clear-facet="lenRanges" data-val="${esc(v)}">Dužina ${esc(v)} ×</button>`));
      state.standards.forEach((v) => chipArr.push(`<button type="button" class="filter-chip" data-clear-facet="standards" data-val="${esc(v)}">${esc(v)} ×</button>`));
      state.strengths.forEach((v) => chipArr.push(`<button type="button" class="filter-chip" data-clear-facet="strengths" data-val="${esc(v)}">Kvalitet ${esc(v)} ×</button>`));
      state.materials.forEach((v) => chipArr.push(`<button type="button" class="filter-chip" data-clear-facet="materials" data-val="${esc(v)}">${esc(v)} ×</button>`));
      if (chipArr.length > 0) {
        chipArr.push(`<button type="button" class="filter-chip-reset" id="chips-reset-all">Poništi sve filtere</button>`);
      }
      chips.innerHTML = chipArr.join("");
    }

    const grid = $("#catalog-results");
    if (grid) {
      grid.classList.toggle("is-list", state.viewMode === "list");
      if (pageItems.length === 0) {
        grid.innerHTML = `
          <div class="empty-state">
            <strong>Nema artikala koji odgovaraju zadatim filterima.</strong>
            <p>Pokušajte sa drugačijom dimenzijom ili poništite aktivne filtere.</p>
            <button type="button" class="btn btn-primary" id="empty-reset-btn">Poništi sve filtere</button>
          </div>`;
      } else {
        grid.innerHTML = pageItems.map((p) => renderProductCard(p)).join("");
      }
    }

    renderPagination(totalPages);
  }

  function renderPagination(totalPages) {
    const el = $("#catalog-pagination");
    if (!el) return;
    if (totalPages <= 1) {
      el.innerHTML = "";
      return;
    }

    const btns = [];
    if (state.page > 1) {
      btns.push(`<button type="button" class="page-btn" data-page="${state.page - 1}">← Prethodna</button>`);
    }

    const pages = new Set([1, totalPages, state.page, state.page - 1, state.page + 1]);
    const sorted = [...pages].filter((n) => n >= 1 && n <= totalPages).sort((a, b) => a - b);
    let prev = 0;
    sorted.forEach((n) => {
      if (n - prev > 1) btns.push(`<span class="muted-note">…</span>`);
      btns.push(`<button type="button" class="page-btn ${n === state.page ? "is-active" : ""}" data-page="${n}">${n}</button>`);
      prev = n;
    });

    if (state.page < totalPages) {
      btns.push(`<button type="button" class="page-btn" data-page="${state.page + 1}">Sljedeća →</button>`);
    }
    el.innerHTML = btns.join("");
  }

  /* ==================== LIVE SEARCH ==================== */
  function renderSearchDropdown(query) {
    const dd = $("#search-dropdown");
    const clearBtn = $("#search-clear");
    if (!dd) return;
    const cleanQuery = sanitizeText(query, MAX_SEARCH_LEN);
    if (clearBtn) clearBtn.hidden = !cleanQuery;

    const qNorm = norm(cleanQuery);
    const qCompact = compactNorm(cleanQuery);
    if (!qNorm || qNorm.length < 2 || !catalog) {
      dd.hidden = true;
      dd.innerHTML = "";
      return;
    }

    const matches = catalog.products
      .filter((p) => p._normText.includes(qNorm) || p._compactText.includes(qCompact) || p._varCompact.includes(qCompact))
      .slice(0, 8);

    if (matches.length === 0) {
      dd.innerHTML = `<div class="search-all-btn">Nema direktnih poklapanja za „${esc(cleanQuery)}“</div>`;
      dd.hidden = false;
      return;
    }

    dd.innerHTML =
      matches
        .map(
          (p) => `
        <button type="button" class="search-hit" data-product-id="${escapeAttr(p.id)}">
          <img class="search-hit-img" src="${escapeAttr(getImgSrc(p.imgKey))}" alt="" width="440" height="330" loading="lazy" decoding="async" />
          <span class="search-hit-info">
            <span class="search-hit-title">${esc(p.name)}</span>
            <span class="search-hit-meta">${esc(p.subcat)} · ${p.variations.length} dim.</span>
          </span>
        </button>`
        )
        .join("") +
      `<button type="button" class="search-all-btn" id="search-view-all">Prikaži sve rezultate u katalogu →</button>`;
    dd.hidden = false;
  }

  /* ==================== VERIFIED DIN SCHEMATIC RENDERER ==================== */
  function renderDinSchematic(product, variation) {
    const std = product.dinDraw || "";
    const rawD = variation && variation.d != null ? Number(variation.d) : NaN;
    const rawL = variation && variation.l != null ? Number(variation.l) : NaN;
    const dVal = Number.isFinite(rawD) && rawD > 0 ? rawD : null;
    const lVal = Number.isFinite(rawL) && rawL > 0 ? rawL : null;
    const dTxt = dVal ? `M${fmtNum(dVal)}` : "d";
    const lTxt = lVal ? `${fmtNum(lVal)} mm` : "L";

    let svgShape = "";
    const rows = [];

    if (std === "DIN 933" || std === "DIN 931") {
      // Hex bolt: DIN 933 full thread vs DIN 931 partial thread
      const isFull = std === "DIN 933";
      const sVal = dVal && DIN_WRENCH_HEX[dVal] ? `${fmtNum(DIN_WRENCH_HEX[dVal])} mm` : null;
      const kVal = dVal && DIN_HEX_HEAD_K[dVal] ? `${fmtNum(DIN_HEX_HEAD_K[dVal])} mm` : null;
      const bNum = !isFull && dVal && lVal
        ? (lVal <= 125 ? 2 * dVal + 6 : (lVal <= 200 ? 2 * dVal + 12 : 2 * dVal + 25))
        : null;
      const hasValidB = Boolean(bNum && lVal && bNum < lVal);

      if (dVal) rows.push(["Nominalni prečnik (d)", dTxt]);
      if (lVal) rows.push(["Dužina vijka (L)", lTxt]);
      if (sVal) rows.push(["Širina ključa (s, DIN)", sVal]);
      if (kVal) rows.push(["Visina glave (k)", kVal]);
      if (hasValidB) rows.push(["Nominalna dužina navoja (b)", `${bNum} mm`]);

      const threadStartX = isFull
        ? 108
        : (hasValidB ? Math.round(268 - 165 * Math.min(0.75, Math.max(0.28, bNum / lVal))) : 176);
      const ticks = [];
      for (let tx = threadStartX; tx <= 262; tx += 12) {
        ticks.push(`M${tx},64 L${tx},96`);
      }
      const isoNote = dVal && [10, 12, 14, 22].includes(dVal) ? " (DIN ≠ ISO na M10/12/14/22)" : "";

      svgShape = `
        <svg viewBox="0 0 360 165" width="320" height="145" aria-label="Tehnički prikaz ${esc(std)}">
          <g fill="none" stroke="#0a2e47" stroke-width="2" stroke-linejoin="round">
            <rect x="65" y="42" width="38" height="76" fill="#eef4fa" />
            <line x1="65" y1="62" x2="103" y2="62" />
            <line x1="65" y1="98" x2="103" y2="98" />
            <rect x="103" y="64" width="165" height="32" fill="#f8fafc" />
            <path d="${ticks.join(" ")}" stroke="#125488" stroke-width="1.2" />
          </g>
          <g stroke="#c97a16" stroke-width="1.2" font-family="IBM Plex Mono, monospace" font-size="11" fill="#0a2e47">
            <line x1="103" y1="26" x2="268" y2="26" />
            <line x1="103" y1="20" x2="103" y2="40" />
            <line x1="268" y1="20" x2="268" y2="62" />
            <text x="185" y="20" stroke="none" text-anchor="middle" font-weight="600">L = ${esc(lTxt)}</text>
            <line x1="286" y1="64" x2="286" y2="96" />
            <text x="294" y="84" stroke="none" font-weight="600">${esc(dTxt)}</text>
            <text x="180" y="138" stroke="none" text-anchor="middle" font-size="10">${isFull ? "Puni navoj (DIN 933)" : "Delimični navoj (DIN 931)"}${sVal ? ` · s=${esc(sVal)}${isoNote}` : ""}</text>
          </g>
        </svg>`;
    } else if (std === "DIN 912") {
      // Socket cap screw with hex recess (k = d = 32px, dk ≈ 1.625*d = 52px)
      const spec = dVal && DIN_ALLEN_912[dVal] ? DIN_ALLEN_912[dVal] : null;
      if (dVal) rows.push(["Nominalni prečnik (d)", dTxt]);
      if (lVal) rows.push(["Dužina vijka (L)", lTxt]);
      if (spec) {
        rows.push(["Imbus ključ (s)", `${fmtNum(spec.s)} mm`]);
        rows.push(["Prečnik glave (dk)", `${fmtNum(spec.dk)} mm`]);
        rows.push(["Visina glave (k)", `${fmtNum(spec.k)} mm`]);
      }

      svgShape = `
        <svg viewBox="0 0 360 165" width="320" height="145" aria-label="Tehnički prikaz DIN 912">
          <g fill="none" stroke="#0a2e47" stroke-width="2" stroke-linejoin="round">
            <rect x="76" y="54" width="32" height="52" rx="2" fill="#eef4fa" />
            <line x1="76" y1="70" x2="96" y2="70" stroke="#125488" stroke-dasharray="3 3" />
            <line x1="76" y1="90" x2="96" y2="90" stroke="#125488" stroke-dasharray="3 3" />
            <line x1="96" y1="70" x2="96" y2="90" stroke="#125488" stroke-dasharray="3 3" />
            <rect x="108" y="64" width="160" height="32" fill="#f8fafc" />
            <path d="M150,64 L150,96 M164,64 L164,96 M178,64 L178,96 M192,64 L192,96 M206,64 L206,96 M220,64 L220,96 M234,64 L234,96 M248,64 L248,96 M262,64 L262,96" stroke="#125488" stroke-width="1.2" />
          </g>
          <g stroke="#c97a16" stroke-width="1.2" font-family="IBM Plex Mono, monospace" font-size="11" fill="#0a2e47">
            <line x1="108" y1="26" x2="268" y2="26" />
            <line x1="108" y1="20" x2="108" y2="52" />
            <line x1="268" y1="20" x2="268" y2="62" />
            <text x="188" y="20" stroke="none" text-anchor="middle" font-weight="600">L = ${esc(lTxt)}</text>
            <text x="282" y="84" stroke="none" font-weight="600">${esc(dTxt)}</text>
            ${spec ? `<text x="180" y="138" stroke="none" text-anchor="middle" font-weight="600">s=${fmtNum(spec.s)} mm · dk=${fmtNum(spec.dk)} mm · k=${fmtNum(spec.k)} mm</text>` : ""}
          </g>
        </svg>`;
    } else if (std === "DIN 7991" || std === "DIN 965") {
      // Exact 90-deg (45-deg/side) countersunk head: d=32 (y=64..96), dk=64 (y=48..112), k=16 (x=96..112)
      const isHexSocket = std === "DIN 7991";
      const spec = dVal ? (isHexSocket ? DIN_ALLEN_7991[dVal] : DIN_PH_965[dVal]) : null;
      if (dVal) rows.push(["Nominalni prečnik (d)", dTxt]);
      if (lVal) rows.push(["Ukupna dužina (L)", lTxt]);
      if (spec) {
        if (isHexSocket) {
          rows.push(["Imbus ključ (s)", `${fmtNum(spec.s)} mm`]);
          rows.push(["Prečnik glave (dk)", `${fmtNum(spec.dk)} mm`]);
        } else {
          rows.push(["Odvijač / Krst (DIN 965)", spec.ph]);
          rows.push(["Prečnik glave (dk, DIN 965)", `${fmtNum(spec.dk)} mm`]);
        }
        rows.push(["Visina glave (k)", `${fmtNum(spec.k)} mm (ugao 90°)`]);
      }

      const driveMarks = isHexSocket
        ? `<line x1="96" y1="71" x2="108" y2="71" stroke="#125488" stroke-dasharray="3 2" /><line x1="96" y1="89" x2="108" y2="89" stroke="#125488" stroke-dasharray="3 2" /><line x1="108" y1="71" x2="108" y2="89" stroke="#125488" stroke-dasharray="3 2" />`
        : `<line x1="96" y1="72" x2="108" y2="80" stroke="#125488" stroke-dasharray="3 2" /><line x1="96" y1="88" x2="108" y2="80" stroke="#125488" stroke-dasharray="3 2" />`;
      const threadPath = isHexSocket
        ? "M138,64 L138,96 M152,64 L152,96 M166,64 L166,96 M180,64 L180,96 M194,64 L194,96 M208,64 L208,96 M222,64 L222,96 M236,64 L236,96 M250,64 L250,96 M262,64 L262,96"
        : "M122,64 L122,96 M136,64 L136,96 M150,64 L150,96 M164,64 L164,96 M178,64 L178,96 M192,64 L192,96 M206,64 L206,96 M220,64 L220,96 M234,64 L234,96 M248,64 L248,96 M262,64 L262,96";

      svgShape = `
        <svg viewBox="0 0 360 165" width="320" height="145" aria-label="Tehnički prikaz ${esc(std)}">
          <g fill="none" stroke="#0a2e47" stroke-width="2" stroke-linejoin="round">
            <polygon points="96,48 112,64 112,96 96,112" fill="#eef4fa" />
            ${driveMarks}
            <rect x="112" y="64" width="156" height="32" fill="#f8fafc" />
            <path d="${threadPath}" stroke="#125488" stroke-width="1.2" />
          </g>
          <g stroke="#c97a16" stroke-width="1.2" font-family="IBM Plex Mono, monospace" font-size="11" fill="#0a2e47">
            <line x1="96" y1="24" x2="268" y2="24" />
            <line x1="96" y1="18" x2="96" y2="46" />
            <line x1="268" y1="18" x2="268" y2="62" />
            <text x="182" y="18" stroke="none" text-anchor="middle" font-weight="600">L = ${esc(lTxt)}</text>
            <text x="280" y="84" stroke="none" font-weight="600">${esc(dTxt)}</text>
            <text x="180" y="142" stroke="none" text-anchor="middle" font-size="10">${isHexSocket ? "Upuštena glava 90° + imbus (DIN 7991)" : "Upuštena glava 90° + krstasti (DIN 965)"}${spec ? (isHexSocket ? ` · s=${esc(fmtNum(spec.s))}` : ` · ${esc(spec.ph)}`) : ""}</text>
          </g>
        </svg>`;
    } else if (std === "DIN 934" || std === "DIN 985") {
      // True regular hexagon front view (R=46, e=92, s≈80) + matching side view e=92 + crimped DIN 985 collar
      const isLock = std === "DIN 985";
      const sVal = dVal && DIN_WRENCH_HEX[dVal] ? `${fmtNum(DIN_WRENCH_HEX[dVal])} mm` : null;
      const m934 = !isLock && dVal && DIN_NUT_934[dVal] ? DIN_NUT_934[dVal] : null;
      const lockSpec = isLock && dVal && DIN_NUT_985[dVal] ? DIN_NUT_985[dVal] : null;
      const isoNote = dVal && [10, 12, 14, 22].includes(dVal) ? " (DIN ≠ ISO)" : "";

      if (dVal) rows.push(["Navoj (d)", dTxt]);
      if (sVal) rows.push(["Širina ključa (s, DIN)", sVal]);
      if (m934) rows.push(["Visina matice (m, DIN 934)", `${fmtNum(m934)} mm`]);
      if (lockSpec) {
        rows.push(["Visina šestougaonog dijela (m)", `${fmtNum(lockSpec.m)} mm`]);
        rows.push(["Ukupna visina sa prstenom (h)", `${fmtNum(lockSpec.h)} mm`]);
      }

      const lockCollar = isLock
        ? `<path d="M256,42 L265,42 Q272,42 272,50 L272,106 Q272,114 265,114 L256,114 Z" fill="#dbe9f7" stroke="#0a2e47" stroke-width="2" /><rect x="258" y="54" width="11" height="48" rx="3" fill="#125488" opacity="0.3" />`
        : "";

      svgShape = `
        <svg viewBox="0 0 360 165" width="320" height="145" aria-label="Tehnički prikaz ${esc(std)}">
          <g fill="none" stroke="#0a2e47" stroke-width="2" stroke-linejoin="round">
            <polygon points="105,38 151,38 174,78 151,118 105,118 82,78" fill="#eef4fa" />
            <circle cx="128" cy="78" r="20" fill="#ffffff" />
            <circle cx="128" cy="78" r="24" stroke="#125488" stroke-width="1.2" stroke-dasharray="4 3" />
            <rect x="218" y="32" width="38" height="92" fill="#eef4fa" />
            <line x1="218" y1="55" x2="256" y2="55" />
            <line x1="218" y1="101" x2="256" y2="101" />
            ${lockCollar}
          </g>
          <g font-family="IBM Plex Mono, monospace" font-size="11" fill="#0a2e47">
            <text x="180" y="148" text-anchor="middle" font-weight="600">${esc(dTxt)}${sVal ? ` · ključ ${esc(sVal)}${isoNote}` : ""}${isLock ? " · poliamidni prsten" : ""}</text>
          </g>
        </svg>`;
    } else if (std === "DIN 125" || std === "DIN 9021") {
      // Standard washer DIN 125 (d2 ≈ 2d) vs wide fender washer DIN 9021 (d2 ≈ 3d)
      const isWide = std === "DIN 9021";
      const wSpec = dVal ? (isWide ? DIN_WASHER_9021[dVal] : DIN_WASHER_125[dVal]) : null;
      if (dVal) rows.push(["Za vijak", dTxt]);
      if (wSpec) {
        rows.push(["Unutrašnji prečnik (d1)", `${fmtNum(wSpec.d1)} mm`]);
        rows.push(["Spoljašnji prečnik (d2)", `${fmtNum(wSpec.d2)} mm`]);
        rows.push(["Debljina (h)", `${fmtNum(wSpec.h)} mm`]);
      }

      const rOut = isWide ? 48 : 40;
      const rIn = isWide ? 16 : 20;
      const sideH = rOut * 2;
      const sideTop = 82 - rOut;

      svgShape = `
        <svg viewBox="0 0 360 165" width="320" height="145" aria-label="Tehnički prikaz ${esc(std)}">
          <g fill="none" stroke="#0a2e47" stroke-width="2">
            <circle cx="140" cy="82" r="${rOut}" fill="#eef4fa" />
            <circle cx="140" cy="82" r="${rIn}" fill="#ffffff" />
            <rect x="235" y="${sideTop}" width="12" height="${sideH}" fill="#eef4fa" />
            <line x1="235" y1="${82 - rIn}" x2="247" y2="${82 - rIn}" stroke="#125488" />
            <line x1="235" y1="${82 + rIn}" x2="247" y2="${82 + rIn}" stroke="#125488" />
          </g>
          <g font-family="IBM Plex Mono, monospace" font-size="11" fill="#0a2e47">
            <text x="140" y="152" text-anchor="middle" font-weight="600">${wSpec ? `d1=${fmtNum(wSpec.d1)} / d2=${fmtNum(wSpec.d2)}` : esc(dTxt)}${isWide ? " (široka 3d)" : ""}</text>
            <text x="241" y="152" text-anchor="middle" font-weight="600">${wSpec ? `h=${fmtNum(wSpec.h)}` : "h"}</text>
          </g>
        </svg>`;
    } else {
      // DIN 975 threaded rod (full length threads)
      if (dVal) rows.push(["Nominalni prečnik (d)", dTxt]);
      if (lVal) rows.push(["Dužina (L)", lTxt]);
      svgShape = `
        <svg viewBox="0 0 360 165" width="320" height="145" aria-label="Tehnički prikaz ${esc(std)}">
          <g fill="none" stroke="#0a2e47" stroke-width="2">
            <rect x="64" y="64" width="232" height="32" rx="2" fill="#eef4fa" />
            <path d="M80,64 L80,96 M96,64 L96,96 M112,64 L112,96 M128,64 L128,96 M144,64 L144,96 M160,64 L160,96 M176,64 L176,96 M192,64 L192,96 M208,64 L208,96 M224,64 L224,96 M240,64 L240,96 M256,64 L256,96 M272,64 L272,96 M288,64 L288,96" stroke="#125488" stroke-width="1.3" />
          </g>
          <g font-family="IBM Plex Mono, monospace" font-size="11" fill="#0a2e47">
            <text x="180" y="42" text-anchor="middle" font-weight="700">Navojna šipka ${esc(std)}</text>
            <text x="180" y="124" text-anchor="middle" font-weight="600">${esc(dTxt)}${lVal ? ` · ${esc(lTxt)}` : ""}</text>
          </g>
        </svg>`;
    }

    const tableHtml =
      rows.length > 0
        ? `<table class="din-dims-table"><tbody>${rows
            .map(([k, v]) => `<tr><th>${esc(k)}</th><td><strong>${esc(v)}</strong></td></tr>`)
            .join("")}</tbody></table>`
        : "";

    return `
      ${svgShape}
      ${tableHtml}
      <div class="din-schematic-note">
        Informativni tehnički prikaz za standard <strong>${esc(std)}</strong>. Za kritične spojeve tačne tolerancije provjerite na pakovanju u prodavnici prije ugradnje.
      </div>`;
  }

  /* ==================== PRODUCT MODAL ==================== */
  function openProductModal(productId, preselectD = null) {
    const p = productMap.get(productId);
    if (!p) return;

    let initialIdx = 0;
    let initialDiamFilter = "all";

    if (preselectD != null && !Number.isNaN(Number(preselectD))) {
      const targetD = Number(preselectD);
      // Prefer exact standard thread (e.g., "M10" before "M10x1") when matching nuts/washers
      let idx = p.variations.findIndex(
        (vr) => vr.d != null && Number(vr.d) === targetD && !/x\d+[,.]\d+/i.test(vr.label || "")
      );
      if (idx < 0) {
        idx = p.variations.findIndex((vr) => vr.d != null && Number(vr.d) === targetD);
      }
      if (idx >= 0) {
        initialIdx = idx;
        if (p.variations.length > 10) {
          initialDiamFilter = String(targetD);
        }
      }
    }

    modalState = {
      productId,
      varIndex: initialIdx,
      diamFilter: initialDiamFilter,
      mediaTab: "photo",
    };

    renderModalContent();
    const backdrop = $("#modal-backdrop");
    backdrop.hidden = false;
    document.body.classList.add("modal-open");
    const modalEl = $("#product-modal");
    if (modalEl) modalEl.scrollTop = 0;
  }

  function closeProductModal() {
    closeLightbox();
    $("#modal-backdrop").hidden = true;
    document.body.classList.remove("modal-open");
    modalState.productId = null;
  }

  function renderModalContent() {
    const p = productMap.get(modalState.productId);
    const body = $("#modal-body");
    if (!p || !body) return;

    const cat = catMap.get(p.catId);
    const v = p.variations[modalState.varIndex] || p.variations[0];
    const hasDin = Boolean(p.dinDraw && VERIFIED_DIN_SET.has(p.dinDraw));
    const driveSpec = getDriveSpec(p, v);

    // Distinct diameters for >10 variations (pre-indexed at init)
    const useDiamFilter = p.variations.length > 10;
    const distinctDiams = useDiamFilter ? (p._distinctDiams || []) : [];

    const visibleVars = p.variations
      .map((vr, idx) => ({ vr, idx }))
      .filter(({ vr }) => modalState.diamFilter === "all" || vr.d === Number(modalState.diamFilter));

    const diamHtml =
      useDiamFilter && distinctDiams.length > 1
        ? `<div class="diam-tabs">
            <button type="button" class="diam-btn ${modalState.diamFilter === "all" ? "is-active" : ""}" data-diam-pick="all">Sve (${p.variations.length})</button>
            ${distinctDiams
              .map(
                (d) =>
                  `<button type="button" class="diam-btn ${String(modalState.diamFilter) === String(d) ? "is-active" : ""}" data-diam-pick="${escapeAttr(d)}">${esc(formatDiamLabel(p, d))}</button>`
              )
              .join("")}
          </div>`
        : "";

    const varPillsHtml = visibleVars
      .map(
        ({ vr, idx }) => `
        <button type="button" class="var-pill ${idx === modalState.varIndex ? "is-active" : ""}" data-var-idx="${idx}">
          ${esc(vr.label)}
        </button>`
      )
      .join("");

    const isDinTab = modalState.mediaTab === "din" && hasDin;
    const imgSrc = getImgSrc(p.imgKey);
    const mediaMainHtml = isDinTab
      ? renderDinSchematic(p, v)
      : `<button type="button" class="modal-photo-trigger" data-open-lightbox="1" aria-label="Uvećaj fotografiju za ${escapeAttr(p.name)}">
          <img src="${escapeAttr(imgSrc)}" alt="${escapeAttr(p.name)}" width="440" height="330" decoding="async" />
          <span class="photo-zoom-hint">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" aria-hidden="true"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/><line x1="11" y1="8" x2="11" y2="14"/><line x1="8" y1="11" x2="14" y2="11"/></svg>
            Uvećaj sliku
          </span>
        </button>`;

    const photoDisclaimerHtml = !isDinTab
      ? `<p class="photo-disclaimer">Fotografija je informativnog karaktera — za tačnog proizvođača i cijenu pošaljite upit ili nas još brže pozovite telefonom.</p>`
      : "";

    const mediaTabsHtml = hasDin
      ? `<div class="media-tabs">
          <button type="button" class="media-tab-btn ${modalState.mediaTab === "photo" ? "is-active" : ""}" data-media-tab="photo">Slika proizvoda</button>
          <button type="button" class="media-tab-btn ${modalState.mediaTab === "din" ? "is-active" : ""}" data-media-tab="din">Tehnički crtež (${esc(p.dinDraw)})</button>
        </div>`
      : "";

    // Wrench / Drive Key Helper Badge right next to selected variant
    const drivePillHtml = driveSpec
      ? `<span class="drive-spec-pill" title="Odgovarajući alat za odabranu dimenziju ${esc(v.label)}">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" aria-hidden="true"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/></svg>
          <span>${esc(driveSpec.label)}:</span>
          <strong>${esc(driveSpec.value)}</strong>
        </span>`
      : "";

    // Diameter-aware precision cross-sells
    const crossList = (p.crossSells || []).map((id) => productMap.get(id)).filter(Boolean);
    const crossWithMatch = crossList.map((cp) => ({
      cp,
      match: getCrossSellMatch(p, v, driveSpec, cp),
    }));
    const hasAnyMatch = crossWithMatch.some((x) => Boolean(x.match));
    const crossHtml =
      crossWithMatch.length > 0
        ? `<div class="cross-sells-section">
            <div class="cross-sells-head">
              <h3 class="cross-sells-title">Preporučena prateća oprema</h3>
              ${
                hasAnyMatch && v && v.d != null
                  ? `<span class="cross-sells-sub">Usklađeno sa dimenzijom <strong>${esc(v.label)}</strong></span>`
                  : ""
              }
            </div>
            <div class="cross-sells-grid">
              ${crossWithMatch
                .map(({ cp, match }) => {
                  const preselectAttr = match ? `data-preselect-d="${esc(match.preselectD)}"` : "";
                  const badgeHtml = match
                    ? `<span class="cross-match-badge">${esc(match.badge)}</span>`
                    : `<span class="cross-sub-hint">${cp.variations.length} dim.</span>`;
                  return `
                    <button type="button" class="cross-card ${match ? "has-match" : ""}" data-product-id="${escapeAttr(cp.id)}" ${preselectAttr}>
                      <img src="${escapeAttr(getImgSrc(cp.imgKey))}" alt="${escapeAttr(cp.name)}" width="440" height="330" loading="lazy" decoding="async" />
                      <div class="cross-card-text">
                        <span class="cross-card-name">${esc(cp.name)}</span>
                        ${badgeHtml}
                      </div>
                    </button>`;
                })
                .join("")}
            </div>
          </div>`
        : "";

    const isMultiVar = p.variations.length > 1;
    const varPickerLabelText = isMultiVar ? "Odaberite dimenziju / varijantu" : "Dostupna varijanta";
    const varCountChip = isMultiVar
      ? `<span class="var-count-chip">${p.variations.length} opcija</span>`
      : "";

    body.innerHTML = `
      <div class="modal-grid">
        <div class="modal-media-col">
          <div class="modal-media-box">${mediaMainHtml}</div>
          ${photoDisclaimerHtml}
          ${mediaTabsHtml}
        </div>
        <div class="modal-info-col">
          <div class="modal-kicker">
            <span class="modal-kicker-cat">${esc(cat ? cat.name : "")}</span>
            <span class="modal-kicker-sep" aria-hidden="true">›</span>
            <span>${esc(p.subcat)}</span>
          </div>
          <h2 class="modal-title" id="modal-product-title">${esc(p.name)}</h2>
          <div class="product-badges">
            ${p.standard ? `<span class="spec-badge is-std">${esc(p.standard)}</span>` : ""}
            ${p.strength ? `<span class="spec-badge is-str">Kvalitet ${esc(p.strength)}</span>` : ""}
            ${p.material ? `<span class="spec-badge ${p._isInox ? "is-inox" : ""}">Zaštita: ${esc(p.material)}</span>` : ""}
          </div>
          <p class="modal-desc">${esc(p.shortDesc)}</p>

          <div class="var-picker-block ${isMultiVar ? "" : "is-single"}">
            <div class="var-picker-head">
              <div class="var-picker-title-row">
                <span class="var-picker-label">${varPickerLabelText}</span>
                ${varCountChip}
              </div>
              ${drivePillHtml}
            </div>
            ${diamHtml}
            <div class="var-pills">${varPillsHtml}</div>
          </div>

          <div class="selected-spec-row">
            <div><span>Šifra (SKU)</span><strong class="spec-sku">${esc(v.sku)}</strong></div>
            <div><span>Varijanta</span><strong>${esc(v.label)}</strong></div>
            <div><span>Jedinica</span><strong>${esc(v.unit || "kom")}</strong></div>
            <div><span>${driveSpec ? esc(driveSpec.label) : (p.standard ? "Standard" : "Grupa")}</span><strong>${esc(driveSpec ? driveSpec.value : (p.standard || p.subcat))}</strong></div>
          </div>

          <div class="modal-actions-row">
            <div class="qty-stepper" aria-label="Odabir količine">
              <button type="button" class="qty-step-btn" data-modal-qty-dec="1" aria-label="Smanji količinu">−</button>
              <input type="number" class="qty-input" id="modal-qty" value="1" min="1" max="${MAX_ITEM_QTY}" aria-label="Količina za upit" />
              <button type="button" class="qty-step-btn" data-modal-qty-inc="1" aria-label="Povećaj količinu">+</button>
            </div>
            <button type="button" class="btn btn-warm btn-lg modal-add-btn" id="modal-add-inquiry">
              <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true"><path d="M9 5H7a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2"/><rect x="9" y="3" width="6" height="4" rx="1"/><line x1="12" y1="11" x2="12" y2="17"/><line x1="9" y1="14" x2="15" y2="14"/></svg>
              <span>Dodaj u listu za upit</span>
            </button>
          </div>
          <div class="modal-shop-note">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>
            <span>Pregled i lično preuzimanje u radnji <strong>TR. Šaraf</strong> (ATC Hala „A“ br. 58, Bijeljina) — za posebne mjere pitajte na pultu.</span>
          </div>
        </div>
      </div>
      ${crossHtml}
    `;
  }

  /* ==================== INTERACTIVE MODAL PHOTO LIGHTBOX ==================== */
  function openLightbox(imgSrc, title) {
    const backdrop = $("#lightbox-backdrop");
    const imgEl = $("#lightbox-img");
    const titleEl = $("#lightbox-title");
    if (!backdrop || !imgEl) return;

    const safeSrc = typeof imgSrc === "string" && SAFE_IMG_PATH_RE.test(imgSrc)
      ? imgSrc
      : "assets/prod-masinski-vijak.webp";
    const safeTitle = sanitizeText(title, 160) || "Fotografija proizvoda";

    imgEl.src = safeSrc;
    imgEl.alt = safeTitle;
    if (titleEl) titleEl.textContent = safeTitle;

    lightboxState.open = true;
    setLightboxZoom(false);
    backdrop.hidden = false;
  }

  function closeLightbox() {
    const backdrop = $("#lightbox-backdrop");
    if (!backdrop || backdrop.hidden) return;
    if (lightboxPanRaf) {
      cancelAnimationFrame(lightboxPanRaf);
      lightboxPanRaf = 0;
      lightboxPendingPan = null;
    }
    lightboxState.open = false;
    setLightboxZoom(false);
    const imgEl = $("#lightbox-img");
    if (imgEl) {
      imgEl.src = BLANK_IMG_URI;
      imgEl.alt = "";
    }
    backdrop.hidden = true;
  }

  function setLightboxZoom(zoomed, originX = 50, originY = 50) {
    const stage = $("#lightbox-stage");
    const imgEl = $("#lightbox-img");
    const btn = $("#lightbox-zoom-btn");
    const lbl = $("#lightbox-zoom-label");
    const hint = $("#lightbox-hint");
    lightboxState.zoomed = Boolean(zoomed);

    if (stage) stage.classList.toggle("is-zoomed", lightboxState.zoomed);
    if (imgEl) {
      imgEl.classList.toggle("is-zoomed", lightboxState.zoomed);
      const x = Math.max(0, Math.min(100, Number(originX) || 50));
      const y = Math.max(0, Math.min(100, Number(originY) || 50));
      imgEl.style.transformOrigin = lightboxState.zoomed ? `${x.toFixed(1)}% ${y.toFixed(1)}%` : "50% 50%";
    }
    if (btn) btn.setAttribute("aria-pressed", String(lightboxState.zoomed));
    if (lbl) lbl.textContent = lightboxState.zoomed ? "1× Vrati" : "2× Zum";
    if (hint) {
      hint.textContent = lightboxState.zoomed
        ? "Pomjerajte kursor po slici za pregled detalja · klik za povratak"
        : "Kliknite na sliku za 2× uvećanje i pomeranje";
    }
  }

  /* ==================== INQUIRY LIST DRAWER ==================== */
  function updateInquiryBadge() {
    const el = $("#inquiry-count");
    if (el) {
      const total = inquiryItems.reduce((s, x) => s + (Number.isFinite(Number(x.qty)) ? Math.floor(Number(x.qty)) : 0), 0);
      el.textContent = String(total);
    }
  }

  function addToInquiry(product, variation, qty) {
    const safeQty = Math.min(MAX_ITEM_QTY, Math.max(1, Math.floor(Number(qty) || 1)));
    const sku = sanitizeText(variation.sku, 64);
    const name = sanitizeText(product.name, 160);
    const label = sanitizeText(variation.label, 80) || "Standard";
    const unit = sanitizeText(variation.unit || "kom", 24) || "kom";
    if (!sku || !name) return;

    const existing = inquiryItems.find((i) => i.sku === sku);
    if (existing) {
      existing.qty = Math.min(MAX_ITEM_QTY, existing.qty + safeQty);
    } else {
      if (inquiryItems.length >= MAX_INQUIRY_ITEMS) {
        showToast(`Lista za upit može sadržati najviše ${MAX_INQUIRY_ITEMS} artikala.`);
        return;
      }
      inquiryItems.push({ sku, name, label, unit, qty: safeQty });
    }
    saveInquiry();
    showToast(`Dodano u listu: ${name} (${label})`);
  }

  function loadInquiryCustomer() {
    try {
      const raw = localStorage.getItem(CUSTOMER_STORAGE_KEY);
      if (!raw || raw.length > 4096) return null;
      const obj = JSON.parse(raw);
      if (!obj || typeof obj !== "object" || Array.isArray(obj)) return null;
      return {
        name: sanitizeText(obj.name, 100),
        phone: sanitizeText(obj.phone, 40),
        city: sanitizeText(obj.city, 80),
        email: sanitizeText(obj.email, 120),
      };
    } catch {
      return null;
    }
  }

  function saveInquiryCustomer(customer) {
    try {
      localStorage.setItem(CUSTOMER_STORAGE_KEY, JSON.stringify(customer));
    } catch {
      // Ignore storage quota errors
    }
  }

  function hydrateInquiryCustomer() {
    const saved = loadInquiryCustomer();
    if (!saved) return;
    if ($("#inq-name") && saved.name) $("#inq-name").value = saved.name;
    if ($("#inq-phone") && saved.phone) $("#inq-phone").value = saved.phone;
    if ($("#inq-city") && saved.city) $("#inq-city").value = saved.city;
    if ($("#inq-email") && saved.email) $("#inq-email").value = saved.email;
  }

  function readAndValidateInquiryCustomer() {
    const nameEl = $("#inq-name");
    const phoneEl = $("#inq-phone");
    const cityEl = $("#inq-city");
    const emailEl = $("#inq-email");
    const errEl = $("#inquiry-form-error");

    const name = sanitizeText(nameEl ? nameEl.value : "", 100);
    const phone = sanitizeText(phoneEl ? phoneEl.value : "", 40);
    const city = sanitizeText(cityEl ? cityEl.value : "", 80);
    const email = sanitizeText(emailEl ? emailEl.value : "", 120);

    [nameEl, phoneEl, cityEl].forEach((el) => {
      if (el) el.classList.remove("is-invalid");
    });
    if (errEl) {
      errEl.textContent = "";
      errEl.hidden = true;
    }

    const missingLabels = [];
    let firstInvalid = null;
    if (!name) {
      missingLabels.push("Ime i prezime");
      if (nameEl) {
        nameEl.classList.add("is-invalid");
        firstInvalid = firstInvalid || nameEl;
      }
    }
    if (!phone) {
      missingLabels.push("Broj telefona");
      if (phoneEl) {
        phoneEl.classList.add("is-invalid");
        firstInvalid = firstInvalid || phoneEl;
      }
    }
    if (!city) {
      missingLabels.push("Mesto");
      if (cityEl) {
        cityEl.classList.add("is-invalid");
        firstInvalid = firstInvalid || cityEl;
      }
    }

    if (missingLabels.length > 0) {
      if (errEl) {
        errEl.textContent = `Molimo popunite obavezna polja: ${missingLabels.join(", ")}.`;
        errEl.hidden = false;
        errEl.scrollIntoView({ block: "nearest", behavior: "smooth" });
      }
      if (firstInvalid) firstInvalid.focus();
      return null;
    }

    const customer = { name, phone, city, email };
    saveInquiryCustomer(customer);
    return customer;
  }

  function buildInquiryText(customer) {
    const lines = [
      "UPIT ZA PONUDU — TR. ŠARAF BIJELJINA",
      "------------------------------------",
    ];
    if (customer) {
      lines.push(`Kupac: ${customer.name}`);
      lines.push(`Telefon: ${customer.phone}`);
      lines.push(`Mesto: ${customer.city}`);
      if (customer.email) lines.push(`E-mail: ${customer.email}`);
      lines.push("");
    }
    lines.push("SPISAK ARTIKALA:");
    inquiryItems.forEach((it, i) => {
      lines.push(`${i + 1}. ${it.name} — ${it.label} | Količina: ${it.qty} (${it.unit}) [${it.sku}]`);
    });
    return lines.join("\n");
  }

  function renderInquiryDrawer() {
    const body = $("#inquiry-list-body");
    const foot = $("#inquiry-foot");
    const form = $("#inquiry-customer-form");
    const errEl = $("#inquiry-form-error");
    if (!body) return;

    if (errEl) {
      errEl.textContent = "";
      errEl.hidden = true;
    }

    if (inquiryItems.length === 0) {
      body.innerHTML = `<div class="empty-state"><p>Vaša lista za upit je trenutno prazna.</p><p class="muted-note">Odaberite artikle iz kataloga i kliknite „Dodaj u listu za upit“.</p></div>`;
      if (form) form.hidden = true;
      if (foot) foot.hidden = true;
      return;
    }

    if (form) form.hidden = false;
    if (foot) foot.hidden = false;
    body.innerHTML = inquiryItems
      .map(
        (item, idx) => `
        <div class="inquiry-item">
          <div>
            <div class="inquiry-item-title">${esc(item.name)}</div>
            <div class="inquiry-item-meta">${esc(item.sku)} · ${esc(item.label)} (${esc(item.unit)})</div>
          </div>
          <div class="inquiry-item-ctrl">
            <button type="button" class="btn btn-sm btn-outline" data-inq-dec="${esc(idx)}" aria-label="Smanji">−</button>
            <strong>${esc(item.qty)}</strong>
            <button type="button" class="btn btn-sm btn-outline" data-inq-inc="${esc(idx)}" aria-label="Povećaj">+</button>
            <button type="button" class="btn btn-sm btn-ghost" data-inq-del="${esc(idx)}" aria-label="Ukloni">×</button>
          </div>
        </div>`
      )
      .join("");
  }

  function openInquiryDrawer() {
    renderInquiryDrawer();
    $("#inquiry-backdrop").hidden = false;
    $("#inquiry-drawer").hidden = false;
  }

  function closeInquiryDrawer() {
    $("#inquiry-backdrop").hidden = true;
    $("#inquiry-drawer").hidden = true;
  }

  function openMobileNav() {
    $("#mobile-nav-backdrop").hidden = false;
    $("#mobile-nav-drawer").hidden = false;
    $("#mobile-menu-toggle")?.setAttribute("aria-expanded", "true");
  }

  function closeMobileNav() {
    $("#mobile-nav-backdrop").hidden = true;
    $("#mobile-nav-drawer").hidden = true;
    $("#mobile-menu-toggle")?.setAttribute("aria-expanded", "false");
  }

  function openMobileSidebar() {
    $("#sidebar-backdrop").hidden = false;
    $("#catalog-sidebar")?.classList.add("is-open");
  }

  function closeMobileSidebar() {
    $("#sidebar-backdrop").hidden = true;
    $("#catalog-sidebar")?.classList.remove("is-open");
  }

  /* ==================== GLOBAL EVENT WIRING ==================== */
  function bindGlobalEvents() {
    // Delegated click handler
    document.addEventListener("click", (e) => {
      const target = e.target;

      // Lightbox controls (highest z-index priority)
      if (target.closest("#lightbox-close-btn") || target === $("#lightbox-backdrop")) {
        closeLightbox();
        return;
      }
      if (target.closest("#lightbox-zoom-btn")) {
        setLightboxZoom(!lightboxState.zoomed, 50, 50);
        return;
      }
      if (target.closest("#lightbox-stage")) {
        const stage = $("#lightbox-stage");
        if (stage) {
          const rect = stage.getBoundingClientRect();
          const xPct = Math.max(0, Math.min(100, ((e.clientX - rect.left) / rect.width) * 100));
          const yPct = Math.max(0, Math.min(100, ((e.clientY - rect.top) / rect.height) * 100));
          setLightboxZoom(!lightboxState.zoomed, xPct, yPct);
        }
        return;
      }

      // Open lightbox from modal photo
      if (target.closest("[data-open-lightbox]")) {
        const p = productMap.get(modalState.productId);
        if (p) openLightbox(getImgSrc(p.imgKey), p.name);
        return;
      }

      // DIN & INOX Navigator interactions
      if (target.closest("#din-collapse-toggle")) {
        state.navigatorOpen = !state.navigatorOpen;
        renderDinNavigator();
        return;
      }
      if (target.closest("#din-mode-toggle")) {
        state.navigatorMode = state.navigatorMode === "tabs" ? "all" : "tabs";
        renderDinNavigator();
        return;
      }
      const navFamBtn = target.closest("[data-nav-family]");
      if (navFamBtn) {
        const famId = navFamBtn.dataset.navFamily;
        state.matrixFamily = famId;
        const fam = DIN_NAV_FAMILIES.find((f) => f.id === famId);
        if (fam && fam._tabs && fam._tabs.length > 0) {
          if (!matrixRowTabs[famId]) matrixRowTabs[famId] = fam._tabs[0].id;
          state.matrixTab = matrixRowTabs[famId];
        }
        renderDinNavigator();
        return;
      }
      const navTabBtn = target.closest("[data-nav-tab]");
      if (navTabBtn) {
        const famId = navTabBtn.dataset.navFam;
        const tabId = navTabBtn.dataset.navTab;
        if (famId) {
          matrixRowTabs[famId] = tabId;
          state.matrixFamily = famId;
        }
        state.matrixTab = tabId;
        renderDinNavigator();
        return;
      }
      const navApplyBtn = target.closest("[data-nav-apply]");
      if (navApplyBtn) {
        applyDinNavigatorTab(navApplyBtn.dataset.navApply, null);
        return;
      }
      const navDiamBtn = target.closest("[data-nav-diam]");
      if (navDiamBtn) {
        applyDinNavigatorTab(navDiamBtn.dataset.navTabId, navDiamBtn.dataset.navDiam);
        return;
      }

      // Catalog load retry button
      if (target.closest("[data-catalog-retry]")) {
        location.reload();
        return;
      }

      // Sidebar pill facets (Prečnik / Dužina)
      const pillFacetBtn = target.closest("[data-pill-facet]");
      if (pillFacetBtn) {
        const set = getFacetSet(pillFacetBtn.dataset.pillFacet);
        const val = pillFacetBtn.dataset.val;
        if (set && val != null) {
          if (set.has(val)) set.delete(val);
          else set.add(val);
          state.page = 1;
          renderCatalogView();
        }
        return;
      }

      // Search hit / view all
      const searchAllBtn = target.closest("#search-view-all");
      if (searchAllBtn) {
        runGlobalSearch($("#global-search")?.value || "");
        return;
      }

      // Nav routes
      const navBtn = target.closest("[data-nav]");
      if (navBtn) {
        if (navBtn.tagName === "A") e.preventDefault();
        const dest = navBtn.dataset.nav;
        if (dest === "katalog-all") {
          state.search = "";
          if ($("#global-search")) $("#global-search").value = "";
          if ($("#search-clear")) $("#search-clear").hidden = true;
          openCategory(null, null);
        } else {
          setView(dest);
        }
        return;
      }

      // Hero open full catalog
      if (target.closest("#hero-open-catalog")) {
        state.search = "";
        openCategory(null, null);
        return;
      }

      // Homepage quick-access shortcuts & inquiry drawer triggers
      const quickDinBtn = target.closest("[data-quick-din]");
      if (quickDinBtn) {
        const stdVal = quickDinBtn.dataset.quickDin;
        if (stdVal) {
          openCategory("vijcana-roba", null);
          state.standards.add(stdVal);
          state.page = 1;
          renderCatalogView();
        }
        return;
      }
      if (target.closest("[data-quick-inox]")) {
        openCategory("vijcana-roba", null);
        state.materials.add("A2 (Prohrom)");
        state.materials.add("A4 (Prohrom)");
        state.page = 1;
        renderCatalogView();
        return;
      }
      if (target.closest("[data-open-inquiry]")) {
        openInquiryDrawer();
        return;
      }

      // Category / Subcategory clicks (top bar, dropdown, home cards, footer, mobile)
      const catBtn = target.closest("[data-cat]");
      if (catBtn) {
        const cid = catBtn.dataset.cat;
        const sc = catBtn.dataset.subcat || null;
        openCategory(cid, sc);
        return;
      }

      // Sidebar category
      const sideCatBtn = target.closest("[data-sidebar-cat]");
      if (sideCatBtn) {
        const cid = sideCatBtn.dataset.sidebarCat || null;
        openCategory(cid, null);
        closeMobileSidebar();
        return;
      }

      // Subcategory tile or sidebar subcat
      const subBtn = target.closest("[data-subcat-pick]");
      if (subBtn) {
        state.subcat = subBtn.dataset.subcatPick || null;
        state.matrixActiveFilter = null;
        state.page = 1;
        renderCatalogView();
        closeMobileSidebar();
        return;
      }

      // Product modal triggers (including diameter-aware cross-sell cards!)
      const prodBtn = target.closest("[data-product-id]");
      if (prodBtn) {
        const dd = $("#search-dropdown");
        if (dd) dd.hidden = true;
        let preselectD = prodBtn.dataset.preselectD != null ? Number(prodBtn.dataset.preselectD) : null;
        if (preselectD == null && state.diams.size === 1) {
          const singleDiam = [...state.diams][0];
          const parsed = parseFloat(singleDiam.slice(1).replace(",", "."));
          if (!Number.isNaN(parsed)) preselectD = parsed;
        }
        openProductModal(prodBtn.dataset.productId, preselectD);
        return;
      }

      // Modal controls
      if (target.closest("#modal-close-btn") || target === $("#modal-backdrop")) {
        closeProductModal();
        return;
      }
      const mediaTabBtn = target.closest("[data-media-tab]");
      if (mediaTabBtn) {
        modalState.mediaTab = mediaTabBtn.dataset.mediaTab;
        renderModalContent();
        return;
      }
      const diamBtn = target.closest("[data-diam-pick]");
      if (diamBtn) {
        modalState.diamFilter = diamBtn.dataset.diamPick;
        const p = productMap.get(modalState.productId);
        if (p && modalState.diamFilter !== "all") {
          const firstMatch = p.variations.findIndex((vr) => String(vr.d) === String(modalState.diamFilter));
          if (firstMatch >= 0) modalState.varIndex = firstMatch;
        }
        renderModalContent();
        return;
      }
      const varPill = target.closest("[data-var-idx]");
      if (varPill) {
        modalState.varIndex = Number(varPill.dataset.varIdx);
        renderModalContent();
        return;
      }
      if (target.closest("[data-modal-qty-dec]")) {
        const inp = $("#modal-qty");
        if (inp) {
          const cur = parseInt(inp.value || "1", 10) || 1;
          inp.value = String(Math.max(1, cur - 1));
        }
        return;
      }
      if (target.closest("[data-modal-qty-inc]")) {
        const inp = $("#modal-qty");
        if (inp) {
          const cur = parseInt(inp.value || "1", 10) || 1;
          inp.value = String(Math.min(MAX_ITEM_QTY, cur + 1));
        }
        return;
      }
      if (target.closest("#modal-add-inquiry")) {
        const p = productMap.get(modalState.productId);
        if (!p) return;
        const v = p.variations[modalState.varIndex] || p.variations[0];
        const qty = Math.min(MAX_ITEM_QTY, Math.max(1, parseInt($("#modal-qty")?.value || "1", 10) || 1));
        addToInquiry(p, v, qty);
        return;
      }

      // Clear filter chips / resets
      if (target.closest("#reset-all-filters") || target.closest("#empty-reset-btn") || target.closest("#chips-reset-all")) {
        const keepCat = target.closest("#chips-reset-all") ? state.catId : null;
        state.catId = keepCat;
        state.subcat = null;
        state.search = "";
        clearAllFacets();
        state.page = 1;
        if ($("#global-search")) $("#global-search").value = "";
        if ($("#search-clear")) $("#search-clear").hidden = true;
        renderCatalogView();
        return;
      }
      const clearBtn = target.closest("[data-clear]");
      if (clearBtn) {
        const what = clearBtn.dataset.clear;
        if (what === "search") {
          state.search = "";
          if ($("#global-search")) $("#global-search").value = "";
          if ($("#search-clear")) $("#search-clear").hidden = true;
        } else if (what === "subcat") {
          state.subcat = null;
        } else if (what === "matrix") {
          state.matrixActiveFilter = null;
        }
        state.page = 1;
        renderCatalogView();
        return;
      }
      const clearFacetBtn = target.closest("[data-clear-facet]");
      if (clearFacetBtn) {
        const set = getFacetSet(clearFacetBtn.dataset.clearFacet);
        if (set) set.delete(clearFacetBtn.dataset.val);
        state.page = 1;
        renderCatalogView();
        return;
      }

      // Pagination
      const pageBtn = target.closest("[data-page]");
      if (pageBtn) {
        state.page = Number(pageBtn.dataset.page);
        renderCatalogView();
        window.scrollTo({ top: 140, behavior: "smooth" });
        return;
      }

      // View mode toggle
      if (target.closest("#view-grid-btn")) {
        state.viewMode = "grid";
        $("#view-grid-btn").classList.add("is-active");
        $("#view-grid-btn").setAttribute("aria-pressed", "true");
        $("#view-list-btn").classList.remove("is-active");
        $("#view-list-btn").setAttribute("aria-pressed", "false");
        renderCatalogView();
        return;
      }
      if (target.closest("#view-list-btn")) {
        state.viewMode = "list";
        $("#view-list-btn").classList.add("is-active");
        $("#view-list-btn").setAttribute("aria-pressed", "true");
        $("#view-grid-btn").classList.remove("is-active");
        $("#view-grid-btn").setAttribute("aria-pressed", "false");
        renderCatalogView();
        return;
      }

      // Inquiry controls
      if (target.closest("#inquiry-open-btn")) {
        openInquiryDrawer();
        return;
      }
      if (target.closest("#inquiry-close-btn") || target === $("#inquiry-backdrop")) {
        closeInquiryDrawer();
        return;
      }
      const decBtn = target.closest("[data-inq-dec]");
      if (decBtn) {
        const idx = parseInt(decBtn.dataset.inqDec, 10);
        if (Number.isInteger(idx) && idx >= 0 && idx < inquiryItems.length) {
          inquiryItems[idx].qty > 1 ? inquiryItems[idx].qty-- : inquiryItems.splice(idx, 1);
          saveInquiry();
          renderInquiryDrawer();
        }
        return;
      }
      const incBtn = target.closest("[data-inq-inc]");
      if (incBtn) {
        const idx = parseInt(incBtn.dataset.inqInc, 10);
        if (Number.isInteger(idx) && idx >= 0 && idx < inquiryItems.length) {
          inquiryItems[idx].qty = Math.min(MAX_ITEM_QTY, inquiryItems[idx].qty + 1);
          saveInquiry();
          renderInquiryDrawer();
        }
        return;
      }
      const delBtn = target.closest("[data-inq-del]");
      if (delBtn) {
        const idx = parseInt(delBtn.dataset.inqDel, 10);
        if (Number.isInteger(idx) && idx >= 0 && idx < inquiryItems.length) {
          inquiryItems.splice(idx, 1);
          saveInquiry();
          renderInquiryDrawer();
        }
        return;
      }
      if (target.closest("#inquiry-clear-btn")) {
        inquiryItems = [];
        saveInquiry();
        renderInquiryDrawer();
        return;
      }
      if (target.closest("#inquiry-copy-btn")) {
        if (inquiryItems.length === 0) return;
        const customer = readAndValidateInquiryCustomer();
        if (!customer) return;
        const text = buildInquiryText(customer);
        const fallbackCopy = () => {
          const ta = document.createElement("textarea");
          ta.value = text;
          ta.setAttribute("readonly", "");
          document.body.appendChild(ta);
          ta.select();
          document.execCommand("copy");
          ta.remove();
          showToast("Spisak za upit je kopiran.");
        };
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard
            .writeText(text)
            .then(() => showToast("Spisak za upit je kopiran."))
            .catch(fallbackCopy);
        } else {
          fallbackCopy();
        }
        return;
      }
      if (target.closest("#inquiry-wa-btn")) {
        if (inquiryItems.length === 0) return;
        const customer = readAndValidateInquiryCustomer();
        if (!customer) return;
        const text = buildInquiryText(customer);
        const waNum = sanitizeText(SHOP_CONTACT.whatsappNumber, 24).replace(/[^\d]/g, "");
        const waUrl = waNum
          ? `https://wa.me/${waNum}?text=${encodeURIComponent(text)}`
          : `https://wa.me/?text=${encodeURIComponent(text)}`;
        window.open(waUrl, "_blank", "noopener,noreferrer");
        return;
      }
      if (target.closest("#inquiry-viber-btn")) {
        if (inquiryItems.length === 0) return;
        const customer = readAndValidateInquiryCustomer();
        if (!customer) return;
        const text = buildInquiryText(customer);
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).catch(() => {});
        }
        const viberNum = sanitizeText(SHOP_CONTACT.viberNumber, 24);
        const viberUrl = viberNum
          ? `viber://chat?number=${encodeURIComponent(viberNum)}&draft=${encodeURIComponent(text)}`
          : `viber://forward?text=${encodeURIComponent(text)}`;
        showToast(`Viber poruka je spremna za ${SHOP_CONTACT.phoneDisplay || "radnju"} (spisak je i kopiran).`);
        window.location.href = viberUrl;
        return;
      }
      if (target.closest("#inquiry-email-btn")) {
        if (inquiryItems.length === 0) return;
        const customer = readAndValidateInquiryCustomer();
        if (!customer) return;
        const text = buildInquiryText(customer);
        const subject = `Upit za ponudu (${customer.name}, ${customer.city}) — TR. Šaraf Bijeljina`;
        const emailTo = sanitizeText(SHOP_CONTACT.email, 120);
        const mailTarget = emailTo ? encodeURIComponent(emailTo) : "";
        window.location.href = `mailto:${mailTarget}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(text)}`;
        return;
      }

      // Mobile drawers
      if (target.closest("#mobile-menu-toggle")) {
        openMobileNav();
        return;
      }
      if (target.closest("#mobile-menu-close") || target === $("#mobile-nav-backdrop")) {
        closeMobileNav();
        return;
      }
      if (target.closest("#mobile-filter-toggle")) {
        openMobileSidebar();
        return;
      }
      if (target.closest("#sidebar-close-btn") || target === $("#sidebar-backdrop")) {
        closeMobileSidebar();
        return;
      }

      // Close search dropdown when clicking outside
      if (!target.closest("#search-wrap")) {
        const dd = $("#search-dropdown");
        if (dd) dd.hidden = true;
      }
    });

    // Smooth rAF-throttled mouse-move pan when lightbox image is 2x zoomed
    const lightboxStage = $("#lightbox-stage");
    if (lightboxStage) {
      lightboxStage.addEventListener("mousemove", (e) => {
        if (!lightboxState.zoomed) return;
        lightboxPendingPan = { clientX: e.clientX, clientY: e.clientY };
        if (lightboxPanRaf) return;
        lightboxPanRaf = requestAnimationFrame(() => {
          lightboxPanRaf = 0;
          if (!lightboxState.zoomed || !lightboxPendingPan) return;
          const imgEl = $("#lightbox-img");
          if (!imgEl) return;
          const rect = lightboxStage.getBoundingClientRect();
          if (rect.width <= 0 || rect.height <= 0) return;
          const xPct = Math.max(0, Math.min(100, ((lightboxPendingPan.clientX - rect.left) / rect.width) * 100));
          const yPct = Math.max(0, Math.min(100, ((lightboxPendingPan.clientY - rect.top) / rect.height) * 100));
          imgEl.style.transformOrigin = `${xPct.toFixed(1)}% ${yPct.toFixed(1)}%`;
        });
      });
    }

    // Search form & debounced live input
    const searchInput = $("#global-search");
    if (searchInput) {
      searchInput.addEventListener("input", () => {
        const val = searchInput.value;
        const clearBtn = $("#search-clear");
        if (clearBtn) clearBtn.hidden = !val;
        clearTimeout(searchDebounceTimer);
        searchDebounceTimer = setTimeout(() => {
          renderSearchDropdown(val);
        }, SEARCH_DEBOUNCE_MS);
      });
      searchInput.addEventListener("focus", () => {
        if (searchInput.value.trim().length >= 2) renderSearchDropdown(searchInput.value);
      });
    }

    $("#search-clear")?.addEventListener("click", () => {
      clearTimeout(searchDebounceTimer);
      if (searchInput) searchInput.value = "";
      renderSearchDropdown("");
      if (state.search) {
        state.search = "";
        state.page = 1;
        if (state.view === "katalog") renderCatalogView();
      }
    });

    $("#search-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      runGlobalSearch(searchInput?.value || "");
    });

    // Facet checkboxes & sort
    document.addEventListener("change", (e) => {
      const cb = e.target.closest("input[data-facet]");
      if (cb) {
        const set = getFacetSet(cb.dataset.facet);
        if (set) {
          if (cb.checked) set.add(cb.value);
          else set.delete(cb.value);
          state.page = 1;
          renderCatalogView();
        }
        return;
      }
      if (e.target.id === "sort-select") {
        state.sort = e.target.value;
        state.page = 1;
        renderCatalogView();
      }
    });

    // Clear validation state as customer edits required inquiry inputs
    document.addEventListener("input", (e) => {
      const inp = e.target.closest(".inq-input");
      if (!inp) return;
      if (sanitizeText(inp.value, 120)) {
        inp.classList.remove("is-invalid");
      }
      const errEl = $("#inquiry-form-error");
      if (errEl && !document.querySelector(".inq-input.is-invalid")) {
        errEl.textContent = "";
        errEl.hidden = true;
      }
    });

    // Escape key handling (Lightbox -> Product Modal -> Inquiry Drawer -> Mobile Nav -> Mobile Sidebar)
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        if (lightboxState.open) closeLightbox();
        else if (!$("#modal-backdrop").hidden) closeProductModal();
        else if (!$("#inquiry-drawer").hidden) closeInquiryDrawer();
        else if (!$("#mobile-nav-drawer").hidden) closeMobileNav();
        else closeMobileSidebar();
      }
    });

    window.addEventListener("hashchange", applyRouteFromHash);
  }

  document.addEventListener("DOMContentLoaded", init);
})();
