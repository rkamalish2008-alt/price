/**
 * Price History Tracker - Interactive Chart.js Line Chart
 * Renders multi-store price history, lowest/average reference lines, and range switching.
 */

(function () {
  "use strict";

  var canvas = document.getElementById("priceHistoryChart");
  if (!canvas || typeof Chart === "undefined" || !window.INITIAL_CHART_DATA) {
    return;
  }

  function formatInr(amount) {
    var rounded = Math.round(Number(amount) || 0);
    return "Rs. " + rounded.toLocaleString("en-IN");
  }

  function getThemeColors() {
    var isDark = document.documentElement.getAttribute("data-theme") === "dark";
    return {
      text: isDark ? "#CBD5E1" : "#475569",
      grid: isDark ? "rgba(148, 163, 184, 0.14)" : "rgba(15, 23, 42, 0.08)",
      tooltipBg: isDark ? "#0F172A" : "#1E293B",
    };
  }

  function buildChartDatasets(payload) {
    var labels = payload.labels || [];
    var baseDatasets = (payload.datasets || []).map(function (ds) {
      return Object.assign({}, ds);
    });

    // Highlight Lowest & Highest point markers on the primary Lowest Market Price series
    if (baseDatasets.length > 0 && labels.length > 0) {
      var mainData = baseDatasets[0].data;
      var minVal = Math.min.apply(null, mainData);
      var maxVal = Math.max.apply(null, mainData);

      baseDatasets[0].pointRadius = mainData.map(function (v) {
        return v === minVal || v === maxVal ? 5 : 1.5;
      });
      baseDatasets[0].pointBackgroundColor = mainData.map(function (v) {
        if (v === minVal) return "#16A34A";
        if (v === maxVal) return "#DC2626";
        return "#0F3D7A";
      });
    }

    // Add reference lines for Lowest & Average price
    if (payload.stats && labels.length > 0) {
      baseDatasets.push({
        label: "Period Average (" + formatInr(payload.stats.avg) + ")",
        data: labels.map(function () { return payload.stats.avg; }),
        borderColor: "#D97706",
        borderWidth: 1.5,
        borderDash: [6, 6],
        pointRadius: 0,
        fill: false,
      });
      baseDatasets.push({
        label: "Period Lowest (" + formatInr(payload.stats.low) + ")",
        data: labels.map(function () { return payload.stats.low; }),
        borderColor: "#16A34A",
        borderWidth: 1.5,
        borderDash: [3, 4],
        pointRadius: 0,
        fill: false,
      });
    }

    return baseDatasets;
  }

  function updateStatPills(stats) {
    if (!stats) return;
    var lowEl = document.getElementById("statLow");
    var avgEl = document.getElementById("statAvg");
    var highEl = document.getElementById("statHigh");
    if (lowEl) lowEl.textContent = formatInr(stats.low);
    if (avgEl) avgEl.textContent = formatInr(stats.avg);
    if (highEl) highEl.textContent = formatInr(stats.high);
  }

  var themeColors = getThemeColors();
  var chart = new Chart(canvas.getContext("2d"), {
    type: "line",
    data: {
      labels: window.INITIAL_CHART_DATA.labels,
      datasets: buildChartDatasets(window.INITIAL_CHART_DATA),
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: {
        mode: "index",
        intersect: false,
      },
      plugins: {
        legend: {
          position: "bottom",
          labels: {
            color: themeColors.text,
            boxWidth: 14,
            padding: 16,
            usePointStyle: true,
          },
        },
        tooltip: {
          backgroundColor: themeColors.tooltipBg,
          padding: 12,
          callbacks: {
            label: function (ctx) {
              if (ctx.parsed.y === null || ctx.parsed.y === undefined) return "";
              return ctx.dataset.label + ": " + formatInr(ctx.parsed.y);
            },
          },
        },
      },
      scales: {
        x: {
          ticks: {
            color: themeColors.text,
            maxTicksLimit: 10,
          },
          grid: {
            color: themeColors.grid,
          },
        },
        y: {
          ticks: {
            color: themeColors.text,
            callback: function (val) {
              return formatInr(val);
            },
          },
          grid: {
            color: themeColors.grid,
          },
        },
      },
    },
  });

  // Range Switch Buttons (7d, 30d, 90d, all)
  var rangeButtons = document.querySelectorAll(".range-btn");
  rangeButtons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var range = btn.getAttribute("data-range");
      if (!range || !window.PRODUCT_HISTORY_API) return;

      rangeButtons.forEach(function (b) { b.classList.remove("active"); });
      btn.classList.add("active");

      fetch(window.PRODUCT_HISTORY_API + "?range=" + encodeURIComponent(range))
        .then(function (res) {
          if (!res.ok) throw new Error("Failed to load chart data");
          return res.json();
        })
        .then(function (payload) {
          chart.data.labels = payload.labels;
          chart.data.datasets = buildChartDatasets(payload);
          chart.update();
          updateStatPills(payload.stats);
        })
        .catch(function (err) {
          console.error("Chart fetch error:", err);
        });
    });
  });

  // React to Dark Mode Toggle
  window.addEventListener("pht:themechange", function () {
    var colors = getThemeColors();
    chart.options.plugins.legend.labels.color = colors.text;
    chart.options.plugins.tooltip.backgroundColor = colors.tooltipBg;
    chart.options.scales.x.ticks.color = colors.text;
    chart.options.scales.x.grid.color = colors.grid;
    chart.options.scales.y.ticks.color = colors.text;
    chart.options.scales.y.grid.color = colors.grid;
    chart.update();
  });
})();
