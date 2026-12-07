import { icon } from './icons.js';
import { escapeHtml } from './products.js';
import { renderChart } from './charts.js';

function trendBadge(prediction, deltaPct) {
  switch (prediction.demand_trend) {
    case 'increasing':
      return `<span class="trend-badge increasing">${icon('trendingUp', 14)}<span>Trending Up (+${deltaPct.toFixed(1)}%)</span></span>`;
    case 'decreasing':
      return `<span class="trend-badge decreasing">${icon('trendingDown', 14)}<span>Contracting (${deltaPct.toFixed(1)}%)</span></span>`;
    case 'volatile':
      return `<span class="trend-badge volatile">${icon('activity', 14)}<span>High Volatility</span></span>`;
    default:
      return `<span class="trend-badge stable">${icon('activity', 14)}<span>Stable Baseline</span></span>`;
  }
}

function riskIcon(level) {
  if (level === 'HIGH') return 'shieldAlert';
  if (level === 'MEDIUM') return 'alertCircle';
  return 'shieldCheck';
}

export function renderResults(state, handlers) {
  const host = document.getElementById('results');
  if (!state.prediction || state.currentStep !== 3) {
    host.innerHTML = '';
    return;
  }

  const p = state.prediction;
  const risk = p.risk_analysis;
  const delta = p.predicted_demand - p.rolling_mean_4;
  const deltaPct = p.rolling_mean_4 > 0 ? (delta / p.rolling_mean_4) * 100 : 0;
  const meterPercent = Math.min(Math.max((risk.weeks_of_cover / 2.5) * 100, 4), 100);
  const featureCount = Object.keys(p.key_inputs_used).length;

  const assumptionHtml = p.assumptions.length
    ? `<div class="note-box">
         <div class="note-title">${icon('helpCircle', 13)}<span>Model Assumptions &amp; Defaults:</span></div>
         <ul class="assumption-list">${p.assumptions.map((a) => `<li>${escapeHtml(a)}</li>`).join('')}</ul>
       </div>`
    : '';

  const featureRows = Object.entries(p.key_inputs_used).map(([key, val]) => {
    const display = typeof val === 'number' ? val.toLocaleString() : String(val);
    return `<tr><td><code>${escapeHtml(key)}</code></td><td class="val">${escapeHtml(display)}</td></tr>`;
  }).join('');

  host.innerHTML = `
    <div class="results-grid">
      <div class="panel-card result-card">
        <div>
          <div class="result-header">
            <div class="panel-title no-margin">${icon('sparkles', 18)}<span>Demand Forecast Result</span></div>
            <div>${trendBadge(p, deltaPct)}</div>
          </div>

          <div class="metric-hero">
            <div class="metric-hero-top">
              <span class="metric-hero-label">Projected Demand for Week ${escapeHtml(p.forecast_week)}</span>
              <span class="metric-hero-model">${p.is_trained_model ? escapeHtml(p.model_name) : 'Heuristic Fallback'}</span>
            </div>
            <div class="metric-number-row">
              <span class="metric-big">${p.predicted_demand.toFixed(1)}</span>
              <span class="metric-unit">units / week</span>
            </div>
            <div class="metric-delta-row">
              <span class="${delta >= 0 ? 'delta-up' : 'delta-down'}">${delta >= 0 ? `+${delta.toFixed(1)}` : delta.toFixed(1)} units</span>
              <span class="muted">vs. 4-week average (${p.rolling_mean_4.toFixed(1)} units)</span>
            </div>
          </div>

          <p class="explanation-text">${escapeHtml(p.explanation)}</p>
          ${assumptionHtml}

          <div class="disclosure">
            <button type="button" class="disclosure-toggle" id="toggle-features">
              <span>View All Calculated Model Features (${featureCount} Inputs)</span>
              <span id="feature-chevron">${icon(state.showFullInputs ? 'chevronUp' : 'chevronDown', 15)}</span>
            </button>
            <div class="disclosure-body" id="feature-body" ${state.showFullInputs ? '' : 'hidden'}>
              <table class="params-table">
                <thead><tr><th>Feature</th><th>Value Used</th></tr></thead>
                <tbody>${featureRows}</tbody>
              </table>
            </div>
          </div>
        </div>

        <div class="result-actions">
          <button type="button" class="btn-primary grow" id="view-graph">${icon('barChart3', 16)}<span>View Graph</span></button>
          <button type="button" class="btn-secondary grow" id="edit-inputs">Modify Forecast Inputs</button>
          <button type="button" class="btn-secondary grow" id="select-another">Select Another Product</button>
        </div>
      </div>

      <div class="panel-card result-card">
        <div>
          <div class="result-header">
            <div class="panel-title no-margin"><span class="teal">${icon('layers', 18)}</span><span>Stockout Risk &amp; Coverage</span></div>
            <div class="risk-tag ${risk.risk_level}">${icon(riskIcon(risk.risk_level), 20)}<span>${risk.risk_level} RISK</span></div>
          </div>

          <div class="metric-hero">
            <div class="metric-hero-top">
              <span class="metric-hero-label">Estimated Weeks of Cover</span>
              <span class="stock-source-badge ${risk.is_assumed_stock ? 'assumed' : 'actual'}">
                ${risk.is_assumed_stock ? 'Assumption-Based Estimate' : 'Actual Stock Supplied'}
              </span>
            </div>
            <div class="metric-number-row">
              <span class="metric-big ${risk.risk_level.toLowerCase()}">${risk.weeks_of_cover.toFixed(2)}</span>
              <span class="metric-unit">weeks</span>
            </div>
            <div class="risk-stats">
              <span>Stock on hand: <strong>${risk.stock_on_hand.toFixed(0)} units</strong></span>
              <span>Projected weekly demand: <strong>${p.predicted_demand.toFixed(1)} units</strong></span>
            </div>
            <div class="meter-container">
              <div class="meter-fill ${risk.risk_level}" style="width: ${meterPercent}%"></div>
            </div>
            <div class="meter-scale">
              <span class="high">0w (Depleted)</span>
              <span class="high">&lt; ${risk.high_threshold.toFixed(2)}w (High)</span>
              <span class="medium">&lt; ${risk.medium_threshold.toFixed(2)}w (Med)</span>
              <span class="low">&gt; ${risk.medium_threshold.toFixed(2)}w (Low)</span>
            </div>
          </div>

          <p class="risk-narrative">${escapeHtml(risk.explanation)}</p>
        </div>

        <div class="note-box compact">
          <div class="note-title secondary">${icon('info', 13)}<span>Coverage Methodology &amp; Thresholds:</span></div>
          <div class="small">
            Calculated as <code>weeks_of_cover = stock_on_hand / max(1, predicted_demand)</code>.
            Risk categorized as: <strong>HIGH</strong> (&lt; ${risk.high_threshold} wk), <strong>MEDIUM</strong> (${risk.high_threshold}–${risk.medium_threshold} wks), or <strong>LOW</strong> (&ge; ${risk.medium_threshold} wks).
          </div>
        </div>
      </div>
    </div>
    <div id="chart-host"></div>`;

  document.getElementById('view-graph').addEventListener('click', handlers.onViewGraph);
  document.getElementById('edit-inputs').addEventListener('click', handlers.onEditInputs);
  document.getElementById('select-another').addEventListener('click', handlers.onSelectAnother);

  const featuresToggle = document.getElementById('toggle-features');
  featuresToggle.addEventListener('click', () => {
    state.showFullInputs = !state.showFullInputs;
    document.getElementById('feature-body').hidden = !state.showFullInputs;
    document.getElementById('feature-chevron').innerHTML = icon(state.showFullInputs ? 'chevronUp' : 'chevronDown', 15);
  });

  renderChart(document.getElementById('chart-host'), p, state);
}
