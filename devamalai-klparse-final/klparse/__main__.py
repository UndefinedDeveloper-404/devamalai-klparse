
"""Command-line entry point for the KL-3 parser."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

from .parser import load_growers, parse_file


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="klparse",
        description="Parse KL-3 analyser export files."
    )
    p.add_argument(
        "exports_dir",
        type=Path,
        help="folder that contains the .kl3 files"
    )
    p.add_argument(
        "--growers",
        type=Path,
        required=True,
        help="path to growers.csv"
    )
    p.add_argument(
        "--out",
        type=Path,
        default=Path("out"),
        help="output folder (created if missing)"
    )
    return p


def run(exports_dir: Path, growers_path: Path, out_dir: Path) -> int:
    """Parse KL-3 files and generate the required output files."""

    if not exports_dir.exists() or not exports_dir.is_dir():
        print(f"Error: exports directory does not exist: {exports_dir}")
        return 1

    if not growers_path.exists() or not growers_path.is_file():
        print(f"Error: growers file does not exist: {growers_path}")
        return 1

    kl3_files = sorted(exports_dir.glob("*.kl3"))

    if not kl3_files:
        print(f"Error: no .kl3 files found in: {exports_dir}")
        return 1

    try:
        growers = load_growers(growers_path)

        results = [
            parse_file(file_path, growers)
            for file_path in kl3_files
        ]

        accepted_records = []
        all_rejects = []
        rejection_counts = Counter()

        ignored_lines = 0
        truncated_files = []
        count_mismatch_files = []

        for result in results:
            accepted_records.extend(result.records)
            all_rejects.extend(result.rejects)

            ignored_lines += result.ignored_lines
            if result.truncated:
                truncated_files.append(result.source_file)
            if result.count_mismatch:
                count_mismatch_files.append(result.source_file)

            for reject in result.rejects:
                rejection_counts[reject.reason] += 1

        accepted_records.sort(
            key=lambda r: (
                r.centre_id,
                r.date,
                0 if r.shift == "M" else 1,
                r.token
            )
        )

        out_dir.mkdir(parents=True, exist_ok=True)

        # Write accepted records
        collections_path = out_dir / "collections.jsonl"

        with collections_path.open("w", encoding="utf-8") as file:
            for record in accepted_records:
                json.dump(
                    record.to_json_dict(),
                    file,
                    ensure_ascii=False
                )
                file.write("\n")

        # Write rejected records
        rejects_path = out_dir / "rejects.csv"

        with rejects_path.open(
            "w", newline="", encoding="utf-8"
        ) as file:
            writer = csv.writer(file)
            writer.writerow([
                "source_file",
                "line_no",
                "reason",
                "raw_line"
            ])

            for reject in sorted(
                all_rejects,
                key=lambda r: (r.source_file, r.line_no)
            ):
                writer.writerow(reject.to_row())

        # Write summary
        kg_total = round(
            sum(float(record.kg) for record in accepted_records),
            2
        )

        summary = {
            "files_read": len(results),
            "records_accepted": len(accepted_records),
            "kg_accepted": kg_total,
            "rejected": dict(sorted(rejection_counts.items())),
            "ignored_lines": ignored_lines,
            "truncated_files": truncated_files,
            "count_mismatch_files": count_mismatch_files
        }

        summary_path = out_dir / "summary.json"

        with summary_path.open("w", encoding="utf-8") as file:
            json.dump(summary, file, indent=4)

        print("KL-3 parsing completed successfully.")
        print("------------------------------------")
        print(f"Files processed: {len(results)}")
        print(f"Accepted records: {len(accepted_records)}")
        print(f"Rejected records: {len(all_rejects)}")
        print(f"Ignored lines: {ignored_lines}")
        print(f"Truncated files: {truncated_files}")
        print(f"Count mismatch files: {count_mismatch_files}")
        print(f"Accepted quantity: {kg_total:.2f} kg")
        print(f"Output folder: {out_dir}")

        return 0

    except (OSError, ValueError, KeyError) as error:
        print(f"Error while processing files: {error}")
        return 1


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    return run(args.exports_dir, args.growers, args.out)


if __name__ == "__main__":
    sys.exit(main())
