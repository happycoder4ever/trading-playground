export type GlossaryKey =
  | "cash"
  | "reserved"
  | "position"
  | "avg_entry"
  | "unrealized_pnl"
  | "realized_pnl"
  | "equity"
  | "market_order"
  | "limit_order"
  | "quantity"
  | "limit_price"
  | "mid"
  | "bid"
  | "ask"
  | "buy"
  | "sell"
  | "open_orders"
  | "cancel"
  | "order_desk"
  | "paper"
  | "topup"
  | "lookback"
  | "replay_speed"
  | "sim_time"
  | "fees"
  | "spread"
  | "candles"
  | "win_rate"
  | "max_drawdown"
  | "total_return";

export interface GlossaryEntry {
  id: GlossaryKey;
  term: string;
  body: string;
  /** Hide on paper Trade how-to */
  trainOnly?: boolean;
  /** Hide on Train how-to */
  paperOnly?: boolean;
}

/** Full term list for the How-to “Terms explained” panel (moved from hover tooltips). */
export const GLOSSARY_GUIDE: GlossaryEntry[] = [
  {
    id: "candles",
    term: "Candles",
    body: "Each bar is one time slice (here, 1 minute). The body spans open→close; the wicks show high and low. Green usually means close ≥ open; red means close < open. Read recent candles before you trade — the chart is context, not decoration.",
  },
  {
    id: "lookback",
    term: "Lookback",
    body: "Past candles shown before live “now” or before your training start (default 24 hours). Orders stay locked until this loads so you never decide from a blank chart. In training, replay still only advances from your start — no future leakage.",
  },
  {
    id: "order_desk",
    term: "Order desk",
    body: "The side panel next to the chart where you choose order type, size, and Buy/Sell while watching price. Account balances and open orders live there too.",
  },
  {
    id: "bid",
    term: "Bid",
    body: "The highest price buyers are willing to pay right now. Market sell orders tend to fill near the bid — you are hitting existing demand.",
  },
  {
    id: "ask",
    term: "Ask",
    body: "The lowest price sellers are offering right now. Market buy orders tend to fill near the ask — you are lifting existing supply.",
  },
  {
    id: "mid",
    term: "Mid",
    body: "Halfway between bid and ask. Used as the mark price for equity and unrealized P&L. The Mid button copies this into a limit price field as a starting point.",
  },
  {
    id: "spread",
    term: "Spread",
    body: "The gap between bid and ask. Wider spreads mean a costlier round-trip for market orders, because buys pay the ask and sells receive the bid.",
  },
  {
    id: "market_order",
    term: "Market order",
    body: "Fills immediately at the current market. You get speed, not an exact price guarantee: the engine applies a small simulated slip plus a fee on notional. Use when getting filled matters more than a precise level.",
  },
  {
    id: "limit_order",
    term: "Limit order",
    body: "Rests until price reaches your level. A buy limit is the most you will pay; a sell limit is the least you will accept. Until fill or cancel, buy limits lock cash (Reserved) and sell limits lock BTC so the same funds cannot be spent twice.",
  },
  {
    id: "quantity",
    term: "Quantity",
    body: "How much BTC the order trades. Start small while learning — size drives both risk and fee (fee scales with notional).",
  },
  {
    id: "limit_price",
    term: "Limit price",
    body: "Your trigger price in USDT. For buys it is the maximum you will pay; for sells it is the minimum you will accept. If the market never reaches it, the order stays open until you cancel.",
  },
  {
    id: "buy",
    term: "Buy",
    body: "Spend USDT to open or add to a long BTC position. Market buys fill near the ask; limit buys wait for your price and reserve cash while resting.",
  },
  {
    id: "sell",
    term: "Sell",
    body: "Reduce or close your BTC position; proceeds return as USDT (minus fees). You can only sell what you hold, minus any BTC already reserved on open sell limits.",
  },
  {
    id: "cash",
    term: "Cash",
    body: "Free USDT available for new buys. It excludes amounts locked under open buy limit orders (those appear under Reserved).",
  },
  {
    id: "reserved",
    term: "Reserved",
    body: "USDT locked for open buy limits (notional + estimated fee) until the order fills or you cancel. Canceling releases it back to Cash.",
  },
  {
    id: "position",
    term: "Position",
    body: "How much BTC you currently hold in this account. Sell limits may reserve part of that quantity so it cannot be sold twice.",
  },
  {
    id: "avg_entry",
    term: "Avg entry",
    body: "Your average purchase price (cost basis) for the current BTC position. Used to compute realized P&L when you sell.",
  },
  {
    id: "unrealized_pnl",
    term: "Unrealized P&L",
    body: "Paper profit or loss on the open position at the current mark (mid). It moves with price and only becomes realized when you sell.",
  },
  {
    id: "realized_pnl",
    term: "Realized P&L",
    body: "Profit or loss already locked in from completed sells, based on avg entry versus sell price (before thinking about fees separately).",
  },
  {
    id: "equity",
    term: "Equity",
    body: "Total account value: free cash + reserved cash + position × mark price. This is the best single number for “how am I doing?” while a position is open.",
  },
  {
    id: "open_orders",
    term: "Open orders",
    body: "Resting limit orders waiting to fill. They appear under the order desk. Cancel anytime to unlock reserved cash or BTC.",
  },
  {
    id: "cancel",
    term: "Cancel",
    body: "Removes a resting limit order and releases any reserved cash (buy) or reserved BTC (sell) back to free balances.",
  },
  {
    id: "fees",
    term: "Fees",
    body: "A small cost taken on each fill, in basis points of the trade’s notional. Fees reduce cash on buys and proceeds on sells, and accumulate in total fees.",
  },
  {
    id: "paper",
    term: "Paper",
    body: "Virtual money only — the platform never sends real orders to Binance. Use it to practice decisions with real market data and zero capital risk.",
    paperOnly: true,
  },
  {
    id: "topup",
    term: "Top-up",
    body: "The +1000 USDT header button adds cash without resetting positions or P&L. The paper wallet is saved so balances survive page reloads and API restarts.",
    paperOnly: true,
  },
  {
    id: "replay_speed",
    term: "Replay speed",
    body: "How fast historical candles advance during training. 1x paces about one candle per second of wall time; higher multipliers compress history so you can practice more bars quickly.",
    trainOnly: true,
  },
  {
    id: "sim_time",
    term: "Sim time",
    body: "The current market timestamp inside the historical replay — where you are in the past tape, not wall-clock now.",
    trainOnly: true,
  },
  {
    id: "total_return",
    term: "Total return",
    body: "Percent change from starting balance to ending equity for a finished training session. Shown on History cards after you stop.",
    trainOnly: true,
  },
  {
    id: "max_drawdown",
    term: "Max drawdown",
    body: "Largest peak-to-trough drop in equity during the session. A measure of how deep the pain got before recovery (or the end).",
    trainOnly: true,
  },
  {
    id: "win_rate",
    term: "Win rate",
    body: "Share of closed trades that were profitable in a finished session. Useful with trade count — a high win rate on few trades can still mislead.",
    trainOnly: true,
  },
];
