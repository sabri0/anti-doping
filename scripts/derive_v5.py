#!/usr/bin/env python3
"""Supplementary Software 1. Analytical derivations; reads archived outputs only
and measures nothing.

No contract, network, driver or measurement is involved. The values are
derived from what release 2.0 of the artefact already archives:

  1. The effect of the R5 guard against a reading of Code Art. 3.2.3, by
     enumerating Table 1 with and without the guard. The enumeration reproduces
     the repository's own formalisation statistics first, and stops if it does
     not, so the derived counts rest on the same table the contract implements.
  2. Completeness and overlap of the decision table in our earlier HIPAA work
     (Barbaria et al., Healthcare 13, 2594, 2025, Table 2), as published.
  3. Sensitivity of the operational-demand estimate to the transactions per
     sample and to the peak-hour concentration, from the measured capacities.
  4. A cost estimate for the distributed evaluation the study did not run,
     from the measured duration of each configuration's run.

To run, from the repository root (release 2.1, scripts/derive_v5.py): first
run scripts/analyse-evaluation.py, which writes manuscript-build/numbers_auto.json
from the archived measurement output; then run this file. It prints every
derived value and writes manuscript-build/numbers_v5.json. It finds the
repository root itself, so it can sit in scripts/ or in manuscript-build/.
Python 3.9 or later; standard library only.

Usage:  python scripts/derive_v5.py
"""

import datetime
import itertools
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROOT = next(p for p in (HERE, *HERE.parents) if (p / "docs" / "formalisation-statistics.json").exists())
OUT_DIR = ROOT / "manuscript-build"
AUTO = json.loads((OUT_DIR / "numbers_auto.json").read_text(encoding="utf8"))
STATS = json.loads((ROOT / "docs" / "formalisation-statistics.json").read_text(encoding="utf8"))

out = {}

# --------------------------------------------------------------------------
# 1. Table 1 with and without the R5 guard
# --------------------------------------------------------------------------

ACCRED = ("verified", "pending", "unverified")


def vectors():
    for q1, q2, q3, q4, q5, q6, q7 in itertools.product(
            (True, False), ACCRED, (True, False), (True, False), (True, False), (True, False), (True, False)):
        yield dict(q1=q1, q2=q2, q3=q3, q4=q4, q5=q5, q6=q6, q7=q7)


# Rows as first specified (no precedence, no R2b, no default), and as implemented.
FIRST = {
    "R5": lambda v: not v["q7"],
    "R1": lambda v: v["q1"] and v["q2"] == "verified",
    "R2": lambda v: v["q1"] and v["q2"] == "pending",
    "R3": lambda v: v["q3"] and v["q4"],
    "R4": lambda v: v["q5"] and v["q6"],
}
IMPLEMENTED = [  # precedence order of Table 1
    ("R5_PROCESS_INVALIDATED", FIRST["R5"]),
    ("R1_AAF_CONFIRMED", FIRST["R1"]),
    ("R2_AAF_PENDING_REVIEW", FIRST["R2"]),
    ("R2B_ANALYSIS_REJECTED", lambda v: v["q1"] and v["q2"] == "unverified"),
    ("R3_ABP_ALERT_INITIATED", FIRST["R3"]),
    ("R4_WHEREABOUTS_ADRV", FIRST["R4"]),
]


def decide(v, rules):
    hits = [rid for rid, f in rules if f(v)]
    return (hits[0] if hits else "R0_NO_ACTION"), hits[1:]


V = list(vectors())
assert len(V) == STATS["vectors"] == 192

# Reproduce the archived statistics before deriving anything from the replica.
unmatched = sum(1 for v in V if not any(f(v) for f in FIRST.values()))
multi = sum(1 for v in V if sum(f(v) for f in FIRST.values()) >= 2)
outcomes, retained = {}, 0
for v in V:
    first, rest = decide(v, IMPLEMENTED)
    outcomes[first] = outcomes.get(first, 0) + 1
    retained += bool(rest)
assert unmatched == STATS["firstSpecification"]["unmatched"], unmatched
assert multi == STATS["firstSpecification"]["multiplyMatched"], multi
assert outcomes == STATS["implemented"]["outcomes"], outcomes
assert retained == STATS["implemented"]["vectorsWithRetainedConcurrentMatches"], retained

# The variant: no guard; a custody departure is recorded and referred for review,
# and the vector takes the outcome the remaining rows give it (Code Art. 3.2.3:
# a departure does not invalidate the result; the burden shifts to the ADO).
WITHOUT_GUARD = IMPLEMENTED[1:]
guarded = [v for v in V if not v["q7"]]
alt = {}
for v in guarded:
    first, _ = decide(v, WITHOUT_GUARD)
    alt[first] = alt.get(first, 0) + 1
