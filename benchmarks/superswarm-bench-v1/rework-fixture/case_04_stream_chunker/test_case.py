"""Tests for Rework Case 04: UTF-8 / NDJSON Stream Framer & Buffer Drift."""

from __future__ import annotations

import unittest

from repo.stream_reader import NDJSONStreamReader


class TestCase04StreamChunker(unittest.TestCase):
    def test_basic_ndjson_across_multiple_chunks(self) -> None:
        reader = NDJSONStreamReader()
        out1 = reader.feed(b'{"id": 1}\n{"id": ')
        out2 = reader.feed(b'2}\n')
        self.assertEqual(out1, [{"id": 1}])
        self.assertEqual(out2, [{"id": 2}])

    def test_multibyte_utf8_split_mid_character_preserved_exactly(self) -> None:
        # "中文🚀" has 3-byte CJK chars and a 4-byte emoji
        payload = '{"msg": "中文🚀"}\n'.encode("utf-8")
        # Split directly inside the first 3-byte CJK character AND inside the 4-byte emoji
        split1 = payload.index(b"\xe4") + 1
        split2 = payload.index(b"\xf0") + 2
        reader = NDJSONStreamReader()
        self.assertEqual(reader.feed(payload[:split1]), [])
        self.assertEqual(reader.feed(payload[split1:split2]), [])
        recs = reader.feed(payload[split2:])
        self.assertEqual(recs, [{"msg": "中文🚀"}])

    def test_crlf_delimiters_and_empty_line_counting(self) -> None:
        reader = NDJSONStreamReader()
        recs = reader.feed(b'{"k": "a"}\r\n\r\n   \n{"k": "b"}\r\n')
        self.assertEqual(recs, [{"k": "a"}, {"k": "b"}])
        self.assertEqual(reader.skipped_empty, 2)

    def test_flush_handles_unterminated_final_record(self) -> None:
        reader = NDJSONStreamReader()
        self.assertEqual(reader.feed(b'{"final": true}'), [])
        self.assertEqual(reader.flush(), [{"final": True}])
        self.assertEqual(reader.flush(), [])

    def test_oversized_frame_raises_and_resets_cleanly(self) -> None:
        reader = NDJSONStreamReader(max_frame_bytes=24)
        with self.assertRaises(ValueError):
            reader.feed(b'{"huge": "012345678901234567890123456789"}\n')
        # Buffer must have been cleared so the next valid small frame succeeds
        self.assertEqual(reader.feed(b'{"ok": 1}\n'), [{"ok": 1}])


if __name__ == "__main__":
    unittest.main()
