"""Hard code-generation tasks with hidden tests, run as a short repair loop.

Each (task, effort) run: the model writes a function, hidden tests score it, and
failed tests are fed back for up to 3 repair rounds. This measures both
first-shot quality and error-correction ability (i.e. agentic recovery), plus
the full token cost of the trajectory.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

KEY = os.environ.get("OPENROUTER_API_KEY", "").strip()
if not KEY:
    raise SystemExit("Set OPENROUTER_API_KEY before running this harness.")
URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "@preset/ds-flash-cheap"
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
OUT = os.path.join(DATA, "codegen_results.jsonl")
PRICE_IN, PRICE_OUT = 0.02 / 1e6, 0.20 / 1e6
LOCK = threading.Lock()

TASKS = []

TASKS.append({
    "id": "normalize_intervals",
    "prompt": (
        "Write a single Python function `normalize_intervals(intervals)` that takes a list of "
        "(start, end) integer tuples, possibly unsorted and overlapping, and returns a sorted "
        "list of tuples where every overlapping OR touching interval has been merged, e.g. "
        "(1,3) and (3,5) merge to (1,5). Containment is merged. The input must not be mutated. "
        "Return a list of tuples. Output ONLY the complete function, no tests, no prose."
    ),
    "entry": "normalize_intervals",
    "tests": [
        ("empty", "normalize_intervals([])", "[]"),
        ("single", "normalize_intervals([(5,7)])", "[(5, 7)]"),
        ("mixed", "normalize_intervals([(1,3),(2,6),(8,10),(15,18)])", "[(1, 6), (8, 10), (15, 18)]"),
        ("unsorted", "normalize_intervals([(10,12),(1,5),(3,8)])", "[(1, 8), (10, 12)]"),
        ("contained", "normalize_intervals([(1,5),(2,3)])", "[(1, 5)]"),
        ("touching", "normalize_intervals([(1,2),(2,3)])", "[(1, 3)]"),
        ("nested_many", "normalize_intervals([(1,10),(2,3),(4,5),(11,12)])", "[(1, 10), (11, 12)]"),
        ("input_immutable", "((lambda a: (normalize_intervals(a), a))([(3,4),(1,2)])[1])", "[(3, 4), (1, 2)]"),
    ],
})

TASKS.append({
    "id": "parse_duration",
    "prompt": (
        "Write a single Python function `parse_duration(s)` that converts a compact duration "
        "string into an integer number of seconds. Supported units are d, h, m, s, each may "
        "appear at most once, and they must appear in descending order with no spaces "
        "('1d2h3m4s', '2h', '45s', '0s'). A bare number with no unit is invalid. Invalid input "
        "raises ValueError. Output ONLY the complete function, no tests, no prose."
    ),
    "entry": "parse_duration",
    "tests": [
        ("seconds", "parse_duration('45s')", "45"),
        ("hours", "parse_duration('2h')", "7200"),
        ("full", "parse_duration('1d2h3m4s')", "93784"),
        ("min_sec", "parse_duration('1m30s')", "90"),
        ("zero", "parse_duration('0s')", "0"),
        ("dup_unit_raises", "parse_duration('1h1h')", "'RAISE'"),
        ("no_unit_raises", "parse_duration('30')", "'RAISE'"),
        ("wrong_order_raises", "parse_duration('1s2m')", "'RAISE'"),
        ("empty_raises", "parse_duration('')", "'RAISE'"),
    ],
})

TASKS.append({
    "id": "topo_order",
    "prompt": (
        "Write a single Python function `topo_order(n, edges)` returning the lexicographically "
        "smallest valid topological order of nodes 0..n-1 as a list, where edges is a list of "
        "(u, v) meaning u must come before v. If the graph has a cycle, raise ValueError. "
        "Duplicate edges may appear. Output ONLY the complete function, no tests, no prose."
    ),
    "entry": "topo_order",
    "tests": [
        ("empty", "topo_order(2, [])", "[0, 1]"),
        ("diamond", "topo_order(4, [(0,1),(0,2),(1,3),(2,3)])", "[0, 1, 2, 3]"),
        ("roots", "topo_order(3, [(2,0),(2,1)])", "[2, 0, 1]"),
        ("cycle_raises", "topo_order(3, [(0,1),(1,2),(2,0)])", "'RAISE'"),
        ("gaps", "topo_order(5, [(1,3),(1,2),(3,4)])", "[0, 1, 2, 3, 4]"),
        ("chain", "topo_order(4, [(3,1),(1,2)])", "[0, 3, 1, 2]"),
        ("dupe_edges", "topo_order(3, [(0,1),(0,1),(1,2)])", "[0, 1, 2]"),
    ],
})

TASKS.append({
    "id": "allocate_cents",
    "prompt": (
        "Write a single Python function `allocate(amount_cents, weights)` that splits an integer "
        "amount of cents proportionally to non-negative integer weights using the largest "
        "remainder method: every share is floor(amount*w/total), remaining cents go one each to "
        "the largest fractional remainders, and ties are broken by the lower index. Each "
        "returned share must be an int and the shares must sum exactly to amount_cents. If all "
        "weights are zero, split as evenly as possible with the leftover cents going to the "
        "lowest indices. Return a list of ints of the same length as weights. "
        "Output ONLY the complete function, no tests, no prose."
    ),
    "entry": "allocate",
    "tests": [
        ("even3", "allocate(100, [1,1,1])", "[34, 33, 33]"),
        ("weighted", "allocate(1000, [1,2,3])", "[167, 333, 500]"),
        ("zero_amount", "allocate(0, [1,1])", "[0, 0]"),
        ("small", "allocate(5, [1,1,1])", "[2, 2, 1]"),
        ("zero_weight", "allocate(100, [1,0,3])", "[25, 0, 75]"),
        ("all_zero", "allocate(5, [0,0,0])", "[2, 2, 1]"),
        ("single", "allocate(7, [5])", "[7]"),
    ],
})

TASKS.append({
    "id": "count_avoid_101",
    "prompt": (
        "Write a single Python function `count_strings(n)` returning the number of binary "
        "strings of length n that avoid the substring '101', modulo 1_000_000_007. "
        "n can be as large as 10**9, so the implementation must run in O(log n) time "
        "(plain O(n) looping will time out). Output ONLY the complete function, no tests, no prose."
    ),
    "entry": "count_strings",
    "tests": [
        ("n1", "count_strings(1)", "2"),
        ("n2", "count_strings(2)", "4"),
        ("n3", "count_strings(3)", "7"),
        ("n5", "count_strings(5)", "24"),
        ("n_huge", "count_strings(10**9)", "2"),
    ],
})

HARNESS = r"""
import json, sys
src = open(r"__FILE__", encoding="utf-8").read()
ns = {}
results = []
try:
    exec(compile(src, "<model>", "exec"), ns)