guard_retained = sum(1 for v in guarded if decide(v, IMPLEMENTED)[1])
out["R5_GUARD_N"] = str(len(guarded))
out["R5_ALT_R1"] = str(alt.get("R1_AAF_CONFIRMED", 0))
out["R5_ALT_FINDING"] = str(sum(alt.get(k, 0) for k in
                                ("R1_AAF_CONFIRMED", "R2_AAF_PENDING_REVIEW", "R2B_ANALYSIS_REJECTED")))
out["R5_ALT_R0"] = str(alt.get("R0_NO_ACTION", 0))
out["R5_RETAINED"] = str(guard_retained)
out["R5_ALT_BREAKDOWN"] = ", ".join(
    f"{k.split('_')[0].replace('R2B', 'R2b')} {alt[k]}" for k in
    ("R1_AAF_CONFIRMED", "R2_AAF_PENDING_REVIEW", "R2B_ANALYSIS_REJECTED",
     "R3_ABP_ALERT_INITIATED", "R4_WHEREABOUTS_ADRV", "R0_NO_ACTION") if alt.get(k))

# --------------------------------------------------------------------------
# 2. Barbaria et al. 2025, Table 2 ("Pseudo-code: HIPAA authorization to use PHI")
# --------------------------------------------------------------------------
# Eleven yes/no conditions Q001-Q011; three rows, as published:
#   GRANTED  (Q001 or Q002) and Q003
#   GRANTED  (Q001 or Q002) and not Q003 and waiver (Q004-Q006 NO, Q007-Q011 YES)
#   DENIED   (Q001 or Q002) and not Q003 and not waiver


def waiver(q):
    return (not q[4] and not q[5] and not q[6]) and all(q[i] for i in range(7, 12))


B25_ROWS = [
    lambda q: (q[1] or q[2]) and q[3],
    lambda q: (q[1] or q[2]) and not q[3] and waiver(q),
    lambda q: (q[1] or q[2]) and not q[3] and not waiver(q),
]
b_vectors = [dict(zip(range(1, 12), bits)) for bits in itertools.product((True, False), repeat=11)]
b_hits = [sum(f(q) for f in B25_ROWS) for q in b_vectors]
out["B25_VECTORS"] = f"{len(b_vectors):,}"
out["B25_UNMATCHED"] = str(sum(1 for h in b_hits if h == 0))
out["B25_UNMATCHED_PCT"] = f"{100 * sum(1 for h in b_hits if h == 0) / len(b_vectors):.0f}"
out["B25_MULTI"] = str(sum(1 for h in b_hits if h >= 2))

# --------------------------------------------------------------------------
# 3. Operational-demand sensitivity
# --------------------------------------------------------------------------
PER_SAMPLE = ["initiateSampleCustody", "acknowledgeSampleCollection", "proposeCustodyTransfer",
              "acceptCustodyTransfer", "recordSampleAnalysisResult", "triggerResultsManagement"]
STAND_INS = [("validateConsent", "the consent decision (fastest write)"),
             ("recordWhereaboutsStatus", "the whereabouts record"),
             ("triggerResultsManagement", "results management (slowest write)")]
SAMPLES_PER_YEAR = 330_000
CONCENTRATIONS = [0.005, 0.01, 0.02]


def cap(k, op):
    return float(AUTO[f"CAPM_{k}_{op}"])


def samples_per_s(k, extra_tx=0, stand_in=None):
    t = sum(1 / cap(k, o) for o in PER_SAMPLE)
    if extra_tx:
        t += extra_tx / cap(k, stand_in)
    return 1 / t


peaks = {c: SAMPLES_PER_YEAR * c / 3600 for c in CONCENTRATIONS}
rows = []
for k in ("K1", "K2", "K3"):
    base = samples_per_s(k)
    rows.append([k, "6 measured writes per sample (as in the main text)", f"{base:.2f}"]
                + [f"{base / peaks[c]:.1f}×" for c in CONCENTRATIONS])
    for op, label in STAND_INS:
        s = samples_per_s(k, 24, op)
        rows.append([k, f"30 per sample: the 6 writes plus 24 at the capacity of {label}", f"{s:.2f}"]
                    + [f"{s / peaks[c]:.1f}×" for c in CONCENTRATIONS])
