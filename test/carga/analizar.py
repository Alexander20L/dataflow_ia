"""Resume los resultados de la prueba de carga (resultados/*.json) en metricas.json."""

import collections
import json
import os
import statistics

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "resultados")


def pctl(values, q):
    if not values:
        return None
    v = sorted(values)
    k = (len(v) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def summary(recs, secs):
    ms = [r["ms"] for r in recs]
    st = collections.Counter(str(r["s"]) for r in recs)
    ok = [r["ms"] for r in recs if r["s"] == 200]
    return {
        "n": len(recs), "rps": round(len(recs) / secs, 1) if secs else None,
        "ok": st.get("200", 0), "status": dict(st),
        "err_pct": round(100 * (len(recs) - st.get("200", 0)) / len(recs), 2) if recs else 0,
        "p50": pctl(ok, .5), "p90": pctl(ok, .9), "p95": pctl(ok, .95), "p99": pctl(ok, .99),
        "max": max(ok) if ok else None, "mean": statistics.fmean(ok) if ok else None,
        "all_p95": pctl(ms, .95),
    }


def resources(samples):
    out = {}
    for c in ("api", "worker", "postgres", "web"):
        s = [x for x in samples if x["c"] == c]
        if s:
            out[c] = {"cpu_max": max(x["cpu"] for x in s), "cpu_mean": round(statistics.fmean(x["cpu"] for x in s), 1),
                      "mem_max": max(x["mem_mb"] for x in s), "mem_first": s[0]["mem_mb"], "mem_last": s[-1]["mem_mb"]}
    return out


def main():
    M = {}
    for f in sorted(os.listdir(RES)):
        if not f.endswith(".json"):
            continue
        name = f[:-5]
        d = json.load(open(os.path.join(RES, f), encoding="utf-8"))
        m = {"meta": d["meta"]}
        if "recs" in d and d["recs"] and "l" in d["recs"][0]:
            recs = d["recs"]
            total = sum(s for _, s in d["meta"]["stages"])
            m["total"] = summary(recs, total)
            m["by_label"] = {lab: summary([r for r in recs if r["l"] == lab], total)
                             for lab in sorted({r["l"] for r in recs})}
            if len(d["marks"]) > 1:
                m["steps"] = []
                for mk in d["marks"]:
                    rr = [r for r in recs if mk["desde"] <= r["t"] < mk["hasta"]]
                    m["steps"].append({"usuarios": mk["usuarios"], **summary(rr, mk["hasta"] - mk["desde"])})
            win = 30 if total >= 300 else 10
            m["windows"] = []
            for a in range(0, int(total), win):
                rr = [r for r in recs if a <= r["t"] < a + win]
                if rr:
                    s = summary(rr, win)
                    m["windows"].append({"t": a, "p50": s["p50"], "p95": s["p95"], "rps": s["rps"], "err": s["err_pct"]})
        elif "res" in d:
            m["uploads"] = d["res"]
        else:
            m["logins"] = d["recs"]
        if d.get("stats"):
            m["resources"] = resources(d["stats"])
            m["series"] = d["stats"]
        M[name] = m
    json.dump(M, open(os.path.join(HERE, "metricas.json"), "w", encoding="utf-8"), indent=1)
    for k, m in M.items():
        t = m.get("total")
        if t:
            print(k, t["n"], "pet", t["rps"], "rps", "err%", t["err_pct"], t["status"], "p50/p95/p99",
                  [round(x) if x else x for x in (t["p50"], t["p95"], t["p99"], t["max"])])
            for s in m.get("steps", []):
                print("   ", s["usuarios"], "us", s["rps"], "rps", s["status"], "p95", round(s["p95"] or 0))
        if "uploads" in m:
            print(k, m["meta"], [(u["i"], u["status"], u.get("start_s"), u.get("end_s"), u.get("states")) for u in m["uploads"]])
        if "logins" in m:
            print(k, collections.Counter((r["s"], r["code"]) for r in m["logins"]),
                  "ms", sorted(r["ms"] for r in m["logins"]))
        if "resources" in m:
            print("   rec", {c: (v["cpu_max"], v["mem_first"], v["mem_max"], v["mem_last"]) for c, v in m["resources"].items()})


if __name__ == "__main__":
    main()
