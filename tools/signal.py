"""Reproduce the educational chart data from LIGO's public Figure 1 archive.

Run 'python3 -m tools.signal /path/to/Fig1_Data.zip' from the repository root.
https://dcc.ligo.org/LIGO-G1600204-v6/public
"""

import json
import sys
from zipfile import ZipFile

from .records import ROOT, require

SOURCE = "https://dcc.ligo.org/LIGO-G1600204-v6/public"
SERIES = {"hanford": "H", "livingston": "L", "aligned": "shifted-inverted-H"}


def extract(archive):
    series = {}
    for name, suffix in SERIES.items():
        member = "Fig1_Data/fig1-observed-" + suffix + ".txt"
        require(archive.getinfo(member).file_size < 200000, "unexpected source size")
        rows = [tuple(map(float, r.split())) for r in archive.read(member).splitlines()]
        require(len(rows) == 3441, "unexpected sample count")
        start = rows[0][0]
        for i, (t, y) in enumerate(rows):
            require(abs(t - start - i / 16384) < 1e-9 and abs(y) < 2, "unexpected sample")
        # The public series is already band limited to 35–350 Hz. Keep every
        # fourth point at 4096 Hz. Preserve the distinct start for aligned H1.
        series[name] = {
            "startSeconds": round(start, 12),
            "values": [round(row[1], 5) for row in rows[::4]],
        }
    return {
        "source": SOURCE,
        "epoch": "2015-09-14T09:50:45Z",
        "strainUnit": 1e-21,
        "samplesPerSecond": 4096,
        "series": series,
    }


if __name__ == "__main__":
    with ZipFile(sys.argv[1]) as archive:
        result = extract(archive)
    (ROOT / "site/assets/gw150914.json").write_text(
        json.dumps(result, separators=(",", ":")) + "\n", encoding="utf-8"
    )
