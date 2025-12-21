#!/usr/bin/env python3
"""Opcode frequency distribution across Adreno shader binaries.

Walks all .bin files in a directory, treats each as a sequence of 64-bit
ir3 instruction words, and reports per-category and per-mnemonic counts.

Usage:
    python3 opcode_frequency.py [tests/corpus/]
    python3 opcode_frequency.py --csv
    python3 opcode_frequency.py --top 30
"""

import argparse
import csv
import os
import struct
import sys
from collections import Counter

CAT_NAMES = {
    0: "cat0 (control)",
    1: "cat1 (mov)",
    2: "cat2 (alu)",
    3: "cat3 (ternary)",
    4: "cat4 (cmp/sfu)",
    5: "cat5 (texture)",
    6: "cat6 (memory)",
    7: "cat7 (barrier)",
}


def load_opcode_names(project_dir):
    """Load (cat, group, opc_lo, brtype) -> mnemonic from docs/opcodes.csv."""
    names = {}
    csv_path = os.path.join(project_dir, "docs", "opcodes.csv")
    if not os.path.exists(csv_path):
        return names
    with open(csv_path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                cat = row["category"]
                cat_num = int(cat[3:]) if cat.startswith("cat") else None
                if cat_num is None:
                    continue
                group = int(row.get("opc_hi_bit51") or "0")
                opc_lo = int(row["opc_lo"], 2)
                brtype = row.get("brtype") or None
                if brtype:
                    brtype = int(brtype, 2)
                names[(cat_num, group, opc_lo, brtype)] = row["mnemonic"]
            except (ValueError, KeyError):
                continue
    return names


def decode_word(word):
    cat = (word >> 61) & 0x7
    opc_lo = (word >> 55) & 0xF
    group = (word >> 51) & 0x1
    brtype = (word >> 37) & 0x7
    return cat, group, opc_lo, brtype


def name_for(decoded, names):
    cat, group, opc_lo, brtype = decoded
    if cat == 0 and group == 0 and opc_lo == 0b0001:
        return names.get((0, 0, 0b0001, brtype), "???")
    return names.get((cat, group, opc_lo, None), "???")


def extract_words(data):
    pos = 0
    while pos + 8 <= len(data):
        word = struct.unpack_from("<Q", data, pos)[0]
        yield word
        pos += 8


def main():
    parser = argparse.ArgumentParser(
        description="Opcode frequency for Adreno shader binaries."
    )
    parser.add_argument(
        "directory",
        nargs="?",
        default="tests/corpus",
        help="Directory containing .bin files (default: tests/corpus)",
    )
    parser.add_argument("--csv", action="store_true", help="Output as CSV")
    parser.add_argument(
        "--top", type=int, default=20, help="Show top N opcodes (default: 20)"
    )
    args = parser.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_dir = os.path.dirname(script_dir)
    names = load_opcode_names(project_dir)

    search_dir = args.directory
    if not os.path.isabs(search_dir):
        search_dir = os.path.join(project_dir, search_dir)
    if not os.path.isdir(search_dir):
        print(f"Error: directory not found: {search_dir}", file=sys.stderr)
        sys.exit(1)

    bin_files = sorted(f for f in os.listdir(search_dir) if f.endswith(".bin"))
    if not bin_files:
        print(f"No .bin files found in {search_dir}", file=sys.stderr)
        sys.exit(1)

    overall = Counter()
    by_cat = Counter()
    file_count = 0

    for fname in bin_files:
        path = os.path.join(search_dir, fname)
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError:
            continue
        if len(data) < 8 or len(data) % 8 != 0:
            continue

        file_count += 1
        for word in extract_words(data):
            decoded = decode_word(word)
            overall[decoded] += 1
            by_cat[decoded[0]] += 1

    total = sum(overall.values())

    if args.csv:
        writer = csv.writer(sys.stdout)
        writer.writerow(["cat", "group", "opc_lo", "brtype", "mnemonic", "count", "pct"])
        for (cat, group, opc_lo, brtype), count in overall.most_common():
            mnem = name_for((cat, group, opc_lo, brtype), names)
            pct = 100.0 * count / total if total else 0
            writer.writerow(
                [cat, group, f"0b{opc_lo:04b}", f"0b{brtype:03b}", mnem, count, f"{pct:.2f}"]
            )
        return

    print("Adreno Opcode Frequency Report")
    print(f"  Files analyzed: {file_count}")
    print(f"  Total instruction words: {total}")
    print(f"  Unique (cat, group, opc_lo, brtype) tuples: {len(overall)}")
    print()

    print("Per-category breakdown:")
    print(f"  {'Category':<24s} {'Count':>8s} {'Pct':>7s}")
    for cat in sorted(by_cat):
        count = by_cat[cat]
        pct = 100.0 * count / total if total else 0
        name = CAT_NAMES.get(cat, f"cat{cat}")
        print(f"  {name:<24s} {count:>8d} {pct:>6.1f}%")
    print()

    print(f"Top {args.top} opcodes (overall):")
    print(f"  {'Mnemonic':<14s} {'Cat':>4s} {'Grp':>4s} {'OPC':>6s} {'BR':>4s} {'Count':>8s} {'Pct':>7s}")
    print(f"  {'-' * 60}")
    for (cat, group, opc_lo, brtype), count in overall.most_common(args.top):
        mnem = name_for((cat, group, opc_lo, brtype), names)
        pct = 100.0 * count / total if total else 0
        print(
            f"  {mnem:<14s} {cat:>4d} {group:>4d} 0b{opc_lo:04b} 0b{brtype:03b} "
            f"{count:>8d} {pct:>6.1f}%"
        )


if __name__ == "__main__":
    main()
