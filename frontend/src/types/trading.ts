export type Side = "BUY" | "SELL";
export type OrderType = "MARKET" | "LIMIT";
export type OrderStatus = "NEW" | "FILLED" | "CANCELLED" | "REJECTED";

export interface Position {
  symbol: string;
  quantity: string;
  avg_entry: string | null;
}

export interface AccountState {
  cash: string;
  reserved_cash?: string;
  equity: string;
  realized_pnl: string;
  unrealized_pnl: string;
  total_fees: string;
  mark_price: string | null;
  initial_balance: string;
  position: Position;
  paper: boolean;
  label: string;
}

export interface MarketTick {
  symbol: string;
  ts: string;
  mid: string;
  bid: string | null;
  ask: string | null;
  volume: string | null;
  open?: string | null;
  high?: string | null;
  low?: string | null;
  close?: string | null;
}

export interface Order {
  id: string;
  symbol: string;
  side: Side;
  type: OrderType;
  quantity: string;
  limit_price: string | null;
  status: OrderStatus;
  created_at: string;
  filled_at: string | null;
  fill_price: string | null;
  fee: string;
  reject_reason: string | null;
  account?: AccountState;
  open_orders?: Order[];
}

export interface WsMessage {
  type: "snapshot" | "update";
  tick: MarketTick | null;
  account: AccountState;
  open_orders?: Order[];
}

export interface ReplayStatusPayload {
  state: string;
  speed: number;
  symbol: string;
  interval: string;
  start: string;
  current_time: string | null;
  remaining_candles: number;
  finished: boolean;
}

export interface ReplayWsMessage {
  type: "snapshot" | "update";
  active: boolean;
  status: ReplayStatusPayload | null;
  tick: MarketTick | null;
  account: AccountState | null;
  open_orders?: Order[];
  lookback_candles?: Array<{
    ts: string;
    open: string;
    high: string;
    low: string;
    close: string;
    volume?: string;
  }>;
  saved?: {
    session_id?: string;
    statistics?: { total_return?: string };
  };
}

export interface HistoryRange {
  symbol: string;
  interval: string;
  count: number;
  start: string | null;
  end: string | null;
}
