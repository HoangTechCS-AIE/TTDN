"use client";

import { ChartToolCall } from "@/lib/api";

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

export default function InlinePieChart({ toolCall }: InlinePieChartProps) {
  const total = toolCall.series.reduce((sum, item) => sum + item.value, 0);
  const gradient = buildConicGradient(toolCall, total);

  return (
    <div className="mt-5 rounded-2xl border border-outline/20 bg-surface px-4 py-5 shadow-sm">
      <div className="flex flex-col gap-6 lg:flex-row lg:items-center">
        <div className="flex justify-center lg:w-[240px]">
          <div
            className="relative h-48 w-48 rounded-full shadow-inner"
            style={{ background: gradient }}
          >
            <div className="absolute inset-[24%] rounded-full bg-surface shadow-[inset_0_1px_6px_rgba(0,0,0,0.05)]" />
            <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
              <span className="text-[11px] font-semibold uppercase tracking-[0.18em] text-on-surface-variant">
                Total
              </span>
              <span className="mt-1 text-3xl font-semibold tracking-tight text-on-surface">
                {total}
              </span>
            </div>
          </div>
        </div>

        <div className="flex-1">
          <div className="mb-4">
            <p className="text-sm font-semibold text-on-surface">{toolCall.title}</p>
            <p className="mt-1 text-sm text-on-surface-variant">
              Distribution across the four configured ticket categories.
            </p>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            {toolCall.series.map((item) => {
              const percentage = total > 0 ? Math.round((item.value / total) * 100) : 0;

              return (
                <div
                  key={item.key}
                  className="rounded-2xl border border-outline/15 bg-surface-container-low px-4 py-3"
                >
                  <div className="flex items-center gap-3">
                    <span
                      className="h-3 w-3 rounded-full"
                      style={{ backgroundColor: item.color }}
                    />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium text-on-surface">{item.label}</p>
                      <p className="text-xs text-on-surface-variant">{percentage}% of total</p>
                    </div>
                    <span className="text-lg font-semibold tracking-tight text-on-surface">
                      {item.value}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
