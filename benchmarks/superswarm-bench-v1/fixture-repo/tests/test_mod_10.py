"""Unit tests for Module 10: Markdown Table Parser, Formatter & Schema Validator."""

from __future__ import annotations

import unittest

from src.modules.mod_10_md_table import (
    MarkdownTable,
    TableParseError,
    format_md_table,
    parse_md_table,
    run_task,
    validate_schema,
)


class TestMod10MdTable(unittest.TestCase):
    def test_parse_all_four_alignments_and_outer_pipes_optional(self) -> None:
        raw = "\n".join(
            [
                "  Name | Count | Ratio | Status ",
                " :--- | ---: | :---: | --- ",
                " api | 12 | 0.95 | ok ",
                " worker | 3 | 1.0 | warn ",
            ]
        )
        tbl = parse_md_table(raw)
        self.assertEqual(tbl.headers, ["Name", "Count", "Ratio", "Status"])
        self.assertEqual(tbl.alignments, ["left", "right", "center", "none"])
        self.assertEqual(
            tbl.rows,
            [["api", "12", "0.95", "ok"], ["worker", "3", "1.0", "warn"]],
        )

    def test_escaped_pipe_inside_cell_preserved_and_re_escaped(self) -> None:
        raw = (
            "| Expr | Meaning |\n"
            "| --- | :--- |\n"
            "| a \\| b | logical or |\n"
        )
        tbl = parse_md_table(raw)
        self.assertEqual(tbl.rows, [["a | b", "logical or"]])
        formatted = format_md_table(tbl)
        self.assertIn("a \\| b", formatted)
        # Re-parsing formatted output must round-trip cleanly
        reparsed = parse_md_table(formatted)
        self.assertEqual(reparsed, tbl)

    def test_format_deterministic_alignment_padding_and_separators(self) -> None:
        tbl = MarkdownTable(
            headers=["K", "N", "C", "D"],
            alignments=["left", "right", "center", "none"],
            rows=[["a", "7", "x", "ok"], ["bb", "123", "yy", "done"]],
        )
        out = format_md_table(tbl)
        lines = out.splitlines()
        self.assertEqual(
            lines,
            [
                "| K    |    N |   C   | D    |",
                "| :--- | ---: | :---: | ---- |",
                "| a    |    7 |   x   | ok   |",
                "| bb   |  123 |   yy  | done |",
            ],
        )

    def test_parse_errors_for_malformed_tables(self) -> None:
        bad_tables = [
            "",
            "| OnlyHeader |",
            "| A | B |\n| -- | --- |\n",  # only 2 dashes in separator
            "| A | B |\n| --- |\n| 1 | 2 |",  # sep col mismatch
            "| A | B |\n| --- | --- |\n| 1 |",  # row col mismatch
            "| A |\n| --- |\n\n| 1 |",  # internal blank line
        ]
        for raw in bad_tables:
            with self.subTest(raw=raw):
                with self.assertRaises(TableParseError):
                    parse_md_table(raw)

    def test_header_only_zero_data_rows_valid(self) -> None:
        tbl = parse_md_table("| Col1 | Col2 |\n| :--- | ---: |\n")
        self.assertEqual(tbl.rows, [])
        self.assertEqual(len(format_md_table(tbl).splitlines()), 2)

    def test_schema_validation_passes_on_valid_types_and_optional_blank(self) -> None:
        tbl = parse_md_table(
            "| Service | Port | Latency | Active | Tier |\n"
            "| :--- | ---: | ---: | :---: | --- |\n"
            "| auth | 8080 | 12.5 | true | gold |\n"
            "| cache |  | 1.2 | FALSE | silver |\n"
        )
        schema = {
            "Service": {"type": "str", "required": True},
            "Port": {"type": "int", "required": False},
            "Latency": {"type": "float", "required": True},
            "Active": {"type": "bool", "required": True},
            "Tier": {"type": "str", "enum": ["gold", "silver"]},
        }
        self.assertEqual(validate_schema(tbl, schema), [])

    def test_schema_validation_reports_missing_col_required_type_and_enum_errors(self) -> None:
        tbl = parse_md_table(
            "| Service | Port | Latency | Active | Tier |\n"
            "| --- | --- | --- | --- | --- |\n"
            "|  | 80.5 | nan | maybe | bronze |\n"
        )
        schema = {
            "Service": {"type": "str", "required": True},
            "Port": {"type": "int", "required": True},
            "Latency": {"type": "float", "required": True},
            "Active": {"type": "bool", "required": True},
            "Tier": {"type": "str", "enum": ["gold", "silver"]},
            "Owner": {"type": "str", "required": True},
        }
        errors = validate_schema(tbl, schema)
        self.assertEqual(len(errors), 6)
        joined = " | ".join(errors)
        for token in ("Owner", "Service", "Port", "Latency", "Active", "Tier"):
            self.assertIn(token, joined)

    def test_run_task_pipeline_contract(self) -> None:
        out = run_task(
            {
                "markdown": "| id | ms |\n| ---: | ---: |\n| 1 | 4.5 |\n",
                "schema": {"id": {"type": "int", "required": True}},
            }
        )
        self.assertTrue(out["valid"])
        self.assertEqual(out["errors"], [])
        self.assertEqual(out["headers"], ["id", "ms"])
        self.assertIn("---:", out["normalized"])


if __name__ == "__main__":
    unittest.main()
