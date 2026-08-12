"use client";

import { useMemo, useState } from "react";

import { GLOSSARY_GUIDE, type GlossaryKey } from "@/lib/glossary";

interface OrderManualProps {
  mode?: "paper" | "training";
}

const STEPS_PAPER = [
  "Read the candle chart first — past bars are your context before any order.",
  "In the Order desk, pick MARKET (fill now) or LIMIT (wait for your price).",
  "Enter quantity in BTC. For limits, set a price or tap Mid, then Buy or Sell.",
  "Watch Reserved / Position update. Cancel open limits anytime before they fill.",
  "Use +1000 USDT in the header if you need more paper cash.",
];

const STEPS_TRAIN = [
  "Start training so 24h lookback candles load before your start time.",
  "In the Order desk, pick MARKET (fill now) or LIMIT (wait for your price).",
  "Enter quantity in BTC. For limits, set a price or tap Mid, then Buy or Sell.",
  "Pause / resume / change speed as you practice — the future stays hidden.",
  "Stop when done; the session saves to History for review.",
];

export function OrderManual({ mode = "paper" }: OrderManualProps) {
  const steps = mode === "training" ? STEPS_TRAIN : STEPS_PAPER;
  const [active, setActive] = useState<GlossaryKey | null>(null);
  const context =
    mode === "training"
      ? "Orders unlock after lookback candles load for your chosen start."
      : "Orders unlock after 24h candle history loads on the chart.";

  const guide = useMemo(
    () =>
      GLOSSARY_GUIDE.filter((g) =>
        mode === "training" ? !g.paperOnly : !g.trainOnly,
      ),
    [mode],
  );

  const selected =
    guide.find((g) => g.id === active) ?? guide[0] ?? null;
  const showingDefault = active == null;

  return (
    <section className="mt-6 overflow-hidden rounded-xl border border-white/10 bg-white/[0.02]">
      <div className="border-b border-white/10 px-4 py-4 md:px-6">
        <h2 className="font-display text-lg tracking-tight text-slate-100 md:text-xl">
          How to place orders
        </h2>
        <p className="mt-1 text-sm text-slate-400">{context}</p>
      </div>

      <div className="grid lg:grid-cols-2">
        <div className="border-b border-white/10 px-4 py-5 md:px-6 lg:border-b-0 lg:border-r">
          <h3 className="text-[11px] uppercase tracking-[0.16em] text-slate-500">
            Steps
          </h3>
          <ol className="mt-4 space-y-4">
            {steps.map((step, i) => (
              <li key={step} className="flex gap-3 text-sm leading-relaxed">
                <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-md border border-teal-400/30 bg-teal-400/10 font-mono text-xs text-teal-300">
                  {i + 1}
                </span>
                <span className="text-slate-300">{step}</span>
              </li>
            ))}
          </ol>
          <p className="mt-6 text-xs text-slate-500">
            Virtual money only — this platform never sends real orders to
            Binance.
          </p>
        </div>

        <div className="bg-black/20 px-4 py-5 md:px-6">
          <h3 className="text-[11px] uppercase tracking-[0.16em] text-slate-500">
            Terms explained
          </h3>
          <p className="mt-1 text-xs text-slate-500">
            Every trading term from the terminal — select one to read it here.
          </p>
          <div className="mt-4 flex max-h-40 flex-wrap gap-2 overflow-y-auto pr-1">
            {guide.map((item) => {
              const isOn = active === item.id || (showingDefault && item === selected);
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setActive(item.id)}
                  className={`rounded-md border px-2.5 py-1.5 text-xs font-medium transition ${
                    isOn
                      ? "border-teal-400/50 bg-teal-400/15 text-teal-200"
                      : "border-white/15 bg-white/[0.03] text-slate-300 hover:border-white/25 hover:bg-white/[0.06]"
                  }`}
                >
                  {item.term}
                </button>
              );
            })}
          </div>

          <div className="mt-4 min-h-[10rem] rounded-lg border border-white/10 bg-[#0b1220]/80 px-4 py-4">
            {selected ? (
              <>
                <h4 className="font-display text-base text-slate-100">
                  {selected.term}
                </h4>
                <p className="mt-2 text-sm leading-relaxed text-slate-300">
                  {selected.body}
                </p>
              </>
            ) : null}
          </div>
        </div>
      </div>
    </section>
  );
}
