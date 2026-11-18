"""One Jev request and its response, through Vercel AI Gateway's Decision API.

This module only builds, sends and reads a single request. It does not decide
whether a request may be sent: that is spend.SpendGuard's job, and score.py
always asks it first.

Failures are sorted into three kinds, because they need different handling:
  StopRun        retrying cannot help (bad key, no credit, model not allowed,
                 a rejected rubric). The whole run stops.
  SkipReview     Jev rejected this one review's text. The run carries on.
  RequestFailed  may be temporary (network, server error, rate limit). Retried.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import requests

from tone_signal import rubric

TIMEOUT_SECONDS = 60
# Replies that mean "stop the whole run and tell the owner", never retried.
STOP_STATUSES = {
    401: "the key was rejected",
    402: "the credit balance or the key budget is used up",
    403: "the account may not use this model",
    404: "the address or the model name is wrong",
}
BEARER = re.compile(r"Bearer\s+\S+", re.IGNORECASE)


class StopRun(Exception):
    """Jev or the gateway refused in a way that retrying cannot fix."""

    def __init__(self, message: str, maybe_billed: bool = False):
        super().__init__(message)
        self.maybe_billed = maybe_billed


class SkipReview(Exception):
    """Jev rejected this review's input; other reviews may still work."""


class RequestFailed(Exception):
    """One request failed in a way that may be worth retrying."""

    def __init__(self, message: str, retry_after: float | None = None, maybe_billed: bool = False):
        super().__init__(message)
        self.retry_after = retry_after
        self.maybe_billed = maybe_billed  # the request left this computer, so it may have been charged


@dataclass
class Usage:
    """What a reply says it cost. Read before anything else, so the ledger row never depends on the answers."""

    input_tokens: int = 0
    output_tokens: int = 0
    gateway_cost: str = ""
    generation_id: str = ""
    answered_by: str = ""


@dataclass
class Scored:
    tone_position: float | None = None
    tone: float | None = None
    tone_confidence: float | None = None
    reason: str | None = None
    reason_confidence: float | None = None
    seller_probability: float | None = None
    refused: list[str] = field(default_factory=list)


def build_request(model: str, review_input: str) -> dict:
    """The JSON body of one request: which model, the review, and the three questions."""
    return {"model": model, "input": review_input, "questions": rubric.questions()}


def _hide(text: str, key: str) -> str:
    """Remove the key (and anything shaped like a Bearer token) BEFORE shortening the text."""
    if key:
        text = text.replace(key, "[key hidden]")
    return BEARER.sub("Bearer [hidden]", text)[:300]


def _error_parts(response, key: str) -> tuple[str, str, str]:
    """(short message, the field Jev says is wrong, whole body lower-cased) from an error reply."""
    raw = _hide(response.text or "", key) if isinstance(getattr(response, "text", ""), str) else ""
    message, param = raw, ""
    try:
        body = response.json()
    except ValueError:
        body = None
    if isinstance(body, dict):
        error = body.get("error", body)
        if isinstance(error, dict):
            message = _hide(f"{error.get('type', '')}: {error.get('message', '')}", key)
            param = error.get("param") if isinstance(error.get("param"), str) else ""
    return message, param, raw.lower()


def send(endpoint: str, key: str, body: dict) -> dict:
    """POST one request. Returns the parsed JSON reply, or raises StopRun / SkipReview / RequestFailed."""
    try:
        response = requests.post(
            endpoint, json=body, timeout=TIMEOUT_SECONDS,
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        )
    except requests.RequestException as problem:
        # Only the error's type: its text can contain the request headers.
        raise RequestFailed(f"network problem ({type(problem).__name__})", maybe_billed=True) from None
    status = response.status_code
    if status == 200:
        try:
            reply = response.json()
        except ValueError:
            reply = None
        if not isinstance(reply, dict) or not isinstance(reply.get("answers"), list):
            # A 200 was probably billed; sending the same thing again would bill it again.
            raise StopRun("HTTP 200, but the reply was not in the documented shape", maybe_billed=True)
        return reply
    message, param, everything = _error_parts(response, key)
    if status in STOP_STATUSES or "no_providers_available" in everything or "no providers available" in everything:
        reason = STOP_STATUSES.get(status, "no provider is available for this model")
        raise StopRun(f"HTTP {status}: {reason} ({message})")
    if status in (400, 413, 422):
        if param.startswith("input") or status == 413:
            raise SkipReview(f"HTTP {status}: Jev rejected this review's text ({message})")
        raise StopRun(f"HTTP {status}: Jev rejected the request itself, so every request would fail ({message})")
    retry_after = None
    if status == 429:
        try:
            retry_after = float(response.headers.get("Retry-After", ""))
        except (AttributeError, TypeError, ValueError):
            retry_after = None
    raise RequestFailed(f"HTTP {status} ({message})", retry_after)


def read_usage(reply: dict) -> Usage:
    """Token counts and cost from a reply. Never raises: odd values become zero or blank."""
    usage = reply.get("usage") if isinstance(reply.get("usage"), dict) else {}
    metadata = reply.get("provider_metadata") if isinstance(reply.get("provider_metadata"), dict) else {}
    gateway = metadata.get("gateway") if isinstance(metadata.get("gateway"), dict) else {}

    def whole(value) -> int:
        return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0

    cost = gateway.get("cost")
    return Usage(
        input_tokens=whole(usage.get("input_tokens")),
        output_tokens=whole(usage.get("output_tokens")),
        gateway_cost=str(cost) if isinstance(cost, (str, int, float)) else "",
        generation_id=str(gateway.get("generationId") or "")[:80],
        answered_by=str(reply.get("model") or "")[:80],
    )


def _number(value) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def parse_answers(reply: dict) -> Scored:
    """The three answers. Raises RequestFailed if a question has no usable answer and was not refused."""
    answers = {answer.get("name"): answer for answer in reply["answers"] if isinstance(answer, dict)}
    scored = Scored()
    for name in rubric.QUESTION_NAMES:
        answer = answers.get(name)
        if answer is None:
            raise RequestFailed(f"the reply has no answer for '{name}'")
        if answer.get("type") == "refusal":
            scored.refused.append(name)
    tone, reason, seller = (answers[name] for name in rubric.QUESTION_NAMES)
    if "tone" not in scored.refused:
        position = _number(tone.get("score"))
        if position is None or not 0 <= position <= len(rubric.TONE_LEVELS) - 1:
            raise RequestFailed("the tone answer has no usable score")
        scored.tone_position = position
        scored.tone = rubric.position_to_tone(position)
        scored.tone_confidence = _number(tone.get("confidence"))
    if "reason" not in scored.refused:
        choice = reason.get("choice")
        if not isinstance(choice, str) or choice not in {value for value, _ in rubric.REASON_TAGS}:
            raise RequestFailed("the reason answer is not one of the tags")
        scored.reason = choice
        scored.reason_confidence = _number(reason.get("confidence"))
    if "seller_or_shipping_only" not in scored.refused:
        probability = _number(seller.get("probability"))
        if probability is None or not 0 <= probability <= 1:
            raise RequestFailed("the seller-or-shipping answer has no usable probability")
        scored.seller_probability = probability
    return scored
