"""
High-level order placement logic.

This layer sits between the raw REST client and the CLI:
  - builds correct Binance parameters for each order type
  - logs a clean request summary before placing
  - parses and returns a structured OrderResult
"""

import logging
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, Optional

from bot.client import BinanceFuturesClient

logger = logging.getLogger("trading_bot.orders")


@dataclass
class OrderResult:
    """Structured representation of a Binance order response."""

    success: bool
    order_id: Optional[int] = None
    client_order_id: Optional[str] = None
    symbol: Optional[str] = None
    side: Optional[str] = None
    order_type: Optional[str] = None
    status: Optional[str] = None
    price: Optional[str] = None
    avg_price: Optional[str] = None
    orig_qty: Optional[str] = None
    executed_qty: Optional[str] = None
    time_in_force: Optional[str] = None
    raw_response: Dict[str, Any] = field(default_factory=dict)
    error_code: Optional[int] = None
    error_message: Optional[str] = None

    def display(self) -> str:
        """Return a formatted multi-line summary suitable for CLI output."""
        if self.success:
            lines = [
                "┌─────────────────────────────────────────┐",
                "│           ORDER PLACED SUCCESSFULLY      │",
                "├─────────────────────────────────────────┤",
                f"│  Order ID       : {self.order_id:<22}│",
                f"│  Symbol         : {self.symbol:<22}│",
                f"│  Side           : {self.side:<22}│",
                f"│  Type           : {self.order_type:<22}│",
                f"│  Status         : {self.status:<22}│",
                f"│  Orig Qty       : {self.orig_qty:<22}│",
                f"│  Executed Qty   : {self.executed_qty:<22}│",
                f"│  Avg Price      : {self.avg_price or 'N/A':<22}│",
                f"│  Limit Price    : {self.price or 'N/A':<22}│",
                f"│  Time In Force  : {self.time_in_force or 'N/A':<22}│",
                "└─────────────────────────────────────────┘",
            ]
        else:
            lines = [
                "┌─────────────────────────────────────────┐",
                "│              ORDER FAILED                │",
                "├─────────────────────────────────────────┤",
                f"│  Error Code  : {self.error_code!s:<25}│",
                f"│  Message     : {str(self.error_message or '')[:25]:<25}│",
                "└─────────────────────────────────────────┘",
            ]
        return "\n".join(lines)


def _parse_response(raw: Dict[str, Any]) -> OrderResult:
    """Map a raw Binance order response to OrderResult."""
    return OrderResult(
        success=True,
        order_id=raw.get("orderId"),
        client_order_id=raw.get("clientOrderId"),
        symbol=raw.get("symbol"),
        side=raw.get("side"),
        order_type=raw.get("type"),
        status=raw.get("status"),
        price=raw.get("price"),
        avg_price=raw.get("avgPrice"),
        orig_qty=raw.get("origQty"),
        executed_qty=raw.get("executedQty"),
        time_in_force=raw.get("timeInForce"),
        raw_response=raw,
    )


def place_market_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: Decimal,
) -> OrderResult:
    """
    Place a MARKET order.

    Args:
        client:   Authenticated BinanceFuturesClient.
        symbol:   Trading pair, e.g. 'BTCUSDT'.
        side:     'BUY' or 'SELL'.
        quantity: Order quantity.

    Returns:
        OrderResult (success or failure).
    """
    params = {
        "symbol": symbol,
        "side": side,
        "type": "MARKET",
        "quantity": str(quantity),
    }

    logger.info(
        "Placing MARKET order | symbol=%s side=%s qty=%s",
        symbol, side, quantity,
    )

    try:
        raw = client.new_order(**params)
        result = _parse_response(raw)
        logger.info(
            "MARKET order SUCCESS | orderId=%s status=%s executedQty=%s",
            result.order_id, result.status, result.executed_qty,
        )
        return result
    except Exception as exc:
        logger.error("MARKET order FAILED | %s", exc)
        code = getattr(exc, "code", -1)
        msg = getattr(exc, "message", str(exc))
        return OrderResult(success=False, error_code=code, error_message=msg)


def place_limit_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: Decimal,
    price: Decimal,
    time_in_force: str = "GTC",
) -> OrderResult:
    """
    Place a LIMIT order.

    Args:
        client:         Authenticated BinanceFuturesClient.
        symbol:         Trading pair.
        side:           'BUY' or 'SELL'.
        quantity:       Order quantity.
        price:          Limit price.
        time_in_force:  GTC (default) | IOC | FOK.

    Returns:
        OrderResult (success or failure).
    """
    params = {
        "symbol": symbol,
        "side": side,
        "type": "LIMIT",
        "quantity": str(quantity),
        "price": str(price),
        "timeInForce": time_in_force,
    }

    logger.info(
        "Placing LIMIT order | symbol=%s side=%s qty=%s price=%s tif=%s",
        symbol, side, quantity, price, time_in_force,
    )

    try:
        raw = client.new_order(**params)
        result = _parse_response(raw)
        logger.info(
            "LIMIT order SUCCESS | orderId=%s status=%s",
            result.order_id, result.status,
        )
        return result
    except Exception as exc:
        logger.error("LIMIT order FAILED | %s", exc)
        code = getattr(exc, "code", -1)
        msg = getattr(exc, "message", str(exc))
        return OrderResult(success=False, error_code=code, error_message=msg)


def place_stop_market_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: Decimal,
    stop_price: Decimal,
) -> OrderResult:
    """
    Bonus: Place a STOP_MARKET order (triggers a market order at stopPrice).

    Args:
        client:      Authenticated BinanceFuturesClient.
        symbol:      Trading pair.
        side:        'BUY' or 'SELL'.
        quantity:    Order quantity.
        stop_price:  Trigger price.

    Returns:
        OrderResult (success or failure).
    """
    params = {
        "symbol": symbol,
        "side": side,
        "type": "STOP_MARKET",
        "quantity": str(quantity),
        "stopPrice": str(stop_price),
    }

    logger.info(
        "Placing STOP_MARKET order | symbol=%s side=%s qty=%s stopPrice=%s",
        symbol, side, quantity, stop_price,
    )

    try:
        raw = client.new_order(**params)
        result = _parse_response(raw)
        logger.info(
            "STOP_MARKET order SUCCESS | orderId=%s status=%s",
            result.order_id, result.status,
        )
        return result
    except Exception as exc:
        logger.error("STOP_MARKET order FAILED | %s", exc)
        code = getattr(exc, "code", -1)
        msg = getattr(exc, "message", str(exc))
        return OrderResult(success=False, error_code=code, error_message=msg)
