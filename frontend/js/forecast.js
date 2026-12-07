import { icon } from './icons.js';
import { escapeHtml } from './products.js';

export function createFormState() {
  return {
    forecastWeek: '',
    isHoliday: false,
    stockOnHand: '',
    avgTemp: '',
    totalRain: '',
    rainyDays: '',
    customPrice: '',
    customOrders: '',
    customCustomers: '',
    highThreshold: 1.0,
    mediumThreshold: 1.25,
    showWeather: false,
    showOverrides: false,
    showThresholds: false,
  };
}

export function applyDefaults(state) {
  const defaults = state.productHistory?.recent_defaults;
  if (!defaults) return;
  const f = state.form;
  f.forecastWeek = defaults.next_week_date;
  f.isHoliday = defaults.is_holiday_default;
  f.customPrice = String(defaults.default_price);
  f.customOrders = String(defaults.default_orders);
  f.customCustomers = String(defaults.default_customers);
  f.stockOnHand = '';
  f.avgTemp = String(defaults.default_temperature);
  f.totalRain = String(defaults.default_rainfall);
  f.rainyDays = String(defaults.default_rainy_days);
}

const numOrNull = (value) => (String(value).trim() ? parseFloat(value) : null);

function accordionMarkup(state, key, title, hint, iconName, iconClass, bodyHtml, isLast = false) {
  const open = state.form[key];
  return `
    <div class="accordion ${isLast ? 'last' : ''}" data-accordion="${key}">
      <button type="button" class="accordion-toggle" data-accordion-toggle="${key}">
        <span class="accordion-label">
          <span class="${iconClass}">${icon(iconName, 15)}</span>
          <span>${title}</span>
          <span class="hint">${hint}</span>
        </span>
        <span data-chevron="${key}">${icon(open ? 'chevronUp' : 'chevronDown', 16)}</span>
      </button>
      <div class="accordion-body" data-accordion-body="${key}" ${open ? '' : 'hidden'}>
        ${bodyHtml}
      </div>
    </div>`;
}

