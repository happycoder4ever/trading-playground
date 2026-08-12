"use client";

import { useState } from "react";

import type { AccountState, Order, OrderType, Side } from "@/types/trading";

interface OrderTicketProps {
  onAccount: (account: AccountState) => void;
  onOpenOrders: (orders: Order[]) => void;
  submitFn: (input: {
    side: Side;
    type: OrderType;
    quantity: string;
    limit_price?: string;
  }) => Promise<Order>;
  disabled?: boolean;
  markPrice?: number | null;
  hint?: string;
  /** Vertical stack for chart-side panel */
  layout?: "row" | "stack";
}

export function OrderTicket({
  onAccount,
  onOpenOrders,
  submitFn,
  disabled,
  markPrice,
  hint = "Paper account · Fees + spread · Limit buys reserve cash until fill/cancel",
  layout = "stack",
}: OrderTicketProps) {
  const [quantity, setQuantity] = useState("0.001");
  const [limitPrice, setLimitPrice] = useState("");
  const [orderType, setOrderType] = useState<OrderType>("MARKET");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const submit = async (side: Side) => {
    setBusy(true);
    setMessage(null);
    try {
      if (orderType === "LIMIT" && !limitPrice.trim()) {
        setMessage("Enter a limit price");
        return;
      }
      const order = await submitFn({
        side,
        type: orderType,
        quantity,
        ...(orderType === "LIMIT" ? { limit_price: limitPrice.trim() } : {}),
      });
      if (order.account) onAccount(order.account);
      if (order.open_orders) onOpenOrders(order.open_orders);
      if (order.status === "REJECTED") {
        setMessage(order.reject_reason ?? "Order rejected");
      } else if (order.status === "NEW") {
        setMessage(
          `${side} limit resting ${order.quantity} @ ${order.limit_price ?? "—"}`,
        );
      } else {
        setMessage(
          `${side} filled ${order.quantity} @ ${order.fill_price ?? "—"}`,
        );
      }
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Order failed");
    } finally {
      setBusy(false);
    }
  };

  const useMark = () => {
    if (markPrice != null) setLimitPrice(markPrice.toFixed(2));
  };

  const stack = layout === "stack";

  return (
    <div className={`flex flex-col gap-3 ${stack ? "px-3 py-3" : "px-4 py-4"}`}>
      <div
        className={
          stack ? "flex flex-col gap-3" : "flex flex-wrap items-end gap-4"
        }
      >
        <div className="flex flex-col gap-2">
          <span className="text-[11px] uppercase tracking-[0.14em] text-slate-400">
            Order type
          </span>
          <div className="flex rounded-md border border-white/15 p-0.5">
            {(["MARKET", "LIMIT"] as const).map((type) => (
              <button
                key={type}
                type="button"
                disabled={disabled || busy}
                onClick={() => setOrderType(type)}
                className={`flex-1 rounded px-3 py-1.5 text-xs font-semibold tracking-wide ${
                  orderType === type
                    ? "bg-teal-400/20 text-teal-200"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                {type}
              </button>
            ))}
          </div>
        </div>

        <div className="flex flex-col gap-2">
          <label
            htmlFor="qty"
            className="text-[11px] uppercase tracking-[0.14em] text-slate-400"
          >
            Quantity (BTC)
          </label>
          <input
            id="qty"
            value={quantity}
            onChange={(e) => setQuantity(e.target.value)}
            disabled={disabled || busy}
            className={`${stack ? "w-full" : "w-36"} rounded-md border border-white/15 bg-black/30 px-3 py-2 font-mono text-sm text-slate-100 outline-none ring-teal-400/40 focus:ring-2`}
            inputMode="decimal"
          />
        </div>

        {orderType === "LIMIT" ? (
          <div className="flex flex-col gap-2">
            <label
              htmlFor="limit"
              className="text-[11px] uppercase tracking-[0.14em] text-slate-400"
            >
              Limit price
            </label>
            <div className="flex gap-2">
              <input
                id="limit"
                value={limitPrice}
                onChange={(e) => setLimitPrice(e.target.value)}
                disabled={disabled || busy}
                className={`${stack ? "min-w-0 flex-1" : "w-40"} rounded-md border border-white/15 bg-black/30 px-3 py-2 font-mono text-sm text-slate-100 outline-none ring-teal-400/40 focus:ring-2`}
                inputMode="decimal"
                placeholder="USDT"
              />
              <button
                type="button"
                onClick={useMark}
                disabled={disabled || busy || markPrice == null}
                className="shrink-0 rounded-md border border-white/15 px-3 py-2 text-xs text-slate-300 hover:bg-white/5 disabled:opacity-40"
              >
                Mid
              </button>
            </div>
          </div>
        ) : null}

        <div
          className={
            stack
              ? "grid grid-cols-2 gap-2"
              : "flex flex-wrap items-center gap-3 pb-0.5"
          }
        >
          <button
            type="button"
            disabled={disabled || busy}
            onClick={() => void submit("BUY")}
            className="rounded-md bg-emerald-500 px-4 py-2.5 text-sm font-semibold text-emerald-950 transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-50"
          >
            Buy
          </button>
          <button
            type="button"
            disabled={disabled || busy}
            onClick={() => void submit("SELL")}
            className="rounded-md bg-rose-500 px-4 py-2.5 text-sm font-semibold text-rose-950 transition hover:bg-rose-400 disabled:cursor-not-allowed disabled:opacity-50"
          >
            Sell
          </button>
        </div>
      </div>

      <p className="text-xs leading-relaxed text-slate-400">{hint}</p>
      {message ? (
        <p className="font-mono text-xs text-slate-300">{message}</p>
      ) : null}
    </div>
  );
}
