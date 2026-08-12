import Link from "next/link";

import type { SessionSummary } from "@/lib/api";

function pct(value: string | null | undefined): string {
  if (value == null) return "—";
  const n = Number(value) * 100;
  if (Number.isNaN(n)) return "—";
  const sign = n > 0 ? "+" : "";
  return `${sign}${n.toFixed(2)}%`;
}

function fmtDay(iso: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function fmtClock(iso: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleTimeString(undefined, {
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatMarket(market: string): string {
  if (market === "BTCUSDT") return "BTC/USDT";
  return market;
}

interface SessionCardProps {
  session: SessionSummary;
}

export function SessionCard({ session }: SessionCardProps) {
  const stats = session.statistics;
  const ret = stats?.total_return;
  const retN = ret != null ? Number(ret) : 0;
  const dd =
    stats?.max_drawdown != null
      ? `-${(Number(stats.max_drawdown) * 100).toFixed(1)}%`
      : "—";

  return (
    <article className="rounded-xl border border-white/10 bg-white/[0.03] px-5 py-5 transition hover:border-white/20 hover:bg-white/[0.05]">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0 flex-1">
          <div className="font-display text-xl tracking-tight">
            {formatMarket(session.market)}
          </div>
          <div className="mt-1 text-sm text-slate-400">
            {fmtDay(session.start_market_time)}
          </div>
          <div className="mt-0.5 font-mono text-xs text-slate-500">
            {fmtClock(session.start_market_time)} →{" "}
            {fmtClock(session.end_market_time)}
          </div>

          <div className="mt-4 flex flex-wrap items-baseline gap-x-5 gap-y-2">
            <div
              className={`font-mono text-2xl font-semibold ${
                retN > 0
                  ? "text-emerald-400"
                  : retN < 0
                    ? "text-rose-400"
                    : "text-slate-200"
              }`}
            >
              {pct(ret)}
            </div>
            <div className="text-sm text-slate-300">
              {stats?.trade_count ?? 0} trades
            </div>
            <div className="text-sm text-slate-400">Max DD {dd}</div>
          </div>
        </div>

        <Link
          href={`/review/${session.id}`}
          className="rounded-md bg-teal-400 px-4 py-2.5 text-sm font-semibold text-teal-950 transition hover:bg-teal-300"
        >
          Review
        </Link>
      </div>
    </article>
  );
}
