"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { AccountStrip } from "@/components/account/AccountStrip";
import {
  CandleChart,
  upsertMinuteCandle,
  type OHLCCandle,
} from "@/components/chart/CandleChart";
import { BlindTopUp } from "@/components/trade/BlindTopUp";
import { OpenOrders } from "@/components/trade/OpenOrders";
import { OrderManual } from "@/components/trade/OrderManual";
import { OrderTicket } from "@/components/trade/OrderTicket";
import {
  cancelOrder,
  connectMarketSocket,
  fetchAccount,
  fetchLookbackCandles,
  fetchOrders,
  submitOrder,
  topUpAccount,
} from "@/lib/api";
import type { AccountState, MarketTick, Order } from "@/types/trading";

export function TradeTerminal() {
  const [account, setAccount] = useState<AccountState | null>(null);
  const [tick, setTick] = useState<MarketTick | null>(null);
  const [openOrders, setOpenOrders] = useState<Order[]>([]);
  const [connected, setConnected] = useState(false);
  const [history, setHistory] = useState<OHLCCandle[]>([]);
  const [liveCandle, setLiveCandle] = useState<OHLCCandle | null>(null);
  const [historyReady, setHistoryReady] = useState(false);
  const [historyError, setHistoryError] = useState<string | null>(null);

  useEffect(() => {
    void fetchAccount()
      .then(setAccount)
      .catch(() => setAccount(null));
    void fetchOrders()
      .then((data) => setOpenOrders(data.open_orders ?? []))
      .catch(() => setOpenOrders([]));
    void fetchLookbackCandles({ lookback_hours: 24 })
      .then((data) => {
        setHistory(
          data.candles.map((c) => ({
            ts: c.ts,
            open: c.open,
            high: c.high,
            low: c.low,
            close: c.close,
          })),
        );
        setHistoryReady(true);
      })
      .catch((err) => {
        setHistoryError(
          err instanceof Error ? err.message : "Failed to load chart history",
        );
        setHistoryReady(false);
      });

    return connectMarketSocket(
      (msg) => {
        if (msg.account) setAccount(msg.account);
        if (msg.tick) {
          setTick(msg.tick);
          const price = Number(msg.tick.mid);
          if (!Number.isNaN(price)) {
            setLiveCandle((prev) =>
              upsertMinuteCandle(prev, msg.tick!.ts, price),
            );
          }
        }
        if (msg.open_orders) setOpenOrders(msg.open_orders);
      },
      setConnected,
    );
  }, []);

  const price = useMemo(
    () => (tick?.mid != null ? Number(tick.mid) : null),
    [tick],
  );
  const canTrade = historyReady && (!!tick || connected);

  return (
    <div className="min-h-screen bg-[radial-gradient(ellipse_at_top,#1a2740_0%,#0b1220_55%,#070b14_100%)] text-slate-100">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 px-4 py-3">
        <div className="flex items-baseline gap-3">
          <Link href="/trade" className="font-display text-xl tracking-tight">
            Trading Playground
          </Link>
          <span className="rounded border border-teal-400/40 bg-teal-400/10 px-2 py-0.5 text-[11px] uppercase tracking-[0.16em] text-teal-300">
            Paper
          </span>
        </div>
        <div className="flex items-center gap-4">
          <BlindTopUp onAccount={setAccount} topUpFn={topUpAccount} />
          <nav className="flex items-center gap-4 text-sm text-slate-400">
            <Link href="/trade" className="text-teal-300">
              Trade
            </Link>
            <Link href="/train" className="hover:text-slate-200">
              Train
            </Link>
            <Link href="/history" className="hover:text-slate-200">
              History
            </Link>
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="font-display text-3xl tracking-tight md:text-4xl">
              BTC/USDT
            </h1>
            <p className="mt-1 text-sm text-slate-400">
              24h candle context · Live Binance stream · Virtual account
            </p>
          </div>
          <div className="text-right">
            <div className="font-mono text-2xl text-teal-300 md:text-3xl">
              {price != null
                ? price.toLocaleString(undefined, {
                    minimumFractionDigits: 2,
                    maximumFractionDigits: 2,
                  })
                : "—"}
            </div>
            <div className="mt-1 text-xs uppercase tracking-[0.14em] text-slate-400">
              {!historyReady
                ? "Loading history…"
                : connected
                  ? "Live stream"
                  : "Reconnecting…"}
              {tick?.bid && tick?.ask
                ? ` · bid ${Number(tick.bid).toFixed(2)} / ask ${Number(tick.ask).toFixed(2)}`
                : null}
            </div>
          </div>
        </div>

        <section className="overflow-hidden rounded-xl border border-white/10 bg-white/[0.03] shadow-[0_20px_60px_rgba(0,0,0,0.35)] backdrop-blur lg:grid lg:grid-cols-[minmax(0,1fr)_20rem]">
          <div className="min-w-0 border-b border-white/10 px-2 pt-2 lg:border-b-0 lg:border-r">
            {historyError ? (
              <p className="px-2 py-8 text-sm text-rose-400">{historyError}</p>
            ) : (
              <CandleChart candles={history} live={liveCandle} />
            )}
          </div>
          <aside className="flex min-h-0 flex-col lg:max-h-[560px] lg:overflow-y-auto">
            <div className="border-b border-white/10 px-3 py-2 text-[11px] uppercase tracking-[0.14em] text-slate-400">
              Order desk
            </div>
            <AccountStrip account={account} layout="panel" />
            <OrderTicket
              onAccount={setAccount}
              onOpenOrders={setOpenOrders}
              submitFn={submitOrder}
              disabled={!canTrade}
              markPrice={price}
              layout="stack"
              hint={
                historyReady
                  ? "Paper account · Decisions require loaded market history"
                  : "Waiting for 24h candle history before orders unlock"
              }
            />
            <div className="mt-auto">
              <OpenOrders
                orders={openOrders}
                onAccount={setAccount}
                onOpenOrders={setOpenOrders}
                cancelFn={cancelOrder}
              />
            </div>
          </aside>
        </section>

        <OrderManual mode="paper" />
      </main>
    </div>
  );
}
