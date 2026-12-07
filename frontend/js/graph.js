import { icon } from './icons.js';
import { escapeHtml } from './products.js';
import { renderChart } from './charts.js';

const riskIcon = (level) => {
  if (level === 'HIGH') return 'shieldAlert';
  if (level === 'MEDIUM') return 'alertCircle';
  return 'shieldCheck';
};

/**
 * Dedicated graph layout. It uses the in-memory prediction that was already
 * produced by /api/predict, so opening or leaving this view never calls the
 * prediction pipeline again.
 */
export function renderGraphView(state, handlers) {
  const host = document.getElementById('graph-view');
  if (state.view !== 'graph') {
    host.innerHTML = '';
    return;
  }

  const p = state.prediction;
  if (!p) {
    host.innerHTML = `
      <div class="view-toolbar">
        <div>
          <div class="view-eyebrow">Graph View</div>
          <h2 class="view-title">Demand Trajectory &amp; Forecast Projection</h2>
        </div>
        <div class="view-toolbar-actions">
          <button type="button" class="btn-secondary" id="graph-back-empty">
            ${icon('arrowLeft', 15)}<span>Back to Forecaster</span>
          </button>
        </div>
      </div>
      <div class="empty-hero">
        <div class="empty-icon-circle">${icon('barChart3', 28)}</div>
        <h2>No active prediction to graph</h2>
        <p>Run a demonstration first. The graph view displays the exact results and chart data returned by the current prediction.</p>
        <button type="button" class="btn-primary" id="graph-start">${icon('sparkles', 16)}<span>Start a Demonstration</span></button>
      </div>`;

    const back = document.getElementById('graph-back-empty');
    const start = document.getElementById('graph-start');
    if (back) back.addEventListener('click', handlers.onBackToMain);
    if (start) start.addEventListener('click', handlers.onBackToMain);
    return;
  }

  const risk = p.risk_analysis;
  const delta = p.predicted_demand - p.rolling_mean_4;
  const deltaPct = p.rolling_mean_4 > 0 ? (delta / p.rolling_mean_4) * 100 : 0;
  const trendText = p.demand_trend === 'increasing'
    ? `Increasing (+${deltaPct.toFixed(1)}%)`
    : p.demand_trend === 'decreasing'
      ? `Contracting (${deltaPct.toFixed(1)}%)`
      : p.demand_trend === 'volatile'
        ? 'High volatility'
        : 'Stable baseline';

  host.innerHTML = `
    <div class="view-toolbar">
      <div>
        <div class="view-eyebrow">Graph View</div>
        <h2 class="view-title">Demand Trajectory &amp; Forecast Projection</h2>
        <div class="view-subtitle">
          <span class="code-pill">${escapeHtml(p.stock_code)}</span>
          <span>${escapeHtml(p.description)}</span>
          <span class="tiny muted">Forecast week ${escapeHtml(p.forecast_week)}</span>
        </div>
      </div>
      <div class="view-toolbar-actions">
        <button type="button" class="btn-secondary" id="graph-back">
          ${icon('arrowLeft', 15)}<span>Back to Results</span>
        </button>
      </div>
    </div>

    <div class="graph-context-grid">
      <div class="graph-context-card">
        <div class="graph-context-label">Projected Demand</div>
        <div class="graph-context-value">${p.predicted_demand.toFixed(1)} <span>units</span></div>
      </div>
      <div class="graph-context-card">
        <div class="graph-context-label">4-Week Average</div>
        <div class="graph-context-value">${p.rolling_mean_4.toFixed(1)} <span>units</span></div>
      </div>
      <div class="graph-context-card">
        <div class="graph-context-label">Demand Trend</div>
        <div class="graph-context-value compact">${escapeHtml(trendText)}</div>
      </div>
      <div class="graph-context-card">
        <div class="graph-context-label">Stock on Hand</div>
        <div class="graph-context-value">${risk.stock_on_hand.toFixed(0)} <span>units</span>
          <span class="stock-source-badge ${risk.is_assumed_stock ? 'assumed' : 'actual'}">${risk.is_assumed_stock ? 'Assumed' : 'Actual'}</span>
        </div>
      </div>
      <div class="graph-context-card">
        <div class="graph-context-label">Weeks of Cover</div>
        <div class="graph-context-value ${risk.risk_level.toLowerCase()}">${risk.weeks_of_cover.toFixed(2)} <span>weeks</span></div>
      </div>
      <div class="graph-context-card">
        <div class="graph-context-label">Stockout Risk</div>
        <div class="graph-context-value compact">
          <span class="risk-tag ${risk.risk_level}">${icon(riskIcon(risk.risk_level), 15)}<span>${risk.risk_level}</span></span>
        </div>
      </div>
    </div>

    <div id="graph-chart-host"></div>

    <div class="note-box compact graph-note">
      <div class="note-title">${icon('info', 13)}<span>Chart Interpretation:</span></div>
      <div class="small">
        The blue series shows up to 12 recent weekly demand observations. The dashed indigo segment projects
        the saved forecast of <strong>${p.predicted_demand.toFixed(1)} units</strong> for
        <strong>${escapeHtml(p.forecast_week)}</strong>. The horizontal reference line marks the 4-week
        moving average of <strong>${p.rolling_mean_4.toFixed(1)} units</strong>. Hover any point for its exact values.
      </div>
      <div class="graph-model-line">
        ${icon('sparkles', 13)}
        <span>Model: ${escapeHtml(p.model_name)}</span>
        <span class="tiny muted">${p.is_trained_model ? 'Trained artifact active' : 'Fallback estimate'}</span>
      </div>
    </div>`;

  document.getElementById('graph-back').addEventListener('click', handlers.onBackToResults);
  renderChart(document.getElementById('graph-chart-host'), p, state, {
    width: 1120,
    height: 480,
    padding: { top: 35, right: 45, bottom: 60, left: 70 },
    cardClass: 'graph-chart-card',
  });
}
