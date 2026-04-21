"""
Low-level Binance Futures Testnet REST client.

Handles:
  - HMAC-SHA256 request signing
  - Server time synchronisation (timestamp offset)
  - Automatic retry on 5xx / rate-limit responses
  - Structured logging of every request and response
"""

import hashlib
import hmac
import logging
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger("trading_bot.client")

TESTNET_BASE_URL = "https://demo-fapi.binance.com"
DEFAULT_TIMEOUT = 10          # seconds
MAX_RETRIES = 3
BACKOFF_FACTOR = 0.5


class BinanceClientError(Exception):
    """Raised when the Binance API returns an error response."""

    def __init__(self, code: int, message: str):
        self.code = code
        self.message = message
        super().__init__(f"Binance API error {code}: {message}")


class BinanceFuturesClient:
    """
    Thread-safe, signed REST client for Binance USDT-M Futures Testnet.

    Usage:
        client = BinanceFuturesClient(api_key="...", api_secret="...")
        resp = client.new_order(symbol="BTCUSDT", side="BUY",
                                order_type="MARKET", quantity="0.001")
    """

    def __init__(self, api_key: str, api_secret: str, base_url: str = TESTNET_BASE_URL):
        self.api_key = api_key
        self.api_secret = api_secret.encode()      # bytes for HMAC
        self.base_url = base_url.rstrip("/")
        self._session = self._build_session()
        self._time_offset: int = 0                 # ms offset vs server time

    # ------------------------------------------------------------------ #
    #  Session / transport                                                 #
    # ------------------------------------------------------------------ #

    def _build_session(self) -> requests.Session:
        session = requests.Session()
        retry = Retry(
            total=MAX_RETRIES,
            backoff_factor=BACKOFF_FACTOR,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET", "POST", "DELETE"],
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.headers.update({
            "X-MBX-APIKEY": self.api_key,
            "Content-Type": "application/x-www-form-urlencoded",
        })
        return session

    # ------------------------------------------------------------------ #
    #  Time synchronisation                                                #
    # ------------------------------------------------------------------ #

    def sync_time(self) -> None:
        """Fetch server time and compute local offset to avoid timestamp errors."""
        resp = self._session.get(
            f"{self.base_url}/fapi/v1/time", timeout=DEFAULT_TIMEOUT
        )
        resp.raise_for_status()
        server_time = resp.json()["serverTime"]
        local_time = int(time.time() * 1000)
        self._time_offset = server_time - local_time
        logger.debug("Time sync complete. Offset: %d ms", self._time_offset)

    def _timestamp(self) -> int:
        return int(time.time() * 1000) + self._time_offset

    # ------------------------------------------------------------------ #
    #  Signing                                                             #
    # ------------------------------------------------------------------ #

    def _sign(self, params: Dict[str, Any]) -> str:
        query = urlencode(params)
        signature = hmac.new(
            self.api_secret,
            query.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return signature

    # ------------------------------------------------------------------ #
    #  HTTP helpers                                                        #
    # ------------------------------------------------------------------ #

    def _request(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = True,
    ) -> Dict[str, Any]:
        """
        Send a request, optionally signing it.

        Raises:
            BinanceClientError: on API-level errors (code/msg in body).
            requests.HTTPError: on non-2xx HTTP status after retries.
        """
        params = params or {}
        url = f"{self.base_url}{path}"

        if signed:
            params["timestamp"] = self._timestamp()
            params["signature"] = self._sign(params)

        logger.debug(">>> %s %s | params=%s", method.upper(), path, {
            k: v for k, v in params.items() if k != "signature"
        })

        try:
            if method.upper() == "GET":
                response = self._session.get(url, params=params, timeout=DEFAULT_TIMEOUT)
            elif method.upper() == "POST":
                response = self._session.post(url, data=params, timeout=DEFAULT_TIMEOUT)
            elif method.upper() == "DELETE":
                response = self._session.delete(url, params=params, timeout=DEFAULT_TIMEOUT)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
        except requests.exceptions.ConnectionError as exc:
            logger.error("Network error connecting to Binance: %s", exc)
            raise
        except requests.exceptions.Timeout as exc:
            logger.error("Request timed out after %ds: %s", DEFAULT_TIMEOUT, exc)
            raise

        logger.debug("<<< HTTP %d | body=%s", response.status_code, response.text[:500])

        # Parse JSON (Binance always returns JSON even for errors)
        try:
            body = response.json()
        except ValueError:
            response.raise_for_status()
            raise

        # Binance API-level error
        if isinstance(body, dict) and "code" in body and body["code"] != 200:
            code = body.get("code", -1)
            msg = body.get("msg", "Unknown error")
            logger.error("Binance API error %d: %s", code, msg)
            raise BinanceClientError(code, msg)

        response.raise_for_status()
        return body

    # ------------------------------------------------------------------ #
    #  Public endpoints                                                    #
    # ------------------------------------------------------------------ #

    def get_exchange_info(self) -> Dict[str, Any]:
        """Fetch exchange info (symbol rules, filters)."""
        return self._request("GET", "/fapi/v1/exchangeInfo", signed=False)

    def get_account(self) -> Dict[str, Any]:
        """Fetch futures account details including balances."""
        return self._request("GET", "/fapi/v2/account")

    # ------------------------------------------------------------------ #
    #  Order endpoints                                                     #
    # ------------------------------------------------------------------ #

    def new_order(self, **kwargs) -> Dict[str, Any]:
        """
        Place a new order.

        Common kwargs:
            symbol, side, type, quantity, price, timeInForce,
            stopPrice, reduceOnly, newClientOrderId
        """
        return self._request("POST", "/fapi/v1/order", params=kwargs)

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Cancel an open order by orderId."""
        return self._request(
            "DELETE", "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
        )

    def get_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Query a single order by orderId."""
        return self._request(
            "GET", "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
        )
