
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal

from klparse import parse_file, kl3_checksum


class TestAdditionalRules(unittest.TestCase):

    growers = {"G0026": "active"}

    def make_record(self, token="0001", grower="G0026",
                    quantity="16.64", flc="63.6",
                    moisture="3.9", leaf="C"):

        body = (
            f"R|{token}|{grower}|10:05|{quantity}|"
            f"{flc}|{moisture}|{leaf}"
        )
        return f"{body}|{kl3_checksum(body)}"

    def parse_text(self, content):
        with tempfile.TemporaryDirectory() as temp_dir:
            file_path = Path(temp_dir) / "test.kl3"
            file_path.write_text(content, encoding="utf-8")
            return parse_file(file_path, self.growers)

    def make_file(self, records, date="13-11-2026",
                  unit="KG", end=True):
        lines = [
            "#KL3 2.1",
            "#CENTRE C01 VELLAIKUNDU",
            f"#DATE {date}",
            "#SHIFT M",
            f"#UNIT {unit}",
            "#FW 2.1.4",
        ]
        lines.extend(records)

        if end:
            lines.append(f"#END {len(records)}")

        return "\n".join(lines) + "\n"

    def test_comma_decimal_values(self):
        record = self.make_record(
            quantity="16,64",
            flc="63,6",
            moisture="3,9"
        )
        result = self.parse_text(self.make_file([record]))

        self.assertEqual(len(result.records), 1)
        self.assertEqual(result.records[0].kg, Decimal("16.64"))

    def test_pounds_to_kg_conversion(self):
        record = self.make_record(quantity="2.00")
        result = self.parse_text(
            self.make_file([record], unit="LB")
        )

        self.assertEqual(result.records[0].kg, Decimal("0.91"))

    def test_utf8_bom_support(self):
        record = self.make_record()
        content = self.make_file([record])
        result = self.parse_text("\ufeff" + content)

        self.assertEqual(len(result.records), 1)
        self.assertEqual(result.centre_id, "C01")

    def test_old_date_format(self):
        record = self.make_record()
        result = self.parse_text(
            self.make_file([record], date="2026/11/13")
        )

        self.assertEqual(result.date, "2026-11-13")

    def test_lowercase_grower_code(self):
        record = self.make_record(grower="g0026")
        result = self.parse_text(self.make_file([record]))

        self.assertEqual(len(result.records), 1)
        self.assertEqual(result.records[0].grower_code, "G0026")

    def test_cancelled_record(self):
        record = self.make_record(token="0001")
        cancellation = "X|0001|WRONG CODE"

        result = self.parse_text(
            self.make_file([record, cancellation])
        )

        self.assertEqual(len(result.records), 0)
        self.assertEqual(len(result.rejects), 1)
        self.assertEqual(result.rejects[0].reason, "cancelled")
        self.assertEqual(result.rejects[0].line_no, 7)

    def test_duplicate_token(self):
        first = self.make_record(token="0001")
        second = self.make_record(
            token="0001", quantity="20.00"
        )

        result = self.parse_text(
            self.make_file([first, second])
        )

        self.assertEqual(len(result.records), 1)
        self.assertEqual(len(result.rejects), 1)
        self.assertEqual(
            result.rejects[0].reason, "duplicate_token"
        )

    def test_missing_end_header(self):
        record = self.make_record()
        result = self.parse_text(
            self.make_file([record], end=False)
        )

        self.assertTrue(result.truncated)
        self.assertEqual(len(result.records), 1)


if __name__ == "__main__":
    unittest.main()
