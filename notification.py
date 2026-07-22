from __future__ import annotations

import os
from dataclasses import dataclass
from typing import TYPE_CHECKING

import resend

from execution import OrderSubmissionResult

if TYPE_CHECKING:
    from orchestrate import OrchestrationResult


@dataclass(frozen=True)
class EmailNotificationResult:
    ok: bool
    status_code: int
    response: dict[str, object] | None = None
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
    resend.api_key = os.environ["RESEND_API_KEY"]
    return {}


def send_email(subject: str, text: str) -> EmailNotificationResult:
    try:
        get_headers()
        response = resend.Emails.send(
            {
                "from": os.environ["RESEND_FROM_EMAIL"],
                "to": [os.environ["RESEND_TO_EMAIL"]],
                "subject": subject,
                "text": text,
            }
        )
        return EmailNotificationResult(
            ok=True,
            status_code=200,
            response=response,
        )
    except Exception as exc:
        return EmailNotificationResult(
            ok=False,
            status_code=0,
            error=str(exc),
        )


def build_completion_subject(orchestration_result: OrchestrationResult) -> str:
    if orchestration_result.order_result and orchestration_result.order_result.ok:
        return "Specula: trade submitted"
    if orchestration_result.decision.allowed:
        return "Specula: trade attempt failed"
    return "Specula: no trade today"


def build_completion_text(orchestration_result: OrchestrationResult) -> str:
    decision = orchestration_result.decision
    lines = [
        "Market-open orchestration completed.",
        "",
        f"allowed: {decision.allowed}",
        f"reason: {decision.reason}",
    ]

    if decision.contract:
        lines.extend(
            [
                "",
                "selected_contract:",
                f"  symbol: {decision.contract.symbol}",
                f"  ticker: {decision.contract.ticker}",
                f"  strike: {decision.contract.strike:.2f}",
                f"  expiration: {decision.contract.expiration}",
                f"  dte: {decision.contract.dte}",
                f"  bid: {decision.contract.bid:.2f}",
                f"  ask: {decision.contract.ask:.2f}",
                f"  mid: {decision.contract.mid:.4f}",
                f"  delta: {decision.contract.delta:.4f}",
                f"  volume: {decision.contract.volume}",
                f"  open_interest: {decision.contract.open_interest}",
                f"  collateral: {decision.contract.collateral:.2f}",
                f"  premium: {decision.contract.premium:.2f}",
                f"  return_on_collateral: {decision.contract.return_on_collateral:.4f}",
            ]
        )

    if orchestration_result.order_result:
        lines.extend(build_order_result_lines(orchestration_result.order_result))

    return "\n".join(lines)


def build_order_result_lines(order_result: OrderSubmissionResult) -> list[str]:
    lines = [
        "",
        "order_result:",
        f"  ok: {order_result.ok}",
        f"  status_code: {order_result.status_code}",
    ]

    if order_result.order:
        order_id = order_result.order.get("id", "")
        order_status = order_result.order.get("status", "")
        client_order_id = order_result.order.get("client_order_id", "")
        lines.extend(
            [
                f"  order_id: {order_id}",
                f"  order_status: {order_status}",
                f"  client_order_id: {client_order_id}",
            ]
        )

    if order_result.error:
        lines.append(f"  error: {order_result.error}")

    return lines


def send_completion_email(orchestration_result: OrchestrationResult) -> EmailNotificationResult:
    load_env_file()
    subject = build_completion_subject(orchestration_result)
    text = build_completion_text(orchestration_result)
    return send_email(subject=subject, text=text)


def send_failure_email(error_message: str) -> EmailNotificationResult:
    load_env_file()
    return send_email(
        subject="Specula: orchestration failed",
        text=f"Market-open orchestration failed.\n\nerror: {error_message}",
    )
