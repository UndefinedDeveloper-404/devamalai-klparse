"""Parser for KOLUNTHULOG KL-3 export files.

Read FORMAT-SPEC.md first. Every TODO below maps to a section of the spec.
You may add more helper functions, but keep the public names
``load_growers`` and ``parse_file`` because the tests import them.
"""
from __future__ import annotations

import csv
import re
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from .checksum import kl3_checksum, split_body_and_checksum  # noqa: F401  (you will need these)
from .models import FileResult, Record, Reject  # noqa: F401


# Compile validation patterns once and reuse them.
DECIMAL_PATTERN = re.compile(r"\d+(?:[.,]\d+)?")
CHECKSUM_PATTERN = re.compile(r"[0-9A-Fa-f]{2}")
TOKEN_PATTERN = re.compile(r"\d{4}")
GROWER_PATTERN = re.compile(r"G\d{4}")
TIME_PATTERN = re.compile(r"(?:[01]\d|2[0-3]):[0-5]\d")


def load_growers(path: str | Path) -> dict[str, str]:
    """Read growers.csv and return {grower_code: status}.

    Example: {"G0026": "active", "G0412": "left", ...}
    """
    growers = {}

    with open(path, "r", encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)

        for row in reader:
            code = row["grower_code"].strip().upper()
            status = row["status"].strip().lower()
            growers[code] = status

    return growers


def parse_date(text: str) -> str:
    """Convert supported dates into YYYY-MM-DD format."""

    formats = ["%d-%m-%Y", "%Y/%m/%d"]

    for date_format in formats:
        try:
            return datetime.strptime(text.strip(), date_format).strftime("%Y-%m-%d")
        except ValueError:
            continue

    raise ValueError(f"Invalid date format: {text}")


def to_decimal(text: str) -> Decimal:
    """Convert valid decimal text into Decimal."""

    text = text.strip()

    if not DECIMAL_PATTERN.fullmatch(text):
        raise ValueError(f"Invalid decimal number: {text}")

    return Decimal(text.replace(",", "."))



