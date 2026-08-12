"use client";

import {
  ColorType,
  createChart,
  type IChartApi,
  type ISeriesApi,
  type LineData,
  type SeriesMarker,
  type Time,
} from "lightweight-charts";
import { useEffect, useMemo, useRef } from "react";

export interface ReviewSnapshot {
  market_ts: string;
  equity: string;
  mark_price: string | null;
}

export interface ReviewTrade {
  id: string;
  side: string;
  quantity: string;
  price: string;
  ts: string;
}

interface ReviewChartProps {
  snapshots: ReviewSnapshot[];
  trades: ReviewTrade[];
  /** Inclusive index into snapshots to reveal; null = show all */
  revealIndex: number | null;
}

function toSec(iso: string): number {
  return Math.floor(Date.parse(iso) / 1000);
}

export function ReviewChart({
  snapshots,
  trades,
  revealIndex,
}: ReviewChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const priceRef = useRef<ISeriesApi<"Line"> | null>(null);
  const equityRef = useRef<ISeriesApi<"Line"> | null>(null);

  const visible = useMemo(() => {
    if (snapshots.length === 0) return [];
    if (revealIndex == null) return snapshots;
    const end = Math.min(Math.max(revealIndex, 0), snapshots.length - 1);
    return snapshots.slice(0, end + 1);
  }, [snapshots, revealIndex]);

  const cutoffTs = useMemo(() => {
    if (visible.length === 0) return null;
    return toSec(visible[visible.length - 1].market_ts);
  }, [visible]);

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
        scaleMargins: { top: 0.1, bottom: 0.2 },
      },
      leftPriceScale: {
        visible: true,
        borderVisible: false,
        scaleMargins: { top: 0.1, bottom: 0.2 },
      },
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

    const price = chart.addLineSeries({
      color: "#2dd4bf",
      lineWidth: 2,
      priceScaleId: "right",
      title: "BTC",
    });
    const equity = chart.addLineSeries({
      color: "#fbbf24",
      lineWidth: 2,
      priceScaleId: "left",
      title: "Equity",
    });

    chartRef.current = chart;
    priceRef.current = price;
    equityRef.current = equity;

    return () => {
      chart.remove();
      chartRef.current = null;
      priceRef.current = null;
      equityRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (!priceRef.current || !equityRef.current || !chartRef.current) return;

    const priceData: LineData[] = [];
    const equityData: LineData[] = [];
    let lastT = -1;

    for (const snap of visible) {
      const t = toSec(snap.market_ts);
      if (t <= lastT) continue;
      lastT = t;
      const time = t as Time;
      if (snap.mark_price != null) {
        const price = Number(snap.mark_price);
        if (!Number.isNaN(price)) priceData.push({ time, value: price });
      }
      const eq = Number(snap.equity);
      if (!Number.isNaN(eq)) equityData.push({ time, value: eq });
    }

    priceRef.current.setData(priceData);
    equityRef.current.setData(equityData);

    const markers: SeriesMarker<Time>[] = [];
    for (const trade of trades) {
      const t = toSec(trade.ts);
      if (cutoffTs != null && t > cutoffTs) continue;
      const isBuy = trade.side === "BUY";
      markers.push({
        time: t as Time,
        position: isBuy ? "belowBar" : "aboveBar",
        color: isBuy ? "#34d399" : "#fb7185",
        shape: isBuy ? "arrowUp" : "arrowDown",
        text: isBuy ? "BUY" : "SELL",
      });
    }
    markers.sort((a, b) => Number(a.time) - Number(b.time));
    priceRef.current.setMarkers(markers);
    chartRef.current.timeScale().fitContent();
  }, [visible, trades, cutoffTs]);

  return (
    <div className="relative">
      <div className="absolute left-3 top-2 z-10 flex gap-3 text-[11px] uppercase tracking-[0.14em] text-slate-400">
        <span className="text-teal-300">BTC price</span>
        <span className="text-amber-300">Equity</span>
      </div>
      <div
        ref={containerRef}
        className="h-[380px] w-full md:h-[460px]"
        aria-label="Session review chart"
      />
    </div>
  );
}