export function renderForecastForm(state, handlers) {
  const host = document.getElementById('forecast-form');
  if (!state.selectedProduct) {
    host.innerHTML = '';
    return;
  }

  const f = state.form;
  const defaults = state.productHistory?.recent_defaults || null;
  const loading = state.predictLoading || state.historyLoading;
  const disabled = loading || !defaults;

  const html = `
    <form class="panel-card forecast-form" id="forecast-form-element">
      <div class="panel-title">
        <span class="">${icon('sliders', 18)}</span>
        <span>Configure Forecast Parameters</span>
      </div>

      <div class="form-grid">
        <div class="form-group">
          <label class="form-label" for="forecast-week">
            ${icon('calendar', 14)}
            <span>Forecast Week</span>
            <span class="badge-required">*Required</span>
          </label>
          <input type="date" id="forecast-week" class="form-input" data-field="forecastWeek" value="${escapeHtml(f.forecastWeek)}" required>
          <span class="form-help">Target Monday week to forecast (e.g. ${escapeHtml(defaults?.next_week_date || '')})</span>
        </div>

        <div class="form-group">
          <div class="form-group-header">
            <label class="form-label" for="stock-on-hand">
              <span>Current Stock on Hand (units)</span>
              <span class="badge-optional">(Optional)</span>
            </label>
            ${defaults ? `<button type="button" class="link-button" id="prefill-stock">Prefill (${defaults.suggested_stock.toFixed(0)})</button>` : ''}
          </div>
          <input type="number" id="stock-on-hand" min="0" step="1" class="form-input" data-field="stockOnHand" placeholder="e.g. 50 (leave empty for estimate)" value="${escapeHtml(f.stockOnHand)}">
          <span class="form-help">If left blank, stockout risk will be marked as an <em>assumption-based estimate</em>.</span>
        </div>

        <div class="form-group centered">
          <label class="form-label">
            <span>Calendar Holiday</span>
            <span class="badge-optional">(Seasonal)</span>
          </label>
          <label class="checkbox-row">
            <input type="checkbox" data-field="isHoliday" ${f.isHoliday ? 'checked' : ''}>
            <span class="checkbox-label ${f.isHoliday ? 'on' : ''}" data-holiday-label>${f.isHoliday ? 'Holiday week active' : 'Regular trading week'}</span>
          </label>
          <span class="form-help">Toggles holiday multiplier effect in the model</span>
        </div>
      </div>

      ${accordionMarkup(
        state,
        'showWeather',
        'Forecast Weather Scenario Inputs',
        '(Optional — uses seasonal history if omitted)',
        'cloudRain',
        'teal',
        `<p>The model expects previous-week weather conditions (temperature, rainfall, rainy days). You may enter custom values to test hypothetical weather scenarios or keep the seasonal UK baseline defaults.</p>
         <div class="form-grid compact">
           <div class="form-group">
             <label class="form-label" for="avg-temp">Avg Temperature (°C)</label>
             <input type="number" id="avg-temp" step="0.1" class="form-input" data-field="avgTemp" placeholder="e.g. 5.5" value="${escapeHtml(f.avgTemp)}">
           </div>
           <div class="form-group">
             <label class="form-label" for="total-rain">Total Rainfall (mm)</label>
             <input type="number" id="total-rain" step="0.1" min="0" class="form-input" data-field="totalRain" placeholder="e.g. 15.0" value="${escapeHtml(f.totalRain)}">
           </div>
           <div class="form-group">
             <label class="form-label" for="rainy-days">Rainy Days (0 to 7)</label>
             <input type="number" id="rainy-days" step="1" min="0" max="7" class="form-input" data-field="rainyDays" placeholder="e.g. 2" value="${escapeHtml(f.rainyDays)}">
           </div>
         </div>`
      )}

      ${accordionMarkup(
        state,
        'showOverrides',
        'Operational Parameter Overrides',
        '(Optional — prefilled from latest product history)',
        'sliders',
        'indigo',
        `<p>Override the previous week's selling price, order volume, or customer count to simulate pricing experiments or promotional campaigns.</p>
         <div class="form-grid compact">
           <div class="form-group">
             <label class="form-label" for="custom-price">Unit Price (£)</label>
             <input type="number" id="custom-price" step="0.01" min="0" class="form-input" data-field="customPrice" value="${escapeHtml(f.customPrice)}">
           </div>
           <div class="form-group">
             <label class="form-label" for="custom-orders">Previous Week Orders</label>
             <input type="number" id="custom-orders" step="1" min="0" class="form-input" data-field="customOrders" value="${escapeHtml(f.customOrders)}">
           </div>
           <div class="form-group">
             <label class="form-label" for="custom-customers">Previous Week Customers</label>
             <input type="number" id="custom-customers" step="1" min="0" class="form-input" data-field="customCustomers" value="${escapeHtml(f.customCustomers)}">
           </div>
         </div>`
      )}

      ${accordionMarkup(
        state,
        'showThresholds',
        'Stockout Risk Thresholds Configuration',
        '(Default: High &lt; 1.0 wk, Medium &lt; 1.25 wks)',
        'shieldAlert',
        'amber',
        `<p>Define when inventory coverage transitions between LOW, MEDIUM, and HIGH risk. Weeks of cover is computed as <code>current_stock / max(1, predicted_demand)</code>.</p>
         <div class="form-grid compact">
           <div class="form-group">
             <label class="form-label" for="high-threshold">High Risk Cutoff (Weeks of Cover &lt;)</label>
             <input type="number" id="high-threshold" step="0.05" min="0.1" max="5.0" class="form-input" data-field="highThreshold" value="${f.highThreshold}">
             <span class="form-help">Inventory will deplete before the forecast week concludes</span>
           </div>
           <div class="form-group">
             <label class="form-label" for="medium-threshold">Medium Risk Cutoff (Weeks of Cover &lt;)</label>
             <input type="number" id="medium-threshold" step="0.05" min="0.2" max="5.0" class="form-input" data-field="mediumThreshold" value="${f.mediumThreshold}">
             <span class="form-help">Thin buffer vulnerable to transit delays or demand spikes</span>
           </div>
         </div>`,
        true
      )}

      <div class="form-actions">
        <button type="submit" class="btn-primary" id="run-forecast" ${disabled ? 'disabled' : ''}>
          ${loading
            ? `<span class="status-dot loading-dot"></span><span>Generating Forecast...</span>`
            : `${icon('sparkles', 16)}<span>Run Demand Forecast &amp; Risk Analysis</span>`}
        </button>
      </div>
    </form>`;

  host.innerHTML = html;

  const form = document.getElementById('forecast-form-element');
  const holidayLabel = form.querySelector('[data-holiday-label]');

  form.querySelectorAll('[data-field]').forEach((el) => {
    const field = el.dataset.field;
    const eventName = el.type === 'checkbox' ? 'change' : 'input';
    el.addEventListener(eventName, () => {
      if (field === 'isHoliday') {
        f.isHoliday = el.checked;
        holidayLabel.textContent = el.checked ? 'Holiday week active' : 'Regular trading week';
        holidayLabel.classList.toggle('on', el.checked);
      } else if (field === 'highThreshold' || field === 'mediumThreshold') {
        // Controlled-input behavior: invalid/empty values snap back to the fallback.
        f[field] = parseFloat(el.value) || (field === 'highThreshold' ? 1.0 : 1.25);
        el.value = String(f[field]);
      } else {
        f[field] = el.value;
      }
    });
  });

  form.querySelectorAll('[data-accordion-toggle]').forEach((btn) => {
    const key = btn.dataset.accordionToggle;
    btn.addEventListener('click', () => {
      const next = !state.form[key];
      state.form[key] = next;
      form.querySelector(`[data-accordion-body="${key}"]`).hidden = !next;
      form.querySelector(`[data-chevron="${key}"]`).innerHTML = icon(next ? 'chevronUp' : 'chevronDown', 16);
    });
  });

  const prefill = document.getElementById('prefill-stock');
  if (prefill && defaults) {
    prefill.addEventListener('click', () => {
      f.stockOnHand = defaults.suggested_stock.toString();
      const input = document.getElementById('stock-on-hand');
      input.value = f.stockOnHand;
      input.focus();
    });
  }

  form.addEventListener('submit', (ev) => {
    ev.preventDefault();
    if (!defaults) return;
    handlers.onSubmit({
      stock_code: defaults.stock_code,
      forecast_week: f.forecastWeek.trim() || defaults.next_week_date,
      is_holiday: f.isHoliday,
      stock_on_hand: numOrNull(f.stockOnHand),
      avg_temperature: numOrNull(f.avgTemp),
      total_rainfall: numOrNull(f.totalRain),
      rainy_days: numOrNull(f.rainyDays),
      custom_price: numOrNull(f.customPrice),
      custom_orders: numOrNull(f.customOrders),
      custom_customers: numOrNull(f.customCustomers),
      high_risk_threshold: f.highThreshold,
      medium_risk_threshold: f.mediumThreshold,
    });
  });
}
