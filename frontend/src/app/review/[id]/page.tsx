"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import {
  ReviewChart,
  type ReviewSnapshot,
  type ReviewTrade,
} from "@/components/review/ReviewChart";
import { fetchSession, type SessionSummary } from "@/lib/api";

type SessionDetail = SessionSummary & {
  trades: ReviewTrade[];
  snapshots: ReviewSnapshot[];
};

function pct(value: string | null | undefined): string {
  if (value == null) return "—";
  const n = Number(value) * 100;
  if (Number.isNaN(n)) return "—";
  const sign = n > 0 ? "+" : "";
  return `${sign}${n.toFixed(2)}%`;
}

function money(value: string | null | undefined, digits = 2): string {
  if (value == null) return "—";
  const n = Number(value);
  if (Number.isNaN(n)) return value;
  return n.toLocaleString(undefined, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

function fmt(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString();
}

export default function ReviewPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const [session, setSession] = useState<SessionDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(5);
  const [cursor, setCursor] = useState<number | null>(null);
  const [showAll, setShowAll] = useState(true);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    void fetchSession(id)
      .then((data) => {
        const detail = data as SessionDetail;
        setSession(detail);
        setShowAll(true);
        setCursor(detail.snapshots.length > 0 ? detail.snapshots.length - 1 : null);
        setPlaying(false);
      })
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Failed to load session"),
      )
      .finally(() => setLoading(false));
  }, [id]);

  useEffect(() => {
    if (!playing || !session || session.snapshots.length === 0) return;
    const max = session.snapshots.length - 1;
    const idTimer = window.setInterval(() => {
      setCursor((prev) => {
        const next = (prev ?? -1) + 1;
        if (next >= max) {
          setPlaying(false);
          return max;
        }
        return next;
      });
    }, Math.max(40, 1000 / speed));
    return () => window.clearInterval(idTimer);
  }, [playing, session, speed]);

  const revealIndex = showAll ? null : cursor;
  const playheadTs =
    session && cursor != null && session.snapshots[cursor]
      ? session.snapshots[cursor].market_ts
      : null;

  const visibleTrades = useMemo(() => {
    if (!session) return [];
    if (showAll || playheadTs == null) return session.trades;
    const cut = Date.parse(playheadTs);
    return session.trades.filter((t) => Date.parse(t.ts) <= cut);
  }, [session, showAll, playheadTs]);

  const stats = session?.statistics;
  const retN = Number(stats?.total_return ?? 0);
  const currentSnap =
    session && cursor != null ? session.snapshots[cursor] : null;

  const startReplay = () => {
    setShowAll(false);
    setCursor(0);
    setPlaying(true);
  };

  return (
    <div className="min-h-screen bg-[radial-gradient(ellipse_at_top,#1a2740_0%,#0b1220_55%,#070b14_100%)] text-slate-100">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 px-4 py-3">
        <div className="flex items-baseline gap-3">
          <Link href="/trade" className="font-display text-xl tracking-tight">
            Trading Playground
          </Link>
          <span className="rounded border border-white/15 px-2 py-0.5 text-[11px] uppercase tracking-[0.16em] text-slate-300">
            Review
          </span>
        </div>
        <nav className="flex items-center gap-4 text-sm text-slate-400">
          <Link href="/history" className="text-teal-300">
            Back to history
          </Link>
        </nav>
      </header>

      <main className="mx-auto max-w-5xl px-4 py-8">
        {loading ? (
          <p className="text-sm text-slate-500">Loading session…</p>
        ) : null}
        {error ? <p className="text-sm text-rose-400">{error}</p> : null}

        {session ? (
          <>
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div>
                <h1 className="font-display text-3xl tracking-tight">
                  {session.market === "BTCUSDT" ? "BTC/USDT" : session.market}
                </h1>
                <p className="mt-2 font-mono text-sm text-slate-400">
                  {fmt(session.start_market_time)} →{" "}
                  {session.end_market_time
                    ? fmt(session.end_market_time)
                    : "—"}
                </p>
              </div>
              <div
                className={`font-mono text-3xl font-semibold ${
                  retN > 0
                    ? "text-emerald-400"
                    : retN < 0
                      ? "text-rose-400"
                      : "text-slate-200"
                }`}
              >
                {pct(stats?.total_return)}
              </div>
            </div>

            <section className="mt-6 grid grid-cols-2 gap-3 rounded-xl border border-white/10 bg-white/[0.03] p-4 md:grid-cols-4">
              {[
                ["Starting balance", money(stats?.starting_balance)],
                ["Ending equity", money(stats?.ending_balance)],
                ["Realized P&L", money(stats?.realized_pnl)],
                ["Unrealized P&L", money(stats?.unrealized_pnl)],
                ["Trades", String(stats?.trade_count ?? 0)],
                [
                  "Win rate",
                  stats?.win_rate != null
                    ? `${(Number(stats.win_rate) * 100).toFixed(0)}%`
                    : "—",
                ],
                [
                  "Max drawdown",
                  stats?.max_drawdown != null
                    ? `-${(Number(stats.max_drawdown) * 100).toFixed(2)}%`
                    : "—",
                ],
                ["Fees", money(stats?.total_fees, 4)],
              ].map(([label, value]) => (
                <div key={label}>
                  <div className="text-[11px] uppercase tracking-[0.14em] text-slate-500">
                    {label}
                  </div>
                  <div className="mt-1 font-mono text-sm text-slate-100">
                    {value}
                  </div>
                </div>
              ))}
            </section>

            <section className="mt-8 overflow-hidden rounded-xl border border-white/10 bg-white/[0.03]">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 px-4 py-3">
                <div>
                  <h2 className="font-display text-xl tracking-tight">
                    Price & equity
                  </h2>
                  <p className="mt-1 text-xs text-slate-400">
                    Full session is visible in review. Replay reveals the path step
                    by step.
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <select
                    value={speed}
                    onChange={(e) => setSpeed(Number(e.target.value))}
                    className="rounded-md border border-white/15 bg-black/30 px-2 py-1.5 text-sm"
                  >
                    {[1, 2, 5, 10, 20].map((s) => (
                      <option key={s} value={s}>
                        {s}x
                      </option>
                    ))}
                  </select>
                  {!playing ? (
                    <button
                      type="button"
                      onClick={startReplay}
                      className="rounded-md bg-teal-400 px-3 py-1.5 text-sm font-semibold text-teal-950"
                    >
                      Replay
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setPlaying(false)}
                      className="rounded-md border border-white/15 px-3 py-1.5 text-sm"
                    >
                      Pause
                    </button>
                  )}
                  {playing ? null : (
                    <button
                      type="button"
                      onClick={() => {
                        setShowAll(false);
                        setPlaying(true);
                      }}
                      disabled={cursor == null || showAll}
                      className="rounded-md border border-white/15 px-3 py-1.5 text-sm disabled:opacity-40"
                    >
                      Resume
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => {
                      setPlaying(false);
                      setShowAll(true);
                      setCursor(
                        session.snapshots.length > 0
                          ? session.snapshots.length - 1
                          : null,
                      );
                    }}
                    className="rounded-md border border-white/15 px-3 py-1.5 text-sm"
                  >
                    Show all
                  </button>
                </div>
              </div>

              {session.snapshots.length === 0 ? (
                <p className="px-4 py-8 text-sm text-slate-500">
                  No snapshots stored for this session.
                </p>
              ) : (
                <>
                  <ReviewChart
                    snapshots={session.snapshots}
                    trades={session.trades}
                    revealIndex={revealIndex}
                  />
                  <div className="flex flex-wrap gap-4 border-t border-white/10 px-4 py-3 font-mono text-xs text-slate-400">
                    <span>
                      Playhead:{" "}
                      {playheadTs ? fmt(playheadTs) : "—"}
                    </span>
                    <span>
                      BTC:{" "}
                      {currentSnap?.mark_price
                        ? money(currentSnap.mark_price)
                        : "—"}
                    </span>
                    <span>
                      Equity:{" "}
                      {currentSnap ? money(currentSnap.equity) : "—"}
                    </span>
                    <span>
                      {(cursor ?? 0) + 1}/{session.snapshots.length} bars
                    </span>
                  </div>
                </>
              )}
            </section>

            <section className="mt-8">
              <h2 className="font-display text-xl tracking-tight">
                Trade timeline
              </h2>
              <p className="mt-1 text-sm text-slate-400">
                {showAll
                  ? "All trades in the session."
                  : "Trades revealed up to the playhead."}
              </p>
              <div className="mt-4 space-y-2">
                {visibleTrades.length === 0 ? (
                  <p className="text-sm text-slate-500">
                    No trades in this session.
                  </p>
                ) : (
                  visibleTrades.map((trade) => {
                    const active =
                      playheadTs != null &&
                      !showAll &&
                      Math.abs(Date.parse(trade.ts) - Date.parse(playheadTs)) <
                        60_000;
                    return (
                      <div
                        key={trade.id}
                        className={`flex flex-wrap items-center justify-between gap-2 rounded-lg border px-3 py-2 font-mono text-xs ${
                          active
                            ? "border-teal-400/40 bg-teal-400/10"
                            : "border-white/10 bg-black/20"
                        }`}
                      >
                        <div className="text-slate-400">{fmt(trade.ts)}</div>
                        <div
                          className={
                            trade.side === "BUY"
                              ? "text-emerald-400"
                              : "text-rose-400"
                          }
                        >
                          {trade.side}
                        </div>
                        <div className="text-slate-200">
                          {trade.quantity} BTC @ {money(trade.price)}
                        </div>
                      </div>
                    );
                  })
                )}
              </div>
            </section>
          </>
        ) : null}
      </main>
    </div>
  );
}
