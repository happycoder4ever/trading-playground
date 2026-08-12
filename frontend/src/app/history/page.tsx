"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { SessionCard } from "@/components/history/SessionCard";
import { fetchSessions, type SessionSummary } from "@/lib/api";

type SortKey = "date" | "return" | "trades";
type PnLFilter = "all" | "profit" | "loss";

function retOf(session: SessionSummary): number {
  return Number(session.statistics?.total_return ?? 0);
}

export default function HistoryPage() {
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [sort, setSort] = useState<SortKey>("date");
  const [pnl, setPnl] = useState<PnLFilter>("all");

  useEffect(() => {
    setLoading(true);
    void fetchSessions()
      .then(setSessions)
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Failed to load sessions"),
      )
      .finally(() => setLoading(false));
  }, []);

  const visible = useMemo(() => {
    let rows = [...sessions];
    if (pnl === "profit") rows = rows.filter((s) => retOf(s) > 0);
    if (pnl === "loss") rows = rows.filter((s) => retOf(s) < 0);

    rows.sort((a, b) => {
      if (sort === "return") return retOf(b) - retOf(a);
      if (sort === "trades") {
        return (b.statistics?.trade_count ?? 0) - (a.statistics?.trade_count ?? 0);
      }
      return (
        new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
      );
    });
    return rows;
  }, [sessions, sort, pnl]);

  return (
    <div className="min-h-screen bg-[radial-gradient(ellipse_at_top,#1a2740_0%,#0b1220_55%,#070b14_100%)] text-slate-100">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 px-4 py-3">
        <div className="flex items-baseline gap-3">
          <Link href="/trade" className="font-display text-xl tracking-tight">
            Trading Playground
          </Link>
          <span className="rounded border border-white/15 px-2 py-0.5 text-[11px] uppercase tracking-[0.16em] text-slate-300">
            History
          </span>
        </div>
        <nav className="flex items-center gap-4 text-sm text-slate-400">
          <Link href="/trade" className="hover:text-slate-200">
            Trade
          </Link>
          <Link href="/train" className="hover:text-slate-200">
            Train
          </Link>
          <Link href="/history" className="text-teal-300">
            History
          </Link>
        </nav>
      </header>

      <main className="mx-auto max-w-3xl px-4 py-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="font-display text-3xl tracking-tight">
              Training History
            </h1>
            <p className="mt-2 text-sm text-slate-400">
              Browse past sessions and open Review for equity overlay + replay.
            </p>
          </div>
          <Link
            href="/train"
            className="rounded-md border border-white/15 px-3 py-2 text-sm text-slate-200 hover:bg-white/5"
          >
            New session
          </Link>
        </div>

        <div className="mt-6 flex flex-wrap gap-3">
          <label className="text-[11px] uppercase tracking-[0.14em] text-slate-400">
            Sort
            <select
              value={sort}
              onChange={(e) => setSort(e.target.value as SortKey)}
              className="ml-2 rounded-md border border-white/15 bg-black/30 px-2 py-1.5 text-sm normal-case tracking-normal text-slate-200"
            >
              <option value="date">Date</option>
              <option value="return">Return</option>
              <option value="trades">Trades</option>
            </select>
          </label>
          <label className="text-[11px] uppercase tracking-[0.14em] text-slate-400">
            P&amp;L
            <select
              value={pnl}
              onChange={(e) => setPnl(e.target.value as PnLFilter)}
              className="ml-2 rounded-md border border-white/15 bg-black/30 px-2 py-1.5 text-sm normal-case tracking-normal text-slate-200"
            >
              <option value="all">All</option>
              <option value="profit">Profit</option>
              <option value="loss">Loss</option>
            </select>
          </label>
          <div className="self-end font-mono text-xs text-slate-500">
            {visible.length} session{visible.length === 1 ? "" : "s"}
          </div>
        </div>

        {error ? <p className="mt-4 text-sm text-rose-400">{error}</p> : null}
        {loading ? (
          <p className="mt-6 text-sm text-slate-500">Loading sessions…</p>
        ) : null}

        <div className="mt-6 space-y-3">
          {!loading && visible.length === 0 && !error ? (
            <div className="rounded-xl border border-dashed border-white/15 px-5 py-10 text-center">
              <p className="text-sm text-slate-400">
                {sessions.length === 0
                  ? "No saved sessions yet."
                  : "No sessions match this filter."}
              </p>
              {sessions.length === 0 ? (
                <Link
                  href="/train"
                  className="mt-4 inline-block text-teal-300 hover:underline"
                >
                  Start training
                </Link>
              ) : null}
            </div>
          ) : null}

          {visible.map((session) => (
            <SessionCard key={session.id} session={session} />
          ))}
        </div>
      </main>
    </div>
  );
}
