import { icon } from './icons.js';
import { escapeHtml } from './products.js';

const DEFAULT_WIDTH = 720;
const DEFAULT_HEIGHT = 260;
const DEFAULT_PADDING = { top: 25, right: 35, bottom: 45, left: 55 };

let chartSequence = 0;

function buildPoints(prediction) {
  const recentHistory = prediction.history_points.slice(-12);
  return [
    ...recentHistory.map((h) => ({
      week: h.week,
      demand: h.demand,
      price: h.price,
      orders: h.orders,
      isHoliday: Boolean(h.is_holiday),
      isForecast: false,
    })),
    {
      week: prediction.forecast_point.week,
      demand: prediction.forecast_point.predicted_demand,
      price: null,
      orders: null,
      isHoliday: Boolean(prediction.forecast_point.is_holiday),
      isForecast: true,
    },
  ];
}

function tooltipHtml(point) {
  const priceRow = point.price !== null
    ? `<div class="tooltip-row"><span>Unit Price:</span><span>£${point.price.toFixed(2)}</span></div>`
    : '';
  const ordersRow = point.orders !== null
    ? `<div class="tooltip-row"><span>Orders:</span><span>${point.orders.toFixed(0)}</span></div>`
    : '';
  const holidayRow = point.isHoliday ? '<div class="tooltip-holiday">&bull; Holiday Week</div>' : '';

  return `
    <div class="tooltip-head">
      <strong>${point.isForecast ? 'Forecast Week' : 'Historical Week'}</strong>
      <span>${escapeHtml(point.week)}</span>
    </div>
    <div class="tooltip-row">
      <span>${point.isForecast ? 'Predicted Demand:' : 'Actual Demand:'}</span>
      <strong class="${point.isForecast ? 'forecast' : 'actual'}">${point.demand.toFixed(1)} units</strong>
    </div>
    ${priceRow}
    ${ordersRow}
    ${holidayRow}`;
}

