"""Sum tile counts by shape and compare them with a saved CSV."""

import argparse
import csv
import stat
import sys
from collections import Counter
from pathlib import Path


def csv_batches(directory):
    if not stat.S_ISDIR(directory.lstat().st_mode):
        raise ValueError("inputs/ must be a local directory")
    pending = [directory]
    while pending:
        for path in pending.pop().iterdir():
            mode = path.lstat().st_mode
            if stat.S_ISDIR(mode):
                pending.append(path)
            elif not stat.S_ISREG(mode):
                raise ValueError(f"expected a regular input file at {path.name!r}")
            elif path.name.endswith(".csv"):
                yield path


def tally(directory):
    counts = Counter()
    batches = sorted(csv_batches(directory))
    if not batches:
        raise ValueError("no CSV batches under inputs/")
    for batch in batches:
        with batch.open(encoding="utf-8", newline="") as stream:
            rows = csv.reader(stream, strict=True)
            if next(rows, []) != ["shape", "tiles"]:
                raise ValueError(f"{batch.name}: expected header shape,tiles")
            for shape, tiles in rows:
                if not shape or not tiles.isascii() or not tiles.isdecimal():
                    raise ValueError(f"{batch.name}: invalid data at line {rows.line_num}")
                counts[shape] += int(tiles)
    return [["shape", "total_tiles"]] + [
        [shape, str(counts[shape])] for shape in sorted(counts)
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare with the saved result")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    try:
        expected = tally(root / "inputs")
        if args.check:
            result = root / "evidence/result.csv"
            if result.parent.is_symlink() or not stat.S_ISREG(result.lstat().st_mode):
                raise ValueError("evidence/result.csv must be a local regular file")
            with result.open(encoding="utf-8", newline="") as stream:
                if list(csv.reader(stream, strict=True)) != expected:
                    print("FAIL: evidence/result.csv differs from the computed tally", file=sys.stderr)
                    return 1
            print(f"PASS: evidence/result.csv matches {len(expected) - 1} shape totals")
        else:
            sys.stdout.reconfigure(encoding="utf-8", newline="")
            csv.writer(sys.stdout).writerows(expected)
    except (OSError, ValueError, csv.Error) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
