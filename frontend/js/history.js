import { icon } from './icons.js';
import { escapeHtml } from './products.js';

const RISK_ICON = (level) => {
  if (level === 'HIGH') return 'shieldAlert';
  if (level === 'MEDIUM') return 'alertCircle';
  return 'shieldCheck';
};

const REQUEST_FIELDS = [
  ['stock_code', 'Stock Code'],
  ['forecast_week', 'Forecast Week'],
  ['is_holiday', 'Holiday Week'],
  ['stock_on_hand', 'Stock on Hand (units)'],
  ['avg_temperature', 'Avg Temperature (°C)'],
  ['total_rainfall', 'Total Rainfall (mm)'],
  ['rainy_days', 'Rainy Days'],
  ['custom_price', 'Unit Price Override (£)'],
  ['custom_orders', 'Previous Week Orders Override'],
  ['custom_customers', 'Previous Week Customers Override'],
  ['high_risk_threshold', 'High Risk Threshold (weeks of cover)'],
  ['medium_risk_threshold', 'Medium Risk Threshold (weeks of cover)'],
];

export function createHistoryState() {
  return {
    records: [],
    total: 0,
    page: 1,
    pageSize: 10,
    totalPages: 0,
    loaded: false,
    loading: false,
    error: null,
    detailId: null,
    detail: null,
    detailLoading: false,
    detailError: null,
  };
}

/** A new successful forecast means the next history visit must refetch. */
export function invalidateHistory(history) {
  history.records = [];
  history.total = 0;
  history.page = 1;
  history.totalPages = 0;
  history.loaded = false;
  history.loading = false;
  history.error = null;
  history.detailId = null;
  history.detail = null;
  history.detailLoading = false;
  history.detailError = null;
}

