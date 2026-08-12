"use client";

import {
  ColorType,
  createChart,
  type IChartApi,
  type ISeriesApi,
  type LineData,
  type Time,
} from "lightweight-charts";
import { useEffect, useRef } from "react";

interface PriceChartProps {
  price: number | null;
  timestamp: number | null;
}

export function PriceChart({ price, timestamp }: PriceChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Line"> | null>(null);
  const lastTimeRef = useRef<number | null>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const chart = createChart(el, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "transparent" },
        textColor: "#8b9bb4",
        fontFamily: "var(--font-plex-mono), ui-monospace, monospace",
      },
      grid: {
        vertLines: { color: "rgba(139, 155, 180, 0.12)" },
        horzLines: { color: "rgba(139, 155, 180, 0.12)" },
      },
      rightPriceScale: {
        borderVisible: false,
      },
      timeScale: {
        borderVisible: false,
        timeVisible: true,
        secondsVisible: true,
      },
      crosshair: {
        vertLine: { color: "rgba(45, 212, 191, 0.45)" },
        horzLine: { color: "rgba(45, 212, 191, 0.45)" },
      },
    });

    const series = chart.addLineSeries({
      color: "#2dd4bf",
      lineWidth: 2,
      priceLineVisible: true,
      lastValueVisible: true,
    });

    chartRef.current = chart;
    seriesRef.current = series;

    return () => {
      chart.remove();
      chartRef.current = null;
      seriesRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (price == null || timestamp == null || !seriesRef.current) return;
    const t = Math.floor(timestamp / 1000) as Time;
    const last = lastTimeRef.current;
    if (last != null && Number(t) < last) return;
    lastTimeRef.current = Number(t);
    const point: LineData = { time: t, value: price };
    seriesRef.current.update(point);
  }, [price, timestamp]);

  return (
    <div
      ref={containerRef}
      className="h-[420px] w-full md:h-[520px]"
      aria-label="BTC/USDT live price chart"
    />
  );
}
