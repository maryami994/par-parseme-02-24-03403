"""Print every json file under the data folder with its record count and the first record.
Usage:  python scripts/inspect_data.py        (send the output to the team chat)"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common import load_cfg  # noqa: E402
from src.data import load_file  # noqa: E402

root = sys.argv[1] if len(sys.argv) > 1 else load_cfg()["data_dir"]
files = sorted(glob.glob(os.path.join(root, "**", "*.json*"), recursive=True))
print(len(files), "json files under", root)
for p in files:
    try:
        rows = load_file(p)
    except Exception as e:  # noqa: BLE001
        print("\n", p, "-> could not read:", e)
        continue
    print("\n", p, "|", len(rows), "records")
    if rows:
        print(json.dumps(rows[0], ensure_ascii=False, indent=1)[:700])
