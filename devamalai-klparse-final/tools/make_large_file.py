"""Generate a large synthetic KL-3 file from accepted source records."""

import argparse
import sys
from pathlib import Path

# Allow the script to run directly from the repository.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from klparse.parser import load_growers, parse_file


def checksum(body: str) -> str:
    value = 0
    for byte in body.encode("ascii"):
        value ^= byte
    return f"{value:02X}"


def main():
    parser = argparse.ArgumentParser(
        description="Generate a large valid KL-3 benchmark file."
    )
    parser.add_argument("source", type=Path)
    parser.add_argument("growers", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--repeat", type=int, default=109)
    args = parser.parse_args()

    if args.repeat < 1:
        parser.error("--repeat must be at least 1")

    growers = load_growers(args.growers)
    result = parse_file(args.source, growers)

    if not result.records:
        raise SystemExit("Error: source file has no accepted records.")

    total_records = len(result.records) * args.repeat
    if total_records > 9999:
        raise SystemExit(
            "Error: generated record count exceeds the four-digit token limit."
        )

    lines = []
    for raw_line in args.source.read_text(
        encoding="utf-8-sig"
    ).splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("R|") or stripped.startswith("X|"):
            continue
        if stripped.startswith("#END"):
            continue
        if stripped.startswith("#UNIT"):
            lines.append("#UNIT KG")
        else:
            lines.append(stripped)

    record_number = 0

    for _ in range(args.repeat):
        for record in result.records:
            record_number += 1
            leaf = "C" if record.leaf == "clonal" else "S"

            body = (
                f"R|{record_number:04d}|{record.grower_code}|{record.time}|"
                f"{record.kg}|{record.flc}|{record.moisture}|{leaf}"
            )
            lines.append(f"{body}|{checksum(body)}")

    lines.append(f"#END {total_records}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8"
    )

    print("Benchmark file generated successfully.")
    print(f"Accepted source records: {len(result.records)}")
    print(f"Rejected source records excluded: {len(result.rejects)}")
    print(f"Repeat count: {args.repeat}")
    print(f"Generated records: {total_records}")
    print(f"Output: {args.output}")
    print(f"File size: {args.output.stat().st_size} bytes")


if __name__ == "__main__":
    main()
