# Devamalai KL-3 Parser

A Python package and command-line tool for parsing KL-3 tea leaf analyser
export files, validating collection records, and generating structured
output files.

## Features

- Parses multiple `.kl3` export files.
- Supports UTF-8 BOM and both supported date formats.
- Validates record structure, checksum, grower, quantity, FLC, and moisture.
- Supports decimal commas and KG/LB unit conversion.
- Detects duplicate tokens and cancelled records.
- Reports truncated files and record-count mismatches.
- Generates JSONL, CSV, and JSON summary outputs.
- Includes automated tests and a large-file benchmark generator.

## Project structure

```text
devamalai-klparse/
├── klparse/
│   ├── __init__.py
│   ├── __main__.py
│   ├── checksum.py
│   ├── models.py
│   └── parser.py
├── tests/
│   ├── test_checksum.py
│   ├── test_sample.py
│   └── test_rules.py
├── tools/
│   ├── check_output.py
│   └── make_large_file.py
├── exports/
├── out/
│   ├── collections.jsonl
│   ├── rejects.csv
│   └── summary.json
├── FORMAT-SPEC.md
├── growers.csv
├── pyproject.toml
└── README.md
```

## Requirements

- Python 3.10 or newer
- No third-party runtime packages are required.

## Installation

Run from the repository root:

```bash
python -m pip install -e .
```

## Run the parser

The exact command used for the full dataset:

```bash
python -m klparse exports --growers growers.csv --out out
```

The parser completed successfully with this output:

```text
KL-3 parsing completed successfully.
------------------------------------
Files processed: 32
Accepted records: 1738
Rejected records: 61
Ignored lines: 15
Truncated files: ['C07_2026-11-15_E.kl3']
Count mismatch files: ['C03_2026-11-14_E.kl3']
Accepted quantity: 39541.94 kg
Output folder: out
```

## Output files

### collections.jsonl

Contains one JSON object per accepted collection record.

### rejects.csv

Contains rejected records with these columns:

- `source_file`
- `line_no`
- `reason`
- `raw_line`

### summary.json

Contains the number of files read, accepted records, accepted kilograms,
rejection counts, ignored lines, and the filenames of truncated and
count-mismatch files.

## Full dataset results

| Metric | Result |
|---|---:|
| Files processed | 32 |
| Accepted records | 1,738 |
| Rejected records | 61 |
| Ignored lines | 15 |
| Accepted quantity | 39,541.94 kg |
| Truncated files | 1 |
| Count mismatch files | 1 |

### Rejection counts

| Rejection reason | Count |
|---|---:|
| bad_checksum | 12 |
| cancelled | 11 |
| duplicate_token | 8 |
| flc_out_of_range | 5 |
| inactive_grower | 4 |
| malformed | 6 |
| moisture_out_of_range | 4 |
| qty_out_of_range | 5 |
| unknown_grower | 6 |
| **Total** | **61** |

## Problems found in the export files

Examples below identify the source file, line number, and rejected record.

| Problem | Example file | Line |
|---|---|---:|
| Bad checksum | C02_2026-11-14_E.kl3 | 32 |
| Cancelled record | C01_2026-11-14_E.kl3 | 21 |
| Duplicate token | C01_2026-11-14_E.kl3 | 30 |
| FLC out of range | C01_2026-11-15_E.kl3 | 26 |
| Inactive grower | C02_2026-11-15_M.kl3 | 11 |
| Malformed record | C01_2026-11-15_M.kl3 | 56 |
| Moisture out of range | C02_2026-11-14_M.kl3 | 22 |
| Quantity out of range | C01_2026-11-15_E.kl3 | 48 |
| Unknown grower | C03_2026-11-14_M.kl3 | 33 |

Additional file-level warnings:

- `C07_2026-11-15_E.kl3`: missing `#END` header; marked as truncated.
- `C03_2026-11-14_E.kl3`: `#END` record count does not match the number of R lines.

There were 15 ignored lines across the C08 export files.

