"""Survey a spread of subnets and check that the three checks discriminate.

Run: PYTHONPATH=src python3 scripts_survey.py 1 3 4 8 9 18 19 27 39 52 64 75 94 114 128
"""

from __future__ import annotations

import sys
from typing import List

from subnet_doctor.doctor import diagnose
from subnet_doctor.model import DoctorError
from subnet_doctor.sources import MetagraphedSource

SOURCE = MetagraphedSource(timeout=25.0)


def main(netuids: List[int]) -> int:
    rows = []
    for netuid in netuids:
        try:
            report = diagnose(SOURCE, netuid)
        except DoctorError as exc:
            print(f"netuid {netuid}: {exc.sentence}")
            continue
        by = {f.check: f for f in report.findings}
        conc = by["emission-concentration"]
        copy = by["weight-copying"]
        reg = by["registration-economics"]
        rows.append({
            "netuid": netuid,
            "neurons": report.neuron_count,
            "earners": conc.evidence.get("earning_neurons", 0),
            "top1": conc.evidence.get("top1_incentive_share"),
            "hhi": conc.evidence.get("incentive_hhi"),
            "pairs": copy.evidence.get("near_identical_share"),
            "validators": copy.evidence.get("validator_count"),
            "zero_emit": reg.evidence.get("zero_emission_pct"),
            "reg_cost": reg.evidence.get("registration_cost_tao"),
            "s_conc": conc.severity,
            "s_copy": copy.severity,
            "s_reg": reg.severity,
            "worst": report.highest,
        })

    import json
    with open("tests/fixtures/survey-2026-12-29.json", "w") as handle:
        json.dump({"sample_date": "2026-12-29", "source": "metagraphed", "subnets": rows}, handle, indent=2)

    print(f"{'netuid':>6} {'neur':>5} {'earn':>5} {'top1':>6} {'hhi':>6} {'pairs':>6} {'vals':>5} "
          f"{'zero%':>6} {'regTAO':>8}  {'conc':<6} {'copy':<6} {'reg':<6} {'worst':<6}")
    for r in rows:
        def f(value, fmt="{:.2f}"):
            return "-" if value is None else fmt.format(value)
        print(f"{r['netuid']:>6} {r['neurons']:>5} {r['earners']:>5} {f(r['top1']):>6} {f(r['hhi']):>6} "
              f"{f(r['pairs']):>6} {r['validators'] or 0:>5} {f(r['zero_emit']):>6} {f(r['reg_cost'],'{:.4f}'):>8}  "
              f"{r['s_conc']:<6} {r['s_copy']:<6} {r['s_reg']:<6} {r['worst']:<6}")

    from collections import Counter
    print("\nworst severity:", dict(Counter(r["worst"] for r in rows)))
    print("copy severity:", dict(Counter(r["s_copy"] for r in rows)))
    print("conc severity:", dict(Counter(r["s_conc"] for r in rows)))
    print("reg severity :", dict(Counter(r["s_reg"] for r in rows)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main([int(a) for a in sys.argv[1:]]))
