import type { AccountState } from "@/types/trading";

function fmt(value: string | null | undefined, digits = 2): string {
  if (value == null || value === "") return "—";
  const n = Number(value);
  if (Number.isNaN(n)) return value;
  return n.toLocaleString(undefined, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

function pnlClass(value: string | null | undefined): string {
  const n = Number(value ?? 0);
  if (n > 0) return "text-emerald-400";
  if (n < 0) return "text-rose-400";
  return "text-slate-200";
}

interface AccountStripProps {
  account: AccountState | null;
  /** Compact vertical panel next to the chart */
  layout?: "strip" | "panel";
}

export function AccountStrip({
  account,
  layout = "strip",
}: AccountStripProps) {
  const items = [
    { label: "Cash", value: fmt(account?.cash), className: "text-slate-100" },
    {
      label: "Reserved",
      value: fmt(account?.reserved_cash ?? "0"),
      className: "text-slate-100",
    },
    {
      label: "Position",
      value: account
        ? `${fmt(account.position.quantity, 6)} BTC`
        : "—",
      className: "text-slate-100",
    },
    {
      label: "Avg entry",
      value: fmt(account?.position.avg_entry),
      className: "text-slate-100",
    },
    {
      label: "Unrealized P&L",
      value: fmt(account?.unrealized_pnl),
      className: pnlClass(account?.unrealized_pnl),
    },
    {
      label: "Realized P&L",
      value: fmt(account?.realized_pnl),
      className: pnlClass(account?.realized_pnl),
    },
    {
      label: "Equity",
      value: fmt(account?.equity),
      className: "text-teal-300",
    },
  ];

  if (layout === "panel") {
    return (
      <div className="grid grid-cols-2 gap-x-3 gap-y-2 border-b border-white/10 bg-black/20 px-3 py-3">
        {items.map((item) => (
          <div key={item.label} className="min-w-0">
            <div className="text-[10px] uppercase tracking-[0.14em] text-slate-500">
              {item.label}
            </div>
            <div
              className={`mt-0.5 truncate font-mono text-xs ${item.className}`}
            >
              {item.value}
            </div>
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className="grid grid-cols-2 gap-3 border-y border-white/10 bg-black/20 px-4 py-3 md:grid-cols-4 lg:grid-cols-7">
      {items.map((item) => (
        <div key={item.label} className="min-w-0">
          <div className="text-[11px] uppercase tracking-[0.14em] text-slate-400">
            {item.label}
          </div>
          <div
            className={`mt-1 truncate font-mono text-sm md:text-base ${item.className}`}
          >
            {item.value}
          </div>
        </div>
      ))}
    </div>
  );
}
