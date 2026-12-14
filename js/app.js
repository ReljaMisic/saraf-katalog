(() => {
  "use strict";

  const STORAGE_KEY = "saraf_inquiry_v1";
  const PER_PAGE = 24;
  const VERIFIED_DIN_SET = new Set([
    "DIN 933", "DIN 931", "DIN 912", "DIN 7991", "DIN 965",
    "DIN 934", "DIN 985", "DIN 125", "DIN 9021", "DIN 975",
  ]);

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

  let catalog = null;
  const catMap = new Map();
  const productMap = new Map();

  const state = {
    view: "pocetna",
    catId: null,
    subcat: null,
    search: "",
    standards: new Set(),
    strengths: new Set(),
    materials: new Set(),
    sort: "featured",
    viewMode: "grid",
    page: 1,
  };

  let modalState = {
    productId: null,
    varIndex: 0,
    diamFilter: "all",
    mediaTab: "photo",
  };

  let inquiryItems = loadInquiry();
  let toastTimer = null;

  const $ = (sel) => document.querySelector(sel);

  function esc(str) {
    if (str == null) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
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
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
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
    return (catalog && catalog.imageMap && catalog.imageMap[imgKey]) || "assets/prod-masinski-vijak.webp";
  }

  function formatDiamLabel(product, d) {
    if (d == null) return "Ostalo";
    const num = Number.isInteger(d) ? String(d) : String(d).replace(".", ",");
    if (product.catId === "vijcana-roba" && !/drvo|iver|lim|7504|571/i.test(product.name + " " + (product.standard || ""))) {
      return `M${num}`;
    }
    return `Ø${num}`;
  }

  function formatSizeLabel(product, v) {
    if (!v || !v.label) return "Standard";
    return v.label;
  }

  /* ==================== INIT & DATA LOAD ==================== */
  async function init() {
    bindGlobalEvents();
    updateInquiryBadge();

    try {
      const res = await fetch("data/catalog.json");
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      catalog = await res.json();

      catalog.categories.forEach((c) => catMap.set(c.id, c));
      catalog.products.forEach((p) => {
        p._normText = norm([p.name, p.subcat, p.standard, p.strength, p.material, p.shortDesc].filter(Boolean).join(" "));
        p._compactText = compactNorm([p.name, p.standard, p.subcat].filter(Boolean).join(""));
        p._varCompact = p.variations.map((v) => compactNorm(`${v.sku} ${v.label}`)).join("|");
        productMap.set(p.id, p);
      });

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
      const target = $("#home-cat-grid");
      if (target) {
        target.innerHTML = `<div class="empty-state"><strong>Greška pri učitavanju kataloga.</strong><p>Molimo osvježite stranicu.</p></div>`;
      }
      console.error("Catalog load failed:", err);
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
                  <span>Sve u kategoriji (${c.productCount})</span>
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
      if (state.catId) {
        document.querySelector(`#nav-category-items .cat-nav-item[data-cat="${state.catId}"]`)?.classList.add("is-active");
      } else {
        document.querySelector('[data-nav="katalog-all"]')?.classList.add("is-active");
      }
    }
  }

  function openCategory(catId, subcat = null) {
    state.catId = catId || null;
    state.subcat = subcat || null;
    state.standards.clear();
    state.strengths.clear();
    state.materials.clear();
    state.page = 1;
    setView("katalog");
  }

  function applyRouteFromHash() {
    const h = (location.hash || "").replace(/^#/, "");
    if (!h || h === "pocetna") {
      setView("pocetna", { keepScroll: true });
    } else if (h === "kontakt") {
      setView("kontakt", { keepScroll: true });
    } else if (h.startsWith("katalog")) {
      const parts = h.split("/");
      const cat = parts[1] && catMap.has(parts[1]) ? parts[1] : null;
      openCategory(cat, null);
    }
  }

  /* ==================== HOME RENDER ==================== */
  function renderHomeCategories() {
    const grid = $("#home-cat-grid");
    if (!grid || !catalog) return;

    grid.innerHTML = catalog.categories
      .map((c) => {
        const previewSubs = c.subcategories.slice(0, 4).map((s) => `<span class="cat-card-pill">${esc(s.name)}</span>`).join("");
        return `
          <button type="button" class="cat-card" data-cat="${esc(c.id)}">
            <div class="cat-card-img-wrap">
              <img src="${esc(getImgSrc(c.imgKey))}" alt="${esc(c.name)}" width="440" height="330" />
            </div>
            <div class="cat-card-body">
              <h3 class="cat-card-title">${esc(c.name)}</h3>
              <div class="cat-card-sublist">${previewSubs}</div>
              <div class="cat-card-foot">
                <span>${c.productCount} artikala · ${c.skuCount} dimenzija</span>
                <span>Otvori →</span>
              </div>
            </div>
          </button>`;
      })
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
    grid.innerHTML = picked.map((p) => renderProductCard(p, true)).join("");
  }

  function runGlobalSearch(val) {
    state.catId = null;
    state.subcat = null;
    state.standards.clear();
    state.strengths.clear();
    state.materials.clear();
    state.search = String(val || "").trim();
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
    const matBadge = p.material ? `<span class="spec-badge">${esc(p.material)}</span>` : "";

    return `
      <article class="product-card">
        <button type="button" class="product-thumb-btn" data-product-id="${esc(p.id)}" aria-label="Detalji za ${esc(p.name)}">
          <img src="${esc(getImgSrc(p.imgKey))}" alt="${esc(p.name)}" width="440" height="330" />
        </button>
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

  /* ==================== CATALOG FILTERING & RENDER ==================== */
  function getFilteredProducts(ignoreFacets = false) {
    const qNorm = norm(state.search);
    const qCompact = compactNorm(state.search);

    return catalog.products.filter((p) => {
      if (state.catId && p.catId !== state.catId) return false;
      if (state.subcat && p.subcat !== state.subcat) return false;
      if (qNorm) {
        const hitText = p._normText.includes(qNorm) || p._compactText.includes(qCompact) || p._varCompact.includes(qCompact);
        if (!hitText) return false;
      }
      if (!ignoreFacets) {
        if (state.standards.size > 0 && !state.standards.has(p.standard)) return false;
        if (state.strengths.size > 0 && !state.strengths.has(p.strength)) return false;
        if (state.materials.size > 0 && !state.materials.has(p.material)) return false;
      }
      return true;
    });
  }

  function sortProducts(list) {
    const arr = list.slice();
    if (state.sort === "name-asc") {
      arr.sort((a, b) => a.name.localeCompare(b.name, "sr"));
    } else if (state.sort === "name-desc") {
      arr.sort((a, b) => b.name.localeCompare(a.name, "sr"));
    } else if (state.sort === "vars-desc") {
      arr.sort((a, b) => b.variations.length - a.variations.length || a.name.localeCompare(b.name, "sr"));
    } else {
      arr.sort((a, b) => (b.featured ? 1 : 0) - (a.featured ? 1 : 0) || b.variations.length - a.variations.length || a.name.localeCompare(b.name, "sr"));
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

    if (tilesWrap && tilesEl) {
      tilesWrap.hidden = false;
      let html = `
        <button type="button" class="subcat-tile ${!state.subcat ? "is-active" : ""}" data-subcat-pick="">
          <div class="subcat-tile-img"><img src="${esc(getImgSrc(cat.imgKey))}" alt="${esc(cat.name)}" /></div>
          <span class="subcat-tile-name">Sve u kategoriji</span>
          <span class="subcat-tile-count">${cat.productCount} art.</span>
        </button>`;
      cat.subcategories.forEach((sc) => {
        const act = state.subcat === sc.name ? "is-active" : "";
        html += `
          <button type="button" class="subcat-tile ${act}" data-subcat-pick="${esc(sc.name)}">
            <div class="subcat-tile-img"><img src="${esc(getImgSrc(sc.imgKey))}" alt="${esc(sc.name)}" /></div>
            <span class="subcat-tile-name">${esc(sc.name)}</span>
            <span class="subcat-tile-count">${sc.productCount} art.</span>
          </button>`;
      });
      tilesEl.innerHTML = html;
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

  function renderFacetCheckboxes(baseList) {
    const stdCounts = new Map();
    const strCounts = new Map();
    const matCounts = new Map();

    baseList.forEach((p) => {
      if (p.standard) stdCounts.set(p.standard, (stdCounts.get(p.standard) || 0) + 1);
      if (p.strength) strCounts.set(p.strength, (strCounts.get(p.strength) || 0) + 1);
      if (p.material) matCounts.set(p.material, (matCounts.get(p.material) || 0) + 1);
    });

    const renderGroup = (blockSel, listSel, countsMap, selectedSet, facetType) => {
      const block = $(blockSel);
      const container = $(listSel);
      if (!block || !container) return;
      const entries = [...countsMap.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
      if (entries.length === 0) {
        block.hidden = true;
        return;
      }
      block.hidden = false;
      container.innerHTML = entries
        .map(([val, cnt]) => {
          const checked = selectedSet.has(val) ? "checked" : "";
          return `
            <label class="filter-check-item">
              <input type="checkbox" data-facet="${facetType}" value="${esc(val)}" ${checked} />
              <span>${esc(val)} <small class="filter-cat-count">(${cnt})</small></span>
            </label>`;
        })
        .join("");
    };

    renderGroup("#filter-std-block", "#filter-standards", stdCounts, state.standards, "standards");
    renderGroup("#filter-str-block", "#filter-strengths", strCounts, state.strengths, "strengths");
    renderGroup("#filter-mat-block", "#filter-materials", matCounts, state.materials, "materials");
  }

  function renderCatalogView() {
    if (!catalog) return;

    const cat = state.catId ? catMap.get(state.catId) : null;
    const bc = $("#catalog-breadcrumbs");
    const titleEl = $("#catalog-title");
    const subEl = $("#catalog-subtitle");

    if (bc) {
      let bcHtml = `<button type="button" data-nav="pocetna">Početna</button> / <button type="button" data-nav="katalog-all">Katalog</button>`;
      if (cat) bcHtml += ` / <button type="button" data-cat="${esc(cat.id)}">${esc(cat.name)}</button>`;
      if (state.subcat) bcHtml += ` / <span>${esc(state.subcat)}</span>`;
      bc.innerHTML = bcHtml;
    }

    if (titleEl) {
      if (state.search) titleEl.textContent = `Pretraga: „${state.search}“`;
      else if (state.subcat) titleEl.textContent = state.subcat;
      else if (cat) titleEl.textContent = cat.name;
      else titleEl.textContent = "Kompletan katalog proizvoda";
    }

    if (subEl) {
      subEl.textContent = cat
        ? `Pregled artikala i dimenzija iz kategorije ${cat.name}.`
        : "Svi artikli iz ponude TR. Šaraf Bijeljina na jednom mjestu.";
    }

    buildSidebarCategories();
    renderSubcatControls();

    const baseList = getFilteredProducts(true);
    renderFacetCheckboxes(baseList);

    const filtered = sortProducts(getFilteredProducts(false));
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
      state.standards.forEach((v) => chipArr.push(`<button type="button" class="filter-chip" data-clear-facet="standards" data-val="${esc(v)}">${esc(v)} ×</button>`));
      state.strengths.forEach((v) => chipArr.push(`<button type="button" class="filter-chip" data-clear-facet="strengths" data-val="${esc(v)}">Kvalitet ${esc(v)} ×</button>`));
      state.materials.forEach((v) => chipArr.push(`<button type="button" class="filter-chip" data-clear-facet="materials" data-val="${esc(v)}">${esc(v)} ×</button>`));
      chips.innerHTML = chipArr.join("");
    }

    const grid = $("#catalog-results");
    if (grid) {
      grid.classList.toggle("is-list", state.viewMode === "list");
      if (pageItems.length === 0) {
        grid.innerHTML = `
          <div class="empty-state">
            <strong>Nema artikala koji odgovaraju zadatim filterima.</strong>
            <p>Pokušajte sa kraćom ključnom riječi ili poništite aktivne filtere.</p>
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
    if (clearBtn) clearBtn.hidden = !query;

    const qNorm = norm(query);
    const qCompact = compactNorm(query);
    if (!qNorm || qNorm.length < 2 || !catalog) {
      dd.hidden = true;
      dd.innerHTML = "";
      return;
    }

    const matches = catalog.products
      .filter((p) => p._normText.includes(qNorm) || p._compactText.includes(qCompact) || p._varCompact.includes(qCompact))
      .slice(0, 8);

    if (matches.length === 0) {
      dd.innerHTML = `<div class="search-all-btn">Nema direktnih poklapanja za „${esc(query)}“</div>`;
      dd.hidden = false;
      return;
    }

    dd.innerHTML =
      matches
        .map(
          (p) => `
        <button type="button" class="search-hit" data-product-id="${esc(p.id)}">
          <img class="search-hit-img" src="${esc(getImgSrc(p.imgKey))}" alt="" />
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
    const dVal = variation && variation.d ? Number(variation.d) : null;
    const lVal = variation && variation.l ? Number(variation.l) : null;
    const dTxt = dVal ? `M${dVal}` : "d";
    const lTxt = lVal ? `${lVal} mm` : "L";

    let svgShape = "";
    const rows = [];

    if (std === "DIN 933" || std === "DIN 931") {
      // Hex bolt: DIN 933 full thread vs DIN 931 partial thread
      const isFull = std === "DIN 933";
      const sVal = dVal && DIN_WRENCH_HEX[dVal] ? `${DIN_WRENCH_HEX[dVal]} mm` : null;
      const kVal = dVal && DIN_HEX_HEAD_K[dVal] ? `${DIN_HEX_HEAD_K[dVal]} mm` : null;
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
        rows.push(["Imbus ključ (s)", `${spec.s} mm`]);
        rows.push(["Prečnik glave (dk)", `${spec.dk} mm`]);
        rows.push(["Visina glave (k)", `${spec.k} mm`]);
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
            ${spec ? `<text x="180" y="138" stroke="none" text-anchor="middle" font-weight="600">s=${spec.s} mm · dk=${spec.dk} mm · k=${spec.k} mm</text>` : ""}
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
          rows.push(["Imbus ključ (s)", `${spec.s} mm`]);
          rows.push(["Prečnik glave (dk)", `${spec.dk} mm`]);
        } else {
          rows.push(["Odvijač / Krst (DIN 965)", spec.ph]);
          rows.push(["Prečnik glave (dk, DIN 965)", `${spec.dk} mm`]);
        }
        rows.push(["Visina glave (k)", `${spec.k} mm (ugao 90°)`]);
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
            <text x="180" y="142" stroke="none" text-anchor="middle" font-size="10">${isHexSocket ? "Upuštena glava 90° + imbus (DIN 7991)" : "Upuštena glava 90° + krstasti (DIN 965)"}${spec ? (isHexSocket ? ` · s=${spec.s}` : ` · ${spec.ph}`) : ""}</text>
          </g>
        </svg>`;
    } else if (std === "DIN 934" || std === "DIN 985") {
      // True regular hexagon front view (R=46, e=92, s≈80) + matching side view e=92 + crimped DIN 985 collar
      const isLock = std === "DIN 985";
      const sVal = dVal && DIN_WRENCH_HEX[dVal] ? `${DIN_WRENCH_HEX[dVal]} mm` : null;
      const m934 = !isLock && dVal && DIN_NUT_934[dVal] ? DIN_NUT_934[dVal] : null;
      const lockSpec = isLock && dVal && DIN_NUT_985[dVal] ? DIN_NUT_985[dVal] : null;
      const isoNote = dVal && [10, 12, 14, 22].includes(dVal) ? " (DIN ≠ ISO)" : "";

      if (dVal) rows.push(["Navoj (d)", dTxt]);
      if (sVal) rows.push(["Širina ključa (s, DIN)", sVal]);
      if (m934) rows.push(["Visina matice (m, DIN 934)", `${m934} mm`]);
      if (lockSpec) {
        rows.push(["Visina šestougaonog dijela (m)", `${lockSpec.m} mm`]);
        rows.push(["Ukupna visina sa prstenom (h)", `${lockSpec.h} mm`]);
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
        rows.push(["Unutrašnji prečnik (d1)", `${wSpec.d1} mm`]);
        rows.push(["Spoljašnji prečnik (d2)", `${wSpec.d2} mm`]);
        rows.push(["Debljina (h)", `${wSpec.h} mm`]);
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
            <text x="140" y="152" text-anchor="middle" font-weight="600">${wSpec ? `d1=${wSpec.d1} / d2=${wSpec.d2}` : esc(dTxt)}${isWide ? " (široka 3d)" : ""}</text>
            <text x="241" y="152" text-anchor="middle" font-weight="600">${wSpec ? `h=${wSpec.h}` : "h"}</text>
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
  function openProductModal(productId) {
    const p = productMap.get(productId);
    if (!p) return;

    modalState = {
      productId,
      varIndex: 0,
      diamFilter: "all",
      mediaTab: "photo",
    };

    renderModalContent();
    const backdrop = $("#modal-backdrop");
    backdrop.hidden = false;
    document.body.style.overflow = "hidden";
  }

  function closeProductModal() {
    $("#modal-backdrop").hidden = true;
    document.body.style.overflow = "";
    modalState.productId = null;
  }

  function renderModalContent() {
    const p = productMap.get(modalState.productId);
    const body = $("#modal-body");
    if (!p || !body) return;

    const cat = catMap.get(p.catId);
    const v = p.variations[modalState.varIndex] || p.variations[0];
    const hasDin = Boolean(p.dinDraw && VERIFIED_DIN_SET.has(p.dinDraw));

    // Distinct diameters for >10 variations
    const useDiamFilter = p.variations.length > 10;
    let distinctDiams = [];
    if (useDiamFilter) {
      const dSet = new Set();
      p.variations.forEach((vr) => {
        if (vr.d != null) dSet.add(vr.d);
      });
      distinctDiams = [...dSet].sort((a, b) => a - b);
    }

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
                  `<button type="button" class="diam-btn ${String(modalState.diamFilter) === String(d) ? "is-active" : ""}" data-diam-pick="${d}">${esc(formatDiamLabel(p, d))}</button>`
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
    const mediaMainHtml = isDinTab
      ? renderDinSchematic(p, v)
      : `<img src="${esc(getImgSrc(p.imgKey))}" alt="${esc(p.name)}" />`;

    const photoDisclaimerHtml = !isDinTab
      ? `<p class="photo-disclaimer">Napomena: Slika proizvoda je informativnog karaktera i može se neznatno razlikovati u detaljima ili pakovanju u odnosu na izabranu dimenziju.</p>`
      : "";

    const mediaTabsHtml = hasDin
      ? `<div class="media-tabs">
          <button type="button" class="media-tab-btn ${modalState.mediaTab === "photo" ? "is-active" : ""}" data-media-tab="photo">Slika proizvoda</button>
          <button type="button" class="media-tab-btn ${modalState.mediaTab === "din" ? "is-active" : ""}" data-media-tab="din">Tehnički crtež (${esc(p.dinDraw)})</button>
        </div>`
      : "";

    const crossList = (p.crossSells || []).map((id) => productMap.get(id)).filter(Boolean);
    const crossHtml =
      crossList.length > 0
        ? `<div class="cross-sells-section">
            <h3 class="cross-sells-title">Povezana oprema za ovu ugradnju</h3>
            <div class="cross-sells-grid">
              ${crossList
                .map(
                  (cp) => `
                  <button type="button" class="cross-card" data-product-id="${esc(cp.id)}">
                    <img src="${esc(getImgSrc(cp.imgKey))}" alt="${esc(cp.name)}" />
                    <span>${esc(cp.name)}</span>
                  </button>`
                )
                .join("")}
            </div>
          </div>`
        : "";

    body.innerHTML = `
      <div class="modal-grid">
        <div>
          <div class="modal-media-box">${mediaMainHtml}</div>
          ${photoDisclaimerHtml}
          ${mediaTabsHtml}
        </div>
        <div>
          <div class="modal-kicker">${esc(cat ? cat.name : "")} · ${esc(p.subcat)}</div>
          <h2 class="modal-title" id="modal-product-title">${esc(p.name)}</h2>
          <div class="product-badges">
            ${p.standard ? `<span class="spec-badge is-std">${esc(p.standard)}</span>` : ""}
            ${p.strength ? `<span class="spec-badge is-str">Kvalitet ${esc(p.strength)}</span>` : ""}
            ${p.material ? `<span class="spec-badge">Zaštita: ${esc(p.material)}</span>` : ""}
          </div>
          <p class="modal-desc">${esc(p.shortDesc)}</p>

          <div class="var-picker-block">
            <span class="var-picker-label">Odaberite dimenziju / varijantu (${p.variations.length} dostupno):</span>
            ${diamHtml}
            <div class="var-pills">${varPillsHtml}</div>
          </div>

          <div class="selected-spec-row">
            <div><span>Šifra artikla (SKU)</span><strong>${esc(v.sku)}</strong></div>
            <div><span>Odabrana dimenzija</span><strong>${esc(v.label)}</strong></div>
            <div><span>Jedinica mjere</span><strong>${esc(v.unit || "kom")}</strong></div>
            <div><span>Standard / Grupa</span><strong>${esc(p.standard || p.subcat)}</strong></div>
          </div>

          <div class="modal-actions-row">
            <input type="number" class="qty-input" id="modal-qty" value="1" min="1" aria-label="Količina za upit" />
            <button type="button" class="btn btn-primary btn-lg" id="modal-add-inquiry" style="flex:1 1 auto;">
              + Dodaj u listu za upit
            </button>
          </div>
        </div>
      </div>
      ${crossHtml}
    `;
  }

  /* ==================== INQUIRY LIST DRAWER ==================== */
  function updateInquiryBadge() {
    const el = $("#inquiry-count");
    if (el) {
      el.textContent = String(inquiryItems.reduce((s, x) => s + x.qty, 0));
    }
  }

  function addToInquiry(product, variation, qty) {
    const existing = inquiryItems.find((i) => i.sku === variation.sku);
    if (existing) {
      existing.qty += qty;
    } else {
      inquiryItems.push({
        sku: variation.sku,
        name: product.name,
        label: variation.label,
        unit: variation.unit || "kom",
        qty,
      });
    }
    saveInquiry();
    showToast(`Dodano u listu: ${product.name} (${variation.label})`);
  }

  function renderInquiryDrawer() {
    const body = $("#inquiry-list-body");
    const foot = $("#inquiry-foot");
    if (!body) return;

    if (inquiryItems.length === 0) {
      body.innerHTML = `<div class="empty-state"><p>Vaša lista za upit je trenutno prazna.</p><p class="muted-note">Odaberite artikle iz kataloga i kliknite „Dodaj u listu za upit“.</p></div>`;
      if (foot) foot.hidden = true;
      return;
    }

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
            <button type="button" class="btn btn-sm btn-outline" data-inq-dec="${idx}" aria-label="Smanji">−</button>
            <strong>${item.qty}</strong>
            <button type="button" class="btn btn-sm btn-outline" data-inq-inc="${idx}" aria-label="Povećaj">+</button>
            <button type="button" class="btn btn-sm btn-ghost" data-inq-del="${idx}" aria-label="Ukloni">×</button>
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
        state.page = 1;
        renderCatalogView();
        closeMobileSidebar();
        return;
      }

      // Product modal triggers
      const prodBtn = target.closest("[data-product-id]");
      if (prodBtn) {
        $("#search-dropdown").hidden = true;
        openProductModal(prodBtn.dataset.productId);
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
      if (target.closest("#modal-add-inquiry")) {
        const p = productMap.get(modalState.productId);
        if (!p) return;
        const v = p.variations[modalState.varIndex] || p.variations[0];
        const qty = Math.max(1, parseInt($("#modal-qty")?.value || "1", 10) || 1);
        addToInquiry(p, v, qty);
        return;
      }

      // Clear filter chips / resets
      if (target.closest("#reset-all-filters") || target.closest("#empty-reset-btn")) {
        state.catId = null;
        state.subcat = null;
        state.search = "";
        state.standards.clear();
        state.strengths.clear();
        state.materials.clear();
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
        }
        state.page = 1;
        renderCatalogView();
        return;
      }
      const clearFacetBtn = target.closest("[data-clear-facet]");
      if (clearFacetBtn) {
        state[clearFacetBtn.dataset.clearFacet].delete(clearFacetBtn.dataset.val);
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
        const idx = Number(decBtn.dataset.inqDec);
        if (inquiryItems[idx]) {
          inquiryItems[idx].qty > 1 ? inquiryItems[idx].qty-- : inquiryItems.splice(idx, 1);
          saveInquiry();
          renderInquiryDrawer();
        }
        return;
      }
      const incBtn = target.closest("[data-inq-inc]");
      if (incBtn) {
        const idx = Number(incBtn.dataset.inqInc);
        if (inquiryItems[idx]) {
          inquiryItems[idx].qty++;
          saveInquiry();
          renderInquiryDrawer();
        }
        return;
      }
      const delBtn = target.closest("[data-inq-del]");
      if (delBtn) {
        inquiryItems.splice(Number(delBtn.dataset.inqDel), 1);
        saveInquiry();
        renderInquiryDrawer();
        return;
      }
      if (target.closest("#inquiry-clear-btn")) {
        inquiryItems = [];
        saveInquiry();
        renderInquiryDrawer();
        return;
      }
      if (target.closest("#inquiry-copy-btn")) {
        const lines = ["TR. ŠARAF BIJELJINA — SPISAK ARTIKALA ZA UPIT", "=".repeat(44)];
        inquiryItems.forEach((it, i) => {
          lines.push(`${i + 1}. [${it.sku}] ${it.name} | Dim: ${it.label} | Kol: ${it.qty} (${it.unit})`);
        });
        const text = lines.join("\n");
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(() => showToast("Spisak za upit je kopiran."));
        } else {
          const ta = document.createElement("textarea");
          ta.value = text;
          document.body.appendChild(ta);
          ta.select();
          document.execCommand("copy");
          ta.remove();
          showToast("Spisak za upit je kopiran.");
        }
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

    // Search form & live input
    const searchInput = $("#global-search");
    if (searchInput) {
      searchInput.addEventListener("input", () => {
        renderSearchDropdown(searchInput.value);
      });
      searchInput.addEventListener("focus", () => {
        if (searchInput.value.trim().length >= 2) renderSearchDropdown(searchInput.value);
      });
    }

    $("#search-clear")?.addEventListener("click", () => {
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
        const set = state[cb.dataset.facet];
        if (cb.checked) set.add(cb.value);
        else set.delete(cb.value);
        state.page = 1;
        renderCatalogView();
        return;
      }
      if (e.target.id === "sort-select") {
        state.sort = e.target.value;
        state.page = 1;
        renderCatalogView();
      }
    });

    // Escape key handling
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        if (!$("#modal-backdrop").hidden) closeProductModal();
        else if (!$("#inquiry-drawer").hidden) closeInquiryDrawer();
        else if (!$("#mobile-nav-drawer").hidden) closeMobileNav();
        else closeMobileSidebar();
      }
    });

    window.addEventListener("hashchange", applyRouteFromHash);
  }

  document.addEventListener("DOMContentLoaded", init);
})();
