"""Task suite for probing DeepSeek Flash 1017 reasoning-effort scaling.

Each task: prompt builder + deterministic grader. Tasks span the work a coding
agent actually does: exact-answer math, combinatorial counting, code debugging,
long-context lookup+join, tool orchestration planning, and spec-conflict spotting.
"""
import itertools
import json
import re

# ---------------------------------------------------------------- T1 arithmetic
T1 = {
    "id": "arith_multi_step",
    "prompt": (
        "A logistics desk processes a batch of 3 pallets. Each pallet holds 14 crates; "
        "each crate holds 9 boxes. 17 boxes were damaged and discarded before shipping. "
        "The remaining boxes are split evenly into 5 outbound trucks, and the leftover "
        "boxes (not enough to fill a truck equally) go to a spare truck. "
        "How many boxes ride in the spare truck?\n"
        "Answer with the integer only."
    ),
    "answer": (3 * 14 * 9 - 17) % 5,
}


def grade_t1(text, spec):
    nums = re.findall(r"-?\d+", text.replace(",", ""))
    return spec["answer"] in [int(n) for n in nums[-3:]]


# ------------------------------------------------------- T2 combinatorial count
def _count_strings(n=8):
    total = 0
    for s in itertools.product("ABC", repeat=n):
        if any(s[i] == s[i + 1] for i in range(n - 1)):
            continue
        if s.count("C") >= 2:
            total += 1
    return total


T2 = {
    "id": "combinatorics",
    "prompt": (
        "Consider all strings of length 8 over the alphabet {A, B, C}. "
        "Count those that contain no two adjacent identical letters AND contain at "
        "least two 'C' characters. Answer with the integer only."
    ),
    "answer": _count_strings(8),
}


def grade_t2(text, spec):
    nums = re.findall(r"-?\d+", text.replace(",", ""))
    return spec["answer"] in [int(n) for n in nums[-3:]]


# ------------------------------------------------------------- T3 code debugging
BUGGY = '''def merge_intervals(intervals):
    if not intervals:
        return []
    intervals.sort(key=lambda x: x[0])
    merged = [intervals[0]]
    for start, end in intervals[1:]:
        last_start, last_end = merged[-1]
        if start <= last_end:
            merged[-1] = (last_start, max(last_end, end))
        else:
            merged.append((start, end))
    return merged


def total_covered(intervals):
    total = 0
    for start, end in merge_intervals(intervals):
        total += end - start
    return total
'''

T3 = {
    "id": "code_debug",
    "prompt": (
        "This code is supposed to return the total length covered by a set of closed "
        "integer intervals, counting shared endpoints correctly (e.g. [(1,3),(3,5)] covers "
        "5 units). It undercounts. Find the single faulty line.\n\n"
        "```python\n" + BUGGY + "```\n"
        "Reply exactly in this format and nothing else:\n"
        "LINE: <1-based line number of the faulty line>\n"
        "FIX: <the corrected version of that one line, Python, no leading whitespace>"
    ),
    "answer_line": 18,  # `total += end - start`
}


def grade_t3(text, spec):
    m = re.search(r"LINE:\s*(\d+)", text)
    if not m:
        return False
    if int(m.group(1)) != spec["answer_line"]:
        return False
    fix = re.search(r"FIX:\s*(.+)", text)
    return bool(fix) and "+ 1" in fix.group(1)


