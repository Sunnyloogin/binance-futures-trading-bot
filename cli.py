#!/usr/bin/env python3
"""
Trading Bot CLI — Binance Futures Testnet (USDT-M)

Usage examples:
    # Market BUY
    python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

    # Limit SELL
    python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 70000

    # Stop-Market BUY (bonus order type)
    python cli.py place --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.001 --price 68000

    # Fetch current price
    python cli.py price --symbol BTCUSDT

    # Cancel an open order
    python cli.py cancel --symbol BTCUSDT --order-id 123456789

    # Check account balance
    python cli.py account

Environment variables (or .env file):
    BINANCE_API_KEY     — your Binance Futures Testnet API key
    BINANCE_API_SECRET  — your Binance Futures Testnet API secret
"""

import os
import sys

import click
from dotenv import load_dotenv

# Load .env before anything else
load_dotenv()

from bot.logging_config import setup_logging
from bot.client import BinanceFuturesClient, BinanceClientError
from bot.orders import place_market_order, place_limit_order, place_stop_market_order
from bot.validators import validate_all, validate_symbol

# ── Initialise logger ────────────────────────────────────────────────────────
logger = setup_logging()


# ── Helper: build authenticated client ──────────────────────────────────────

def _get_client() -> BinanceFuturesClient:
    """Build and return an authenticated BinanceFuturesClient from env vars."""
    api_key = os.getenv("BINANCE_API_KEY", "").strip()
    api_secret = os.getenv("BINANCE_API_SECRET", "").strip()

    if not api_key or not api_secret:
        click.secho(
            "\n[ERROR] BINANCE_API_KEY and BINANCE_API_SECRET must be set.\n"
            "        Add them to a .env file or export as environment variables.\n",
            fg="red",
            err=True,
        )
        sys.exit(1)

    client = BinanceFuturesClient(api_key=api_key, api_secret=api_secret)
    client.sync_time()
    return client


def _print_divider(label: str = "", color: str = "blue") -> None:
    """Print a consistent section divider."""
    width = 45
    if label:
        line = f"── {label} " + "─" * (width - len(label) - 4)
    else:
        line = "─" * width
    click.echo(click.style(line, fg=color))


# ── Banner ───────────────────────────────────────────────────────────────────

BANNER = r"""
 ____  _                              ____        _
| __ )(_)_ __   __ _ _ __   ___ ___ | __ )  ___ | |_
|  _ \| | '_ \ / _` | '_ \ / __/ _ \|  _ \ / _ \| __|
| |_) | | | | | (_| | | | | (_|  __/| |_) | (_) | |_
|____/|_|_| |_|\__,_|_| |_|\___\___||____/ \___/ \__|

         Binance Futures Testnet  |  USDT-M
"""


# ── CLI group ────────────────────────────────────────────────────────────────

@click.group()
def cli():
    """Binance Futures Testnet trading bot — place, cancel, and monitor orders."""
    click.echo(click.style(BANNER, fg="cyan"))


# ── place command ─────────────────────────────────────────────────────────────

@cli.command()
@click.option("--symbol",   required=True,  help="Trading pair, e.g. BTCUSDT")
@click.option("--side",     required=True,
              type=click.Choice(["BUY", "SELL"], case_sensitive=False),
              help="Order side: BUY or SELL")
@click.option("--type",     "order_type",
              required=True,
              type=click.Choice(["MARKET", "LIMIT", "STOP_MARKET"], case_sensitive=False),
              help="Order type: MARKET | LIMIT | STOP_MARKET")
@click.option("--quantity", required=True,  help="Order quantity (e.g. 0.001)")
@click.option("--price",    default=None,
              help="Limit / stop price — required for LIMIT and STOP_MARKET orders")
@click.option("--tif",      default="GTC",
              type=click.Choice(["GTC", "IOC", "FOK"], case_sensitive=False),
              help="Time-in-force for LIMIT orders (default: GTC)")
