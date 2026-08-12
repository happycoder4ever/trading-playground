import type {
  AccountState,
  HistoryRange,
  Order,
  OrderType,
  ReplayWsMessage,
  Side,
  WsMessage,
} from "@/types/trading";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE?.replace(/\/$/, "") ?? "http://127.0.0.1:8080";
const WS_BASE =
  process.env.NEXT_PUBLIC_WS_BASE?.replace(/\/$/, "") ?? "ws://127.0.0.1:8080";

async function parseOrderResponse(res: Response): Promise<Order> {
  const data = (await res.json()) as Order & { detail?: Order | string };
  if (!res.ok) {
    if (data.detail && typeof data.detail === "object") {
      return data.detail;
    }
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : `Request failed (${res.status})`,
    );
  }
  return data;
}

async function parseJson<T>(res: Response, label: string): Promise<T> {
  const data = (await res.json()) as T & { detail?: string };
  if (!res.ok) {
    throw new Error(
      typeof data.detail === "string" ? data.detail : `${label} failed (${res.status})`,
    );
  }
  return data;
}

export async function fetchAccount(): Promise<AccountState> {
  const res = await fetch(`${API_BASE}/api/account`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Account request failed (${res.status})`);
  }
  return res.json() as Promise<AccountState>;
}

export async function topUpAccount(amount: string): Promise<AccountState> {
  const res = await fetch(`${API_BASE}/api/account/topup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ amount }),
  });
  return parseJson<AccountState>(res, "Top-up");
}