function formatDateTime(value) {
  if (!value) return '—';
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return String(value);
  return parsed.toLocaleString('en-GB', {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function formatNumber(value, digits = 1) {
  if (value === null || value === undefined || value === '') return '—';
  const number = Number(value);
  if (!Number.isFinite(number)) return String(value);
  return number.toLocaleString('en-GB', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

function formatInputValue(key, value) {
  if (value === null || value === undefined || value === '') {
    return '<span class="muted">Not supplied (model default)</span>';
  }
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';
  if (key === 'stock_code') return `<span class="code-pill">${escapeHtml(value)}</span>`;
  if (typeof value === 'number') {
    const digits = Number.isInteger(value) ? 0 : 2;
    return escapeHtml(formatNumber(value, digits));
  }
  return escapeHtml(value);
}

function trendBadge(trend) {
  const label = trend
    ? trend.charAt(0).toUpperCase() + trend.slice(1)
    : 'Unavailable';
  const cls = ['increasing', 'decreasing', 'volatile', 'stable'].includes(trend)
    ? trend
    : 'stable';
  const trendIcon = trend === 'increasing'
    ? 'trendingUp'
    : trend === 'decreasing'
      ? 'trendingDown'
      : 'activity';
  return `<span class="trend-badge ${cls}">${icon(trendIcon, 13)}<span>${escapeHtml(label)}</span></span>`;
}

function inputSummary(row) {
  const req = row.request_json || {};
  const parts = [];
  parts.push(`Stock: <strong>${formatNumber(row.stock_on_hand, 0)} units</strong>${row.is_assumed_stock ? ' (assumed)' : ''}`);
  parts.push(`Holiday: <strong>${row.is_holiday ? 'Yes' : 'No'}</strong>`);
  if (req.avg_temperature !== null && req.avg_temperature !== undefined) {
    parts.push(`Temp: <strong>${formatNumber(req.avg_temperature, 1)}°C</strong>`);
  }
  if (req.total_rainfall !== null && req.total_rainfall !== undefined) {
    parts.push(`Rain: <strong>${formatNumber(req.total_rainfall, 1)} mm</strong>`);
  }
  if (req.rainy_days !== null && req.rainy_days !== undefined) {
    parts.push(`Rainy days: <strong>${formatNumber(req.rainy_days, 0)}</strong>`);
  }
  parts.push(`Risk cutoffs: <strong>${formatNumber(row.high_risk_threshold, 2)} / ${formatNumber(row.medium_risk_threshold, 2)} wks</strong>`);
  return parts.join('<span class="history-summary-separator">•</span>');
}

function metric(label, value, extra = '') {
  return `
    <div class="history-metric">
      <div class="history-metric-label">${label}</div>
      <div class="history-metric-value">${value}${extra ? ` <span class="history-metric-extra">${extra}</span>` : ''}</div>
    </div>`;
}

function renderToolbar(handlers, showRefresh) {
  return `
    <div class="view-toolbar">
      <div>
        <div class="view-eyebrow">Prediction History</div>
        <h2 class="view-title">Saved Demonstration Results</h2>
        <div class="view-subtitle">
          Every successful forecast is stored in MySQL. History is read live from the database, newest first.
        </div>
      </div>
      <div class="view-toolbar-actions">
        ${showRefresh ? `<button type="button" class="btn-secondary" id="history-refresh">${icon('rotateCcw', 15)}<span>Refresh</span></button>` : ''}
        <button type="button" class="btn-secondary" id="history-back-main">
          ${icon('arrowLeft', 15)}<span>Back to Forecaster</span>
        </button>
      </div>
    </div>`;
}

function bindToolbar(handlers) {
  const refresh = document.getElementById('history-refresh');
  const back = document.getElementById('history-back-main');
  if (refresh) refresh.addEventListener('click', handlers.onRefresh);
  if (back) back.addEventListener('click', handlers.onBackToMain);
}

function renderList(history, handlers) {
  if (history.loading) {
    return `
      <div class="panel-card history-state-card">
        <span class="status-dot loading-dot"></span>
        <div>
          <div class="history-state-title">Loading prediction history…</div>
          <div class="small muted">Fetching saved demonstrations from MySQL.</div>
        </div>
      </div>`;
  }

  if (history.error) {
    return `
      <div class="panel-card history-state-card error">
        <span class="history-state-icon">${icon('alertCircle', 22)}</span>
        <div>
          <div class="history-state-title">Prediction history could not be loaded</div>
          <div class="small muted">${escapeHtml(history.error)}</div>
        </div>
        <button type="button" class="btn-secondary" id="history-retry">${icon('rotateCcw', 15)}<span>Retry</span></button>
      </div>`;
  }

  if (!history.loaded || history.records.length === 0) {
    return `
      <div class="empty-hero">
        <div class="empty-icon-circle">${icon('fileText', 28)}</div>
        <h2>No prediction history yet</h2>
        <p>No successful demonstrations have been saved to MySQL. Run a forecast from the main workspace and it will appear here automatically.</p>
        <button type="button" class="btn-primary" id="history-start">${icon('sparkles', 16)}<span>Start a Demonstration</span></button>
      </div>`;
  }

  const records = history.records.map((row) => `
    <article class="history-item">
      <div class="history-item-header">
        <div class="history-id-group">
          <span class="history-id">#${row.id}</span>
          <span class="tiny muted">${escapeHtml(formatDateTime(row.created_at))}</span>
        </div>
        <div class="history-item-badges">
          ${trendBadge(row.demand_trend)}
          <span class="risk-tag ${row.risk_level}">${icon(RISK_ICON(row.risk_level), 15)}<span>${escapeHtml(row.risk_level)} RISK</span></span>
        </div>
      </div>

      <div class="history-product-row">
        <div class="history-product">
          <span class="code-pill">${escapeHtml(row.stock_code)}</span>
          <strong>${escapeHtml(row.description || 'Unknown Product')}</strong>
        </div>
        <button type="button" class="btn-secondary history-detail-btn" data-history-id="${row.id}">
          ${icon('fileText', 14)}<span>View Details</span>
        </button>
      </div>

      <div class="history-metrics">
        ${metric('Forecast Week', escapeHtml(row.forecast_week))}
        ${metric('Predicted Demand', `${formatNumber(row.predicted_demand, 1)}`, 'units')}
        ${metric('Stock on Hand', `${formatNumber(row.stock_on_hand, 0)}`, row.is_assumed_stock ? 'assumed' : 'actual')}
        ${metric('Weeks of Cover', formatNumber(row.weeks_of_cover, 2), 'weeks')}
        ${metric('Model', escapeHtml(row.model_name || 'Unknown'))}
      </div>

      <div class="history-inputs-summary">
        ${icon('sliders', 13)}
        <span>${inputSummary(row)}</span>
      </div>
    </article>`).join('');

  const pagination = history.totalPages > 1
    ? `<div class="history-pagination">
         <button type="button" class="btn-secondary" id="history-prev" ${history.page <= 1 ? 'disabled' : ''}>
           ${icon('chevronLeft', 15)}<span>Previous</span>
         </button>
         <span class="history-page-label">Page <strong>${history.page}</strong> of <strong>${history.totalPages}</strong> &bull; ${history.total.toLocaleString('en-GB')} saved predictions</span>
         <button type="button" class="btn-secondary" id="history-next" ${history.page >= history.totalPages ? 'disabled' : ''}>
           <span>Next</span>${icon('chevronRight', 15)}
         </button>
       </div>`
    : `<div class="history-pagination single">
         <span class="history-page-label">${history.total.toLocaleString('en-GB')} saved prediction${history.total === 1 ? '' : 's'}</span>
       </div>`;

  return `<div class="history-list">${records}</div>${pagination}`;
}

function detailGrid(label, value) {
  return `
    <div class="detail-grid-item">
      <div class="detail-grid-label">${label}</div>
      <div class="detail-grid-value">${value}</div>
    </div>`;
}

function renderDetail(history) {
  if (history.detailLoading) {
    return `
      <div class="panel-card history-state-card">
        <span class="status-dot loading-dot"></span>
        <div>
          <div class="history-state-title">Loading prediction #${history.detailId}…</div>
          <div class="small muted">Reading the stored request and response from MySQL.</div>
        </div>
      </div>`;
  }

  if (history.detailError) {
    return `
      <div class="panel-card history-state-card error">
        <span class="history-state-icon">${icon('alertCircle', 22)}</span>
        <div>
          <div class="history-state-title">Prediction details could not be loaded</div>
          <div class="small muted">${escapeHtml(history.detailError)}</div>
        </div>
        <button type="button" class="btn-secondary" id="history-detail-retry">${icon('rotateCcw', 15)}<span>Retry</span></button>
      </div>`;
  }

  const row = history.detail;
  if (!row) {
    return `
      <div class="panel-card history-state-card">
        <div>
          <div class="history-state-title">Prediction details are unavailable.</div>
          <div class="small muted">Return to the history list and choose a record again.</div>
        </div>
      </div>`;
  }

  const response = row.response_json || {};
  const risk = response.risk_analysis || {};
  const assumptions = Array.isArray(response.assumptions) ? response.assumptions : [];
  const keyInputs = response.key_inputs_used && typeof response.key_inputs_used === 'object'
    ? response.key_inputs_used
    : {};

  const requestRows = REQUEST_FIELDS.map(([key, label]) => {
    const value = row.request_json ? row.request_json[key] : undefined;
    return `<tr><td>${escapeHtml(label)}<div class="detail-field-key"><code>${escapeHtml(key)}</code></div></td><td class="val">${formatInputValue(key, value)}</td></tr>`;
  }).join('');

  const outputRows = [
    ['Predicted Demand', `${formatNumber(row.predicted_demand, 1)} units`],
    ['4-Week Rolling Mean', `${formatNumber(row.rolling_mean_4, 1)} units`],
    ['Raw Model Delta', formatNumber(row.raw_model_delta, 2)],
    ['Demand Trend', trendBadge(row.demand_trend)],
    ['Stockout Risk Level', `<span class="risk-tag ${row.risk_level}">${icon(RISK_ICON(row.risk_level), 15)}<span>${escapeHtml(row.risk_level)}</span></span>`],
    ['Weeks of Cover', `${formatNumber(row.weeks_of_cover, 2)} weeks`],
    ['Stock on Hand', `${formatNumber(row.stock_on_hand, 0)} units ${row.is_assumed_stock ? '(assumed estimate)' : '(actual stock supplied)'}`],
    ['High Risk Threshold', `${formatNumber(row.high_risk_threshold, 2)} weeks of cover`],
    ['Medium Risk Threshold', `${formatNumber(row.medium_risk_threshold, 2)} weeks of cover`],
    ['Demand Forecast Week', row.forecast_week],
    ['Model Name', row.model_name || 'Unknown'],
    ['Trained Model Active', row.is_trained_model ? 'Yes' : 'No'],
  ].map(([label, value]) => `<tr><td>${escapeHtml(label)}</td><td class="val">${value}</td></tr>`).join('');

  const keyInputRows = Object.entries(keyInputs).map(([key, value]) => {
    const display = typeof value === 'number' ? formatNumber(value, Number.isInteger(value) ? 0 : 2) : value;
    return `<tr><td><code>${escapeHtml(key)}</code></td><td class="val">${escapeHtml(display)}</td></tr>`;
  }).join('');

  const assumptionsHtml = assumptions.length
    ? `<ul class="assumption-list">${assumptions.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul>`
    : '<div class="small muted">No assumptions were recorded for this prediction.</div>';

  return `
    <div class="history-detail-header">
      <button type="button" class="btn-secondary" id="history-back-list">
        ${icon('arrowLeft', 15)}<span>Back to History</span>
      </button>
      <div class="history-detail-heading">
        <span class="history-id">#${row.id}</span>
        <span class="code-pill">${escapeHtml(row.stock_code)}</span>
        <strong>${escapeHtml(row.description || 'Unknown Product')}</strong>
      </div>
      <div class="tiny muted">Saved ${escapeHtml(formatDateTime(row.created_at))}</div>
    </div>

    <div class="detail-summary-grid">
      ${detailGrid('Prediction ID', `#${row.id}`)}
      ${detailGrid('Product', `<span class="code-pill">${escapeHtml(row.stock_code)}</span> ${escapeHtml(row.description || 'Unknown Product')}`)}
      ${detailGrid('Forecast Week', escapeHtml(row.forecast_week))}
      ${detailGrid('Predicted Demand', `${formatNumber(row.predicted_demand, 1)} units`)}
      ${detailGrid('Risk Level', `<span class="risk-tag ${row.risk_level}">${icon(RISK_ICON(row.risk_level), 15)}<span>${escapeHtml(row.risk_level)}</span></span>`)}
      ${detailGrid('Weeks of Cover', `${formatNumber(row.weeks_of_cover, 2)} weeks`)}
      ${detailGrid('Stock on Hand', `${formatNumber(row.stock_on_hand, 0)} units`)}
      ${detailGrid('Stock Assumption', row.is_assumed_stock ? 'Assumed estimate' : 'Actual stock supplied')}
    </div>

    <div class="history-detail-grid">
      <div class="panel-card">
        <div class="panel-title">${icon('sliders', 18)}<span>Submitted Input Configuration</span></div>
        <table class="params-table detail-table">
          <thead><tr><th>Request Field</th><th>Submitted Value</th></tr></thead>
          <tbody>${requestRows}</tbody>
        </table>
      </div>

      <div class="panel-card">
        <div class="panel-title">${icon('sparkles', 18)}<span>Stored Prediction Output</span></div>
        <table class="params-table detail-table">
          <thead><tr><th>Result</th><th>Value</th></tr></thead>
          <tbody>${outputRows}</tbody>
        </table>
      </div>
    </div>

    <div class="panel-card history-detail-block">
      <div class="panel-title">${icon('shieldAlert', 18)}<span>Risk Assessment</span></div>
      <div class="detail-explanation">
        <strong>${escapeHtml(risk.risk_summary || `${row.risk_level} risk`)}</strong>
        <p>${escapeHtml(risk.explanation || response.explanation || 'No risk narrative was stored for this prediction.')}</p>
      </div>
      <div class="note-box compact">
        <div class="note-title secondary">${icon('info', 13)}<span>Coverage Formula:</span></div>
        <div class="small">
          <code>weeks_of_cover = stock_on_hand / max(1, predicted_demand)</code>.
          High risk below ${formatNumber(row.high_risk_threshold, 2)} weeks, medium risk below
          ${formatNumber(row.medium_risk_threshold, 2)} weeks, otherwise low risk.
        </div>
      </div>
    </div>

    <div class="panel-card history-detail-block">
      <div class="panel-title">${icon('helpCircle', 18)}<span>Model Assumptions &amp; Defaults</span></div>
      ${assumptionsHtml}
    </div>

    <div class="panel-card history-detail-block">
      <div class="panel-title">${icon('layers', 18)}<span>Calculated Model Inputs</span></div>
      <div class="detail-table-scroll">
        <table class="params-table detail-table">
          <thead><tr><th>Feature</th><th>Value Used</th></tr></thead>
          <tbody>${keyInputRows || '<tr><td colspan="2" class="muted">No calculated model inputs were stored.</td></tr>'}</tbody>
        </table>
      </div>
    </div>

    <div class="panel-card history-detail-block">
      <div class="panel-title">${icon('fileText', 18)}<span>Stored JSON Payloads</span></div>
      <p class="small muted">These are the exact request and response JSON values saved in the <code>prediction_history</code> table.</p>
      <details class="history-raw">
        <summary>Stored request JSON</summary>
        <pre>${escapeHtml(JSON.stringify(row.request_json, null, 2))}</pre>
      </details>
      <details class="history-raw">
        <summary>Stored response JSON</summary>
        <pre>${escapeHtml(JSON.stringify(row.response_json, null, 2))}</pre>
      </details>
    </div>`;
}

export function renderHistoryView(state, handlers) {
  const host = document.getElementById('history-view');
  const history = state.history;

  if (state.view !== 'history') {
    host.innerHTML = '';
    return;
  }

  const inDetail = Boolean(history.detailId);
  host.innerHTML = `
    ${renderToolbar(handlers, !inDetail)}
    ${inDetail ? renderDetail(history) : renderList(history, handlers)}`;

  bindToolbar(handlers);

  if (inDetail) {
    const back = document.getElementById('history-back-list');
    if (back) back.addEventListener('click', handlers.onBackToHistory);

    const retry = document.getElementById('history-detail-retry');
    if (retry) retry.addEventListener('click', () => handlers.onRetryDetail(history.detailId));
    return;
  }

  if (history.loading || history.error) {
    const retry = document.getElementById('history-retry');
    if (retry) retry.addEventListener('click', handlers.onRefresh);
    return;
  }

  if (!history.loaded || history.records.length === 0) {
    const start = document.getElementById('history-start');
    if (start) start.addEventListener('click', handlers.onBackToMain);
    return;
  }

  document.querySelectorAll('[data-history-id]').forEach((button) => {
    button.addEventListener('click', () => {
      handlers.onViewDetails(Number(button.dataset.historyId));
    });
  });

  const prev = document.getElementById('history-prev');
  const next = document.getElementById('history-next');
  if (prev) prev.addEventListener('click', () => handlers.onPageChange(history.page - 1));
  if (next) next.addEventListener('click', () => handlers.onPageChange(history.page + 1));
}
