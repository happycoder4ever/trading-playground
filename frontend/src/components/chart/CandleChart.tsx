"use client";

import {
  ColorType,
  createChart,
  type CandlestickData,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from "lightweight-charts";
import { useEffect, useRef } from "react";

export interface OHLCCandle {
  ts: string;
  open: string;
  high: string;
  low: string;
  close: string;
}

interface CandleChartProps {
  candles: OHLCCandle[];
  /** Live/replay forming candle update */
  live?: OHLCCandle | null;
  resetKey?: string | number;
}

function toCandle(c: OHLCCandle): CandlestickData | null {
  const t = Math.floor(Date.parse(c.ts) / 1000);
  if (Number.isNaN(t)) return null;
  const open = Number(c.open);
  const high = Number(c.high);
  const low = Number(c.low);
  const close = Number(c.close);
  if ([open, high, low, close].some((n) => Number.isNaN(n))) return null;
  return {
    time: t as UTCTimestamp,
    open,
    high,
    low,
    close,
  };
}

export function CandleChart({ candles, live, resetKey }: CandleChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);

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
      rightPriceScale: { borderVisible: false },
      timeScale: {
        borderVisible: false,
        timeVisible: true,
        secondsVisible: false,
      },
      crosshair: {
        vertLine: { color: "rgba(45, 212, 191, 0.45)" },
        horzLine: { color: "rgba(45, 212, 191, 0.45)" },
      },
    });

    const series = chart.addCandlestickSeries({
      upColor: "#34d399",
      downColor: "#fb7185",
      borderUpColor: "#34d399",
      borderDownColor: "#fb7185",
      wickUpColor: "#34d399",
      wickDownColor: "#fb7185",
    });

    chartRef.current = chart;
    seriesRef.current = series;

    return () => {
      chart.remove();
      chartRef.current = null;
      seriesRef.current = null;
    };
  }, [resetKey]);

  useEffect(() => {
    if (!seriesRef.current) return;
    const data: CandlestickData[] = [];
    let last = -1;
    for (const c of candles) {
      const point = toCandle(c);
      if (!point) continue;
      const t = Number(point.time);
      if (t <= last) continue;
      last = t;
      data.push(point);
    }
    seriesRef.current.setData(data);
    chartRef.current?.timeScale().fitContent();
  }, [candles, resetKey]);

  useEffect(() => {
    if (!seriesRef.current || !live) return;
    const point = toCandle(live);
    if (!point) return;
    seriesRef.current.update(point);
  }, [live]);

  return (
    <div
      ref={containerRef}
      className="h-[420px] w-full md:h-[520px]"
      aria-label="BTC/USDT candlestick chart"
    />
  );
}

/** Build/update a 1m candle from a mid-price tick for live mode. */
export function upsertMinuteCandle(
  prev: OHLCCandle | null,
  tsIso: string,
  price: number,
): OHLCCandle {
  const ms = Date.parse(tsIso);
  const minute = Math.floor(ms / 60_000) * 60_000;
  const bucketIso = new Date(minute).toISOString();
  const px = String(price);
  if (prev && Date.parse(prev.ts) === minute) {
    const high = Math.max(Number(prev.high), price);
    const low = Math.min(Number(prev.low), price);
    return {
      ts: bucketIso,
      open: prev.open,
      high: String(high),
      low: String(low),
      close: px,
    };
  }
  return { ts: bucketIso, open: px, high: px, low: px, close: px };
}

export function tickToCandle(tick: {
  ts: string;
  open?: string | null;
  high?: string | null;
  low?: string | null;
  close?: string | null;
  mid: string;
}): OHLCCandle {
  const close = tick.close ?? tick.mid;
  return {
    ts: tick.ts,
    open: tick.open ?? close,
    high: tick.high ?? close,
    low: tick.low ?? close,
    close,
  };
}
