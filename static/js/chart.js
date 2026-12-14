/**
 * Chart.js controller for Product Detail Price History Graph.
 * Supports 7d, 30d, 90d (3 months), and all-time views, highlights lowest/highest/average,
 * and adapts colors automatically when dark mode is toggled.
 */
(function () {
  const section = document.getElementById('chartSection');
  const canvas = document.getElementById('priceHistoryChart');
  if (!section || !canvas || typeof Chart === 'undefined') return;

  const productId = section.dataset.productId;
  const statLowest = document.getElementById('statLowest');
  const statAverage = document.getElementById('statAverage');
  const statHighest = document.getElementById('statHighest');
  const rangeButtons = section.querySelectorAll('.range-btn');

  let chartInstance = null;
  let currentRange = '90d';
  let lastPayload = null;

  function formatINR(value) {
    if (value === null || value === undefined || isNaN(value)) return '--';
    return 'Rs. ' + Number(value).toLocaleString('en-IN', { maximumFractionDigits: 0 });
  }

  function getThemeColors() {
    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    return {
      text: isDark ? '#CBD5E1' : '#334155',
      grid: isDark ? 'rgba(148, 163, 184, 0.14)' : 'rgba(15, 23, 42, 0.08)',
      tooltipBg: isDark ? '#0F172A' : '#1E293B',
    };
  }

  function renderChart(payload) {
    if (!payload || !payload.labels || payload.labels.length === 0) return;
    lastPayload = payload;

    const { stats, labels, datasets } = payload;
    if (statLowest) statLowest.textContent = formatINR(stats.lowest);
    if (statAverage) statAverage.textContent = formatINR(stats.average);
    if (statHighest) statHighest.textContent = formatINR(stats.highest);

    const theme = getThemeColors();
    const n = labels.length;

    const chartDatasets = datasets.map(function (ds) {
      return {
        label: ds.label,
        data: ds.data,
        borderColor: ds.color,
        backgroundColor: ds.color + '18',
        borderWidth: 2.2,
        pointRadius: n <= 14 ? 3.5 : 0,
        pointHoverRadius: 5,
        tension: 0.25,
        spanGaps: true,
      };
    });

    // Reference lines for Average, Lowest, and Highest
    chartDatasets.push({
      label: 'Average (' + formatINR(stats.average) + ')',
      data: Array(n).fill(stats.average),
      borderColor: '#3B82F6',
      borderDash: [6, 5],
      borderWidth: 1.5,
      pointRadius: 0,
      fill: false,
    });

    chartDatasets.push({
      label: 'Lowest (' + formatINR(stats.lowest) + ')',
      data: Array(n).fill(stats.lowest),
      borderColor: '#16A34A',
      borderDash: [4, 4],
      borderWidth: 1.5,
      pointRadius: 0,
      fill: false,
    });

    chartDatasets.push({
      label: 'Highest (' + formatINR(stats.highest) + ')',
      data: Array(n).fill(stats.highest),
      borderColor: '#DC2626',
      borderDash: [4, 4],
      borderWidth: 1.5,
      pointRadius: 0,
      fill: false,
    });

    if (chartInstance) {
      chartInstance.destroy();
    }

    chartInstance = new Chart(canvas.getContext('2d'), {
      type: 'line',
      data: {
        labels: labels,
        datasets: chartDatasets,
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: {
          mode: 'index',
          intersect: false,
        },
        plugins: {
          legend: {
            position: 'bottom',
            labels: {
              color: theme.text,
              usePointStyle: true,
              boxWidth: 10,
              padding: 14,
            },
          },
          tooltip: {
            backgroundColor: theme.tooltipBg,
            padding: 10,
            callbacks: {
              label: function (ctx) {
                return ctx.dataset.label + ': ' + formatINR(ctx.parsed.y);
              },
            },
          },
        },
        scales: {
          x: {
            ticks: {
              color: theme.text,
              maxTicksLimit: 10,
            },
            grid: {
              color: theme.grid,
            },
          },
          y: {
            ticks: {
              color: theme.text,
              callback: function (val) {
                return 'Rs. ' + Number(val).toLocaleString('en-IN');
              },
            },
            grid: {
              color: theme.grid,
            },
          },
        },
      },
    });
  }

  async function loadRange(range) {
    currentRange = range;
    rangeButtons.forEach(function (btn) {
      btn.classList.toggle('active', btn.dataset.range === range);
    });
    try {
      const res = await fetch('/api/products/' + productId + '/history?range=' + encodeURIComponent(range));
      if (!res.ok) return;
      const payload = await res.json();
      renderChart(payload);
    } catch (err) {
      console.error('Failed to load price history:', err);
    }
  }

  rangeButtons.forEach(function (btn) {
    btn.addEventListener('click', function () {
      loadRange(btn.dataset.range);
    });
  });

  window.addEventListener('pht:theme-change', function () {
    if (lastPayload) {
      renderChart(lastPayload);
    }
  });

  loadRange(currentRange);
})();