out["S14_HEADER"] = ["Configuration", "Transactions per sample", "Samples s⁻¹ (estimate)"] + [
    f"Margin over peak, {c * 100:g}% of annual volume in the busiest hour ({peaks[c]:.2f} samples s⁻¹)"
    for c in CONCENTRATIONS]
out["S14_ROWS"] = rows
for k in ("K2", "K3"):
    vals = [samples_per_s(k, 24, op) for op, _ in STAND_INS]
    out[f"SAMPLES30_{k}_LO"] = f"{min(vals):.2f}"
    out[f"SAMPLES30_{k}_HI"] = f"{max(vals):.2f}"
out["PEAK_SAMPLES_LO"] = f"{peaks[0.005]:.2f}"
out["PEAK_SAMPLES_HI"] = f"{peaks[0.02]:.2f}"

# --------------------------------------------------------------------------
# 4. Cost of the distributed evaluation not run
# --------------------------------------------------------------------------
# Price inputs, stated so they can be replaced: on-demand rate of a 4-vCPU,
# 16-GiB general-purpose instance (AWS m7i.xlarge, eu-central-1), USD 0.2415 per
# hour, spot from USD 0.11, as listed by the DoiT price aggregator and retrieved
# November 2026. Storage, transfer and snapshots are carried as an allowance.
PRICE_ON_DEMAND = 0.2415
PRICE_SPOT = 0.11
ALLOWANCE = 0.25          # storage (100 GiB per host), inter-host transfer, snapshots
HOSTS = 6                 # one per organisation, one for the driver
BRING_UP_H = 0.5          # network up, deployment and scenarios, per configuration
SETUP_H = 24              # porting, dry runs and validation on the new hosts
CONTINGENCY = 1.5
MIXED_H = 1.0             # a mixed full-workflow workload, per configuration


def run_hours(name):
    d = json.loads((ROOT / "docs" / "measurements" / f"{name}.json").read_text(encoding="utf8"))
    f = lambda s: datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
    return (f(d["finishedAt"]) - f(d["startedAt"])).total_seconds() / 3600


H = {k: run_hours(k) for k in ("K1", "K2", "K3", "baselines")}
campaigns = [
    ("A. The present plan repeated on six hosts in one region",
     "K1, K2, K3 and both baselines; three replicate blocks",
     H["K1"] + H["K2"] + H["K3"] + H["baselines"] + 4 * BRING_UP_H),
    ("B. Six hosts in three regions, with a mixed full-workflow workload",
     "K2 and K3 only (the LevelDB configurations); three blocks; mixed workload added",
     H["K2"] + H["K3"] + 2 * (BRING_UP_H + MIXED_H)),
    ("C. As B, extended to five replicate blocks and all configurations",
     "K1, K2, K3 and both baselines; five blocks; mixed workload added",
     (H["K1"] + H["K2"] + H["K3"] + H["baselines"]) * 5 / 3 + 4 * BRING_UP_H + 3 * MIXED_H),
]
cost_rows = []
for name, scope, meas in campaigns:
    wall = (meas + SETUP_H) * CONTINGENCY
    vmh = wall * HOSTS
    od = vmh * PRICE_ON_DEMAND * (1 + ALLOWANCE)
    sp = vmh * PRICE_SPOT * (1 + ALLOWANCE)
    cost_rows.append([name, scope, f"{meas:.1f}", f"{wall:.0f}", f"{vmh:.0f}", f"{od:,.0f}", f"{sp:,.0f}"])
out["S15_HEADER"] = ["Campaign", "Scope", "Measured run (h)", "Host time incl. set-up, ×1.5 (h)",
                     "Host-hours (6 hosts)", "USD, on demand", "USD, spot"]
out["S15_ROWS"] = cost_rows
costs = [float(r[5].replace(",", "")) for r in cost_rows]
out["COST_MIN"] = f"{min(costs):,.0f}"
out["COST_MAX"] = f"{max(costs):,.0f}"
pilot = 730 * PRICE_ON_DEMAND * 12
out["PILOT_ORG_YEAR"] = f"{pilot:,.0f}"
out["PILOT_ALL_YEAR"] = f"{5 * pilot:,.0f}"
out["RUN_HOURS"] = ", ".join(f"{k} {v:.1f} h" for k, v in H.items())
out["PRICE_ON_DEMAND"] = f"{PRICE_ON_DEMAND:.4f}"

(OUT_DIR / "numbers_v5.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
for k, v in out.items():
    if not isinstance(v, list):
        print(f"{k:22s} {v}")
for r in rows:
    print("  ", r)
for r in cost_rows:
    print("  ", r)