# ------------------------------------------------------------ T4 long-context join
def build_log_context(n_lines=1400):
    rows = []
    for i in range(n_lines):
        hh = 3
        mm = i % 60
        ss = (i * 7) % 60
        shard = "s%d" % (i % 12)
        rows.append(
            "2026-12-0%dT%02d:%02d:%02dZ req-%05d shard=%s status=%d retry_count=%d"
            % (1 + (i // 500), hh, mm, ss, i, shard, 200 if i % 9 else 503, 0 if i % 13 else 1)
        )
    # the incident line
    rows[847] = "2026-12-02T03:47:11Z req-08842 shard=s7 status=503 retry_count=3"
    body = "\n".join(rows)
    cfg = (
        "## shard runtime config (timeout_ms)\n"
        + "\n".join("shard=s%d timeout_ms=%d" % (i, 1200 + 130 * i) for i in range(12))
    )
    return (
        "Below are two artifacts from a service: a request log and the shard runtime config.\n\n"
        "<<<LOG>>>\n" + body + "\n<<<END LOG>>>\n\n<<<CONFIG>>>\n" + cfg + "\n<<<END CONFIG>>>\n\n"
        "Question: the request that ended with retry_count=3 is served by one shard. "
        "What is that shard's timeout_ms in the config?\n"
        "Answer with the integer only."
    )


T4 = {"id": "longctx_join", "prompt": build_log_context(), "answer": 1200 + 130 * 7}


def grade_t4(text, spec):
    nums = re.findall(r"-?\d+", text.replace(",", ""))
    return spec["answer"] in [int(n) for n in nums[-3:]]


# ------------------------------------------------------------- T5 tool planning
TOOLS = """Available tools:
- search_flights(origin: str, dest: str, date: str)
- get_fare_rules(flight_id: str)  # returns refundable flag, change fee
- hold_seat(flight_id: str, passenger_id: str, seat_pref: str)  # 15 min hold
- pay_hold(hold_id: str, card_token: str)
- send_email(to: str, subject: str, body: str)"""

T5 = {
    "id": "tool_plan",
    "prompt": (
        "You are an agent with these tools:\n" + TOOLS + "\n\n"
        "Task: passenger P-8842 wants the cheapest *fully refundable* aisle seat on a "
        "nonstop morning flight SHA->PEK on 2026-12-12, paid with card token ct-91, and a "
        "confirmation email to p8842@example.com. Fares are only visible after calling "
        "search_flights; refundability is only visible after get_fare_rules. A seat must be "
        "held before payment.\n"
        "Output ONLY a JSON array of tool names in the exact order you would call them, "
        'e.g. ["search_flights", "get_fare_rules"]. No other text.'
    ),
    "answer": ["search_flights", "get_fare_rules", "hold_seat", "pay_hold", "send_email"],
}


def grade_t5(text, spec):
    m = re.search(r"\[.*\]", text, re.S)
    if not m:
        return False
    try:
        seq = json.loads(m.group(0))
    except Exception:
        return False
    seq = [str(x).strip() for x in seq]
    # allow repeated get_fare_rules (one per candidate fare), drop repeats
    dedup = []
    for x in seq:
        if not (x == "get_fare_rules" and dedup and dedup[-1] == x):
            dedup.append(x)
    return dedup == spec["answer"]


# ------------------------------------------------------- T6 constraint puzzle
T6 = {
    "id": "constraint_puzzle",
    "prompt": (
        "Six colleagues A, B, C, D, E, F sit in six seats numbered 1..6 left to right.\n"
        "1. A sits in neither seat 1 nor seat 6.\n"
        "2. B sits immediately to the left of C (B in seat k, C in seat k+1).\n"
        "3. D sits in an even-numbered seat.\n"
        "4. E and F sit next to each other.\n"
        "5. C sits in seat 5.\n"
        "6. F does not sit next to A.\n"
        "Give the seating order from seat 1 to seat 6.\n"
        "Reply exactly: ORDER: <six letters separated by spaces>"
    ),
    "answer": "F E A B C D",
}


def grade_t6(text, spec):
    m = re.search(r"ORDER:\s*([A-F](?:[\s,\-]*[A-F]){5})", text, re.I)
    if not m:
        return False
    letters = re.findall(r"[A-F]", m.group(1).upper())
    return " ".join(letters) == spec["answer"]


# ------------------------------------------------------------- T7 strict format
T7 = {
    "id": "json_extract",
    "prompt": (
        "Extract fields from this message into a JSON object with exactly these keys: "
        '{"order_id": str, "items": int, "currency": str, "refund_due": number, "deadline": "YYYY-MM-DD"}.\n\n'
        "Message: \"Hi, this is about order #A-77213. We shipped 4 items but you charged for 5. "
        "Please refund the difference of 39.50 euros by 2026-12-19 or I escalate.\"\n\n"
        "Output the JSON object only, no markdown fences, no commentary."
    ),
}


def grade_t7(text, spec):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return False
    try:
        d = json.loads(m.group(0))
    except Exception:
        return False
    return (
        str(d.get("order_id", "")).strip("# ").upper() in {"A-77213", "#A-77213"}
        and d.get("items") == 4
        and str(d.get("currency", "")).lower() in {"eur", "euro", "euros", "€"}
        and abs(float(d.get("refund_due", -1)) - 39.5) < 1e-6
        and d.get("deadline") == "2026-12-19"
    )


# --------------------------------------------------- H1 trace a program by hand
H1_CODE = """def h(n):
    x = 0
    for i in range(1, n + 1):
        if i % 4 == 0:
            x += i // 2
        elif i % 3 == 0:
            x -= i
        else:
            x += i
    return x
"""


def _h(n):
    x = 0
    for i in range(1, n + 1):
        if i % 4 == 0:
            x += i // 2
        elif i % 3 == 0:
            x -= i
        else:
            x += i
    return x


H1 = {
    "id": "program_trace",
    "prompt": (
        "Trace this Python function exactly as the interpreter would, without executing it.\n"
        "```python\n" + H1_CODE + "```\n"
        "What does h(57) return? Answer with the integer only."
    ),
    "answer": _h(57),
}


def grade_h1(text, spec):
    nums = re.findall(r"-?\d+", text.replace(",", ""))
    return spec["answer"] in [int(n) for n in nums[-3:]]


# --------------------------------------------------------- H2 DP counting problem
def _count_binary(n=18):
    # dp[i][run][zeros] counts strings of length i ending with run ones
    dp = {(0, 0): 1}
    for _ in range(n):
        nxt = {}
        for (run, zeros), v in dp.items():
            nxt[(0, zeros + 1)] = nxt.get((0, zeros + 1), 0) + v
            if run < 2:
                nxt[(run + 1, zeros)] = nxt.get((run + 1, zeros), 0) + v
        dp = nxt
    return sum(v for (run, zeros), v in dp.items() if zeros % 2 == 0)


H2 = {
    "id": "dp_count",
    "prompt": (
        "Count the binary strings of length 18 that contain no three consecutive 1s "
        "AND contain an even number of 0s (zero is even). "
        "Answer with the integer only."
    ),
    "answer": _count_binary(18),
}


def grade_h2(text, spec):
    nums = re.findall(r"-?\d+", text.replace(",", ""))
    return spec["answer"] in [int(n) for n in nums[-3:]]


TASKS = [
    (T1, grade_t1),
    (T2, grade_t2),
    (T3, grade_t3),
    (T4, grade_t4),
    (T5, grade_t5),
    (T6, grade_t6),
    (T7, grade_t7),
    (H1, grade_h1),
    (H2, grade_h2),
]