def place(symbol, side, order_type, quantity, price, tif):
    """Place a new MARKET, LIMIT, or STOP_MARKET order."""

    # ── Validate inputs ──────────────────────────────────────────────────────
    try:
        params = validate_all(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
        )
    except ValueError as exc:
        click.secho(f"\n  ✗ Validation Error: {exc}\n", fg="yellow", bold=True, err=True)
        logger.warning("Validation failed: %s", exc)
        sys.exit(1)

    # ── Print request summary ────────────────────────────────────────────────
    click.echo()
    _print_divider("Order Request Summary")
    click.echo(f"  Symbol     : {click.style(params['symbol'], fg='white', bold=True)}")
    click.echo(f"  Side       : {click.style(params['side'], fg='green' if params['side'] == 'BUY' else 'red', bold=True)}")
    click.echo(f"  Type       : {params['order_type']}")
    click.echo(f"  Quantity   : {params['quantity']}")
    if params["price"] is not None:
        click.echo(f"  Price      : {params['price']}")
    if params["order_type"] == "LIMIT":
        click.echo(f"  Time-in-F  : {tif.upper()}")
    _print_divider()
    click.echo()

    logger.info(
        "Order request | symbol=%s side=%s type=%s qty=%s price=%s",
        params["symbol"], params["side"], params["order_type"],
        params["quantity"], params["price"],
    )

    # ── Confirmation prompt ──────────────────────────────────────────────────
    confirm = click.confirm(
        click.style("  Confirm order placement?", fg="yellow"),
        default=True,
    )
    if not confirm:
        click.secho("\n  Order cancelled by user.\n", fg="yellow")
        logger.info("Order cancelled by user before placement.")
        sys.exit(0)

    # ── Build client ─────────────────────────────────────────────────────────
    try:
        client = _get_client()
    except Exception as exc:
        click.secho(f"\n  ✗ Connection Error: {exc}\n", fg="red", bold=True, err=True)
        sys.exit(1)

    # ── Dispatch order ───────────────────────────────────────────────────────
    otype = params["order_type"]

    if otype == "MARKET":
        result = place_market_order(
            client=client,
            symbol=params["symbol"],
            side=params["side"],
            quantity=params["quantity"],
        )
    elif otype == "LIMIT":
        result = place_limit_order(
            client=client,
            symbol=params["symbol"],
            side=params["side"],
            quantity=params["quantity"],
            price=params["price"],
            time_in_force=tif.upper(),
        )
    elif otype == "STOP_MARKET":
        result = place_stop_market_order(
            client=client,
            symbol=params["symbol"],
            side=params["side"],
            quantity=params["quantity"],
            stop_price=params["price"],
        )

    # ── Print result ─────────────────────────────────────────────────────────
    color = "green" if result.success else "red"
    click.secho("\n" + result.display(), fg=color)

    if result.success:
        click.secho("\n  ✓ Order submitted successfully.\n", fg="green", bold=True)
        logger.info("Order complete | orderId=%s status=%s", result.order_id, result.status)
    else:
        click.secho("\n  ✗ Order failed. See details above.\n", fg="red", bold=True)
        logger.error("Order failed | code=%s msg=%s", result.error_code, result.error_message)
        sys.exit(1)


# ── price command ─────────────────────────────────────────────────────────────

@cli.command()
@click.option("--symbol", required=True, help="Trading pair, e.g. BTCUSDT")
def price(symbol):
    """Fetch the latest market price for a symbol."""

    # Validate symbol
    try:
        symbol = validate_symbol(symbol)
    except ValueError as exc:
        click.secho(f"\n  ✗ Validation Error: {exc}\n", fg="yellow", bold=True, err=True)
        sys.exit(1)

    logger.info("Fetching price | symbol=%s", symbol)

    try:
        client = _get_client()
        data = client._request(
            "GET",
            "/fapi/v1/ticker/price",
            params={"symbol": symbol},
            signed=False,
        )
    except BinanceClientError as exc:
        click.secho(f"\n  ✗ API Error {exc.code}: {exc.message}\n", fg="red", bold=True, err=True)
        logger.error("Price fetch failed | code=%s msg=%s", exc.code, exc.message)
        sys.exit(1)
    except Exception as exc:
        click.secho(f"\n  ✗ Error: {exc}\n", fg="red", bold=True, err=True)
        logger.error("Price fetch error: %s", exc)
        sys.exit(1)

    current_price = data.get("price", "N/A")

    click.echo()
    _print_divider("Live Market Price")
    click.echo(
        f"  Symbol  : {click.style(symbol, fg='white', bold=True)}"
    )
    click.echo(
        f"  Price   : {click.style(current_price + ' USDT', fg='cyan', bold=True)}"
    )
    _print_divider()
    click.echo()

    logger.info("Price fetched | symbol=%s price=%s", symbol, current_price)
    click.secho(f"  ✓ Price fetched successfully.\n", fg="green", bold=True)


# ── cancel command ────────────────────────────────────────────────────────────

@cli.command()
@click.option("--symbol",   required=True, help="Trading pair, e.g. BTCUSDT")
@click.option("--order-id", required=True, type=int,
              help="The orderId of the open order to cancel")
