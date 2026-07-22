from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any, Literal
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from rules import OptionCandidate


PaperOrderStatus = Literal[
    "new",
    "accepted",
    "partially_filled",
    "filled",
    "done_for_day",
    "canceled",
    "expired",
    "replaced",
    "pending_cancel",
    "pending_replace",
    "rejected",
    "suspended",
    "calculated",
]

OptionPositionIntent = Literal[
    "sell_to_open", #cash secured put
    "buy_to_close", # close that short put later
]


PAPER_BASE_URL = "https://paper-api.alpaca.markets"


@dataclass(frozen=True)
class OptionOrderRequest:
    symbol: str
    qty: int
    limit_price: float
    side: Literal["sell", "buy"]
    position_intent: OptionPositionIntent
    time_in_force: Literal["day"] = "day"
    order_type: Literal["limit"] = "limit"


@dataclass(frozen=True)
class OrderSubmissionResult:
    ok: bool
    status_code: int
    order: dict[str, Any] | None = None
    error: str | None = None


def load_env_file(path: str = ".env") -> None:
    if not os.path.exists(path):
        return

    with open(path, "r", encoding="utf-8") as env_file:
        for raw_line in env_file:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key, value)


def get_headers() -> dict[str, str]:
    return {
        "accept": "application/json",
        "content-type": "application/json",
        "APCA-API-KEY-ID": os.environ["APCA_API_KEY_ID"],
        "APCA-API-SECRET-KEY": os.environ["APCA_API_SECRET_KEY"],
    }


def fetch_json(
    path: str,
    params: dict[str, Any] | None = None,
) -> dict[str, Any] | list[dict[str, Any]]:
    query = f"?{urlencode(params)}" if params else ""
    request = Request(f"{PAPER_BASE_URL}{path}{query}", headers=get_headers())
    with urlopen(request) as response:
        return json.loads(response.read().decode("utf-8"))


def post_json(path: str, payload: dict[str, Any]) -> OrderSubmissionResult:
    request = Request(
        f"{PAPER_BASE_URL}{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers=get_headers(),
        method="POST",
    )
    try:
        with urlopen(request) as response:
            return OrderSubmissionResult(
                ok=True,
                status_code=response.status,
                order=json.loads(response.read().decode("utf-8")),
            )
    except HTTPError as exc:
        body = exc.read().decode("utf-8")
        try:
            parsed = json.loads(body)
            message = parsed.get("message", body)
        except json.JSONDecodeError:
            message = body
        return OrderSubmissionResult(
            ok=False,
            status_code=exc.code,
            error=message,
        )


def build_option_limit_order_payload(order_request: OptionOrderRequest) -> dict[str, Any]:
    return {
        "symbol": order_request.symbol,
        "qty": str(order_request.qty),
        "side": order_request.side,
        "type": order_request.order_type,
        "time_in_force": order_request.time_in_force,
        "limit_price": f"{order_request.limit_price:.2f}",
        "position_intent": order_request.position_intent,
    }


def submit_option_limit_order(order_request: OptionOrderRequest) -> OrderSubmissionResult:
    payload = build_option_limit_order_payload(order_request)
    return post_json("/v2/orders", payload)


def submit_cash_secured_put_order(
    symbol: str,
    limit_price: float,
    qty: int = 1,
) -> OrderSubmissionResult:
    order_request = OptionOrderRequest(
        symbol=symbol,
        qty=qty,
        limit_price=limit_price,
        side="sell",
        position_intent="sell_to_open",
    )
    return submit_option_limit_order(order_request)


def build_cash_secured_put_order_request(
    contract: OptionCandidate,
    qty: int = 1,
) -> OptionOrderRequest:
    return OptionOrderRequest(
        symbol=contract.symbol,
        qty=qty,
        limit_price=contract.mid,
        side="sell",
        position_intent="sell_to_open",
    )


def submit_cash_secured_put_candidate(
    contract: OptionCandidate,
    qty: int = 1,
) -> OrderSubmissionResult:
    order_request = build_cash_secured_put_order_request(contract=contract, qty=qty)
    return submit_option_limit_order(order_request)


def submit_buy_to_close_order(
    symbol: str,
    limit_price: float,
    qty: int = 1,
) -> OrderSubmissionResult:
    order_request = OptionOrderRequest(
        symbol=symbol,
        qty=qty,
        limit_price=limit_price,
        side="buy",
        position_intent="buy_to_close",
    )
    return submit_option_limit_order(order_request)


def get_order(order_id: str) -> dict[str, Any]:
    return fetch_json(f"/v2/orders/{order_id}")


def list_orders(
    status: Literal["open", "closed", "all"] = "all",
    limit: int = 50,
    nested: bool = False,
) -> list[dict[str, Any]]:
    orders = fetch_json(
        "/v2/orders",
        {
            "status": status,
            "limit": limit,
            "nested": str(nested).lower(),
        },
    )
    if isinstance(orders, list):
        return orders
    return []


def get_open_positions() -> list[dict[str, Any]]:
    positions = fetch_json("/v2/positions")
    if isinstance(positions, list):
        return positions
    return []
