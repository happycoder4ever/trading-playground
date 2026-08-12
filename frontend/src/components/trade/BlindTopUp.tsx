"use client";

import { useState } from "react";

import type { AccountState } from "@/types/trading";

const TOPUP_USDT = "1000";

interface BlindTopUpProps {
  onAccount: (account: AccountState) => void;
  topUpFn: (amount: string) => Promise<AccountState>;
  disabled?: boolean;
}

export function BlindTopUp({ onAccount, topUpFn, disabled }: BlindTopUpProps) {
  const [busy, setBusy] = useState(false);

  const onClick = async () => {
    setBusy(true);
    try {
      onAccount(await topUpFn(TOPUP_USDT));
    } catch {
      // Keep UI quiet — blind top-up, no form feedback
    } finally {
      setBusy(false);
    }
  };

  return (
    <button
      type="button"
      disabled={disabled || busy}
      onClick={() => void onClick()}
      className="rounded-md border border-teal-400/40 bg-teal-400/10 px-3 py-1.5 text-xs font-semibold text-teal-200 hover:bg-teal-400/20 disabled:opacity-50"
    >
      {busy ? "…" : "+1000 USDT"}
    </button>
  );
}