export function renderChart(host, prediction, state, options = {}) {
  const width = options.width || DEFAULT_WIDTH;
  const height = options.height || DEFAULT_HEIGHT;
  const padding = options.padding || DEFAULT_PADDING;

  const innerWidth = width - padding.left - padding.right;
  const innerHeight = height - padding.top - padding.bottom;

  const points = buildPoints(prediction);
  if (points.length === 0) {
    host.innerHTML = '';
    return;
  }

  const chartId = `demand-chart-${++chartSequence}`;
  const areaGradientId = `${chartId}-hist-area`;
  const glowId = `${chartId}-glow`;

  const rollingMean4 = prediction.rolling_mean_4;
  const maxVal = Math.max(...points.map((p) => p.demand), rollingMean4, 10);
  const yMax = Math.ceil(maxVal * 1.15);
  const yMin = 0;

  const getX = (idx) => points.length === 1
    ? padding.left + innerWidth / 2
    : padding.left + (idx / (points.length - 1)) * innerWidth;
  const getY = (val) => padding.top + innerHeight - ((val - yMin) / (yMax - yMin)) * innerHeight;

  const histPoints = points.filter((p) => !p.isForecast);
  const histPathD = histPoints.reduce((acc, p, idx) => {
    const cmd = idx === 0 ? 'M' : 'L';
    return `${acc} ${cmd} ${getX(idx)} ${getY(p.demand)}`;
  }, '').trim();

  const lastHistIdx = Math.max(0, histPoints.length - 1);
  const forecastIdx = points.length - 1;
  const forecastPathD = `M ${getX(lastHistIdx)} ${getY(points[lastHistIdx].demand)} L ${getX(forecastIdx)} ${getY(points[forecastIdx].demand)}`;
  const areaPathD = histPoints.length
    ? `${histPathD} L ${getX(lastHistIdx)} ${getY(0)} L ${getX(0)} ${getY(0)} Z`
    : '';

  const rollingY = getY(rollingMean4);
  const yTicks = [0, Math.round(yMax * 0.33), Math.round(yMax * 0.66), yMax];

  const gridAndTicks = yTicks.map((tick) => {
    const y = getY(tick);
    return `
      <g>
        <line x1="${padding.left}" y1="${y}" x2="${width - padding.right}" y2="${y}" stroke="var(--border-subtle)" stroke-dasharray="3 3"/>
        <text x="${padding.left - 10}" y="${y + 4}" text-anchor="end" fill="var(--text-muted)" font-size="10" font-family="var(--font-mono)">${tick}</text>
      </g>`;
  }).join('');

  const dataPoints = points.map((p, idx) => {
    const cx = getX(idx);
    const cy = getY(p.demand);
    if (p.isForecast) {
      return `
        <g class="point-group" data-index="${idx}">
          <circle cx="${cx}" cy="${cy}" r="10" fill="#818cf8" opacity="0.3" filter="url(#${glowId})"/>
          <circle cx="${cx}" cy="${cy}" r="6" fill="#818cf8" stroke="#ffffff" stroke-width="2"/>
        </g>`;
    }
    return `
      <g class="point-group" data-index="${idx}">
        <circle class="point-circle" cx="${cx}" cy="${cy}" r="3.5" fill="${p.isHoliday ? '#f59e0b' : '#38bdf8'}" stroke="#0f1523" stroke-width="2"/>
      </g>`;
  }).join('');

  const xLabels = points.map((p, idx) => {
    if (idx % 2 !== 0 && idx !== points.length - 1) return null;
    const dateShort = p.week.slice(5);
    return `
      <text x="${getX(idx)}" y="${height - 14}" text-anchor="middle"
        fill="${p.isForecast ? '#a5b4fc' : 'var(--text-muted)'}"
        font-size="10" font-weight="${p.isForecast ? '600' : '400'}" font-family="var(--font-mono)">
        ${p.isForecast ? `Forecast (${escapeHtml(dateShort)})` : escapeHtml(dateShort)}
      </text>`;
  }).join('');

  state.chartHover = null;

  host.innerHTML = `
    <div class="panel-card chart-card ${options.cardClass || ''}">
      <div class="result-header">
        <div class="panel-title no-margin">${icon('trendingUp', 18)}<span>Demand Trajectory &amp; Forecast Projection</span></div>
        <div class="chart-legend">
          <div class="chart-legend-item"><span class="legend-line"></span><span>Actual History</span></div>
          <div class="chart-legend-item"><span class="legend-line dashed"></span><span>Forecast Model</span></div>
          <div class="chart-legend-item"><span class="legend-line avg"></span><span>4W Avg (${rollingMean4.toFixed(1)})</span></div>
        </div>
      </div>

      <div class="chart-scroll">
        <svg class="chart-svg" viewBox="0 0 ${width} ${height}" preserveAspectRatio="xMidYMid meet">
          <defs>
            <linearGradient id="${areaGradientId}" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#38bdf8" stopOpacity="0.22"/>
              <stop offset="100%" stopColor="#38bdf8" stopOpacity="0.0"/>
            </linearGradient>
            <filter id="${glowId}" x="-20%" y="-20%" width="140%" height="140%">
              <feGaussianBlur stdDeviation="4" result="blur"/>
              <feComposite in="SourceGraphic" in2="blur" operator="over"/>
            </filter>
          </defs>

          ${gridAndTicks}

          <line x1="${padding.left}" y1="${rollingY}" x2="${width - padding.right}" y2="${rollingY}" stroke="#64748b" stroke-width="1.2" stroke-dasharray="4 4"/>
          <path d="${areaPathD}" fill="url(#${areaGradientId})"/>
          <path d="${histPathD}" fill="none" stroke="#38bdf8" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="${forecastPathD}" fill="none" stroke="#818cf8" stroke-width="2.5" stroke-dasharray="5 4" stroke-linecap="round"/>

          ${dataPoints}
          ${xLabels}
        </svg>
        <div class="chart-tooltip" hidden></div>
      </div>
    </div>`;

  const tooltip = host.querySelector('.chart-tooltip');
  const chartScroll = host.querySelector('.chart-scroll');

  host.querySelectorAll('.point-group').forEach((group) => {
    const idx = Number(group.dataset.index);
    const point = points[idx];

    group.addEventListener('mouseenter', () => {
      state.chartHover = idx;
      tooltip.innerHTML = tooltipHtml(point);
      tooltip.hidden = false;

      // The SVG scales to its container, so convert the viewBox X position
      // into the container's rendered pixels before positioning the tooltip.
      const renderedWidth = chartScroll.clientWidth || width;
      const scale = renderedWidth / width;
      const left = Math.min(
        Math.max(getX(idx) * scale - 90, 10),
        Math.max(10, renderedWidth - 190)
      );
      tooltip.style.left = `${left}px`;

      if (!point.isForecast) {
        const circle = group.querySelector('.point-circle');
        if (circle) circle.setAttribute('r', '5.5');
      }
    });

    group.addEventListener('mouseleave', () => {
      state.chartHover = null;
      tooltip.hidden = true;

      if (!point.isForecast) {
        const circle = group.querySelector('.point-circle');
        if (circle) circle.setAttribute('r', '3.5');
      }
    });
  });
}
