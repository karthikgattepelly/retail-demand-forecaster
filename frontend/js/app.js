import {
  fetchHealth,
  fetchProducts,
  fetchProductHistory,
  predictDemand,
  fetchPredictionHistory,
  fetchPredictionHistoryDetail,
} from './api.js';
import { icon } from './icons.js';
import {
  initProductSelector,
  renderEmptyState,
  renderProductHero,
} from './products.js';
import { createFormState, applyDefaults, renderForecastForm } from './forecast.js';
import { renderResults } from './results.js';
import { renderGraphView } from './graph.js';
import {
  createHistoryState,
  invalidateHistory,
  renderHistoryView,
} from './history.js';

const state = {
  health: null,
  healthLoading: true,
  products: [],
  productsLoading: false,

  currentStep: 1,

  selectedProduct: null,
  productHistory: null,
  historyLoading: false,

  prediction: null,
  predictLoading: false,

  errorMessage: null,

  // Component-local state from the original React components.
  searchTerm: '',
  dropdownOpen: false,
  form: createFormState(),
  showFullInputs: false,
  chartHover: null,

  // New dedicated views: 'main' | 'graph' | 'history'.
  view: 'main',
  mainScrollY: 0,
  history: createHistoryState(),
};

const els = {
  brandIcon: document.getElementById('brand-icon'),
  modelBadge: document.getElementById('model-badge'),
  statusBadge: document.getElementById('status-badge'),
  errorBanner: document.getElementById('error-banner'),
  errorText: document.getElementById('error-text'),
  errorIcon: document.getElementById('error-icon'),
  errorDismiss: document.getElementById('error-dismiss'),
  mainView: document.getElementById('main-view'),
  graphView: document.getElementById('graph-view'),
  historyView: document.getElementById('history-view'),
  historyNav: document.getElementById('history-nav'),
  historyNavIcon: document.getElementById('history-nav-icon'),
};

els.brandIcon.innerHTML = icon('barChart3', 22);
els.errorIcon.innerHTML = icon('alertCircle', 18);
els.historyNavIcon.innerHTML = icon('fileText', 14);

function renderHeader() {
  const isHealthy = state.health?.status === 'healthy';

  if (state.health?.model_loaded) {
    els.modelBadge.hidden = false;
    els.modelBadge.innerHTML = `${icon('sparkles', 13, 'indigo')}<span>${state.health.model_name || 'Ensemble Model'}</span>`;
  } else {
    els.modelBadge.hidden = true;
    els.modelBadge.innerHTML = '';
  }

  const text = state.healthLoading
    ? 'Connecting...'
    : isHealthy
      ? `Live (${(state.health?.products_count ?? 0).toLocaleString()} Products)`
      : 'Degraded Model';

  els.statusBadge.innerHTML = `<span class="status-dot ${isHealthy ? 'active' : 'warning'}"></span><span>${text}</span>`;
  els.historyNav.classList.toggle('active', state.view === 'history');
}

function renderErrorBanner() {
  els.errorBanner.hidden = !state.errorMessage;
  els.errorText.textContent = state.errorMessage || '';
}

function renderStepper() {
  const items = document.querySelectorAll('#stepper .step-item');
  items.forEach((el) => {
    const step = Number(el.dataset.step);
    const active = state.currentStep === step;
    const completed = state.currentStep > step;
    el.classList.toggle('active', active);
    el.classList.toggle('completed', completed && step < 3);

    const clickable = step === 1 || (step === 2 && Boolean(state.selectedProduct)) || (step === 3 && Boolean(state.prediction));
    el.classList.toggle('clickable', clickable);
  });
}

let selectorApi = null;

function renderAll() {
  els.mainView.hidden = state.view !== 'main';
  els.graphView.hidden = state.view !== 'graph';
  els.historyView.hidden = state.view !== 'history';

  renderHeader();
  renderErrorBanner();
  renderStepper();
  if (selectorApi) selectorApi.render();
  renderEmptyState(state, handleSelectProduct);
  renderProductHero(state);
  renderForecastForm(state, formHandlers);
  renderResults(state, resultHandlers);
  renderGraphView(state, graphHandlers);
  renderHistoryView(state, historyHandlers);
}

