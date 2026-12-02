(() => {
  'use strict';

  const API = '/api/v1';
  const CART_KEY = 'thelawala_cart_v1';
  const RECENT_KEY = 'thelawala_recent_searches_v1';
  const ALLOWED_SORTS = new Set(['relevance', 'popular', 'price_asc', 'price_desc', 'name_asc']);

  const CATEGORY_STYLES = {
    'Atta & Flour': ['#fff6dc', '#f8e8b8'],
    'Beverages': ['#e8f8ff', '#c9ecfa'],
    'Dairy & Eggs': ['#eef7ff', '#d3eaff'],
    'Fruits & Vegetables': ['#edfbdf', '#d2f0b6'],
    'Household Cleaning': ['#eef5ff', '#d9e8ff'],
    'Oils & Ghee': ['#fff7df', '#ffe8ac'],
    'Packaged Foods': ['#fff1e8', '#ffdcc2'],
    'Personal Care': ['#f8efff', '#ead7ff'],
    'Rice & Dal': ['#f8f4e8', '#eadfc4'],
    'Snacks & Biscuits': ['#fff0ec', '#ffd8cd'],
    'Spices & Masala': ['#fff1df', '#ffd7ab'],
  };

  const state = {
    meta: null,
    query: '',
    categories: [],
    brands: [],
    availability: [],
    minPrice: null,
    maxPrice: null,
    privateOnly: false,
    sort: 'relevance',
    page: 1,
    pageSize: 24,
    total: 0,
    totalPages: 1,
    results: [],
    facets: {},
    interpreted: null,
    productMap: new Map(),
    cart: loadCart(),
    recent: loadRecent(),
    suggestItems: [],
    suggestIndex: -1,
    suggestQuery: '',
    suggestAbort: null,
    searchAbort: null,
    suggestTimer: null,
    featuredLoaded: false,
    featuredLoading: false,
    modalSku: null,
  };

  const els = {};
  const inr = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 });
  let toastTimer = null;

  document.addEventListener('DOMContentLoaded', init);

  function init() {
    cacheElements();
    bindEvents();
    updateCartUI();
    readUrl();
    syncSearchInput();
    toggleClearButton();

    fetchJson(`${API}/meta`)
      .then((meta) => {
        state.meta = meta;
        renderMeta();
      })
      .catch((error) => {
        showToast(`Catalogue metadata could not load: ${error.message}`, 'error');
      })
      .finally(() => {
        if (hasContext()) {
          runSearch({ urlMode: 'none' });
        } else {
          showDiscoveryView();
        }
      });
  }

  function cacheElements() {
    els.searchShell = document.getElementById('searchShell');
    els.searchForm = document.getElementById('searchForm');
    els.searchInput = document.getElementById('searchInput');
    els.suggestPanel = document.getElementById('suggestPanel');
    els.clearSearch = document.getElementById('clearSearch');
    els.categoryNav = document.getElementById('categoryNav');
    els.heroExamples = document.getElementById('heroExamples');
    els.heroSearchFocus = document.getElementById('heroSearchFocus');
    els.discoveryView = document.getElementById('discoveryView');
    els.resultsView = document.getElementById('resultsView');
    els.resultsEyebrow = document.getElementById('resultsEyebrow');
    els.resultsTitle = document.getElementById('resultsTitle');
    els.resultsMeta = document.getElementById('resultsMeta');
    els.interpretedChips = document.getElementById('interpretedChips');
    els.filterToggle = document.getElementById('filterToggle');
    els.sortSelect = document.getElementById('sortSelect');
    els.filtersPanel = document.getElementById('filtersPanel');
    els.filtersContent = document.getElementById('filtersContent');
    els.resetFilters = document.getElementById('resetFilters');
    els.activeFilters = document.getElementById('activeFilters');
    els.resultsGrid = document.getElementById('resultsGrid');
    els.pagination = document.getElementById('pagination');
    els.featuredGrid = document.getElementById('featuredGrid');
    els.categoryTiles = document.getElementById('categoryTiles');
    els.catalogueNote = document.getElementById('catalogueNote');
    els.browseAllButton = document.getElementById('browseAllButton');
    els.cartTrigger = document.getElementById('cartTrigger');
    els.cartCount = document.getElementById('cartCount');
    els.cartLabel = document.getElementById('cartLabel');
    els.cartOverlay = document.getElementById('cartOverlay');
    els.cartDrawer = document.getElementById('cartDrawer');
    els.closeCart = document.getElementById('closeCart');
    els.cartItems = document.getElementById('cartItems');
    els.cartEmpty = document.getElementById('cartEmpty');
    els.emptyCartBrowse = document.getElementById('emptyCartBrowse');
    els.cartSubtotal = document.getElementById('cartSubtotal');
    els.checkoutButton = document.getElementById('checkoutButton');
    els.productModalRoot = document.getElementById('productModalRoot');
    els.toast = document.getElementById('toast');
    els.accountButton = document.getElementById('accountButton');
  }

  function bindEvents() {
    els.searchForm.addEventListener('submit', onSubmitSearch);
    els.searchInput.addEventListener('input', onSearchInput);
    els.searchInput.addEventListener('focus', onSearchFocus);
    els.searchInput.addEventListener('keydown', onSearchKeydown);
    els.clearSearch.addEventListener('click', onClearSearch);
    els.heroSearchFocus.addEventListener('click', () => {
      els.searchInput.focus();
      els.searchInput.select();
    });
    els.browseAllButton.addEventListener('click', browseAll);
    els.sortSelect.addEventListener('change', () => {
      state.sort = ALLOWED_SORTS.has(els.sortSelect.value) ? els.sortSelect.value : 'relevance';
      state.page = 1;
      runSearch({ resetPage: true, urlMode: 'replace' });
    });
    els.filterToggle.addEventListener('click', toggleFilters);
    els.resetFilters.addEventListener('click', () => resetFilters());
    els.filtersContent.addEventListener('change', onFilterChange);
    els.filtersContent.addEventListener('submit', onFilterSubmit);
    els.filtersContent.addEventListener('click', onFilterClick);
    els.pagination.addEventListener('click', onPaginationClick);
    els.cartTrigger.addEventListener('click', openCart);
    els.closeCart.addEventListener('click', closeCart);
    els.cartOverlay.addEventListener('click', closeCart);
    els.checkoutButton.addEventListener('click', () => {
      showToast('Checkout and delivery are not connected in this synthetic demo.');
    });
    els.emptyCartBrowse.addEventListener('click', () => {
      closeCart();
      browseAll();
    });
    els.suggestPanel.addEventListener('mouseover', onSuggestHover);
    els.productModalRoot.addEventListener('click', (event) => {
      if (event.target === els.productModalRoot || event.target.classList.contains('modal-overlay')) {
        closeProductModal();
      }
    });
    document.addEventListener('click', onDocumentClick);
    document.addEventListener('keydown', onDocumentKeydown);
    window.addEventListener('popstate', onPopState);
  }

  // -------------------------------------------------------------------
  // URL and initial state
  // -------------------------------------------------------------------
  function readUrl() {
    const params = new URLSearchParams(window.location.search);
    state.query = (params.get('q') || '').trim();
    state.categories = flattenValues(params.getAll('category'));
    state.brands = flattenValues(params.getAll('brand'));
    state.availability = flattenValues(params.getAll('availability'));
    state.minPrice = numberOrNull(params.get('min_price'));
    state.maxPrice = numberOrNull(params.get('max_price'));
    state.privateOnly = params.get('private_label') === 'true';
    state.sort = ALLOWED_SORTS.has(params.get('sort')) ? params.get('sort') : 'relevance';
    const parsedPage = Number.parseInt(params.get('page') || '1', 10);
    state.page = Number.isFinite(parsedPage) && parsedPage > 0 ? parsedPage : 1;
  }

  function syncSearchInput() {
    if (document.activeElement !== els.searchInput) {
      els.searchInput.value = state.query;
    }
  }

  function toggleClearButton() {
    els.clearSearch.hidden = !els.searchInput.value.trim();
  }

  function flattenValues(values) {
    return values
      .flatMap((value) => String(value).split(','))
      .map((value) => value.trim())
      .filter(Boolean);
  }

  function numberOrNull(value) {
    if (value === null || value === undefined || String(value).trim() === '') {
      return null;
    }
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
  }

  function hasAnyFilter() {
    return Boolean(
      state.categories.length ||
        state.brands.length ||
        state.availability.length ||
        state.minPrice !== null ||
        state.maxPrice !== null ||
        state.privateOnly
    );
  }

  function hasContext() {
    return Boolean(state.query || hasAnyFilter());
  }

  function buildApiParams() {
    const params = new URLSearchParams();
    if (state.query) params.set('q', state.query);
    params.set('page', String(state.page));
    params.set('page_size', String(state.pageSize));
    state.categories.forEach((value) => params.append('category', value));
    state.brands.forEach((value) => params.append('brand', value));
    state.availability.forEach((value) => params.append('availability', value));
    if (state.minPrice !== null) params.set('min_price', String(state.minPrice));
    if (state.maxPrice !== null) params.set('max_price', String(state.maxPrice));
    if (state.privateOnly) params.set('private_label', 'true');
    if (state.sort !== 'relevance') params.set('sort', state.sort);
    return params.toString();
  }

  function buildUrlParams() {
    const params = new URLSearchParams();
    if (state.query) params.set('q', state.query);
    state.categories.forEach((value) => params.append('category', value));
    state.brands.forEach((value) => params.append('brand', value));
    state.availability.forEach((value) => params.append('availability', value));
    if (state.minPrice !== null) params.set('min_price', String(state.minPrice));
    if (state.maxPrice !== null) params.set('max_price', String(state.maxPrice));
    if (state.privateOnly) params.set('private_label', 'true');
    if (state.sort !== 'relevance') params.set('sort', state.sort);
    if (state.page > 1) params.set('page', String(state.page));
    return params.toString();
  }

  function updateUrl(push = false) {
    const queryString = buildUrlParams();
    const next = `${window.location.pathname}${queryString ? `?${queryString}` : ''}`;
    const current = `${window.location.pathname}${window.location.search}`;
    if (next === current) return;
    const method = push ? 'pushState' : 'replaceState';
    window.history[method]({}, '', next);
  }

  function onPopState() {
    readUrl();
    syncSearchInput();
    toggleClearButton();
    closeSuggestions();
    if (hasContext()) {
      runSearch({ urlMode: 'none' });
    } else {
      showDiscoveryView();
      updateUrl(false);
    }
  }

  // -------------------------------------------------------------------
  // Metadata, navigation and discovery
  // -------------------------------------------------------------------
  function renderMeta() {
    const meta = state.meta || {};
    const app = meta.app || {};
    const catalog = meta.catalog || {};
    const categories = meta.categories || [];

    document.title = `${app.title || 'Thelawala Groceries'} — grocery search portal`;
    els.catalogueNote.textContent = `${formatNumber(catalog.products || 0)} products · ${formatNumber(
      catalog.brands || 0
    )} brands · ${formatNumber(catalog.categories || 0)} categories`;

    const navHtml = [
      `<button class="nav-chip" type="button" data-category-select="">`,
      `<span class="nav-chip__icon" aria-hidden="true">🛒</span><span>All</span></button>`,
    ];
    categories.forEach((category) => {
      navHtml.push(
        `<button class="nav-chip" type="button" data-category-select="${escapeAttr(category.name)}">`,
        `<span class="nav-chip__icon" aria-hidden="true">${escapeHtml(category.icon || '🛒')}</span>`,
        `<span>${escapeHtml(category.name)}</span></button>`
      );
    });
    els.categoryNav.innerHTML = navHtml.join('');

    if (categories.length) {
      els.categoryTiles.innerHTML = categories
        .map(
          (category) => `
            <button class="category-tile" type="button" data-category-select="${escapeAttr(category.name)}" style="${tileVars(category.name)}">
              <span class="category-tile__icon" aria-hidden="true">${escapeHtml(category.icon || '🛒')}</span>
              <strong>${escapeHtml(category.name)}</strong>
              <small>${formatNumber(category.count || 0)} products · ${formatNumber(category.in_stock || 0)} in stock</small>
            </button>`
        )
        .join('');
    } else {
      els.categoryTiles.innerHTML = `<div class="empty-state"><p>No categories loaded.</p></div>`;
    }

    const examples = (app.examples || []).slice(0, 6);
    els.heroExamples.innerHTML = examples
      .map(
        (example) =>
          `<button class="hero-example" type="button" data-search-example="${escapeAttr(example)}">${escapeHtml(
            example
          )}</button>`
      )
      .join('');

    const sortOptions = meta.sort_options || [];
    if (sortOptions.length) {
      els.sortSelect.innerHTML = sortOptions
        .map(
          (option) =>
            `<option value="${escapeAttr(option.value)}">${escapeHtml(option.label)}</option>`
        )
        .join('');
    }
    els.sortSelect.value = state.sort;
    updateCategoryNav();
  }

  function updateCategoryNav() {
    const activeCategory = state.categories.length === 1 ? state.categories[0] : '';
    els.categoryNav.querySelectorAll('[data-category-select]').forEach((button) => {
      const value = button.dataset.categorySelect || '';
      const isActive = value
        ? value === activeCategory
        : !state.query && state.categories.length === 0;
      button.classList.toggle('is-active', isActive);
    });
  }

  function showDiscoveryView() {
    els.discoveryView.hidden = false;
    els.resultsView.hidden = true;
    updateCategoryNav();
    if (!state.featuredLoaded) loadFeatured();
  }

  function showResultsView() {
    els.discoveryView.hidden = true;
    els.resultsView.hidden = false;
  }

  async function loadFeatured() {
    if (state.featuredLoaded || state.featuredLoading) return;
    state.featuredLoading = true;
    try {
      const data = await fetchJson(`${API}/search?page_size=8&sort=popular`);
      state.featuredLoaded = true;
      renderGrid(
        els.featuredGrid,
        data.results || [],
        `<div class="empty-state"><span class="empty-state__icon" aria-hidden="true">🧺</span><h3>No shelf picks yet</h3><p>The synthetic catalogue is empty.</p></div>`
      );
    } catch (error) {
      els.featuredGrid.innerHTML = `<div class="error-state"><span class="error-state__icon" aria-hidden="true">!</span><h3>Shelf picks unavailable</h3><p>${escapeHtml(
        error.message
      )}</p></div>`;
    } finally {
      state.featuredLoading = false;
    }
  }

  function selectCategory(name) {
    if (name) {
      state.categories = [name];
      state.brands = [];
      state.availability = [];
      state.minPrice = null;
      state.maxPrice = null;
      state.privateOnly = false;
      state.query = '';
      els.searchInput.value = '';
      toggleClearButton();
      state.page = 1;
      closeSuggestions();
      runSearch({ resetPage: true, scroll: true, urlMode: 'push' });
      return;
    }

    state.categories = [];
    if (!hasContext()) {
      showDiscoveryView();
      updateUrl(false);
      return;
    }
    state.page = 1;
    runSearch({ resetPage: true, scroll: true, urlMode: 'replace' });
  }

  function browseAll() {
    state.query = '';
    state.categories = [];
    state.brands = [];
    state.availability = [];
    state.minPrice = null;
    state.maxPrice = null;
    state.privateOnly = false;
    state.sort = 'popular';
    state.page = 1;
    els.searchInput.value = '';
    toggleClearButton();
    closeSuggestions();
    runSearch({ resetPage: true, scroll: true, urlMode: 'push' });
  }

  // -------------------------------------------------------------------
  // Search execution and result rendering
  // -------------------------------------------------------------------
  async function runSearch({ resetPage = false, scroll = false, urlMode = 'replace' } = {}) {
    if (resetPage) state.page = 1;
    if (state.searchAbort) state.searchAbort.abort();
    const controller = new AbortController();
    state.searchAbort = controller;

    showResultsView();
    renderSkeletons();

    try {
      const data = await fetchJson(`${API}/search?${buildApiParams()}`, {
        signal: controller.signal,
      });
      if (controller.signal.aborted) return;

      state.query = (data.query || '').trim();
      state.page = data.page || 1;
      state.total = data.total || 0;
      state.totalPages = data.total_pages || 1;
      state.results = data.results || [];
      state.facets = data.facets || {};
      state.interpreted = data.interpreted || null;
      state.sort = ALLOWED_SORTS.has(data.sort) ? data.sort : state.sort;
      els.sortSelect.value = state.sort;
      syncSearchInput();
      toggleClearButton();

      renderResults(data);
      if (urlMode !== 'none') updateUrl(urlMode === 'push');
      if (scroll) {
        window.setTimeout(() => {
          els.resultsView.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }, 40);
      }
    } catch (error) {
      if (error.name === 'AbortError') return;
      renderResultsError(error.message || String(error));
    } finally {
      if (state.searchAbort === controller) state.searchAbort = null;
    }
  }

  function renderSkeletons() {
    els.resultsEyebrow.textContent = 'Searching catalogue';
    els.resultsTitle.textContent = state.query ? `Looking for “${state.query}”…` : 'Loading groceries…';
    els.resultsMeta.textContent = 'Running hybrid retrieval and applying hard constraints.';
    els.interpretedChips.innerHTML = '';
    els.activeFilters.innerHTML = '';
    els.pagination.innerHTML = '';
    els.resultsGrid.innerHTML = Array.from({ length: 8 })
      .map(() => '<div class="product-card skeleton-card" aria-hidden="true"></div>')
      .join('');
  }

  function renderResults(data) {
    const title = data.query
      ? `Results for “${data.query}”`
      : state.categories.length === 1
        ? state.categories[0]
        : 'All groceries';
    els.resultsTitle.textContent = title;
    els.resultsEyebrow.textContent =
      data.mode === 'browse' ? 'Browse catalogue' : 'Search results';

    const truncated = data.truncated
      ? ` · ranked preview capped at ${formatNumber(data.result_cap || 0)}`
      : '';
    els.resultsMeta.textContent = `${formatNumber(data.total || 0)} product${
      data.total === 1 ? '' : 's'
    } · ${Number(data.latency_ms || 0).toFixed(0)} ms${truncated} · synthetic catalogue`;

    renderInterpreted(data.interpreted, data.mode);
    renderFilters(data.facets || {});
    renderActiveFilters();
    renderGrid(
      els.resultsGrid,
      data.results || [],
      emptyStateHtml(data.query)
    );
    renderPagination();
    updateCategoryNav();
  }

  function renderInterpreted(parsed, mode) {
    if (!parsed || mode === 'browse') {
      els.interpretedChips.innerHTML = '';
      return;
    }
    const chips = [];
    if (parsed.corrected_terms && parsed.corrected_terms.length) {
      chips.push({
        text: `Spell-corrected: ${parsed.corrected_terms.join(', ')}`,
        warn: true,
      });
    }
    if (parsed.brands && parsed.brands.length) {
      chips.push({ text: `Brand: ${parsed.brands.join(', ')}` });
    }
    if (parsed.categories && parsed.categories.length) {
      chips.push({ text: `Category: ${parsed.categories.join(', ')}` });
    }
    if (parsed.size && parsed.size.display) {
      chips.push({ text: `Pack: ${parsed.size.display}` });
    }
    if (parsed.price_min !== null && parsed.price_min !== undefined && parsed.price_max !== null && parsed.price_max !== undefined) {
      chips.push({ text: `Price: ${money(parsed.price_min)}–${money(parsed.price_max)}` });
    } else if (parsed.price_max !== null && parsed.price_max !== undefined) {
      chips.push({ text: `Under ${money(parsed.price_max)}` });
    } else if (parsed.price_min !== null && parsed.price_min !== undefined) {
      chips.push({ text: `Above ${money(parsed.price_min)}` });
    }
    (parsed.warnings || []).forEach((warning) => {
      chips.push({ text: warning, warn: true });
    });
    els.interpretedChips.innerHTML = chips
      .map(
        (chip) =>
          `<span class="interpreted-chip${chip.warn ? ' interpreted-chip--warn' : ''}">${escapeHtml(
            chip.text
          )}</span>`
      )
      .join('');
  }

  function renderGrid(container, products, emptyHtml) {
    products.forEach((product) => {
      if (product && product.sku) state.productMap.set(product.sku, product);
    });
    if (!products.length) {
      container.innerHTML = emptyHtml || '';
      return;
    }
    container.innerHTML = products.map(productCardHtml).join('');
    refreshProductButtons();
  }

  function productCardHtml(product) {
    const qty = cartQty(product.sku);
    const isOut = product.availability === 'out_of_stock';
    const badges = [];
    if (product.is_private_label) {
      badges.push('<span class="badge badge--label">Thelawala</span>');
    }
    if (product.stale && product.availability !== 'out_of_stock') {
      badges.push('<span class="badge badge--warn">Stock unverified</span>');
    }
    if (
      product.availability === 'in_stock' &&
      product.stock_quantity !== null &&
      product.stock_quantity !== undefined &&
      product.stock_quantity <= 5
    ) {
      badges.push(`<span class="badge badge--warn">Only ${product.stock_quantity} left</span>`);
    }
    if (isOut) {
      badges.push('<span class="badge badge--muted">Out of stock</span>');
    }

    const stockNote =
      isOut && product.restock_date
        ? `<span class="product-stock-note">Restock ${escapeHtml(product.restock_date)}</span>`
        : product.stale
          ? '<span class="product-stock-note">Stock unverified</span>'
          : '';

    return `
      <article
        class="product-card${isOut ? ' is-unavailable' : ''}"
        data-sku="${escapeAttr(product.sku)}"
        tabindex="0"
        role="button"
        aria-label="${escapeAttr(`${product.name}, ${money(product.price)}, ${availabilityText(product)}`)}"
      >
        <div class="product-media" style="${tileVars(product.category)}">
          <div class="product-badges">${badges.join('')}</div>
          <span class="product-emoji" aria-hidden="true">${escapeHtml(product.category_icon || '🛒')}</span>
          ${stockNote}
        </div>
        <div class="product-body">
          <span class="product-brand">${escapeHtml(product.brand || 'Thelawala')}</span>
          <h3 class="product-name">${escapeHtml(product.name)}</h3>
          <span class="product-sub">${escapeHtml(product.pack_size || '')} · ${escapeHtml(
            product.category || ''
          )}</span>
          <div class="product-price-row">
            <span class="product-price">${escapeHtml(product.price_display || money(product.price))}</span>
            <span class="product-unit">incl. taxes</span>
          </div>
          <span class="product-availability">
            <span class="availability-dot availability-dot--${escapeAttr(product.availability || 'unknown')}"></span>
            ${escapeHtml(availabilityText(product))}
          </span>
          <div class="product-action">${actionHtml(product, qty)}</div>
        </div>
      </article>`;
  }

  function actionHtml(product, qty) {
    if (product.availability === 'out_of_stock') {
      return '<button class="add-button is-disabled" type="button" disabled>Out of stock</button>';
    }
    if (qty > 0) return stepperHtml(product.sku, qty);
    return `<button class="add-button" type="button" data-add="${escapeAttr(
      product.sku
    )}" aria-label="${escapeAttr(`Add ${product.name} to basket`)}">ADD <span aria-hidden="true">+</span></button>`;
  }

  function stepperHtml(sku, qty) {
    return `
      <div class="qty-stepper">
        <button type="button" data-dec="${escapeAttr(sku)}" aria-label="Remove one">−</button>
        <span>${qty}</span>
        <button type="button" data-inc="${escapeAttr(sku)}" aria-label="Add one">+</button>
      </div>`;
  }

  function availabilityText(product) {
    if (product.availability === 'in_stock') {
      return product.stock_quantity !== null && product.stock_quantity !== undefined && product.stock_quantity <= 5
        ? `In stock · ${product.stock_quantity} left`
        : 'In stock';
    }
    if (product.availability === 'out_of_stock') {
      return product.restock_date ? `Out of stock · restock ${product.restock_date}` : 'Out of stock';
    }
    return product.stale ? 'Stock unverified' : 'Availability unknown';
  }

  function refreshProductButtons() {
    document.querySelectorAll('.product-card[data-sku]').forEach((card) => {
      const sku = card.dataset.sku;
      const product = state.productMap.get(sku);
      const action = card.querySelector('.product-action');
      if (product && action) {
        action.innerHTML = actionHtml(product, cartQty(sku));
      }
    });

    const modalSlot = document.querySelector('[data-modal-action-slot]');
    if (modalSlot) {
      const sku = modalSlot.dataset.modalActionSlot;
      const product = state.productMap.get(sku);
      if (product) modalSlot.innerHTML = actionHtml(product, cartQty(sku));
    }
  }

  function emptyStateHtml(query) {
    const examples = (state.meta?.app?.examples || ['milk', 'oil under 200', 'atta 5kg']).slice(0, 3);
    const heading = query ? `No products matched “${query}”` : 'No products matched those filters';
    const copy = query
      ? 'The synthetic catalogue may not contain this exact combination, or a hard price/product constraint removed it. Try a broader query or clear a filter.'
      : 'Try widening the category, availability or price filters.';
    return `
      <div class="empty-state">
        <span class="empty-state__icon" aria-hidden="true">🧺</span>
        <h3>${escapeHtml(heading)}</h3>
        <p>${escapeHtml(copy)}</p>
        <div class="empty-state__actions">
          <button class="primary-button primary-button--small" type="button" data-clear-all>Clear filters</button>
          ${examples
            .map(
              (example) =>
                `<button class="ghost-button" style="min-height:37px;border-color:var(--line-strong);background:#fff;color:var(--green-800)" type="button" data-search-example="${escapeAttr(
                  example
                )}">Try “${escapeHtml(example)}”</button>`
            )
            .join('')}
        </div>
      </div>`;
  }

  function renderResultsError(message) {
    els.resultsEyebrow.textContent = 'Search unavailable';
    els.resultsTitle.textContent = 'Could not load search results';
    els.resultsMeta.textContent = 'The API did not return a result. Check that the portal service is running.';
    els.interpretedChips.innerHTML = '';
    els.activeFilters.innerHTML = '';
    els.pagination.innerHTML = '';
    els.resultsGrid.innerHTML = `
      <div class="error-state">
        <span class="error-state__icon" aria-hidden="true">!</span>
        <h3>The search service did not respond</h3>
        <p>${escapeHtml(message)}</p>
        <button class="primary-button primary-button--small" type="button" data-retry>Try again</button>
      </div>`;
  }

  // -------------------------------------------------------------------
  // Filters
  // -------------------------------------------------------------------
  function renderFilters(facets) {
    const metaCategories = state.meta?.categories || [];
    const categoryCounts = new Map((facets.categories || []).map((item) => [item.name, item.count]));
    const categoryRows = metaCategories.map((category) => {
      const count = categoryCounts.get(category.name) || 0;
      return filterOptionHtml({
        type: 'category',
        value: category.name,
        label: category.name,
        count,
        checked: state.categories.includes(category.name),
      });
    });

    if (!categoryRows.length) {
      (facets.categories || []).forEach((category) => {
        categoryRows.push(
          filterOptionHtml({
            type: 'category',
            value: category.name,
            label: category.name,
            count: category.count,
            checked: state.categories.includes(category.name),
          })
        );
      });
    }

    const facetBrands = facets.brands || [];
    const brandItems = facetBrands.length
      ? facetBrands
      : (state.meta?.brands || []).map((brand) => ({ name: brand.name, count: null }));
    const selectedBrand = state.brands[0] || '';
    if (selectedBrand && !brandItems.some((brand) => brand.name === selectedBrand)) {
      brandItems.unshift({ name: selectedBrand, count: null });
    }
    const brandOptions = brandItems
      .map(
        (brand) =>
          `<option value="${escapeAttr(brand.name)}"${brand.name === selectedBrand ? ' selected' : ''}>${escapeHtml(
            brand.name
          )}${brand.count !== null ? ` (${brand.count})` : ''}</option>`
      )
      .join('');

    const labels = state.meta?.availability_labels || {
      in_stock: 'In stock',
      unknown: 'Availability unknown',
      out_of_stock: 'Out of stock',
    };
    const availabilityCounts = new Map(
      (facets.availability || []).map((item) => [item.value, item.count])
    );
    const availabilityRows = ['in_stock', 'unknown', 'out_of_stock']
      .map((value) =>
        filterOptionHtml({
          type: 'availability',
          value,
          label: labels[value] || value,
          count: availabilityCounts.get(value) || 0,
          checked: state.availability.includes(value),
        })
      )
      .join('');

    const priceRange = facets.price || {};
    const priceFloor = priceRange.min !== null && priceRange.min !== undefined ? Math.floor(priceRange.min) : 0;
    const priceCeil = priceRange.max !== null && priceRange.max !== undefined ? Math.ceil(priceRange.max) : '';

    els.filtersContent.innerHTML = `
      <div class="filter-group">
        <h3 class="filter-group__title">Category <span>${metaCategories.length} aisles</span></h3>
        <div class="filter-options">${categoryRows.join('')}</div>
      </div>
      <div class="filter-group">
        <h3 class="filter-group__title">Brand</h3>
        <select class="filter-select" id="filterBrand" aria-label="Filter by brand">
          <option value="">All brands</option>
          ${brandOptions}
        </select>
      </div>
      <div class="filter-group">
        <h3 class="filter-group__title">Availability</h3>
        <div class="filter-options">${availabilityRows}</div>
      </div>
      <form class="filter-group" id="priceFilterForm">
        <h3 class="filter-group__title">Price <span>₹</span></h3>
        <div class="price-inputs">
          <input id="priceMin" type="number" min="0" step="1" inputmode="numeric" placeholder="${escapeAttr(
            String(priceFloor)
          )}" value="${state.minPrice !== null ? escapeAttr(String(state.minPrice)) : ''}" aria-label="Minimum price">
          <input id="priceMax" type="number" min="0" step="1" inputmode="numeric" placeholder="${escapeAttr(
            String(priceCeil)
          )}" value="${state.maxPrice !== null ? escapeAttr(String(state.maxPrice)) : ''}" aria-label="Maximum price">
        </div>
        <button class="price-apply" type="submit">Apply price</button>
      </form>
      <div class="filter-group">
        <h3 class="filter-group__title">Labels</h3>
        <label class="filter-option">
          <input type="checkbox" id="filterPrivate"${state.privateOnly ? ' checked' : ''}>
          <span class="filter-option__name">Thelawala private label</span>
        </label>
      </div>`;
  }

  function filterOptionHtml({ type, value, label, count, checked }) {
    return `
      <label class="filter-option">
        <input type="checkbox" data-filter-${type} value="${escapeAttr(value)}"${checked ? ' checked' : ''}>
        <span class="filter-option__name">${escapeHtml(label)}</span>
        <span class="filter-option__count">${count === null || count === undefined ? '' : formatNumber(count)}</span>
      </label>`;
  }

  function onFilterChange(event) {
    const category = event.target.closest('[data-filter-category]');
    if (category) {
      state.categories = toggleValue(state.categories, category.value, category.checked);
      state.page = 1;
      runAfterFilterChange();
      return;
    }
    const availability = event.target.closest('[data-filter-availability]');
    if (availability) {
      state.availability = toggleValue(state.availability, availability.value, availability.checked);
      state.page = 1;
      runAfterFilterChange();
      return;
    }
    if (event.target.id === 'filterBrand') {
      state.brands = event.target.value ? [event.target.value] : [];
      state.page = 1;
      runAfterFilterChange();
      return;
    }
    if (event.target.id === 'filterPrivate') {
      state.privateOnly = event.target.checked;
      state.page = 1;
      runAfterFilterChange();
    }
  }

  function onFilterSubmit(event) {
    if (event.target.id !== 'priceFilterForm') return;
    event.preventDefault();
    applyPriceFilter();
  }

  function onFilterClick(event) {
    if (event.target.closest('[data-apply-price]')) applyPriceFilter();
  }

  function applyPriceFilter() {
    const minInput = document.getElementById('priceMin');
    const maxInput = document.getElementById('priceMax');
    const min = numberOrNull(minInput?.value);
    const max = numberOrNull(maxInput?.value);
    if (min !== null && max !== null && min > max) {
      showToast('Minimum price must be less than or equal to maximum price.', 'error');
      return;
    }
    state.minPrice = min;
    state.maxPrice = max;
    state.page = 1;
    runAfterFilterChange();
  }

  function toggleValue(values, value, checked) {
    const next = values.filter((item) => item !== value);
    if (checked) next.push(value);
    return next;
  }

  function runAfterFilterChange() {
    if (!hasContext()) {
      showDiscoveryView();
      updateUrl(false);
      return;
    }
    runSearch({ resetPage: true, urlMode: 'replace' });
  }

  function resetFilters({ clearQuery = false } = {}) {
    state.categories = [];
    state.brands = [];
    state.availability = [];
    state.minPrice = null;
    state.maxPrice = null;
    state.privateOnly = false;
    state.page = 1;
    if (clearQuery) {
      state.query = '';
      els.searchInput.value = '';
      toggleClearButton();
    }
    if (!hasContext()) {
      showDiscoveryView();
      updateUrl(false);
    } else {
      runSearch({ resetPage: true, urlMode: 'replace' });
    }
  }

  function removeFilter(type, value) {
    if (type === 'category') state.categories = state.categories.filter((item) => item !== value);
    if (type === 'brand') state.brands = [];
    if (type === 'availability') {
      state.availability = state.availability.filter((item) => item !== value);
    }
    if (type === 'price') {
      state.minPrice = null;
      state.maxPrice = null;
    }
    if (type === 'private') state.privateOnly = false;
    state.page = 1;
    runAfterFilterChange();
  }

  function renderActiveFilters() {
    const chips = [];
    const labels = state.meta?.availability_labels || {
      in_stock: 'In stock',
      unknown: 'Availability unknown',
      out_of_stock: 'Out of stock',
    };
    state.categories.forEach((value) => {
      chips.push(activeFilterHtml('category', value, value));
    });
    state.brands.forEach((value) => {
      chips.push(activeFilterHtml('brand', value, value));
    });
    state.availability.forEach((value) => {
      chips.push(activeFilterHtml('availability', value, labels[value] || value));
    });
    if (state.minPrice !== null || state.maxPrice !== null) {
      const label =
        state.minPrice !== null && state.maxPrice !== null
          ? `${money(state.minPrice)}–${money(state.maxPrice)}`
          : state.maxPrice !== null
            ? `Under ${money(state.maxPrice)}`
            : `Above ${money(state.minPrice)}`;
      chips.push(activeFilterHtml('price', 'price', label));
    }
    if (state.privateOnly) chips.push(activeFilterHtml('private', 'private', 'Private label'));

    if (!chips.length) {
      els.activeFilters.innerHTML = '';
      return;
    }
    chips.push(
      `<span class="active-filter active-filter--reset"><button type="button" data-clear-all>Reset all</button></span>`
    );
    els.activeFilters.innerHTML = chips.join('');
  }

  function activeFilterHtml(type, value, label) {
    return `<span class="active-filter">${escapeHtml(label)}<button type="button" data-remove-filter="${escapeAttr(
      type
    )}" data-filter-value="${escapeAttr(value)}" aria-label="Remove ${escapeAttr(label)} filter">×</button></span>`;
  }

  function toggleFilters() {
    const open = els.filtersPanel.classList.toggle('is-open');
    els.filterToggle.setAttribute('aria-expanded', String(open));
  }

  function onPaginationClick(event) {
    const button = event.target.closest('[data-page]');
    if (!button || button.disabled) return;
    const page = Number.parseInt(button.dataset.page, 10);
    if (!Number.isFinite(page) || page < 1 || page === state.page) return;
    state.page = page;
    runSearch({ urlMode: 'push', scroll: true });
  }

  function renderPagination() {
    const total = state.totalPages;
    const page = state.page;
    if (total <= 1) {
      els.pagination.innerHTML = '';
      return;
    }
    const items = [];
    items.push(
      `<button class="page-button" type="button" data-page="${page - 1}"${
        page <= 1 ? ' disabled' : ''
      } aria-label="Previous page">←</button>`
    );
    buildPageNumbers(total, page).forEach((item) => {
      if (item === '...') {
        items.push('<span class="page-ellipsis">…</span>');
      } else {
        items.push(
          `<button class="page-button${item === page ? ' is-active' : ''}" type="button" data-page="${item}"${
            item === page ? ' aria-current="page"' : ''
          }>${item}</button>`
        );
      }
    });
    items.push(
      `<button class="page-button" type="button" data-page="${page + 1}"${
        page >= total ? ' disabled' : ''
      } aria-label="Next page">→</button>`
    );
    els.pagination.innerHTML = items.join('');
  }

  function buildPageNumbers(total, current) {
    if (total <= 7) return Array.from({ length: total }, (_, index) => index + 1);
    const pages = new Set([1, total, current, current - 1, current + 1]);
    if (current <= 4) [2, 3, 4, 5].forEach((page) => pages.add(page));
    if (current >= total - 3) {
      [total - 4, total - 3, total - 2, total - 1].forEach((page) => pages.add(page));
    }
    const sorted = [...pages].filter((page) => page >= 1 && page <= total).sort((a, b) => a - b);
    const output = [];
    let previous = 0;
    sorted.forEach((page) => {
      if (previous && page - previous > 1) output.push('...');
      output.push(page);
      previous = page;
    });
    return output;
  }

  // -------------------------------------------------------------------
  // Typeahead and search box
  // -------------------------------------------------------------------
  function onSearchInput() {
    state.query = els.searchInput.value;
    toggleClearButton();
    state.suggestIndex = -1;
    if (!state.query.trim()) {
      showRecentSuggestions();
      return;
    }
    window.clearTimeout(state.suggestTimer);
    state.suggestTimer = window.setTimeout(() => loadSuggestions(state.query), 170);
  }

  function onSearchFocus() {
    if (state.query.trim()) {
      window.clearTimeout(state.suggestTimer);
      state.suggestTimer = window.setTimeout(() => loadSuggestions(state.query), 40);
    } else {
      showRecentSuggestions();
    }
  }

  function onSearchKeydown(event) {
    const isOpen = !els.suggestPanel.hidden;
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      if (!isOpen) {
        if (els.searchInput.value.trim()) loadSuggestions(els.searchInput.value);
        else showRecentSuggestions();
      }
      moveSuggestion(1);
      return;
    }
    if (event.key === 'ArrowUp') {
      event.preventDefault();
      moveSuggestion(-1);
      return;
    }
    if (event.key === 'Escape') {
      closeSuggestions();
      return;
    }
    if (event.key === 'Enter' && isOpen && state.suggestIndex >= 0) {
      const active = state.suggestItems[state.suggestIndex];
      if (active) {
        event.preventDefault();
        active.click();
      }
    }
  }

  async function loadSuggestions(query) {
    const trimmed = String(query || '').trim();
    if (!trimmed) {
      showRecentSuggestions();
      return;
    }
    if (state.suggestAbort) state.suggestAbort.abort();
    const controller = new AbortController();
    state.suggestAbort = controller;
    state.suggestQuery = trimmed;
    renderSuggestLoading(trimmed);

    try {
      const data = await fetchJson(
        `${API}/suggest?q=${encodeURIComponent(trimmed)}&limit=6`,
        { signal: controller.signal }
      );
      if (controller.signal.aborted || state.suggestQuery !== trimmed) return;
      renderSuggestionData(data);
    } catch (error) {
      if (error.name === 'AbortError') return;
      if (state.suggestQuery !== trimmed) return;
      els.suggestPanel.innerHTML = `<div class="suggest-empty">Typeahead is unavailable right now. Press Search to try the full search.</div>`;
      openSuggestions();
    } finally {
      if (state.suggestAbort === controller) state.suggestAbort = null;
    }
  }

  function renderSuggestLoading(query) {
    els.suggestPanel.innerHTML = `<div class="suggest-loading"><span class="spinner" aria-hidden="true"></span> Searching for “${escapeHtml(
      query
    )}”…</div>`;
    openSuggestions();
  }

  function renderSuggestionData(data) {
    const query = data.query || state.suggestQuery;
    const sections = [];
    const products = data.products || [];
    const queries = data.queries || [];
    const categories = data.categories || [];

    if (products.length) {
      sections.push('<div class="suggest-section"><div class="suggest-label">Products</div>');
      products.forEach((product) => {
        sections.push(`
          <button class="suggest-item" type="button" data-open-product="${escapeAttr(product.sku)}" role="option">
            <span class="suggest-item__icon" style="${tileVars(product.category)}" aria-hidden="true">${escapeHtml(
              product.category_icon || '🛒'
            )}</span>
            <span class="suggest-item__copy">
              <strong>${escapeHtml(product.name)}</strong>
              <small>${escapeHtml(product.brand || '')} · ${escapeHtml(product.pack_size || '')} · ${escapeHtml(
                availabilityText(product)
              )}</small>
            </span>
            <span class="suggest-item__price">${escapeHtml(product.price_display || money(product.price))}</span>
          </button>`);
      });
      sections.push('</div>');
    }

    if (queries.length) {
      sections.push('<div class="suggest-section"><div class="suggest-label">Search ideas</div>');
      queries.forEach((suggestion) => {
        sections.push(`
          <button class="suggest-item suggest-item--query" type="button" data-suggest-query="${escapeAttr(
            suggestion
          )}" role="option">
            <span class="suggest-item__icon" aria-hidden="true">🔎</span>
            <span class="suggest-item__copy"><strong>${escapeHtml(suggestion)}</strong><small>Search this phrase</small></span>
          </button>`);
      });
      sections.push('</div>');
    }

    if (categories.length) {
      sections.push('<div class="suggest-section"><div class="suggest-label">Categories</div>');
      categories.forEach((category) => {
        sections.push(`
          <button class="suggest-item suggest-item--category" type="button" data-suggest-category="${escapeAttr(
            category.name
          )}" role="option">
            <span class="suggest-item__icon" aria-hidden="true">${escapeHtml(category.icon || '🛒')}</span>
            <span class="suggest-item__copy"><strong>${escapeHtml(category.name)}</strong><small>${formatNumber(
              category.count || 0
            )} products</small></span>
          </button>`);
      });
      sections.push('</div>');
    }

    if (!products.length && !queries.length && !categories.length) {
      sections.push(
        `<div class="suggest-empty">No quick matches for “${escapeHtml(query)}”. Press Search to run the full hybrid retrieval.</div>`
      );
    }

    sections.push(
      `<button class="suggest-item suggest-item--all" type="button" data-suggest-query="${escapeAttr(
        query
      )}">See all results for “${escapeHtml(query)}” <span aria-hidden="true">→</span></button>`
    );

    els.suggestPanel.innerHTML = sections.join('');
    state.suggestItems = Array.from(els.suggestPanel.querySelectorAll('.suggest-item'));
    state.suggestIndex = -1;
    openSuggestions();
  }

  function showRecentSuggestions() {
    window.clearTimeout(state.suggestTimer);
    state.suggestItems = [];
    state.suggestIndex = -1;
    const recents = state.recent.slice(0, 5);
    const examples = (state.meta?.app?.examples || ['milk', 'oil under 200', 'atta 5kg']).slice(0, 6);
    const sections = [];

    if (recents.length) {
      sections.push('<div class="suggest-section"><div class="suggest-label">Recent searches</div>');
      recents.forEach((query) => {
        sections.push(
          `<button class="suggest-item suggest-item--query" type="button" data-suggest-query="${escapeAttr(
            query
          )}" role="option"><span class="suggest-item__icon" aria-hidden="true">🕘</span><span class="suggest-item__copy"><strong>${escapeHtml(
            query
          )}</strong><small>Recent search</small></span></button>`
        );
      });
      sections.push(
        '<button class="suggest-item suggest-item--all" type="button" data-recent-clear>Clear recent searches</button></div>'
      );
    }

    if (examples.length) {
      sections.push('<div class="suggest-section"><div class="suggest-label">Try searching</div>');
      examples.forEach((query) => {
        sections.push(
          `<button class="suggest-item suggest-item--query" type="button" data-suggest-query="${escapeAttr(
            query
          )}" role="option"><span class="suggest-item__icon" aria-hidden="true">✨</span><span class="suggest-item__copy"><strong>${escapeHtml(
            query
          )}</strong><small>Example query</small></span></button>`
        );
      });
      sections.push('</div>');
    }

    if (!sections.length) {
      sections.push('<div class="suggest-empty">Start typing to search the synthetic grocery catalogue.</div>');
    }
    els.suggestPanel.innerHTML = sections.join('');
    state.suggestItems = Array.from(els.suggestPanel.querySelectorAll('.suggest-item'));
    openSuggestions();
  }

  function openSuggestions() {
    els.suggestPanel.hidden = false;
    els.searchInput.setAttribute('aria-expanded', 'true');
  }

  function closeSuggestions() {
    els.suggestPanel.hidden = true;
    els.searchInput.setAttribute('aria-expanded', 'false');
    state.suggestIndex = -1;
    state.suggestItems.forEach((item) => item.classList.remove('is-active'));
  }

  function moveSuggestion(direction) {
    if (!state.suggestItems.length) return;
    state.suggestIndex += direction;
    if (state.suggestIndex < 0) state.suggestIndex = state.suggestItems.length - 1;
    if (state.suggestIndex >= state.suggestItems.length) state.suggestIndex = 0;
    state.suggestItems.forEach((item, index) => {
      item.classList.toggle('is-active', index === state.suggestIndex);
    });
    state.suggestItems[state.suggestIndex].scrollIntoView({ block: 'nearest' });
  }

  function onSuggestHover(event) {
    const item = event.target.closest('.suggest-item');
    if (!item) return;
    state.suggestIndex = state.suggestItems.indexOf(item);
    state.suggestItems.forEach((candidate, index) => {
      candidate.classList.toggle('is-active', index === state.suggestIndex);
    });
  }

  function onSubmitSearch(event) {
    event.preventDefault();
    const query = els.searchInput.value.trim();
    state.query = query;
    state.page = 1;
    closeSuggestions();
    toggleClearButton();
    if (query) saveRecent(query);
    if (!query && !hasAnyFilter()) {
      showDiscoveryView();
      updateUrl(false);
      return;
    }
    runSearch({ resetPage: true, scroll: true, urlMode: 'push' });
  }

  function onClearSearch() {
    els.searchInput.value = '';
    state.query = '';
    toggleClearButton();
    closeSuggestions();
    state.page = 1;
    if (hasAnyFilter()) {
      runSearch({ resetPage: true, urlMode: 'replace' });
    } else {
      showDiscoveryView();
      updateUrl(false);
    }
    els.searchInput.focus();
  }

  function selectSuggestionQuery(query) {
    els.searchInput.value = query;
    state.query = query;
    state.page = 1;
    toggleClearButton();
    closeSuggestions();
    saveRecent(query);
    runSearch({ resetPage: true, scroll: true, urlMode: 'push' });
  }

  function saveRecent(query) {
    const normalized = query.trim();
    if (!normalized) return;
    state.recent = [normalized, ...state.recent.filter((item) => item.toLowerCase() !== normalized.toLowerCase())].slice(
      0,
      8
    );
    try {
      localStorage.setItem(RECENT_KEY, JSON.stringify(state.recent));
    } catch {
      /* localStorage can be unavailable in private modes. */
    }
  }

  function clearRecent() {
    state.recent = [];
    try {
      localStorage.removeItem(RECENT_KEY);
    } catch {
      /* ignore */
    }
    showRecentSuggestions();
  }

  // -------------------------------------------------------------------
  // Product modal and basket
  // -------------------------------------------------------------------
  async function openProduct(sku) {
    const cached = state.productMap.get(sku) || state.cart[sku]?.product || null;
    state.modalSku = sku;
    if (cached) renderProductModal(cached, true);

    try {
      const detail = await fetchJson(`${API}/products/${encodeURIComponent(sku)}`);
      if (state.modalSku !== sku) return;
      const merged = { ...(cached || {}), ...detail };
      merged.pack_size = detail.pack_size_display || cached?.pack_size || '';
      merged.price_display = detail.price_display || money(detail.price);
      merged.category_icon = detail.category_icon || cached?.category_icon || '🛒';
      merged.reasons = cached?.reasons || [];
      state.productMap.set(sku, merged);
      renderProductModal(merged, false);
      refreshProductButtons();
    } catch (error) {
      if (state.modalSku !== sku) return;
      if (cached) {
        renderProductModal(cached, false);
        showToast(`Product details could not load: ${error.message}`, 'error');
      } else {
        showToast(`Product details could not load: ${error.message}`, 'error');
      }
    }
  }

  function renderProductModal(product, loading) {
    state.modalSku = product.sku || state.modalSku;
    const qty = cartQty(product.sku);
    const reasons = (product.reasons || []).filter(Boolean).slice(0, 5);
    const description =
      product.description ||
      'Synthetic catalogue entry. Product descriptions are generated fixtures, not real marketing copy.';
    const modal = `
      <div class="modal-overlay" id="productModal">
        <div class="product-modal" role="dialog" aria-modal="true" aria-labelledby="productModalTitle">
          <button class="icon-button modal-close" type="button" data-modal-close aria-label="Close product details">×</button>
          <div class="modal-media" style="${tileVars(product.category)}">
            <span aria-hidden="true">${escapeHtml(product.category_icon || '🛒')}</span>
          </div>
          <div class="modal-body">
            <span class="modal-brand">${escapeHtml(product.brand || 'Thelawala')}</span>
            <h2 id="productModalTitle">${escapeHtml(product.name || 'Loading product…')}</h2>
            <p class="modal-sub">${escapeHtml(product.pack_size || '')} · ${escapeHtml(
              product.category || ''
            )}</p>
            <div class="modal-price">
              <strong>${escapeHtml(product.price_display || money(product.price))}</strong>
              <span>incl. taxes</span>
            </div>
            <span class="modal-availability"><span class="availability-dot availability-dot--${escapeAttr(
              product.availability || 'unknown'
            )}"></span>${escapeHtml(availabilityText(product))}</span>
            <p class="modal-description">${escapeHtml(
              loading ? 'Loading the full synthetic product record…' : description
            )}</p>
            ${
              reasons.length
                ? `<div class="modal-reasons"><strong>Why this result appears</strong><ul>${reasons
                    .map((reason) => `<li>${escapeHtml(reason)}</li>`)
                    .join('')}</ul></div>`
                : ''
            }
            <div class="modal-actions" data-modal-action-slot="${escapeAttr(product.sku)}">
              ${actionHtml(product, qty)}
              <span class="modal-sku">SKU ${escapeHtml(product.sku || '')}</span>
            </div>
          </div>
        </div>
      </div>`;
    els.productModalRoot.innerHTML = modal;
    syncBodyLock();
  }

  function closeProductModal() {
    els.productModalRoot.innerHTML = '';
    state.modalSku = null;
    syncBodyLock();
  }

  function loadCart() {
    try {
      const parsed = JSON.parse(localStorage.getItem(CART_KEY) || '{}');
      const cart = {};
      Object.entries(parsed || {}).forEach(([sku, item]) => {
        if (item && item.product && Number(item.qty) > 0) {
          cart[sku] = { product: item.product, qty: Number(item.qty) };
        }
      });
      return cart;
    } catch {
      return {};
    }
  }

  function loadRecent() {
    try {
      const parsed = JSON.parse(localStorage.getItem(RECENT_KEY) || '[]');
      return Array.isArray(parsed) ? parsed.filter((item) => typeof item === 'string').slice(0, 8) : [];
    } catch {
      return [];
    }
  }

  function saveCart() {
    try {
      localStorage.setItem(CART_KEY, JSON.stringify(state.cart));
    } catch {
      /* ignore */
    }
  }

  function cartQty(sku) {
    return state.cart[sku]?.qty || 0;
  }

  function addToCart(sku) {
    const product = state.productMap.get(sku) || state.cart[sku]?.product;
    if (!product) return;
    if (product.availability === 'out_of_stock') {
      showToast('This product is out of stock in the synthetic inventory feed.', 'error');
      return;
    }
    state.cart[sku] = { product: { ...product }, qty: cartQty(sku) + 1 };
    saveCart();
    updateCartUI();
    refreshProductButtons();
    showToast(`${product.name} added to your demo basket.`);
  }

  function changeCartQty(sku, delta) {
    const item = state.cart[sku];
    if (!item) return;
    const next = item.qty + delta;
    if (next <= 0) {
      delete state.cart[sku];
    } else {
      state.cart[sku] = { ...item, qty: next };
    }
    saveCart();
    updateCartUI();
    refreshProductButtons();
  }

  function removeCartItem(sku) {
    delete state.cart[sku];
    saveCart();
    updateCartUI();
    refreshProductButtons();
  }

  function updateCartUI() {
    const entries = Object.values(state.cart);
    const count = entries.reduce((total, item) => total + item.qty, 0);
    const subtotal = entries.reduce((total, item) => total + Number(item.product.price || 0) * item.qty, 0);
    els.cartCount.textContent = count > 99 ? '99+' : String(count);
    els.cartLabel.textContent = `${count} item${count === 1 ? '' : 's'}`;
    els.cartSubtotal.textContent = money(subtotal);

    if (!entries.length) {
      els.cartItems.innerHTML = '';
      els.cartEmpty.classList.add('is-visible');
    } else {
      els.cartEmpty.classList.remove('is-visible');
      els.cartItems.innerHTML = entries
        .map(({ product, qty }) => {
          return `
            <article class="cart-item">
              <div class="cart-item__media" style="${tileVars(product.category)}" aria-hidden="true">${escapeHtml(
                product.category_icon || '🛒'
              )}</div>
              <div class="cart-item__copy">
                <strong>${escapeHtml(product.name)}</strong>
                <small>${escapeHtml(product.brand || '')} · ${escapeHtml(product.pack_size || '')}</small>
                <div class="cart-item__price">${escapeHtml(product.price_display || money(product.price))}</div>
              </div>
              <div class="cart-item__controls">
                ${stepperHtml(product.sku, qty)}
                <button class="cart-item__remove" type="button" data-remove-cart="${escapeAttr(
                  product.sku
                )}">Remove</button>
              </div>
            </article>`;
        })
        .join('');
    }
    refreshProductButtons();
  }

  function openCart() {
    els.cartDrawer.classList.add('is-open');
    els.cartDrawer.setAttribute('aria-hidden', 'false');
    els.cartOverlay.hidden = false;
    syncBodyLock();
  }

  function closeCart() {
    els.cartDrawer.classList.remove('is-open');
    els.cartDrawer.setAttribute('aria-hidden', 'true');
    els.cartOverlay.hidden = true;
    syncBodyLock();
  }

  function isModalOpen() {
    return Boolean(els.productModalRoot.firstElementChild);
  }

  function isCartOpen() {
    return els.cartDrawer.classList.contains('is-open');
  }

  function syncBodyLock() {
    document.body.classList.toggle('no-scroll', isModalOpen() || isCartOpen());
  }

  // -------------------------------------------------------------------
  // Global event delegation
  // -------------------------------------------------------------------
  function onDocumentClick(event) {
    const target = event.target;
    if (!(target instanceof Element)) return;

    const toastTrigger = target.closest('[data-toast]');
    if (toastTrigger) {
      showToast(toastTrigger.dataset.toast);
      return;
    }

    const addButton = target.closest('[data-add]');
    if (addButton) {
      addToCart(addButton.dataset.add);
      return;
    }

    const increase = target.closest('[data-inc]');
    if (increase) {
      changeCartQty(increase.dataset.inc, 1);
      return;
    }

    const decrease = target.closest('[data-dec]');
    if (decrease) {
      changeCartQty(decrease.dataset.dec, -1);
      return;
    }

    const removeCart = target.closest('[data-remove-cart]');
    if (removeCart) {
      removeCartItem(removeCart.dataset.removeCart);
      return;
    }

    const removeFilterButton = target.closest('[data-remove-filter]');
    if (removeFilterButton) {
      removeFilter(removeFilterButton.dataset.removeFilter, removeFilterButton.dataset.filterValue);
      return;
    }

    const clearAll = target.closest('[data-clear-all]');
    if (clearAll) {
      resetFilters();
      return;
    }

    const retry = target.closest('[data-retry]');
    if (retry) {
      runSearch({ urlMode: 'replace' });
      return;
    }

    const categoryButton = target.closest('[data-category-select]');
    if (categoryButton) {
      selectCategory(categoryButton.dataset.categorySelect || '');
      return;
    }

    const browseAllButton = target.closest('[data-browse-all]');
    if (browseAllButton) {
      browseAll();
      return;
    }

    const example = target.closest('[data-search-example]');
    if (example) {
      selectSuggestionQuery(example.dataset.searchExample);
      return;
    }

    const querySuggestion = target.closest('[data-suggest-query]');
    if (querySuggestion) {
      selectSuggestionQuery(querySuggestion.dataset.suggestQuery);
      return;
    }

    const categorySuggestion = target.closest('[data-suggest-category]');
    if (categorySuggestion) {
      closeSuggestions();
      selectCategory(categorySuggestion.dataset.suggestCategory);
      return;
    }

    const recentClear = target.closest('[data-recent-clear]');
    if (recentClear) {
      clearRecent();
      return;
    }

    const openProductButton = target.closest('[data-open-product]');
    if (openProductButton) {
      closeSuggestions();
      openProduct(openProductButton.dataset.openProduct);
      return;
    }

    const modalClose = target.closest('[data-modal-close]');
    if (modalClose) {
      closeProductModal();
      return;
    }

    const pageButton = target.closest('[data-page]');
    if (pageButton) {
      onPaginationClick(event);
      return;
    }

    const productCard = target.closest('.product-card[data-sku]');
    if (productCard) {
      openProduct(productCard.dataset.sku);
      return;
    }

    if (!els.searchShell.contains(target)) {
      closeSuggestions();
    }
  }

  function onDocumentKeydown(event) {
    if (event.key === 'Escape') {
      if (isModalOpen()) {
        closeProductModal();
        return;
      }
      if (isCartOpen()) {
        closeCart();
        return;
      }
      closeSuggestions();
      return;
    }
    if (
      (event.key === 'Enter' || event.key === ' ') &&
      event.target instanceof Element &&
      event.target.matches('.product-card[data-sku]')
    ) {
      event.preventDefault();
      openProduct(event.target.dataset.sku);
    }
  }

  // -------------------------------------------------------------------
  // Utilities
  // -------------------------------------------------------------------
  async function fetchJson(url, options = {}) {
    const response = await fetch(url, {
      ...options,
      headers: {
        Accept: 'application/json',
        ...(options.headers || {}),
      },
    });
    let data = null;
    try {
      data = await response.json();
    } catch {
      data = null;
    }
    if (!response.ok) {
      let message = `Request failed (${response.status})`;
      if (data && data.detail) {
        message = Array.isArray(data.detail)
          ? data.detail.map((item) => item.msg || String(item)).join(', ')
          : String(data.detail);
      }
      throw new Error(message);
    }
    return data || {};
  }

  function tileVars(category) {
    const colors = CATEGORY_STYLES[category] || ['#f0f8e9', '#dcefd0'];
    return `--tile-a:${colors[0]};--tile-b:${colors[1]};`;
  }

  function money(value) {
    return `₹${inr.format(Number(value) || 0)}`;
  }

  function formatNumber(value) {
    return new Intl.NumberFormat('en-IN').format(Number(value) || 0);
  }

  function escapeHtml(value) {
    return String(value ?? '').replace(/[&<>"']/g, (character) => {
      return {
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;',
      }[character];
    });
  }

  function escapeAttr(value) {
    return escapeHtml(value);
  }

  function showToast(message, tone = '') {
    window.clearTimeout(toastTimer);
    els.toast.textContent = message;
    els.toast.className = `toast is-visible${tone === 'error' ? ' toast--error' : ''}`;
    toastTimer = window.setTimeout(() => {
      els.toast.className = 'toast';
    }, 3600);
  }
})();
