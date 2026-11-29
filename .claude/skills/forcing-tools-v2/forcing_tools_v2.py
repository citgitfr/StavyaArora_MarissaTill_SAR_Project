"""Forcing tools v2 (final project, core 4): the frozen v1 tool plus one new command, check_model.

qc, compare, check and repair are passed unchanged to v1 (.claude/skills/forcing-tools/forcing_tools.py, frozen;
same thresholds, same repair menu, same 2-repair limit). check_model tests the MODEL file on its own, because
model_only is the fallback for every bad radar: if the model is broken, no automatic choice is safe.

  python .claude/skills/forcing-tools-v2/forcing_tools_v2.py check_model --model F
  python .claude/skills/forcing-tools-v2/forcing_tools_v2.py qc|compare|check|repair ...   (as v1)

check_model tests (thresholds from configs/thresholds.yaml, plus configs/thresholds_v2.yaml for ocean_coverage):
  units           u and v units recognized and equal
  speed_bound     model speed_max <= speed.max_m_s
  fill_values     no configured fill values in the model
  time_axis       times increasing with one regular step (no missing model time steps)
  ocean_coverage  at every model time step, at least model.min_step_ocean_fraction of the ocean cells have data
Whether the model covers the radar's times is v1 check's time_axis test (a radar fault, e.g. a time shift).
A model time offset cannot be seen by any test here: it looks the same as a radar offset of the opposite sign.
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("forcing_tools", HERE.parent / "forcing-tools" / "forcing_tools.py")
ft = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ft)

THRESHOLDS_V2 = ft.REPO / "configs" / "thresholds_v2.yaml"
REQUIRED_V2 = ("date", "model.min_step_ocean_fraction")
V1_COMMANDS = ("qc", "compare", "check", "repair")


def check_model(model_path, thr, thr2):
    """Pass/fail per test for the model file alone."""
    ft.require(thr, ("speed.max_m_s", "qc.fill_values"))
    ft.require(thr2, REQUIRED_V2)
    fill = thr["qc.fill_values"] if isinstance(thr["qc.fill_values"], list) else [thr["qc.fill_values"]]
    q = ft.qc(model_path, "model", fill)
    m = ft._open(model_path)
    tests = {}

    def add(name, ok, **detail):
        tests[name] = {"pass": bool(ok), **detail}

    add("units", not any(f in q["flags"] for f in ("units_unrecognized", "units_u_v_differ")),
        model=q["units_attr"])
    add("speed_bound", ft._le(q["speed_max"], thr["speed.max_m_s"]),
        speed_max=q["speed_max"], max_m_s=thr["speed.max_m_s"])
    add("fill_values", q["fill_value_hits"] == 0, model_hits=q["fill_value_hits"])
    add("time_axis", not {"time_not_increasing", "time_step_irregular"} & set(q["flags"]),
        time_step_s=q["time_step_s"], largest_gap_s=q["largest_gap_s"])

    u, v = m["u"].values, m["v"].values
    ok = np.isfinite(u) & np.isfinite(v)
    ocean = ok.any(axis=0)
    n_ocean = int(ocean.sum())
    per_step = (ok & ocean[None]).sum(axis=(1, 2)) / n_ocean if n_ocean else None
    lo = float(per_step.min()) if n_ocean else None
    worst = str(np.datetime_as_string(m["time"].values[int(per_step.argmin())], unit="m")) if n_ocean else None
    add("ocean_coverage", n_ocean > 0 and lo >= thr2["model.min_step_ocean_fraction"],
        ocean_cells=n_ocean, step_fraction_min=lo, worst_step=worst,
        min_step_ocean_fraction=thr2["model.min_step_ocean_fraction"])

    return {"tool": "check_model", "model": str(model_path),
            "thresholds_date": thr["date"], "thresholds_v2_date": thr2["date"],
            "result": "pass" if all(t["pass"] for t in tests.values()) else "fail", "tests": tests}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in V1_COMMANDS:
        return ft.main(argv)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("check_model")
    a.add_argument("--model", required=True)
    for name in V1_COMMANDS:
        sub.add_parser(name, help="as in v1 (forcing-tools)")
    args = ap.parse_args(argv)
    code = 0
    try:
        res = check_model(args.model, ft.load_thresholds(), ft.load_thresholds(THRESHOLDS_V2))
    except (ft.ToolError, OSError, ValueError, KeyError) as e:
        res = {"tool": args.cmd, "model": args.model, "error": str(e)}
        code = 2
    print(json.dumps(ft._clean(res), indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
