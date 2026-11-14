"use client";

import { ChartToolCall } from "@/lib/api";
import { useT } from "@/lib/i18n";

interface InlinePieChartProps {
  toolCall: ChartToolCall;
}

function buildConicGradient(toolCall: ChartToolCall, total: number) {
  if (total <= 0) {
    return "conic-gradient(#d6d3d1 0deg 360deg)";
  }

  let currentDegrees = 0;
  const stops = toolCall.series.map((item) => {
    const start = currentDegrees;
    currentDegrees += (item.value / total) * 360;
    return `${item.color} ${start}deg ${currentDegrees}deg`;
  });

  return `conic-gradient(${stops.join(", ")})`;
}

function formatPercent(value: number, total: number): string {
  if (total <= 0) {
    return "0%";
  }

  const percentage = (value / total) * 100;
  const rounded = Math.round(percentage);
  return Math.abs(percentage - rounded) < 0.05
    ? `${rounded}%`
    : `${percentage.toFixed(1)}%`;
}

function PieChart({ toolCall, total }: { toolCall: ChartToolCall; total: number }) {
  const gradient = buildConicGradient(toolCall, total);
  const t = useT();

  return (
    <div className="flex flex-col gap-5 lg:flex-row lg:items-center">
      <div className="flex justify-center lg:w-[240px]">
        <div
          className="relative h-44 w-44 rounded-full shadow-inner"
          style={{ background: gradient }}
        >
          <div className="absolute inset-[24%] rounded-full bg-surface shadow-[inset_0_1px_6px_rgba(0,0,0,0.05)]" />
          <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
            <span className="text-[11px] font-semibold uppercase tracking-[0.18em] text-on-surface-variant">
              {t("Total", "Tổng")}
            </span>
            <span className="mt-1 text-3xl font-semibold tracking-tight text-on-surface">
              {total}
            </span>
          </div>
        </div>
      </div>

      <SeriesCards toolCall={toolCall} total={total} />
    </div>
  );
}

