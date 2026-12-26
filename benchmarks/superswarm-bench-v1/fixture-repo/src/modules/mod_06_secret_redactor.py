"""Module 06: Structured Log Secret Redactor with Audit Counts.

Implementation Specification
----------------------------
Implement ``redact_text``, ``redact_record``, and ``run_task(payload)`` using
only the Python standard library.

Ordered text redaction rules (applied in this EXACT priority order so overlapping
patterns like ``Bearer <jwt>`` are counted deterministically once):
1. ``"bearer"``:
   - Matches ``(?i)\\bBearer\\s+[A-Za-z0-9._~+/=-]{12,}``.
   - Replacement: ``"Bearer [REDACTED:BEARER]"``.
2. ``"jwt"``:
   - Matches standalone 3-segment JWTs:
     ``\\beyJ[A-Za-z0-9_-]{5,}\\.eyJ[A-Za-z0-9_-]{5,}\\.[A-Za-z0-9_-]{5,}\\b``.
   - Replacement: ``"[REDACTED:JWT]"``.
3. ``"api_key"``:
   - Matches known prefixed API/cloud tokens:
     - ``\\bsk-[A-Za-z0-9_-]{16,}\\b``
     - ``\\bAIza[0-9A-Za-z_-]{20,}\\b``
     - ``\\bghp_[A-Za-z0-9]{20,}\\b``
     - ``\\bAKIA[0-9A-Z]{16}\\b``
     - ``\\bxox[baprs]-[A-Za-z0-9-]{12,}\\b``
   - Replacement: ``"[REDACTED:API_KEY]"``.
4. ``"email"``:
   - Matches ``\\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}\\b``.
   - Replacement: ``"[REDACTED:EMAIL]"``.

Allowlist rule:
- If ``allowlist`` (optional iterable of exact strings) is provided:
  - Whenever a regex match's exact matched text is in ``allowlist`` (for
    ``"bearer"``, check both the full ``Bearer <token>`` match AND the bare
    ``<token>`` portion), leave it untouched and DO NOT increment counts.

Structured record rule (``redact_record``):
- MUST NOT mutate the input object (returns a deep-copied redacted value).
- Sensitive dictionary keys (compared via ``key.lower()``):
  ``SENSITIVE_KEYS = frozenset({"password", "passwd", "secret", "api_key",
    "apikey", "access_token", "refresh_token", "private_key", "authorization"})``.
- When traversing a ``dict``:
  - If ``isinstance(k, str) and k.lower() in SENSITIVE_KEYS`` and ``isinstance(v, str)``
    and ``v != ""``:
    - If ``v`` is in ``allowlist``: keep ``v`` untouched.
    - Else: replace the value with ``"[REDACTED:FIELD]"`` and increment
      ``counts["sensitive_field"]`` by 1 (do NOT also run text regexes on it).
  - Otherwise recursively redact ``v`` (dicts, lists, tuples, strings; leave
    primitives like int/float/bool/None unchanged).
- ``counts`` dictionary MUST include only categories with count ``> 0``.

``run_task(payload)`` contract:
- Input payload:
  ``{"record": Any, "allowlist": Optional[List[str]]}`` OR
  ``{"text": str, "allowlist": Optional[List[str]]}``.
- Returns:
  ``{"redacted": Any, "counts": Dict[str, int], "total": int}``
  where ``total == sum(counts.values())``.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, Optional, Tuple

from src.core.types import ModuleSpec

SENSITIVE_KEYS = frozenset(
    {
        "password",
        "passwd",
        "secret",
        "api_key",
        "apikey",
        "access_token",
        "refresh_token",
        "private_key",
        "authorization",
    }
)


def redact_text(
    text: str,
    allowlist: Optional[Iterable[str]] = None,
) -> Tuple[str, Dict[str, int]]:
    raise NotImplementedError("Implement mod_06_secret_redactor.redact_text")


def redact_record(
    record: Any,
    allowlist: Optional[Iterable[str]] = None,
) -> Tuple[Any, Dict[str, int]]:
    raise NotImplementedError("Implement mod_06_secret_redactor.redact_record")


def run_task(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Redact secrets from structured log records or raw text with audit counts."""
    raise NotImplementedError("Implement mod_06_secret_redactor.run_task")


MODULE_SPEC = ModuleSpec(
    name="secret_redactor",
    version="1.0.0",
    description="Structured log secret redactor (JWT, Bearer, API keys, emails, sensitive fields)",
    entry_fn=run_task,
    module_path="src.modules.mod_06_secret_redactor",
    capabilities=("redact_text", "redact_record", "audit_counts"),
)
