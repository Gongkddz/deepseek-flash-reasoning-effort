"""Run the effort-scaling benchmark against DeepSeek Flash 1017 (Sail endpoint)."""
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tasks import TASKS  # noqa: E402

KEY = os.environ.get("OPENROUTER_API_KEY", "").strip()
if not KEY:
    raise SystemExit("Set OPENROUTER_API_KEY before running this harness.")
URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "@preset/ds-flash-cheap"
DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
OUT = os.path.join(DATA, "results.jsonl")
LOCK = threading.Lock()
PRICE_IN, PRICE_OUT = 0.02 / 1e6, 0.20 / 1e6


def call(prompt, effort, max_tokens=48000, retries=3):
    body = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "provider": {"order": ["Sail Research"], "allow_fallbacks": True},
        "usage": {"include": True},
    }
    body["reasoning"] = {"effort": effort}
    data = json.dumps(body).encode()
    last = None
    for attempt in range(retries):
        t0 = time.time()
        try:
            req = urllib.request.Request(
                URL,
                data=data,
                headers={
                    "Authorization": "Bearer " + KEY,
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://localhost",
                    "X-Title": "dsh-effort-bench",
                },
            )
            with urllib.request.urlopen(req, timeout=900) as r:
                d = json.load(r)
            dt = time.time() - t0
            u = d.get("usage") or {}
            det = u.get("completion_tokens_details") or {}
            msg = d["choices"][0]["message"]
            return {
                "ok": True,
                "content": msg.get("content") or "",
                "provider": d.get("provider"),
                "in": u.get("prompt_tokens") or 0,
                "out": u.get("completion_tokens") or 0,
                "reasoning": det.get("reasoning_tokens") or 0,
                "latency": dt,
            }
        except Exception as e:  # noqa: BLE001
            last = "%s: %s" % (type(e).__name__, e)
            time.sleep(2 + 3 * attempt)
    return {"ok": False, "error": last, "content": "", "in": 0, "out": 0,
            "reasoning": 0, "latency": 0.0}


def main():
    efforts = sys.argv[1].split(",") if len(sys.argv) > 1 else ["none", "low", "medium", "high", "max"]
    reps = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    only = sys.argv[3].split(",") if len(sys.argv) > 3 and sys.argv[3] else None
    jobs = []
    for spec, grader in TASKS:
        if only and spec["id"] not in only:
            continue
        for eff in efforts:
            for rep in range(reps):
                jobs.append((spec, grader, eff, rep))

    done = 0
    total = len(jobs)

    def work(job):
        nonlocal done
        spec, grader, eff, rep = job
        res = call(spec["prompt"], eff)
        row = {
            "task": spec["id"],
            "effort": eff,
            "rep": rep,
            "ok": res["ok"],
            "correct": bool(res["ok"] and grader(res["content"], spec)),
            "in": res["in"],
            "out": res["out"],
            "reasoning": res["reasoning"],
            "latency": round(res["latency"], 2),
            "provider": res.get("provider"),
            "cost": res["in"] * PRICE_IN + res["out"] * PRICE_OUT,
            "content": res["content"][:2000],
            "error": res.get("error"),
        }
        with LOCK:
            with open(OUT, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            done += 1
            print("[%3d/%3d] %-18s %-7s rep%d correct=%s out=%5d reason=%5d %.1fs"
                  % (done, total, spec["id"], eff, rep, row["correct"], res["out"],
                     res["reasoning"], res["latency"]), flush=True)
        return row

    if os.path.exists(OUT) and os.environ.get("BENCH_APPEND") != "1":
        os.rename(OUT, OUT + ".bak-%d" % int(time.time()))
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=10) as ex:
        list(ex.map(work, jobs))
    print("elapsed %.1f min" % ((time.time() - t0) / 60))


if __name__ == "__main__":
    main()