except Exception as e:
    print(json.dumps({"setup_error": f"{type(e).__name__}: {e}", "results": []}))
    sys.exit(0)
CASES = __CASES__
for name, expr, expected in CASES:
    try:
        got = eval(expr, ns)
        ok = repr(got) == expected
        results.append({"name": name, "ok": ok, "got": repr(got)[:200], "want": expected})
    except Exception as e:
        ok = expected == "'RAISE'" and isinstance(e, ValueError)
        results.append({"name": name, "ok": ok, "got": f"{type(e).__name__}: {e}"[:200], "want": expected})
print(json.dumps({"setup_error": None, "results": results}))
"""


def extract_code(text):
    m = re.search(r"```(?:python)?\s*(.*?)```", text, re.S)
    return (m.group(1) if m else text).strip()


def score_code(code, tests, entry):
    with tempfile.TemporaryDirectory() as d:
        fp = os.path.join(d, "mod.py")
        with open(fp, "w", encoding="utf-8") as f:
            f.write(code)
        hp = os.path.join(d, "harness.py")
        src = HARNESS.replace('r"__FILE__"', repr(fp)).replace("__CASES__", repr([list(t) for t in tests]))
        with open(hp, "w", encoding="utf-8") as f:
            f.write(src)
        try:
            p = subprocess.run([sys.executable, hp], capture_output=True, text=True, timeout=20)
            d2 = json.loads(p.stdout.strip().splitlines()[-1])
        except Exception as e:  # noqa: BLE001
            return 0.0, ["harness error: %s" % e], None
    res = d2["results"]
    if d2.get("setup_error"):
        return 0.0, ["setup error: " + d2["setup_error"]], None
    passed = sum(1 for r in res if r["ok"])
    fails = ["%s: got %s want %s" % (r["name"], r["got"], "<hidden>" if r["name"] == "n_huge" else r["want"])
             for r in res if not r["ok"]]
    return passed / len(res), fails, res


def call(messages, effort, max_tokens=16000, retries=3):
    body = {
        "model": MODEL,
        "messages": messages,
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
            req = urllib.request.Request(URL, data=data, headers={
                "Authorization": "Bearer " + KEY,
                "Content-Type": "application/json",
                "HTTP-Referer": "https://localhost",
                "X-Title": "dsh-effort-codegen"})
            with urllib.request.urlopen(req, timeout=900) as r:
                d = json.load(r)
            u = d.get("usage") or {}
            det = u.get("completion_tokens_details") or {}
            return {
                "ok": True,
                "content": d["choices"][0]["message"].get("content") or "",
                "in": u.get("prompt_tokens") or 0,
                "out": u.get("completion_tokens") or 0,
                "reasoning": det.get("reasoning_tokens") or 0,
                "latency": time.time() - t0,
            }
        except Exception as e:  # noqa: BLE001
            last = "%s: %s" % (type(e).__name__, e)
            time.sleep(2 + 3 * attempt)
    return {"ok": False, "error": last, "content": "", "in": 0, "out": 0, "reasoning": 0, "latency": 0.0}


def run_one(task, effort, max_rounds=4):
    msgs = [{"role": "user", "content": task["prompt"]}]
    tin = tout = treason = 0
    lat = 0.0
    rounds = 0
    score = 0.0
    for r in range(max_rounds):
        res = call(msgs, effort)
        rounds += 1
        lat += res["latency"]
        tin += res["in"]
        tout += res["out"]
        treason += res["reasoning"]
        if not res["ok"]:
            break
        code = extract_code(res["content"])
        score, fails, _ = score_code(code, task["tests"], task["entry"])
        if score >= 1.0:
            break
        msgs.append({"role": "assistant", "content": res["content"]})
        msgs.append({"role": "user", "content":
                     "Hidden tests failed (%d/%d passing).\n%s\n\nReturn the complete corrected "
                     "function only, no prose." % (
                         len(task["tests"]) - len(fails), len(task["tests"]), "\n".join(fails))})
    return {
        "task": task["id"],
        "effort": effort,
        "rounds": rounds,
        "score": score,
        "in": tin,
        "out": tout,
        "reasoning": treason,
        "latency": round(lat, 1),
        "cost": tin * PRICE_IN + tout * PRICE_OUT,
    }


def main():
    efforts = sys.argv[1].split(",") if len(sys.argv) > 1 else ["none", "low", "medium", "high", "max"]
    reps = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    only = sys.argv[3].split(",") if len(sys.argv) > 3 and sys.argv[3] else None
    tasks = [t for t in TASKS if not only or t["id"] in only]
    jobs = [(t, e, r) for t in tasks for e in efforts for r in range(reps)]
    if os.path.exists(OUT) and os.environ.get("BENCH_APPEND") != "1":
        os.rename(OUT, OUT + ".bak-%d" % int(time.time()))
    done = 0

    def work(job):
        nonlocal done
        t, e, r = job
        row = run_one(t, e)
        row["rep"] = r
        with LOCK:
            with open(OUT, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
            done += 1
            print("[%2d/%2d] %-19s %-6s rep%d score=%.2f rounds=%d out=%5d reason=%5d $%.4f"
                  % (done, len(jobs), row["task"], e, r, row["score"], row["rounds"],
                     row["out"], row["reasoning"], row["cost"]), flush=True)

    import concurrent.futures as cf
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(work, jobs))


if __name__ == "__main__":
    main()
