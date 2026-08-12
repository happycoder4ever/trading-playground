# Trading Playground

Paper-trading flight simulator using real Binance market data. Virtual money only — the platform never sends real orders to Binance.

## Core UX rule

No trading decisions without past history. Both **Trade** and **Train** seed a **24h OHLC candle lookback** before orders unlock. Training never starts from a blank chart.

## Phase 1 (this repo)

- Live BTC/USDT candlestick chart with 24h lookback seed
- Shared Trading Engine (market + limit orders, fees, bid/ask fills, P&L)
- Cancel open limit orders
- Virtual paper account (default $10,000 USDT)
- Next.js trade terminal + FastAPI WebSocket stream

## Phase 2

- Limit buy/sell with resting order book (in-memory)
- Cash reservation for buy limits; position reservation for sell limits
- Matching on live ticks when price crosses the limit
- Open-orders panel with cancel

## Phase 3

- Binance historical kline ingest → in-memory candle store
- `HistoricalReplayProvider` + `ReplayClock` (start/pause/resume/stop/speed)
- Hard information boundary (no future candles exposed)
- Replay session uses the **same TradingEngine** as live mode
- APIs: `/api/history/*`, `/api/replay/*`, `WS /ws/replay`
- `/train` preview page to ingest + control replay

## Phase 4

- Full Training Mode terminal (chart, account, market/limit/cancel)
- Choose historical start, balance, and replay speed
- Start / pause / resume / stop with live-feeling paced replay
- Auto-ingest when candle store is empty
- Session-end summary stub

## Phase 5

- Persist training sessions to SQLite (`backend/data/trading_playground.db` by default)
- Store trades, account snapshots, order events, and session statistics on Stop
- APIs: `GET /api/sessions`, `GET /api/sessions/{id}`
- `/history` lists saved sessions with return / trades / max drawdown

## Phase 6

- Training History summary cards (market, time range, return, trades, max DD)
- Light sort (date / return / trades) and P&L filter (all / profit / loss)
- Review navigation to session summary + trade timeline

## Phase 7

- Review chart: BTC price + equity overlay on a shared timeline
- Buy/sell markers on the price series
- Session replay (progressive reveal) with speed controls
- Trade timeline synced to the playhead

## Quick start

### 1. Backend

```bash
cd backend
python -m venv .venv
# Windows Git Bash:
source .venv/Scripts/activate
pip install -r requirements.txt
cp ../.env.example ../.env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8080
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) (redirects to `/trade`).

### Optional infra (later phases)

```bash
docker compose -f docker/docker-compose.yml up -d
```

Starts TimescaleDB, Redis, and MinIO. Not required for Phase 1.

## Architecture

Trading Mode and Training Mode share one `TradingEngine`. Only the `MarketDataProvider` changes (`LiveBinanceProvider` vs future `HistoricalReplayProvider`).

Domain code lives in `backend/engine/` and must stay free of FastAPI imports.

## Tests

```bash
cd backend
pytest -q
```

## Safety

- Public Binance market data only
- No exchange API keys required for Phase 1
- All balances and fills are virtual / paper
