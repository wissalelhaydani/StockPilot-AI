export const PALETTE = {
  plum: "#53354A",
  deepPlum: "#392634",
  mauve: "#92738D",
  dustyRose: "#D4A6B2",
  softBlush: "#F2E4E8",
  warmBrown: "#76584D",
  success: "#3D8064",
  warning: "#C28A3C",
  danger: "#B84F5C",
  grid: "#EDE6EA",
  text: "#80747C",
};

const chartInstances = new Map();

export function renderChart(canvasId, config) {
  const canvas = document.getElementById(canvasId);
  if (!canvas || typeof window.Chart === "undefined") return null;

  if (chartInstances.has(canvasId)) {
    chartInstances.get(canvasId).destroy();
  }

  const defaults = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        labels: {
          color: "#30282E",
          font: { family: "Inter, sans-serif", size: 12 },
          boxWidth: 12,
        },
      },
    },
  };

  const mergedConfig = {
    ...config,
    options: {
      ...defaults,
      ...(config.options || {}),
      plugins: {
        ...defaults.plugins,
        ...((config.options && config.options.plugins) || {}),
      },
    },
  };

  const instance = new window.Chart(canvas.getContext("2d"), mergedConfig);
  chartInstances.set(canvasId, instance);
  return instance;
}
