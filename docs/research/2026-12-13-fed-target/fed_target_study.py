"""The Fed policy rate as the FOMC target: run once, per docs/FED_POLICY_RATE_TIMING.md."""

import asyncio
import importlib.util
import json
import os
import sqlite3
import sys
import urllib.request
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from investment.db.sqlite import InvestmentDB
from investment.market import derivatives
from investment.mechanical import invariants as production

HERE = Path(__file__).parent
BENCH = HERE.parent / "2026-10-05-verdict-calibration" / "bench.py"
spec = importlib.util.spec_from_file_location("bench", BENCH)
bench = importlib.util.module_from_spec(spec)
sys.modules["bench"] = bench
spec.loader.exec_module(bench)
inv = bench.inv

LIVE = Path.home() / "data/investment/investment.db"
COPY = Path(sys.argv[1])  # a scratch path for the candidate database
PRISTINE = COPY.with_name("pristine.db")  # the live database, copied unchanged
LAG_DAYS = 2
LOOKBACK = 30
INTEGRATED = "01M326ZB100SYNVEKGD1433EWT"
EQUITIES = {
    "handle": "asset-class:equities",
    "metric": "return",
    "method": "cross_class",
    "direction": "outperform",
}
IRX = {"signal": "irx", "feature": "speed", "op": "<", "value": 0.0}
GROWTH = {"signal": "growth", "feature": "speed", "op": ">", "value": 0.0}
CUT = {"signal": "fed_funds", "feature": "speed", "op": "<", "value": -0.20}
NO_CUT = {"signal": "fed_funds", "feature": "speed", "op": ">=", "value": -0.20}
H = {"H0": [IRX, GROWTH], "H1": [CUT, GROWTH], "H2": [IRX, GROWTH, NO_CUT], "H3": [CUT]}


def fred(series_id: str) -> pd.Series:
    url = (
        "https://api.stlouisfed.org/fred/series/observations?series_id="
        f"{series_id}&api_key={os.environ['FRED_API_KEY']}&file_type=json"
    )
    with urllib.request.urlopen(url, timeout=60) as r:
        obs = json.load(r)["observations"]
    s = pd.Series({pd.Timestamp(o["date"]): float(o["value"]) for o in obs if o["value"] != "."})
    return s.sort_index()


def target_series() -> pd.Series:
    """DFEDTAR until 2008-12-15, the range's midpoint after; dated +LAG_DAYS."""
    old = fred("DFEDTAR")
    mid = ((fred("DFEDTARL") + fred("DFEDTARU")) / 2).dropna()
    s = pd.concat([old[old.index < mid.index[0]], mid]).sort_index()
    s.index = s.index + timedelta(days=LAG_DAYS)
    return s


def stored_policy(path: Path) -> pd.Series:
    with sqlite3.connect(path) as c:
        rows = c.execute(
            "SELECT ts, level FROM market_data WHERE ticker='fed_funds_policy' ORDER BY ts"
        ).fetchall()
    return pd.Series({pd.Timestamp(t): v for t, v in rows})


def timing(target: pd.Series, policy: pd.Series) -> dict:
    t = target[target.index >= "1991-01-01"]
    changes = t[t.diff().abs() > 1e-9]
    lags = []
    for when, new in changes.items():
        old = t[t.index < when].iloc[-1]
        half = old + (new - old) / 2
        after = policy[policy.index >= when]
        moved = after[(after - half) * np.sign(new - old) >= 0]
        if not moved.empty:
            lags.append((moved.index[0] - when).days)
    a = np.array(lags)
    return {
        "changes": len(changes),
        "matched": len(a),
        "median": float(np.median(a)),
        "p90": float(np.percentile(a, 90)),
        "max": int(a.max()),
    }


def copy_live(path: Path) -> None:
    src = sqlite3.connect(LIVE.resolve().as_uri() + "?mode=ro", uri=True)
    dst = sqlite3.connect(path)
    src.backup(dst)
    src.close()
    dst.close()