def parse_file(path: str | Path, growers: dict[str, str]) -> FileResult:
    """Parse one KL-3 file and validate every record against the spec."""

    path = Path(path)
    result = FileResult(source_file=path.name)

    seen_tokens = set()
    accepted_by_token = {}
    r_line_count = 0
    end_count = None
    end_found = False

    def reject(line_no, reason, raw_line):
        result.rejects.append(
            Reject(
                source_file=path.name,
                line_no=line_no,
                reason=reason,
                raw_line=raw_line
            )
        )

    with path.open("r", encoding="utf-8-sig") as file:
        for line_no, original_line in enumerate(file, start=1):

            line = original_line.strip()

            if not line:
                continue

            # Header lines
            if line.startswith("#"):
                if line.startswith("#CENTRE "):
                    parts = line.split(maxsplit=2)
                    if len(parts) >= 2:
                        result.centre_id = parts[1]

                elif line.startswith("#DATE "):
                    result.date = parse_date(line.split(maxsplit=1)[1])

                elif line.startswith("#SHIFT "):
                    result.shift = line.split(maxsplit=1)[1]

                elif line.startswith("#UNIT "):
                    result.unit = line.split(maxsplit=1)[1]

                elif line.startswith("#END "):
                    end_found = True
                    try:
                        end_count = int(line.split(maxsplit=1)[1])
                    except ValueError:
                        end_count = -1

                continue

            # Record lines
            if line.startswith("R|"):
                r_line_count += 1
                fields = line.split("|")

                # Rule 1: Exactly 9 fields
                if len(fields) != 9:
                    reject(line_no, "malformed", line)
                    continue

                body, checksum = split_body_and_checksum(line)

                # Rule 2: Checksum
                if not CHECKSUM_PATTERN.fullmatch(checksum):
                    reject(line_no, "bad_checksum", line)
                    continue

                if kl3_checksum(body) != checksum.upper():
                    reject(line_no, "bad_checksum", line)
                    continue

                (
                    tag, token, grower_code, time_text,
                    quantity_text, flc_text, moisture_text,
                    leaf_type, checksum_field
                ) = fields

                grower_code = grower_code.upper()

                # Rule 3: Field formats
                if not TOKEN_PATTERN.fullmatch(token):
                    reject(line_no, "malformed", line)
                    continue

                if not GROWER_PATTERN.fullmatch(grower_code):
                    reject(line_no, "malformed", line)
                    continue

                if not TIME_PATTERN.fullmatch(time_text):
                    reject(line_no, "malformed", line)
                    continue

                if leaf_type not in ("C", "S"):
                    reject(line_no, "malformed", line)
                    continue

                try:
                    quantity = to_decimal(quantity_text)
                    flc = to_decimal(flc_text)
                    moisture = to_decimal(moisture_text)
                except ValueError:
                    reject(line_no, "malformed", line)
                    continue

                # Rule 4: Duplicate token
                if token in seen_tokens:
                    reject(line_no, "duplicate_token", line)
                    continue

                seen_tokens.add(token)

                # Convert quantity into kilograms
                if result.unit == "LB":
                    kg = (quantity * Decimal("0.4536")).quantize(
                        Decimal("0.01"),
                        rounding=ROUND_HALF_UP
                    )
                elif result.unit == "KG":
                    kg = quantity.quantize(
                        Decimal("0.01"),
                        rounding=ROUND_HALF_UP
                    )
                else:
                    reject(line_no, "malformed", line)
                    continue

                flc = flc.quantize(Decimal("0.1"))
                moisture = moisture.quantize(Decimal("0.1"))

                # Rule 5: Unknown grower
                if grower_code not in growers:
                    reject(line_no, "unknown_grower", line)
                    continue

                # Rule 6: Inactive grower
                if growers[grower_code] == "left":
                    reject(line_no, "inactive_grower", line)
                    continue

                # Rule 7: Quantity range
                if kg < Decimal("0.50") or kg > Decimal("120.00"):
                    reject(line_no, "qty_out_of_range", line)
                    continue

                # Rule 8: FLC range
                if leaf_type == "C":
                    if flc < Decimal("40.0") or flc > Decimal("95.0"):
                        reject(line_no, "flc_out_of_range", line)
                        continue
                else:
                    if flc < Decimal("30.0") or flc > Decimal("90.0"):
                        reject(line_no, "flc_out_of_range", line)
                        continue

                # Rule 9: Moisture range
                if (
                    moisture < Decimal("0.5")
                    or moisture > Decimal("20.0")
                ):
                    reject(line_no, "moisture_out_of_range", line)
                    continue

                # Create accepted record
                record = Record(
                    centre_id=result.centre_id,
                    date=result.date,
                    shift=result.shift,
                    token=token,
                    grower_code=grower_code,
                    time=time_text,
                    kg=kg,
                    flc=flc,
                    moisture=moisture,
                    leaf="clonal" if leaf_type == "C" else "seedling",
                    source_file=path.name,
                    line_no=line_no
                )

                result.records.append(record)
                accepted_by_token[token] = (record, line_no, line)

            # Cancellation lines
            elif line.startswith("X|"):
                parts = line.split("|")

                if len(parts) >= 3:
                    token = parts[1]

                    if token in accepted_by_token:
                        record, original_line_no, original_line = (
                            accepted_by_token.pop(token)
                        )

                        result.records.remove(record)

                        reject(
                            original_line_no,
                            "cancelled",
                            original_line
                        )

            # Unknown line types
            elif "|" in line:
                result.ignored_lines += 1

    # File-level warnings
    result.truncated = not end_found

    if end_found:
        result.count_mismatch = end_count != r_line_count

    # Sort rejects by original physical line number
    result.rejects.sort(key=lambda item: item.line_no)

    return result