## Tests

Run all tests from the repository root:

```bash
python -m unittest discover -s tests -v
```

### Test results

**16 tests passed.**

- 3 checksum tests
- 5 sample-file tests
- 8 additional rule tests

Additional rule tests cover:

- Decimal values using commas
- LB to KG conversion
- UTF-8 BOM
- Old date format
- Lowercase grower codes
- Cancelled records
- Duplicate tokens
- Missing `#END` header

Test result:

```text
Ran 16 tests in 0.016s

OK
```

## Official output checker

Run:

```bash
python tools/check_output.py out
```

Result:

```text
PASS  collections.jsonl exists
PASS  rejects.csv exists
PASS  summary.json exists
PASS  every line of collections.jsonl is valid JSON
PASS  every record has exactly the agreed keys, in order
PASS  dates are YYYY-MM-DD
PASS  shift is M or E
PASS  grower codes are upper case G + 4 digits
PASS  leaf is clonal or seedling
PASS  kg, flc and moisture are JSON numbers, not strings
PASS  all kg values are inside 0.50-120.00
PASS  no two records share centre + date + shift + token
PASS  records are sorted by centre, date, shift (M first), token
PASS  rejects.csv has the agreed header
PASS  every reject has a known reason code
PASS  summary.json has exactly the agreed keys
PASS  summary records_accepted equals lines in collections.jsonl
PASS  summary rejected counts add up to the rows in rejects.csv
PASS  summary kg_accepted equals the sum of kg in collections.jsonl

All shape checks passed.
```

**Checker exit code: 0**

## Missing directory behaviour

The CLI was tested with a nonexistent exports directory:

```bash
python -m klparse missing_exports --growers growers.csv --out missing_out
```

Output:

```text
Error: exports directory does not exist: missing_exports
```

Exit code: `1`.

The CLI reports the problem clearly without displaying a Python traceback.

## Large-file benchmark

The largest original export file used as the benchmark source was:

`C03_2026-11-14_M.kl3`

- Original file size: 2,899 bytes
- Accepted source records: 69
- Rejected source records excluded: 3
- Repetition count: 109
- Generated records: 7,521
- Generated file size: 292,114 bytes
- Size multiplier: 100.76x

The benchmark file was generated outside the repository and was not committed.

### Generate the benchmark

Run from the repository root:

```bash
python tools/make_large_file.py exports/C03_2026-11-14_M.kl3 growers.csv /tmp/large_benchmark.kl3 --repeat 109
```

### Performance measurements

Five measured parser runs were performed after a warm-up run.

| Measurement | Result |
|---|---:|
| Average parsing time | 1.7435 seconds |
| Fastest run | 1.2817 seconds |
| Slowest run | 3.0173 seconds |
| Average peak Python memory | 6,862.34 KB |

Memory was measured with Python `tracemalloc`. It represents peak traced
Python allocations, not total operating-system process memory.

### Profiling

The parser was profiled using Python `cProfile`.

The main time-consuming areas were:

- `parse_file()` — main parsing function.
- Regular-expression matching — repeated field validation.
- `to_decimal()` — numeric conversion and validation.
- `kl3_checksum()` — checksum calculation.

### Optimization

Validation regular expressions were compiled once at module load time
and reused during parsing instead of repeatedly compiling patterns.

The parser was tested again after this change. All 16 tests passed.

Timing can vary between runs, so the benchmark measurements above are
reported as observed rather than as a guaranteed performance improvement.

## Error handling

The CLI checks for:

- Missing exports directory
- Missing growers file
- No `.kl3` files in the exports directory
- File-processing errors

It returns a nonzero exit code when processing cannot continue.

## Repository validation

Final validation completed successfully:

- 16 automated tests passed.
- All 32 export files processed.
- Official output checker passed all 19 checks.
- Missing exports directory behaviour passed.
- Large-file benchmark generated and parsed successfully.

## License

This project was created as part of the KL-3 data file parser assignment.
