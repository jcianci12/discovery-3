"""Compare raw state transitions in LilyGO rolling CSVs or SavvyCAN CSV.gz (offline)."""

import csv
import gzip
import sys
from collections import Counter, defaultdict
from pathlib import Path


def frames(path):
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt", newline="") as f:
        rows = csv.reader(f)
        rolling = next(rows)[0] == "trigger_time"
        for row in rows:
            if rolling:
                yield row[3], int(row[5], 16), bytes.fromhex(row[7])
            else:
                yield (
                    row[0],
                    int(row[1], 16),
                    bytes.fromhex("".join(row[6 : 6 + int(row[5])])),
                )


def analyse(path):
    states = defaultdict(Counter)
    previous = {}
    print(path.name)
    for t, k, d in frames(path):
        if k == 0x071C0AA0 and len(d) == 6:
            state = (d[2] >> 6, d[4] >> 4)
        elif k == 0x0BD5FDF0 and len(d) == 7:
            state = d[2:4].hex()
        elif k == 0x108CF1F0 and len(d) == 8:
            state = (d[1], d[3], d[6] & 0xEF)
        elif k == 0x17E012B0 and len(d) == 2:
            state = d.hex()
        elif k == 0x17D80420 and len(d) == 6:
            state = d[5] & 7
        elif k == 0x17ADBF70 and len(d) == 8:
            state = d[0]
        else:
            continue
        if (
            k in previous
            and previous[k][0] != state
            and len(t) >= 19
            and k != 0x17ADBF70
        ):
            print(f"{k:08X}", *previous[k][1:], "->", t, d.hex())
        states[k][state] += 1
        previous[k] = state, t, d.hex()
    for k, values in sorted(states.items()):
        print(f"{k:08X}", sum(values.values()), values.most_common(5))


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        analyse(Path(arg))
