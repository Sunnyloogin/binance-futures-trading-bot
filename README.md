# 🤖 Binance Futures Testnet Trading Bot

A clean, production-grade Python CLI trading bot that places, monitors, and cancels orders on **Binance USDT-M Futures Testnet** — built with a layered architecture, structured logging, robust error handling, and an interactive CLI.

---

## ✨ Features

| Feature | Details |
|---|---|
| **Order types** | MARKET, LIMIT, STOP_MARKET (bonus) |
| **Sides** | BUY & SELL |
| **Open orders listing** | View all open orders with real order IDs |
| **Cancel orders** | Cancel any open order by ID with confirmation prompt |
| **Account balances** | View wallet balance + unrealised PnL per asset |
| **Live price fetch** | Get real-time market price for any symbol |
| **Input validation** | Symbol, side, type, quantity, price — all validated before hitting the API |
| **Logging** | Dual-output: timestamped file (`logs/`) + clean console |
| **Error handling** | API errors, network failures, invalid inputs — all caught gracefully |
| **Layered architecture** | `client.py` → `orders.py` → `cli.py` (no cross-layer leakage) |
| **Time sync** | Auto server-time offset to prevent timestamp rejection errors |
| **Retry logic** | Automatic retry on 5xx / 429 responses (3 attempts, exponential backoff) |

---

## 📁 Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # Low-level signed REST client (HMAC-SHA256)
│   ├── orders.py          # Order placement logic + OrderResult dataclass
│   ├── validators.py      # Input validation (raises ValueError on bad input)
│   └── logging_config.py  # File + console logging setup
├── cli.py                 # Click CLI entry point (place, cancel, orders, account, price)
├── logs/
│   ├── market_order_sample.log   # Sample log from a real market order
│   ├── limit_order_sample.log    # Sample log from a real limit order
│   └── trading_bot_YYYYMMDD.log  # Daily rotating live log
├── .env.example           # Template for credentials
├── requirements.txt
└── README.md
```

---

## ⚙️ Setup

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/trading-bot.git
cd trading-bot
```

### 2. Create a virtual environment

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Get Testnet credentials

