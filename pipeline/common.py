import gzip
import json
import math
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = Path(os.environ.get("MERIDIAN_STATE", ROOT / "state"))
OUT = Path(os.environ.get("MERIDIAN_OUT", ROOT / "web" / "public" / "data"))
FAILED = []


def fail(key, stage, err):
    FAILED.append({"key": key, "stage": stage, "error": str(err)[:300]})
    print(f"[fail] {stage} {key}: {str(err)[:200]}", file=sys.stderr)


def retry(fn, tries=4, base=15, what=""):
    for i in range(tries):
        try:
            return fn()
        except Exception as e:
            if i == tries - 1:
                raise
            wait = base * 2**i
            print(f"[retry] {what} {type(e).__name__}: {str(e)[:120]} - waiting {wait}s", file=sys.stderr)
            time.sleep(wait)


def chunks(xs, n):
    return [xs[i : i + n] for i in range(0, len(xs), n)]


def rnd(x):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return None
    return round(float(x), 2 if abs(x) >= 1 else 4)


def fid(key):
    return key.replace(":", "_")


def write_gz(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    path.write_bytes(gzip.compress(data, 9, mtime=0))
    return len(data)


def load_json(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def save_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))
    tmp.replace(path)