function BarChart({ toolCall, total }: { toolCall: ChartToolCall; total: number }) {
  const maxValue = Math.max(...toolCall.series.map((item) => item.value), 1);
  const minWidth = Math.max(toolCall.series.length * 96, 320);

  return (
    <div className="flex flex-col gap-5">
      <div className="overflow-x-auto pb-2">
        <div
          className="flex h-72 items-end gap-3 rounded-[24px] border border-outline/60 bg-white p-4"
          style={{ minWidth }}
        >
          {toolCall.series.map((item) => {
            const barHeight = Math.max((item.value / maxValue) * 100, item.value > 0 ? 10 : 2);

            return (
              <div key={item.key} className="flex min-w-[72px] flex-1 flex-col items-center gap-2">
                <span className="text-sm font-semibold text-on-surface">{item.value}</span>
                <div className="flex h-full w-full items-end">
                  <div
                    className="w-full rounded-t-2xl shadow-sm transition-[height] duration-300"
                    style={{
                      height: `${barHeight}%`,
                      background: `linear-gradient(180deg, ${item.color} 0%, ${item.color}CC 100%)`,
                    }}
                  />
                </div>
                <div className="min-h-[3rem] text-center text-xs font-medium leading-relaxed text-on-surface-variant">
                  {item.label}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      <SeriesCards toolCall={toolCall} total={total} compact />
    </div>
  );
}

function LineChart({ toolCall, total }: { toolCall: ChartToolCall; total: number }) {
  const width = 720;
  const height = 260;
  const paddingX = 52;
  const paddingTop = 24;
  const paddingBottom = 54;
  const maxValue = Math.max(...toolCall.series.map((item) => item.value), 1);
  const plotWidth = width - paddingX * 2;
  const plotHeight = height - paddingTop - paddingBottom;

  const points = toolCall.series.map((item, index) => {
    const ratio = toolCall.series.length === 1 ? 0.5 : index / (toolCall.series.length - 1);
    const x = paddingX + ratio * plotWidth;
    const y = paddingTop + plotHeight - (item.value / maxValue) * plotHeight;
    return { ...item, x, y };
  });

  const polylinePoints = points.map((point) => `${point.x},${point.y}`).join(" ");
  const gridLines = 4;

  return (
    <div className="flex flex-col gap-5">
      <div className="overflow-x-auto rounded-[24px] border border-outline/60 bg-white p-4">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="min-w-[360px]"
          role="img"
          aria-label={toolCall.title}
        >
          {Array.from({ length: gridLines + 1 }).map((_, index) => {
            const value = Math.round((maxValue / gridLines) * (gridLines - index));
            const y = paddingTop + (plotHeight / gridLines) * index;

            return (
              <g key={`grid-${index}`}>
                <line
                  x1={paddingX}
                  y1={y}
                  x2={width - paddingX}
                  y2={y}
                  stroke="currentColor"
                  strokeOpacity="0.12"
                />
                <text
                  x={paddingX - 10}
                  y={y + 4}
                  textAnchor="end"
                  className="fill-on-surface-variant text-[11px]"
                >
                  {value}
                </text>
              </g>
            );
          })}

          <polyline
            fill="none"
            stroke="#2563eb"
            strokeWidth="4"
            strokeLinejoin="round"
            strokeLinecap="round"
            points={polylinePoints}
          />

          {points.map((point) => (
            <g key={point.key}>
              <circle cx={point.x} cy={point.y} r="6" fill={point.color} />
              <text
                x={point.x}
                y={point.y - 12}
                textAnchor="middle"
                className="fill-on-surface text-[12px] font-semibold"
              >
                {point.value}
              </text>
              <text
                x={point.x}
                y={height - 18}
                textAnchor="middle"
                className="fill-on-surface-variant text-[11px]"
              >
                {point.label}
              </text>
            </g>
          ))}
        </svg>
      </div>

      <SeriesCards toolCall={toolCall} total={total} compact />
    </div>
  );
}

function SeriesCards({
  toolCall,
  total,
  compact = false,
}: {
  toolCall: ChartToolCall;
  total: number;
  compact?: boolean;
}) {
  const t = useT();
  return (
    <div className="flex-1">
      <div className={`grid gap-3 ${compact ? "sm:grid-cols-3" : "sm:grid-cols-2"}`}>
        {toolCall.series.map((item) => (
          <div
            key={item.key}
            className="rounded-2xl border border-outline/60 bg-white px-4 py-3"
          >
            <div className="flex items-center gap-3">
              <span
                className="h-3 w-3 rounded-full"
                style={{ backgroundColor: item.color }}
              />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-on-surface">{item.label}</p>
                <p className="text-xs text-on-surface-variant">
                  {t(`${formatPercent(item.value, total)} of total`, `${formatPercent(item.value, total)} trên tổng`)}
                </p>
              </div>
              <span className="text-lg font-semibold tracking-tight text-on-surface">
                {item.value}
              </span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function InlinePieChart({ toolCall }: InlinePieChartProps) {
  const total = toolCall.series.reduce((sum, item) => sum + item.value, 0);
  const t = useT();

  return (
    <div className="rounded-[26px] border border-outline/70 bg-surface-container-low/60 px-4 py-5 shadow-[0_10px_24px_rgba(17,24,39,0.03)]">
      <div className="mb-4 flex flex-col gap-2">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-on-surface-variant">
              {t("Analytics", "Thống kê")}
            </p>
            <p className="mt-2 text-sm font-semibold text-on-surface">{toolCall.title}</p>
            {toolCall.description && (
              <p className="mt-1 text-sm leading-6 text-on-surface-variant">
                {toolCall.description}
              </p>
            )}
          </div>
          <div className="rounded-2xl border border-outline/60 bg-white px-3 py-2 text-right">
            <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-on-surface-variant">
              {t("Total", "Tổng")}
            </p>
            <p className="text-2xl font-semibold tracking-tight text-on-surface">{total}</p>
          </div>
        </div>

        {(toolCall.x_axis_label || toolCall.y_axis_label) && (
          <p className="text-xs text-on-surface-variant">
            {[toolCall.x_axis_label, toolCall.y_axis_label].filter(Boolean).join(" • ")}
          </p>
        )}
      </div>

      {toolCall.chart_type === "bar" ? (
        <BarChart toolCall={toolCall} total={total} />
      ) : toolCall.chart_type === "line" ? (
        <LineChart toolCall={toolCall} total={total} />
      ) : (
        <PieChart toolCall={toolCall} total={total} />
      )}
    </div>
  );
}
