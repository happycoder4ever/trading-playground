"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import { AccountStrip } from "@/components/account/AccountStrip";
import {
  CandleChart,
  tickToCandle,
  type OHLCCandle,
} from "@/components/chart/CandleChart";
import { OpenOrders } from "@/components/trade/OpenOrders";
import { OrderManual } from "@/components/trade/OrderManual";
import { OrderTicket } from "@/components/trade/OrderTicket";
import {
  cancelReplayOrder,
  connectReplaySocket,
  fetchHistoryRange,
  replayPause,
  replayResume,
  replaySpeed,
  replayStart,
  replayStatus,
  replayStop,
  submitReplayOrder,
} from "@/lib/api";
import type {
  AccountState,
  MarketTick,
  Order,
  ReplayStatusPayload,
} from "@/types/trading";

function defaultStartLocal(): string {
  const d = new Date(Date.now() - 6 * 60 * 60 * 1000);
  d.setSeconds(0, 0);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function fmtTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString();
}

function mapCandles(
  rows: Array<{ ts: string; open: string; high: string; low: string; close: string }>,
): OHLCCandle[] {
  return rows.map((c) => ({
    ts: c.ts,
    open: c.open,
    high: c.high,
    low: c.low,
    close: c.close,
  }));
}

export function TrainTerminal() {
  const [startLocal, setStartLocal] = useState(defaultStartLocal);
  const [speed, setSpeed] = useState(1);
  const [balance, setBalance] = useState("10000");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [connected, setConnected] = useState(false);
  const [status, setStatus] = useState<ReplayStatusPayload | null>(null);
  const [account, setAccount] = useState<AccountState | null>(null);
  const [tick, setTick] = useState<MarketTick | null>(null);
  const [openOrders, setOpenOrders] = useState<Order[]>([]);
  const [chartKey, setChartKey] = useState(0);
  const [summary, setSummary] = useState<AccountState | null>(null);
  const [candles, setCandles] = useState<OHLCCandle[]>([]);
  const [liveCandle, setLiveCandle] = useState<OHLCCandle | null>(null);
  const [lookbackCount, setLookbackCount] = useState(0);
  const [range, setRange] = useState<{
    count: number;
    start: string | null;
    end: string | null;
  } | null>(null);

  const active =
    status != null &&
    (status.state === "RUNNING" || status.state === "PAUSED") &&
    !status.finished;

  const historyReady = lookbackCount > 0;
  const canTrade = active && historyReady && !!tick;

  const refreshRange = useCallback(async () => {
    try {
      setRange(await fetchHistoryRange());
    } catch {
      setRange(null);
    }
  }, []);

  useEffect(() => {
    void refreshRange();
    void replayStatus()
      .then((data) => {
        if (data.status) setStatus(data.status);
        if (data.account) setAccount(data.account);
        if (data.tick) setTick(data.tick);
        if (data.open_orders) setOpenOrders(data.open_orders);
        if (data.lookback_candles?.length) {
          setCandles(mapCandles(data.lookback_candles));
          setLookbackCount(data.lookback_candles.length);
        }
      })
      .catch(() => undefined);

    return connectReplaySocket((msg) => {
      if (msg.status) setStatus(msg.status);
      if (msg.account) setAccount(msg.account);
      if (msg.open_orders) setOpenOrders(msg.open_orders);
      if (msg.lookback_candles?.length) {
        setLookbackCount((prev) => {
          if (prev === 0) {
            setCandles(mapCandles(msg.lookback_candles!));
            return msg.lookback_candles!.length;
          }
          return prev;
        });
      }
      if (msg.tick) {
        setTick(msg.tick);
        setLiveCandle(tickToCandle(msg.tick));
      }
      if (!msg.active) {
        if (msg.account) setSummary(msg.account);
        setStatus(null);
      }
    }, setConnected);
  }, [refreshRange]);

  const price = useMemo(
    () => (tick?.mid != null ? Number(tick.mid) : null),
    [tick],
  );

  const onStart = async () => {
    setBusy(true);
    setMessage(null);
    setSummary(null);
    setLiveCandle(null);
    try {
      setMessage("Loading 24h lookback + starting session…");
      const data = await replayStart({
        start: new Date(startLocal).toISOString(),
        speed,
        interval: "1m",
        pace: true,
        initial_balance: balance,
      });
      if (data.status) setStatus(data.status);
      if (data.account) setAccount(data.account);
      if (data.tick) {
        setTick(data.tick);
        setLiveCandle(tickToCandle(data.tick));
      }
      if (data.open_orders) setOpenOrders(data.open_orders);
      const lookback = data.lookback_candles ?? [];
      if (!lookback.length) {
        throw new Error("Lookback history missing — cannot start without past candles");
      }
      setCandles(mapCandles(lookback));
      setLookbackCount(lookback.length);
      setChartKey((k) => k + 1);
      await refreshRange();
      setMessage(`Loaded ${lookback.length} lookback candles · session running`);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Start failed");
      setLookbackCount(0);
      setCandles([]);
    } finally {
      setBusy(false);
    }
  };

  const onStop = async () => {
    setBusy(true);
    try {
      const data = await replayStop();
      if (data.account) {
        setSummary(data.account);
        setAccount(data.account);
      }
      setStatus(null);
      setOpenOrders([]);
      const saved = data.saved;
      if (saved?.session_id) {
        const ret = saved.statistics?.total_return;
        const retPct =
          ret != null ? `${(Number(ret) * 100).toFixed(2)}%` : "—";
        setMessage(`Session saved · return ${retPct} · open History to review`);
      } else {
        setMessage("Session stopped");
      }
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Stop failed");
    } finally {
      setBusy(false);
    }
  };

  const onSpeedChange = async (next: number) => {
    setSpeed(next);
    if (!active) return;
    try {
      const data = await replaySpeed(next);
      if (data.status) setStatus(data.status);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Speed change failed");
    }
  };

  return (
    <div className="min-h-screen bg-[radial-gradient(ellipse_at_top,#1a2740_0%,#0b1220_55%,#070b14_100%)] text-slate-100">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 px-4 py-3">
        <div className="flex items-baseline gap-3">
          <Link href="/trade" className="font-display text-xl tracking-tight">
            Trading Playground
          </Link>
          <span className="rounded border border-amber-400/40 bg-amber-400/10 px-2 py-0.5 text-[11px] uppercase tracking-[0.16em] text-amber-200">
            Training
          </span>
        </div>
        <nav className="flex items-center gap-4 text-sm text-slate-400">
          <Link href="/trade" className="hover:text-slate-200">
            Trade
          </Link>
          <Link href="/train" className="text-teal-300">
            Train
          </Link>
          <Link href="/history" className="hover:text-slate-200">
            History
          </Link>
        </nav>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="font-display text-3xl tracking-tight md:text-4xl">
              BTC/USDT
            </h1>
            <p className="mt-1 text-sm text-slate-400">
              24h candle lookback before start · Replay never shows the future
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
              {status?.state === "RUNNING"
                ? `Replaying ${status.speed}x`
                : status?.state === "PAUSED"
                  ? "Paused"
                  : connected
                    ? "Ready"
                    : "Reconnecting…"}
              {tick?.bid && tick?.ask
                ? ` · bid ${Number(tick.bid).toFixed(2)} / ask ${Number(tick.ask).toFixed(2)}`
                : null}
            </div>
          </div>
        </div>

        <section className="mb-4 rounded-xl border border-white/10 bg-white/[0.03] p-4">
          <div className="grid gap-4 md:grid-cols-4">
            <label className="block text-[11px] uppercase tracking-[0.14em] text-slate-400">
              Market start
              <input
                type="datetime-local"
                value={startLocal}
                disabled={active || busy}
                onChange={(e) => setStartLocal(e.target.value)}
                className="mt-1 w-full rounded-md border border-white/15 bg-black/30 px-3 py-2 font-mono text-sm disabled:opacity-50"
              />
            </label>
            <label className="block text-[11px] uppercase tracking-[0.14em] text-slate-400">
              Starting balance
              <input
                value={balance}
                disabled={active || busy}
                onChange={(e) => setBalance(e.target.value)}
                className="mt-1 w-full rounded-md border border-white/15 bg-black/30 px-3 py-2 font-mono text-sm disabled:opacity-50"
                inputMode="decimal"
              />
            </label>
            <label className="block text-[11px] uppercase tracking-[0.14em] text-slate-400">
              Replay speed
              <select
                value={speed}
                disabled={busy}
                onChange={(e) => void onSpeedChange(Number(e.target.value))}
                className="mt-1 w-full rounded-md border border-white/15 bg-black/30 px-3 py-2 text-sm disabled:opacity-50"
              >
                {[0.5, 1, 2, 5, 10].map((s) => (
                  <option key={s} value={s}>
                    {s}x
                  </option>
                ))}
              </select>
            </label>
            <div className="flex flex-col justify-end gap-2">
              {!active ? (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void onStart()}
                  className="rounded-md bg-teal-400 px-4 py-2.5 text-sm font-semibold text-teal-950 hover:bg-teal-300 disabled:opacity-50"
                >
                  Start training
                </button>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {status?.state === "RUNNING" ? (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void replayPause()}
                      className="rounded-md border border-white/15 px-3 py-2 text-sm hover:bg-white/5"
                    >
                      Pause
                    </button>
                  ) : (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void replayResume()}
                      className="rounded-md border border-white/15 px-3 py-2 text-sm hover:bg-white/5"
                    >
                      Resume
                    </button>
                  )}
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void onStop()}
                    className="rounded-md border border-rose-400/40 px-3 py-2 text-sm text-rose-300 hover:bg-rose-400/10"
                  >
                    Stop
                  </button>
                </div>
              )}
            </div>
          </div>

          <div className="mt-3 flex flex-wrap gap-x-6 gap-y-1 font-mono text-xs text-slate-400">
            <span>Sim time: {fmtTime(status?.current_time)}</span>
            <span>Lookback bars: {lookbackCount || "—"}</span>
            <span>Remaining: {status?.remaining_candles ?? "—"}</span>
            <span>Cached: {range?.count ?? 0}</span>
            {message ? <span className="text-amber-200">{message}</span> : null}
          </div>
        </section>

        {summary && !active ? (
          <section className="mb-4 rounded-xl border border-amber-400/20 bg-amber-400/5 px-4 py-3">
            <div className="text-[11px] uppercase tracking-[0.14em] text-amber-200">
              Session ended
            </div>
            <div className="mt-2 grid grid-cols-2 gap-3 font-mono text-sm md:grid-cols-4">
              <div>
                <div className="text-slate-400">Equity</div>
                <div>{Number(summary.equity).toFixed(2)}</div>
              </div>
              <div>
                <div className="text-slate-400">Realized P&L</div>
                <div>{Number(summary.realized_pnl).toFixed(2)}</div>
              </div>
              <div>
                <div className="text-slate-400">Unrealized P&L</div>
                <div>{Number(summary.unrealized_pnl).toFixed(2)}</div>
              </div>
              <div>
                <div className="text-slate-400">Fees</div>
                <div>{Number(summary.total_fees).toFixed(4)}</div>
              </div>
            </div>
            <p className="mt-2 text-xs text-slate-400">
              Session is saved to history. Open{" "}
              <Link href="/history" className="text-teal-300 hover:underline">
                Training History
              </Link>{" "}
              then Review for equity overlay and session replay.
            </p>
          </section>
        ) : null}

        <section className="overflow-hidden rounded-xl border border-white/10 bg-white/[0.03] shadow-[0_20px_60px_rgba(0,0,0,0.35)] backdrop-blur lg:grid lg:grid-cols-[minmax(0,1fr)_20rem]">
          <div className="min-w-0 border-b border-white/10 px-2 pt-2 lg:border-b-0 lg:border-r">
            {candles.length === 0 && !active ? (
              <p className="px-2 py-16 text-center text-sm text-slate-500">
                Start training to load 24h of candles before the start time, then
                trade from that context.
              </p>
            ) : (
              <CandleChart
                key={chartKey}
                candles={candles}
                live={liveCandle}
              />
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
              submitFn={submitReplayOrder}
              disabled={!canTrade}
              markPrice={price}
              layout="stack"
              hint={
                !active
                  ? "Start a session to unlock orders (requires lookback history)"
                  : historyReady
                    ? "Training · Orders only after lookback candles are loaded"
                    : "Waiting for lookback history…"
              }
            />
            <div className="mt-auto">
              <OpenOrders
                orders={openOrders}
                onAccount={setAccount}
                onOpenOrders={setOpenOrders}
                cancelFn={cancelReplayOrder}
              />
            </div>
          </aside>
        </section>

        <OrderManual mode="training" />
      </main>
    </div>
  );
}