export async function fetchOrders(): Promise<{
  orders: Order[];
  open_orders: Order[];
}> {
  const res = await fetch(`${API_BASE}/api/orders`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Orders request failed (${res.status})`);
  }
  return res.json() as Promise<{ orders: Order[]; open_orders: Order[] }>;
}

export async function submitOrder(input: {
  side: Side;
  type: OrderType;
  quantity: string;
  limit_price?: string;
}): Promise<Order> {
  const res = await fetch(`${API_BASE}/api/orders`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  return parseOrderResponse(res);
}

export async function cancelOrder(orderId: string): Promise<Order> {
  const res = await fetch(`${API_BASE}/api/orders/${orderId}`, {
    method: "DELETE",
  });
  return parseOrderResponse(res);
}

export async function fetchHistoryRange(
  symbol = "BTCUSDT",
  interval = "1m",
): Promise<HistoryRange> {
  const res = await fetch(
    `${API_BASE}/api/history/range?symbol=${symbol}&interval=${interval}`,
    { cache: "no-store" },
  );
  return parseJson(res, "History range");
}

export interface HistoryCandle {
  ts: string;
  open: string;
  high: string;
  low: string;
  close: string;
  volume?: string;
}

export async function fetchLookbackCandles(input?: {
  as_of?: string;
  lookback_hours?: number;
  symbol?: string;
  interval?: string;
}): Promise<{ candles: HistoryCandle[]; lookback_hours: number; count: number }> {
  const params = new URLSearchParams({
    symbol: input?.symbol ?? "BTCUSDT",
    interval: input?.interval ?? "1m",
  });
  if (input?.as_of) params.set("as_of", input.as_of);
  if (input?.lookback_hours != null) {
    params.set("lookback_hours", String(input.lookback_hours));
  }
  const res = await fetch(`${API_BASE}/api/history/candles?${params}`, {
    cache: "no-store",
  });
  return parseJson(res, "Lookback candles");
}

export async function ingestHistory(input: {
  start: string;
  end?: string;
  symbol?: string;
  interval?: string;
}): Promise<{ fetched: number; stored: number; start: string; end: string }> {
  const res = await fetch(`${API_BASE}/api/history/ingest`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      symbol: input.symbol ?? "BTCUSDT",
      interval: input.interval ?? "1m",
      start: input.start,
      end: input.end,
    }),
  });
  return parseJson(res, "Ingest");
}

export async function replayStatus(): Promise<ReplayWsMessage> {
  const res = await fetch(`${API_BASE}/api/replay/status`, { cache: "no-store" });
  return parseJson(res, "Replay status");
}

export async function replayStart(input: {
  start: string;
  speed?: number;
  interval?: string;
  pace?: boolean;
  initial_balance?: string;
}): Promise<ReplayWsMessage> {
  const res = await fetch(`${API_BASE}/api/replay/start`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      symbol: "BTCUSDT",
      interval: input.interval ?? "1m",
      start: input.start,
      speed: input.speed ?? 1,
      pace: input.pace ?? true,
      initial_balance: input.initial_balance,
    }),
  });
  return parseJson(res, "Replay start");
}

export async function replayPause(): Promise<ReplayWsMessage> {
  const res = await fetch(`${API_BASE}/api/replay/pause`, { method: "POST" });
  return parseJson(res, "Replay pause");
}

export async function replayResume(): Promise<ReplayWsMessage> {
  const res = await fetch(`${API_BASE}/api/replay/resume`, { method: "POST" });
  return parseJson(res, "Replay resume");
}

export async function replayStop(): Promise<ReplayWsMessage> {
  const res = await fetch(`${API_BASE}/api/replay/stop`, { method: "POST" });
  return parseJson(res, "Replay stop");
}

export async function replaySpeed(speed: number): Promise<ReplayWsMessage> {
  const res = await fetch(`${API_BASE}/api/replay/speed`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ speed }),
  });
  return parseJson(res, "Replay speed");
}

export async function submitReplayOrder(input: {
  side: Side;
  type: OrderType;
  quantity: string;
  limit_price?: string;
}): Promise<Order> {
  const res = await fetch(`${API_BASE}/api/replay/orders`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  return parseOrderResponse(res);
}

export async function cancelReplayOrder(orderId: string): Promise<Order> {
  const res = await fetch(`${API_BASE}/api/replay/orders/${orderId}`, {
    method: "DELETE",
  });
  return parseOrderResponse(res);
}

export interface SessionSummary {
  id: string;
  market: string;
  interval: string;
  start_market_time: string;
  end_market_time: string | null;
  initial_balance: string;
  replay_speed: number;
  status: string;
  created_at: string;
  stopped_at: string | null;
  statistics: {
    starting_balance: string;
    ending_balance: string;
    total_return: string;
    realized_pnl: string;
    unrealized_pnl: string;
    trade_count: number;
    winning_trades: number;
    losing_trades: number;
    win_rate: string;
    total_fees: string;
    max_drawdown: string;
    duration_seconds: number;
  } | null;
}

export async function fetchSessions(): Promise<SessionSummary[]> {
  const res = await fetch(`${API_BASE}/api/sessions`, { cache: "no-store" });
  const data = await parseJson<{ sessions: SessionSummary[] }>(res, "Sessions");
  return data.sessions;
}

export async function fetchSession(id: string): Promise<SessionSummary & {
  trades: Array<{
    id: string;
    side: string;
    quantity: string;
    price: string;
    fee: string;
    ts: string;
  }>;
  snapshots: Array<{
    market_ts: string;
    equity: string;
    mark_price: string | null;
  }>;
}> {
  const res = await fetch(`${API_BASE}/api/sessions/${id}`, { cache: "no-store" });
  return parseJson(res, "Session");
}

function connectSocket<T>(
  path: string,
  onMessage: (msg: T) => void,
  onStatus?: (connected: boolean) => void,
): () => void {
  let closed = false;
  let socket: WebSocket | null = null;
  let retryMs = 1000;
  let timer: ReturnType<typeof setTimeout> | null = null;

  const connect = () => {
    if (closed) return;
    socket = new WebSocket(`${WS_BASE}${path}`);

    socket.onopen = () => {
      retryMs = 1000;
      onStatus?.(true);
      socket?.send("ping");
    };

    socket.onmessage = (event) => {
      try {
        const msg = JSON.parse(String(event.data)) as T;
        onMessage(msg);
      } catch {
        // ignore malformed frames
      }
    };

    socket.onclose = () => {
      onStatus?.(false);
      if (closed) return;
      timer = setTimeout(connect, retryMs);
      retryMs = Math.min(retryMs * 2, 15000);
    };

    socket.onerror = () => {
      socket?.close();
    };
  };

  connect();

  const ping = setInterval(() => {
    if (socket?.readyState === WebSocket.OPEN) {
      socket.send("ping");
    }
  }, 15000);

  return () => {
    closed = true;
    clearInterval(ping);
    if (timer) clearTimeout(timer);
    socket?.close();
  };
}

export function connectMarketSocket(
  onMessage: (msg: WsMessage) => void,
  onStatus?: (connected: boolean) => void,
): () => void {
  return connectSocket("/ws/market", onMessage, onStatus);
}

export function connectReplaySocket(
  onMessage: (msg: ReplayWsMessage) => void,
  onStatus?: (connected: boolean) => void,
): () => void {
  return connectSocket("/ws/replay", onMessage, onStatus);
}
