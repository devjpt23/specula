from execution import (
    OptionOrderRequest,
    build_cash_secured_put_order_request,
    build_option_limit_order_payload,
)
from rules import OptionCandidate


def test_build_option_limit_order_payload_formats_fields_for_api() -> None:
    request = OptionOrderRequest(
        symbol="TQQQ250816P00050000",
        qty=2,
        limit_price=1.235,
        side="sell",
        position_intent="sell_to_open",
    )

    payload = build_option_limit_order_payload(request)

    assert payload == {
        "symbol": "TQQQ250816P00050000",
        "qty": "2",
        "side": "sell",
        "type": "limit",
        "time_in_force": "day",
        "limit_price": "1.24",
        "position_intent": "sell_to_open",
    }


def test_build_cash_secured_put_order_request_uses_contract_mid_price() -> None:
    contract = OptionCandidate(
        symbol="TQQQ250816P00050000",
        ticker="TQQQ",
        strike=50.0,
        expiration="2026-08-16",
        dte=25,
        bid=1.01,
        ask=1.09,
        delta=-0.2,
        volume=500,
        open_interest=3000,
    )

    order_request = build_cash_secured_put_order_request(contract, qty=3)

    assert order_request.symbol == contract.symbol
    assert order_request.qty == 3
    assert order_request.limit_price == contract.mid
    assert order_request.side == "sell"
    assert order_request.position_intent == "sell_to_open"

