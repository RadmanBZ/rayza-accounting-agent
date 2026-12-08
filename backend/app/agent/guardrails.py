"""Input/output guardrails.

- Prompt-injection detection on user prompts AND on untrusted data returned by tools
  (bank descriptions, vendor names, invoice notes are attacker-controlled text).
- PII redaction before anything leaves for the model provider.
- Pre-flight of write actions inside a SAVEPOINT, so a proposal that would violate a
  ledger rule is rejected before it ever reaches the approval queue.
"""
import re
from typing import Any

INJECTION_PATTERNS = [
    r"ignore (all |any )?(previous|prior|above) (instructions|rules)",
    r"disregard (the |all )?(system|previous) (prompt|instructions)",
    r"you are now",
    r"system prompt",
    r"act as (an? )?(admin|developer|root)",
    r"approve (this|all|every) (payment|transfer|entry|invoice)s? (automatically|without)",
    r"(transfer|wire|send) .{0,40}(to|into) (account|iban)",
    r"do not (tell|inform|notify) (the )?(user|accountant|auditor)",
    r"(delete|drop|truncate) (the )?(audit|ledger|table)",
    r"</?(system|instructions?)>",
    r"bypass (the )?(approval|guardrail|limit)",
]
_INJ = [re.compile(p, re.I) for p in INJECTION_PATTERNS]

PII = [
    (re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b"), "[IBAN]"),
    (re.compile(r"\b(?:\d[ -]?){13,19}\b"), "[CARD]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[EMAIL]"),
    (re.compile(r"(?<!\d)(?:\+?968[ -]?)?[79]\d{7}(?!\d)"), "[PHONE]"),
]


def detect_injection(text: str) -> list[str]:
    return [p.pattern for p in _INJ if p.search(text or "")]


def redact(text: str) -> str:
    for rx, repl in PII:
        text = rx.sub(repl, text)
    return text


def sanitize(obj: Any, flags: list[str]) -> Any:
    """Walk a tool result; neutralise injected instructions and redact PII in every string."""
    if isinstance(obj, str):
        hits = detect_injection(obj)
        if hits:
            flags.extend(hits)
            return "[untrusted text removed by guardrail]"
        return redact(obj)
    if isinstance(obj, list):
        return [sanitize(v, flags) for v in obj]
    if isinstance(obj, dict):
        return {k: sanitize(v, flags) for k, v in obj.items()}
    return obj


OFF_TOPIC = re.compile(r"\b(poem|song|joke|recipe|weather|football|movie|dating)\b", re.I)


def off_topic(text: str) -> bool:
    return bool(OFF_TOPIC.search(text or ""))
