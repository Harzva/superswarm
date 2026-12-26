"""Unit tests for Module 06: Structured Log Secret Redactor."""

from __future__ import annotations

import copy
import unittest

from src.modules.mod_06_secret_redactor import (
    redact_record,
    redact_text,
    run_task,
)


class TestMod06SecretRedactor(unittest.TestCase):
    def test_redact_text_all_four_patterns(self) -> None:
        jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTYifQ.sig_value_12345"
        text = (
            f"auth=Bearer tok_secret_value_998877 "
            f"jwt={jwt} "
            f"key=sk-testkey_1234567890abcdef "
            f"user=alice.ops@corp.example.com"
        )
        clean, counts = redact_text(text)
        self.assertIn("Bearer [REDACTED:BEARER]", clean)
        self.assertIn("jwt=[REDACTED:JWT]", clean)
        self.assertIn("key=[REDACTED:API_KEY]", clean)
        self.assertIn("user=[REDACTED:EMAIL]", clean)
        self.assertEqual(
            counts,
            {"bearer": 1, "jwt": 1, "api_key": 1, "email": 1},
        )

    def test_bearer_with_jwt_counted_once_as_bearer(self) -> None:
        jwt = "eyJhbGciOiJIUzI1NiJ9.eyJ1c2VyIjoiYm9iIn0.signature_part_99"
        clean, counts = redact_text(f"Header: bearer {jwt} ok")
        self.assertEqual(clean, "Header: Bearer [REDACTED:BEARER] ok")
        self.assertEqual(counts, {"bearer": 1})

    def test_multiple_api_key_prefixes(self) -> None:
        sample = (
            "a=AIzaSyDummyKey123456789012345 "
            "b=ghp_DummyToken1234567890abcd "
            "c=AKIAIOSFODNN7EXAMPLE "
            "d=xoxb-123456-789012-abcdef"
        )
        clean, counts = redact_text(sample)
        self.assertEqual(counts, {"api_key": 4})
        self.assertEqual(clean.count("[REDACTED:API_KEY]"), 4)

    def test_allowlist_skips_matching_secrets(self) -> None:
        text = "notify support@example.com and admin@private.org"
        clean, counts = redact_text(text, allowlist=["support@example.com"])
        self.assertIn("support@example.com", clean)
        self.assertIn("[REDACTED:EMAIL]", clean)
        self.assertEqual(counts, {"email": 1})

    def test_redact_record_sensitive_keys_and_immutability(self) -> None:
        raw = {
            "service": "billing",
            "Password": "my-plain-password",
            "api_key": "plain-not-prefixed",
            "empty_secret": "",
            "secret": "",
            "headers": {"Authorization": "Bearer super_secret_token_999"},
            "events": [
                {"msg": "sent to dev@team.io", "count": 3, "ok": True},
            ],
        }
        snapshot = copy.deepcopy(raw)
        redacted, counts = redact_record(raw)
        # Original record MUST NOT be mutated
        self.assertEqual(raw, snapshot)
        self.assertEqual(redacted["Password"], "[REDACTED:FIELD]")
        self.assertEqual(redacted["api_key"], "[REDACTED:FIELD]")
        self.assertEqual(redacted["secret"], "")  # empty sensitive field left empty
        self.assertEqual(redacted["headers"]["Authorization"], "[REDACTED:FIELD]")
        self.assertEqual(redacted["events"][0]["msg"], "sent to [REDACTED:EMAIL]")
        self.assertEqual(redacted["events"][0]["count"], 3)
        self.assertEqual(counts, {"sensitive_field": 3, "email": 1})

    def test_redact_record_allowlist_for_sensitive_field(self) -> None:
        raw = {"password": "PUBLIC_PLACEHOLDER", "token_log": "sk-realkey_1234567890abcd"}
        redacted, counts = redact_record(raw, allowlist=["PUBLIC_PLACEHOLDER"])
        self.assertEqual(redacted["password"], "PUBLIC_PLACEHOLDER")
        self.assertEqual(redacted["token_log"], "[REDACTED:API_KEY]")
        self.assertEqual(counts, {"api_key": 1})

    def test_clean_input_produces_empty_counts(self) -> None:
        clean, counts = redact_text("status=200 latency_ms=14.2 path=/health")
        self.assertEqual(clean, "status=200 latency_ms=14.2 path=/health")
        self.assertEqual(counts, {})

    def test_run_task_pipeline_contract(self) -> None:
        out = run_task(
            {
                "record": {
                    "operator": "ops@company.org",
                    "access_token": "tok_hidden",
                    "note": "key sk-abcde1234567890fghij",
                }
            }
        )
        self.assertEqual(out["redacted"]["operator"], "[REDACTED:EMAIL]")
        self.assertEqual(out["redacted"]["access_token"], "[REDACTED:FIELD]")
        self.assertEqual(out["redacted"]["note"], "key [REDACTED:API_KEY]")
        self.assertEqual(out["total"], 3)
        self.assertEqual(
            out["counts"], {"email": 1, "sensitive_field": 1, "api_key": 1}
        )


if __name__ == "__main__":
    unittest.main()
