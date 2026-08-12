"use client";

import { useState } from "react";

import type { AccountState, Order } from "@/types/trading";

interface OpenOrdersProps {
  orders: Order[];
  onAccount: (account: AccountState) => void;
  onOpenOrders: (orders: Order[]) => void;
  cancelFn: (orderId: string) => Promise<Order>;
}

export function OpenOrders({
  orders,
  onAccount,
  onOpenOrders,
  cancelFn,
}: OpenOrdersProps) {
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (orders.length === 0) {
    return (
      <div className="border-t border-white/10 px-4 py-3 text-xs text-slate-500">
        No open orders
      </div>
    );
  }

  const onCancel = async (id: string) => {
    setBusyId(id);
    setError(null);
    try {
      const order = await cancelFn(id);
      if (order.account) onAccount(order.account);
      if (order.open_orders) onOpenOrders(order.open_orders);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Cancel failed");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="border-t border-white/10 px-4 py-3">
      <div className="mb-2 text-[11px] uppercase tracking-[0.14em] text-slate-400">
        Open orders
      </div>
      <div className="space-y-2">
        {orders.map((order) => (
          <div
            key={order.id}
            className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-white/10 bg-black/20 px-3 py-2 font-mono text-xs"
          >
            <div className="flex flex-wrap gap-3 text-slate-200">
              <span
                className={
                  order.side === "BUY" ? "text-emerald-400" : "text-rose-400"
                }
              >
                {order.side}
              </span>
              <span>{order.type}</span>
              <span>{order.quantity} BTC</span>
              <span>@ {order.limit_price ?? "—"}</span>
            </div>
            <button
              type="button"
              disabled={busyId === order.id}
              onClick={() => void onCancel(order.id)}
              className="rounded border border-white/15 px-2 py-1 text-slate-300 hover:bg-white/5 disabled:opacity-50"
            >
              Cancel
            </button>
          </div>
        ))}
      </div>
      {error ? <p className="mt-2 text-xs text-rose-400">{error}</p> : null}
    </div>
  );
}