def write_candidate(target: pd.Series) -> None:
    copy_live(COPY)
    deriv = derivatives.compute_derivatives(target, "fed_funds_policy", LOOKBACK)
    deriv = deriv.astype(object).where(pd.notna(deriv), None)
    dst = sqlite3.connect(COPY)
    with dst:
        dst.execute("DELETE FROM market_data WHERE ticker='fed_funds_policy'")
        dst.executemany(
            "INSERT INTO market_data (ticker, asset_class, currency, ts, level, speed,"
            " acceleration)"
            " VALUES ('fed_funds_policy', 'MACRO', 'USD', ?, ?, ?, ?)",
            [
                (ts.date().isoformat(), r["level"], r["speed"], r["acceleration"])
                for ts, r in deriv.iterrows()
            ],
        )
    dst.close()


async def production_records(path: Path) -> dict[str, dict]:
    """DEVIATION (2026-12-13, after the first run stopped on its guard): the
    bench reproduces production for cross-class claims only; on the corpus
    invariant, an ABSOLUTE claim, it read 25/50 against a stored 7/22. Those
    invariants are measured by production's own maturation on a copy."""
    db = InvestmentDB(path)
    try:
        rows = await db.query("SELECT * FROM invariant WHERE condition LIKE '%fed_funds%'")
        inputs = await production._load_measurement_inputs(db, rows)
        out = {}
        for row in rows:
            r = await production._mature_one(db, row, inputs, True)
            decided = r.confirmations + r.infirmations
            out[r.invariant_id] = {
                "decided": decided,
                "confirmed": r.confirmations,
                "neutral": r.neutral,
                "rate": round(r.confirmations / decided, 3) if decided else None,
                "status": r.status,
                "stored": (
                    int(row["confirmation_count"]),
                    int(row["confirmation_count"]) + int(row["infirmation_count"]),
                ),
            }
    finally:
        await db.close()
    return out


async def rows_for(path: Path) -> dict[str, dict]:
    snap = bench.ReadOnlySnapshot(path)
    try:
        integrated = (await snap.query("SELECT * FROM invariant WHERE id=:i", i=INTEGRATED))[0]
        corpus = await snap.query("SELECT * FROM invariant WHERE condition LIKE '%fed_funds%'")
        rows = {
            hid: {
                **integrated,
                "id": hid,
                "condition": json.dumps(c),
                "effect": json.dumps(EQUITIES),
            }
            for hid, c in H.items()
        }
        rows.update({r["id"]: r for r in corpus})
        inputs = await inv._load_measurement_inputs(snap, list(rows.values()))
    finally:
        snap.close()
    return rows, inputs


def measure(path: Path) -> dict:
    rows, inputs = asyncio.run(rows_for(path))
    horizon = inputs.horizon.days
    out = {}
    for rid, row in rows.items():
        p = bench.build_protocol(row, (0, 0), inputs)
        if isinstance(p, str):
            raise SystemExit(f"{rid}: no protocol — {p}")
        o = bench.record(p, 0, horizon)
        rule = bench.adopted_rule(p.null_rate)
        out[rid] = {
            "decided": len(o),
            "confirmed": int(o.sum()),
            "rate": round(float(o.mean()), 3) if len(o) else None,
            "null": round(p.null_rate, 3),
            "status": bench.STATUS_NAMES[bench.read_record(rule, o[: bench.MAX_DECIDED])[1]],
            "stored": (
                int(row["confirmation_count"]),
                int(row["confirmation_count"]) + int(row["infirmation_count"]),
            )
            if rid not in H
            else None,
        }
    return out


target = target_series()
m1_current = timing(target, stored_policy(LIVE))
print("M1 current:", m1_current)
current = measure(LIVE)
if (current["H0"]["confirmed"], current["H0"]["decided"]) != (46, 69):
    raise SystemExit(f"guard: H0 measured {current['H0']}, stored 46/69")
copy_live(PRISTINE)
current.update(asyncio.run(production_records(PRISTINE)))
for rid, r in current.items():
    if r.get("stored") and r["stored"] != (r["confirmed"], r["decided"]):
        raise SystemExit(
            f"guard: {rid} measured {r['confirmed']}/{r['decided']}, stored {r['stored']}"
        )
print("guard passed")
write_candidate(target)
m1_target = timing(target, stored_policy(COPY))
candidate = measure(COPY)
candidate.update(asyncio.run(production_records(COPY)))
result = {
    "m1": {"current": m1_current, "target": m1_target},
    "m2": {rid: {"current": current[rid], "target": candidate[rid]} for rid in current},
}
print(json.dumps(result, indent=1))
(HERE / "results").mkdir(exist_ok=True)
(HERE / "results" / "fed_target.json").write_text(json.dumps(result, indent=2))