def cancel(symbol, order_id):
    """Cancel an open order by order ID."""

    # Validate symbol
    try:
        symbol = validate_symbol(symbol)
    except ValueError as exc:
        click.secho(f"\n  ✗ Validation Error: {exc}\n", fg="yellow", bold=True, err=True)
        sys.exit(1)

    # Validate order_id
    if order_id <= 0:
        click.secho("\n  ✗ Validation Error: Order ID must be a positive integer.\n",
                    fg="yellow", bold=True, err=True)
        sys.exit(1)

    # ── Print cancel summary ─────────────────────────────────────────────────
    click.echo()
    _print_divider("Cancel Order Request")
    click.echo(f"  Symbol    : {click.style(symbol, fg='white', bold=True)}")
    click.echo(f"  Order ID  : {click.style(str(order_id), fg='white', bold=True)}")
    _print_divider()
    click.echo()

    # ── Confirmation prompt ──────────────────────────────────────────────────
    confirm = click.confirm(
        click.style("  ⚠  Are you sure you want to cancel this order?", fg="yellow"),
        default=False,  # Safer default: No
    )
    if not confirm:
        click.secho("\n  Cancellation aborted by user.\n", fg="yellow")
        logger.info("Cancel aborted by user | symbol=%s orderId=%s", symbol, order_id)
        sys.exit(0)

    logger.info("Cancelling order | symbol=%s orderId=%s", symbol, order_id)

    # ── Call API ─────────────────────────────────────────────────────────────
    try:
        client = _get_client()
        data = client.cancel_order(symbol=symbol, order_id=order_id)
    except BinanceClientError as exc:
        click.secho(f"\n  ✗ API Error {exc.code}: {exc.message}\n", fg="red", bold=True, err=True)
        logger.error("Cancel failed | code=%s msg=%s", exc.code, exc.message)
        sys.exit(1)
    except Exception as exc:
        click.secho(f"\n  ✗ Error: {exc}\n", fg="red", bold=True, err=True)
        logger.error("Cancel error: %s", exc)
        sys.exit(1)

    # ── Print result ─────────────────────────────────────────────────────────
    click.echo()
    _print_divider("Cancellation Result", color="green")
    click.echo(f"  Order ID  : {data.get('orderId', 'N/A')}")
    click.echo(f"  Symbol    : {data.get('symbol', 'N/A')}")
    click.echo(f"  Status    : {click.style(data.get('status', 'N/A'), fg='cyan', bold=True)}")
    click.echo(f"  Orig Qty  : {data.get('origQty', 'N/A')}")
    click.echo(f"  Side      : {data.get('side', 'N/A')}")
    click.echo(f"  Type      : {data.get('type', 'N/A')}")
    _print_divider(color="green")
    click.echo()

    logger.info(
        "Order cancelled | orderId=%s symbol=%s status=%s",
        data.get("orderId"), symbol, data.get("status"),
    )
    click.secho("  ✓ Order cancelled successfully.\n", fg="green", bold=True)


# ── account command ───────────────────────────────────────────────────────────

@cli.command()
def account():
    """Display futures account balances and unrealised PnL."""
    try:
        client = _get_client()
        data = client.get_account()
    except BinanceClientError as exc:
        click.secho(f"\n  ✗ API Error {exc.code}: {exc.message}\n", fg="red", bold=True, err=True)
        sys.exit(1)
    except Exception as exc:
        click.secho(f"\n  ✗ Error: {exc}\n", fg="red", bold=True, err=True)
        sys.exit(1)

    assets = [a for a in data.get("assets", []) if float(a.get("walletBalance", 0)) > 0]

    click.echo()
    _print_divider("Account Balances")

    if not assets:
        click.secho("  No assets with non-zero balance found.", fg="yellow")
    else:
        for asset in assets:
            pnl = float(asset.get("unrealizedProfit", 0))
            pnl_color = "green" if pnl >= 0 else "red"
            pnl_prefix = "+" if pnl >= 0 else ""
            asset_name = click.style(f"{asset['asset']:<8}", bold=True)
            wallet_bal = click.style(f"{float(asset['walletBalance']):.4f}", fg="cyan")
            pnl_str    = click.style(f"{pnl_prefix}{pnl:.4f}", fg=pnl_color)
            click.echo(f"  {asset_name}  Wallet: {wallet_bal}  Unrealised PnL: {pnl_str}")

    _print_divider()
    click.echo()
    logger.info("Account balances displayed.")


# ── entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    cli()