/* ------------------------------------------------------------------------- */
/* View routing                                                              */
/* ------------------------------------------------------------------------- */

function parseRoute() {
  const route = window.location.hash.replace(/^#\/?/, '');

  if (route === 'graph') return { view: 'graph', detailId: null };
  if (route === 'history') return { view: 'history', detailId: null };

  const detailMatch = route.match(/^history\/(\d+)$/);
  if (detailMatch) {
    return { view: 'history', detailId: Number(detailMatch[1]) };
  }

  return { view: 'main', detailId: null };
}

function routeUrl(view, detailId = null) {
  const base = `${window.location.pathname}${window.location.search}`;
  if (view === 'graph') return `${base}#/graph`;
  if (view === 'history') {
    return `${base}#/history${detailId != null ? `/${detailId}` : ''}`;
  }
  return base;
}

function navigate(view, { detailId = null } = {}) {
  if (state.view === 'main') {
    state.mainScrollY = window.scrollY;
  }

  const target = routeUrl(view, detailId);
  if (target !== window.location.href) {
    window.history.pushState({ view, detailId }, '', target);
  }

  applyRoute();
  window.scrollTo({ top: view === 'main' ? state.mainScrollY : 0, behavior: 'smooth' });
}

function applyRoute() {
  const route = parseRoute();
  const previousView = state.view;
  state.view = route.view;

  if (route.view === 'graph') {
    state.history.detailId = null;
    state.history.detail = null;
    state.history.detailError = null;
    state.history.detailLoading = false;
    renderAll();
    return;
  }

  if (route.view === 'history') {
    if (route.detailId != null) {
      if (state.history.detailId !== route.detailId) {
        state.history.detailId = route.detailId;
        state.history.detail = null;
        state.history.detailError = null;
        state.history.detailLoading = true;
        renderAll();
        loadHistoryDetail(route.detailId);
        return;
      }

      renderAll();
      return;
    }

    const returningToList = state.history.detailId != null;
    state.history.detailId = null;
    state.history.detail = null;
    state.history.detailError = null;
    state.history.detailLoading = false;

    if (!state.history.loaded && !state.history.loading) {
      state.history.error = null;
      state.history.page = 1;
      loadHistoryPage(1);
      return;
    }

    if (previousView !== 'history' && returningToList) {
      renderAll();
      return;
    }

    renderAll();
    return;
  }

  state.history.detailId = null;
  state.history.detail = null;
  state.history.detailError = null;
  state.history.detailLoading = false;
  renderAll();
}

/* ------------------------------------------------------------------------- */
/* Data loading                                                              */
/* ------------------------------------------------------------------------- */

async function handleSearch(query) {
  try {
    state.productsLoading = true;
    if (selectorApi) selectorApi.render();
    const products = await fetchProducts(query, 100);
    state.products = products;
  } catch (err) {
    console.error('Search error:', err);
  } finally {
    state.productsLoading = false;
    if (selectorApi) selectorApi.render();
    renderEmptyState(state, handleSelectProduct);
  }
}

async function handleSelectProduct(product) {
  state.selectedProduct = product;
  state.prediction = null;
  state.errorMessage = null;
  state.showFullInputs = false;
  state.historyLoading = true;

  renderAll();

  try {
    const history = await fetchProductHistory(product.stock_code);
    state.productHistory = history;
    applyDefaults(state);
    state.currentStep = 2;
  } catch (err) {
    state.errorMessage = err.message || `Failed to fetch history for ${product.stock_code}`;
  } finally {
    state.historyLoading = false;
    renderAll();
  }
}

async function handleRunForecast(payload) {
  state.errorMessage = null;
  state.predictLoading = true;
  renderAll();

  try {
    const result = await predictDemand(payload);
    state.prediction = result;
    state.currentStep = 3;
    invalidateHistory(state.history);
    window.scrollTo({ top: 180, behavior: 'smooth' });
  } catch (err) {
    state.errorMessage = err.message || 'Prediction calculation failed';
  } finally {
    state.predictLoading = false;
    renderAll();
  }
}

function handleResetToStep1() {
  state.selectedProduct = null;
  state.productHistory = null;
  state.prediction = null;
  state.currentStep = 1;
  state.errorMessage = null;
  // The original ForecastForm unmounts here, so its local state resets.
  state.form = createFormState();
  renderAll();
}

function handleEditInputs() {
  state.currentStep = 2;
  // The original ResultsSummary unmounts here, collapsing the feature table.
  state.showFullInputs = false;
  window.scrollTo({ top: 120, behavior: 'smooth' });
  renderAll();
}

function applyHistoryData(history, data) {
  history.records = Array.isArray(data.items) ? data.items : [];
  history.total = Number(data.total) || 0;
  history.page = Number(data.page) || 1;
  history.pageSize = Number(data.page_size) || history.pageSize;
  history.totalPages = Number(data.total_pages) || 0;
  history.loaded = true;
}

async function loadHistoryPage(page) {
  const history = state.history;
  if (history.loading) return;

  history.loading = true;
  history.error = null;
  history.page = Math.max(1, page);
  renderAll();

  try {
    let data = await fetchPredictionHistory(history.page, history.pageSize);

    // A page can become invalid if records were added concurrently. Fall back
    // to the last available page instead of showing a misleading empty state.
    if (data.total_pages > 0 && history.page > data.total_pages) {
      history.page = data.total_pages;
      data = await fetchPredictionHistory(history.page, history.pageSize);
    }

    applyHistoryData(history, data);
  } catch (err) {
    history.error = err.message || 'Failed to load prediction history.';
  } finally {
    history.loading = false;
    renderAll();
  }
}

async function loadHistoryDetail(predictionId) {
  const history = state.history;
  history.detailLoading = true;
  history.detailError = null;
  renderAll();

  try {
    const detail = await fetchPredictionHistoryDetail(predictionId);
    if (state.view === 'history' && history.detailId === predictionId) {
      history.detail = detail;
    }
  } catch (err) {
    if (state.view === 'history' && history.detailId === predictionId) {
      history.detailError = err.message || `Failed to load prediction #${predictionId}.`;
    }
  } finally {
    if (history.detailId === predictionId) {
      history.detailLoading = false;
      renderAll();
    }
  }
}

const formHandlers = { onSubmit: handleRunForecast };

const resultHandlers = {
  onViewGraph: () => navigate('graph'),
  onEditInputs: handleEditInputs,
  onSelectAnother: handleResetToStep1,
};

const graphHandlers = {
  onBackToResults: () => navigate('main'),
  onBackToMain: () => navigate('main'),
};

const historyHandlers = {
  onBackToMain: () => navigate('main'),
  onRefresh: () => {
    state.history.page = 1;
    loadHistoryPage(1);
  },
  onPageChange: (page) => {
    if (page < 1 || (state.history.totalPages > 0 && page > state.history.totalPages)) return;
    loadHistoryPage(page);
  },
  onViewDetails: (predictionId) => navigate('history', { detailId: predictionId }),
  onBackToHistory: () => navigate('history'),
  onRetryDetail: (predictionId) => loadHistoryDetail(predictionId),
};

async function initApp() {
  try {
    state.healthLoading = true;
    state.health = await fetchHealth();
  } catch (err) {
    console.error('Health fetch error:', err);
  } finally {
    state.healthLoading = false;
    renderHeader();
  }

  try {
    state.productsLoading = true;
    state.products = await fetchProducts(undefined, 100);
  } catch (err) {
    state.errorMessage = err.message || 'Failed to load initial products catalog';
  } finally {
    state.productsLoading = false;
    applyRoute();
  }
}

els.errorDismiss.addEventListener('click', () => {
  state.errorMessage = null;
  renderErrorBanner();
});

els.historyNav.addEventListener('click', (event) => {
  event.preventDefault();
  navigate('history');
});

document.querySelectorAll('#stepper .step-item').forEach((el) => {
  const step = Number(el.dataset.step);
  el.addEventListener('click', () => {
    if (step === 1) {
      state.currentStep = 1;
      renderAll();
    } else if (step === 2 && state.selectedProduct) {
      state.currentStep = 2;
      renderAll();
    }
    // Step 3 has no click handler in the original application.
  });
});

window.addEventListener('popstate', applyRoute);
window.addEventListener('hashchange', applyRoute);

selectorApi = initProductSelector(state, {
  onSearchChange: handleSearch,
  onSelectProduct: handleSelectProduct,
});

renderAll();
initApp();
