import json
import os, time, urllib.request

KEY = os.environ.get("OPENROUTER_API_KEY", "").strip()
if not KEY:
    raise SystemExit("Set OPENROUTER_API_KEY before running this probe.")
URL = "https://openrouter.ai/api/v1/chat/completions"

def call(model, effort, prompt, maxtok=6000, provider=None):
    body = {"model": model, "messages":[{"role":"user","content":prompt}], "max_tokens": maxtok}
    if effort: body["reasoning"] = {"effort": effort}
    if provider: body["provider"] = {"order":[provider], "allow_fallbacks": False}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={
        "Authorization": f"Bearer {KEY}", "Content-Type":"application/json",
        "HTTP-Referer":"https://localhost","X-Title":"dsh-effort-bench"})
    t0=time.time()
    with urllib.request.urlopen(req, timeout=300) as r:
        d=json.load(r)
    dt=time.time()-t0
    u=d.get("usage",{}) or {}
    det=u.get("completion_tokens_details",{}) or {}
    msg=d["choices"][0]["message"]
    return {"model":d.get("model"),"provider":d.get("provider"),"lat":round(dt,1),
            "in":u.get("prompt_tokens"),"out":u.get("completion_tokens"),
            "reason":det.get("reasoning_tokens"),"text_len":len(msg.get("content") or ""),
            "content":(msg.get("content") or "")[:120]}

q = "A train leaves at 14:05 and travels for 3h47m, then waits 25 minutes, then travels 2h16m more. What time does it arrive? Answer with the time only."
for eff in ["none","low","medium","high","max"]:
    try:
        print(eff, call("@preset/ds-flash-cheap", eff, q))
    except Exception as e:
        print(eff, "ERR", e)

