from execution import OrderSubmissionResult
from orchestrate import run
from rules import EntryDecision, OptionCandidate


def make_candidate() -> OptionCandidate:
    return OptionCandidate(
        symbol="TQQQ250816P00050000",
        ticker="TQQQ",
        strike=50.0,
        expiration="2026-08-16",
        dte=25,
        bid=1.0,
        ask=1.2,
        delta=-0.2,
        volume=250,
        open_interest=1400,
    )


def test_run_skips_order_submission_when_decision_disallows_trade(monkeypatch) -> None:
    monkeypatch.setattr(
        "orchestrate.get_best_contract",
        lambda: EntryDecision(allowed=False, reason="no setup", contract=None),
    )
    submit_calls: list[OptionCandidate] = []
    monkeypatch.setattr(
        "orchestrate.submit_cash_secured_put_candidate",
        lambda contract: submit_calls.append(contract),
    )

    result = run()

    assert result.decision.allowed is False
    assert result.order_result is None
    assert submit_calls == []


def test_run_submits_selected_contract_when_trade_is_allowed(monkeypatch) -> None:
    contract = make_candidate()
    monkeypatch.setattr(
        "orchestrate.get_best_contract",
        lambda: EntryDecision(allowed=True, reason="ok", contract=contract),
    )
    monkeypatch.setattr(
        "orchestrate.submit_cash_secured_put_candidate",
        lambda selected_contract: OrderSubmissionResult(
            ok=True,
            status_code=200,
            order={"symbol": selected_contract.symbol},
        ),
    )

    result = run()

    assert result.decision.contract == contract
    assert result.order_result is not None
    assert result.order_result.ok is True