1. Visit [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Log in (GitHub OAuth is the easiest option)
3. Go to **API Management** → Generate a new key pair
4. Copy your **API Key** and **Secret Key**

### 5. Configure credentials

```bash
cp .env.example .env
# Open .env and fill in your API key and secret
```

```env
BINANCE_API_KEY=your_testnet_api_key_here
BINANCE_API_SECRET=your_testnet_api_secret_here
```

---

## 🚀 Commands

### Place a MARKET order

```bash
# BUY 0.001 BTC at market price
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# SELL 0.001 BTC at market price
python cli.py place --symbol BTCUSDT --side SELL --type MARKET --quantity 0.001
```

### Place a LIMIT order

```bash
# BUY 0.001 BTC at limit price 60000 USDT (Good-Till-Cancel)
python cli.py place --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.001 --price 60000

# SELL with custom Time-in-Force (IOC = Immediate-Or-Cancel)
python cli.py place --symbol ETHUSDT --side BUY --type LIMIT --quantity 0.01 --price 3200 --tif IOC
```

### Place a STOP_MARKET order (bonus order type)

```bash
# Trigger a market SELL if price drops to 60000
python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --price 60000
```

### List open orders

```bash
# All open orders
python cli.py orders

# Filtered by symbol
python cli.py orders --symbol BTCUSDT
```

### Cancel an open order

```bash
# Step 1: list orders to get a real order ID
python cli.py orders --symbol BTCUSDT

# Step 2: cancel using the real ID
python cli.py cancel --symbol BTCUSDT --order-id 13058446980
```

### Check account balances

```bash
python cli.py account
```

### Fetch live market price

```bash
python cli.py price --symbol BTCUSDT
```

### View all available commands

```bash
python cli.py --help
python cli.py place --help
```

---

## 📋 Example Output

### Placing a Market Order

```
── Order Request Summary ──────────────────────
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Quantity   : 0.001
───────────────────────────────────────────────

  Confirm order placement? [Y/n]: Y

┌─────────────────────────────────────────────┐
│          ORDER PLACED SUCCESSFULLY           │
├─────────────────────────────────────────────┤
│  Order ID       : 13058249698               │
│  Symbol         : BTCUSDT                   │
│  Side           : BUY                       │
│  Type           : MARKET                    │
│  Status         : FILLED                    │
│  Orig Qty       : 0.001                     │
│  Executed Qty   : 0.001                     │
│  Avg Price      : 84321.50                  │
└─────────────────────────────────────────────┘

  ✓ Order submitted successfully.
```

### Listing Open Orders

```
── Open Orders ────────────────────────────────
  Order ID : 13058251036
  Symbol   : BTCUSDT
  Side     : SELL
  Type     : LIMIT
  Qty      : 0.0010
  Price    : 75000.00
  Status   : NEW
───────────────────────────────────────────────

  ✓ 1 open order(s) found.
```

### Account Balances

```
── Account Balances ───────────────────────────
  BTC       Wallet: 0.0100   Unrealised PnL: +0.0000
  USDT      Wallet: 4999.83  Unrealised PnL: -0.9223
  USDC      Wallet: 5000.00  Unrealised PnL: +0.0000
───────────────────────────────────────────────
```

---

## 📝 Logging

All activity is written to `logs/trading_bot_YYYYMMDD.log` (rotates daily). Each line includes:

```
2026-04-21 21:51:40 | INFO  | trading_bot         | Order request | symbol=BTCUSDT side=BUY type=MARKET qty=0.001
2026-04-21 21:51:41 | INFO  | trading_bot.orders  | Placing MARKET order | symbol=BTCUSDT side=BUY qty=0.001
2026-04-21 21:51:41 | DEBUG | trading_bot.client  | >>> POST /fapi/v1/order | params={...}
2026-04-21 21:51:41 | DEBUG | trading_bot.client  | <<< HTTP 200 | body={...}
2026-04-21 21:51:41 | INFO  | trading_bot.orders  | MARKET order SUCCESS | orderId=13058249698 status=FILLED
```

- **Console**: INFO+ only (clean, human-readable)
- **File**: DEBUG+ (full request/response details for debugging)

Sample log files are included in `logs/` for reference.

---

## 🧪 Validation Rules

| Field | Rules |
|---|---|
| `symbol` | Letters only, min 5 chars (e.g. BTCUSDT) |
| `side` | Must be BUY or SELL |
| `type` | Must be MARKET, LIMIT, or STOP_MARKET |
| `quantity` | Positive non-zero decimal |
| `price` | Required for LIMIT/STOP_MARKET; must be positive |
| `order-id` | Must be a positive integer |

---

## 🏗️ Architecture

```
CLI Layer (cli.py)
      │  validates input, prints summaries, handles exit codes
      ▼
Orders Layer (bot/orders.py)
      │  builds correct Binance params, logs intent, returns OrderResult
      ▼
Client Layer (bot/client.py)
      │  signs requests (HMAC-SHA256), handles retries, parses errors
      ▼
Binance Futures Testnet REST API
```

Each layer has a single responsibility. The CLI never touches raw HTTP; the client never interprets business logic.

---

## 🔧 Assumptions & Notes

- All orders use the default position side (`BOTH` / one-way mode)
- Quantity precision follows testnet symbol rules — if you get `-1111`, round quantity to fewer decimals
- The `.env` file is the recommended way to pass credentials; env vars also supported
- Log files rotate daily (new file per date)
- The `orders` command lists only **open** orders; filled/cancelled orders won't appear

---

## 📦 Dependencies

| Package | Purpose |
|---|---|
| `requests` | HTTP client for Binance REST API |
| `click` | CLI framework (commands, options, colours) |
| `python-dotenv` | Load credentials from `.env` |
| `urllib3` | Retry logic via `HTTPAdapter` |

---

## 🧑‍💻 Author

Built as a Python Developer Intern assignment for Primetrade.ai — demonstrating clean architecture, robust API integration, and production-level code quality.
