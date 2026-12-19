#!/usr/bin/env python3
"""Headless demo for Adaptive CVaR Barrier Functions.

Runs upstream main.py (unchanged logic) for the bundled scenarios and
controllers, then compares the resulting metrics with the JSON files that the
authors ship in config/<scenario>/figures/.

main.py hard-codes the scenario folder (config/one_obs/) and writes results
into it, so each scenario is run in a copy of the source tree placed in an
output directory (DEMO_OUT or a temporary directory); only the config_folder
line of the copied main.py is changed.
"""
import json
import os
import shutil
import subprocess  # nosec B404 - runs upstream main.py with fixed arguments
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RUNS = [
    ("cvarbf", "dist"),
    ("adap_cvarbf", "dist"),
    ("adap_cvarbf", "dist_cone"),
]
KEYS = ["success", "collision", "reached_goal", "trajectory_length",
        "trajectory_time", "min_safety_margin"]
ORIG_LINE = "config_folder = SCRIPT_DIR + '/config/' + 'one_obs/'"


def prepare_tree(out_dir, scenario):
    work = os.path.join(out_dir, scenario)
    shutil.copytree(REPO, work, ignore=shutil.ignore_patterns(
        ".git", "__pycache__", "docker", "*.gif", "*.json"))
    main_py = os.path.join(work, "main.py")
    with open(main_py) as f:
        src = f.read()
    if ORIG_LINE not in src:
        raise RuntimeError("main.py layout changed: config_folder line not found")
    src = src.replace(ORIG_LINE, "config_folder = SCRIPT_DIR + '/config/' + '%s/'" % scenario)
    if os.environ.get("DEMO_SAVE_GIF", "0") != "1":
        # skip only the GIF writing; metrics are still computed by upstream code
        src = src.replace("        animate(env, controllers, filename, save_ani=save_ani)\n", "")
    with open(main_py, "w") as f:
        f.write(src)
    return work


def close(a, b, tol=1e-6):
    if a is None or b is None:
        return a is b
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    return abs(float(a) - float(b)) <= tol * max(1.0, abs(float(b)))


def num(v):
    return "-" if v is None else "%.3f" % v


def fmt(d):
    if d is None:
        return "n/a"
    outcome = "success" if d["success"] else ("collision" if d["collision"] else "no-goal")
    return "%-9s %7s %8s %13s" % (outcome, num(d["trajectory_length"]),
                                  num(d["trajectory_time"]), num(d["min_safety_margin"]))


def main():
    out_dir = os.environ.get("DEMO_OUT") or tempfile.mkdtemp(prefix="acvarbf_")
    os.makedirs(out_dir, exist_ok=True)
    scenarios = os.environ.get("DEMO_SCENARIOS", "one_obs 20obs").split()
    print("[demo] output directory: %s" % out_dir)
    rows = []
    for scenario in scenarios:
        work = prepare_tree(out_dir, scenario)
        for ctrl, htype in RUNS:
            name = "%s_beta0.99_h%s" % (ctrl, htype)
            print("[demo] running %s / %s ..." % (scenario, name), flush=True)
            log_path = os.path.join(out_dir, "%s_%s.log" % (scenario, name))
            with open(log_path, "w") as log:
                proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
                    [sys.executable, "main.py", "--ctrl-type", ctrl, "--htype", htype],
                    cwd=work, stdout=log, stderr=subprocess.STDOUT, check=False)
            res_file = os.path.join(work, "config", scenario, "figures", name + ".json")
            ref_file = os.path.join(REPO, "config", scenario, "figures", name + ".json")
            if proc.returncode != 0 or not os.path.exists(res_file):
                print("[demo]   run failed (exit %d), see %s" % (proc.returncode, log_path))
                rows.append((scenario, name, None, None, False, False))
                continue
            with open(res_file) as f:
                res = json.load(f)[0]
            ref = None
            if os.path.exists(ref_file):
                with open(ref_file) as f:
                    ref = json.load(f)[0]
            outcome_ok = ref is not None and all(
                res.get(k) == ref.get(k) for k in ("success", "collision", "reached_goal"))
            exact = ref is not None and all(close(res.get(k), ref.get(k)) for k in KEYS)
            rows.append((scenario, name, res, ref, outcome_ok, exact))

    print("\n[demo] scenario  controller/h                      outcome   len[m]  time[s]  min_margin[m] | reference (authors' JSON)")
    for scenario, name, res, ref, outcome_ok, exact in rows:
        tag = "MATCH" if exact else ("SAME-OUTCOME" if outcome_ok else "DIFFERENT")
        print("[demo] %-9s %-33s %s | %s  [%s]" % (scenario, name, fmt(res), fmt(ref), tag))

    n = len(rows)
    n_outcome = sum(1 for r in rows if r[4])
    n_exact = sum(1 for r in rows if r[5])
    adaptive_cone = [r for r in rows if r[1].startswith("adap_cvarbf") and r[1].endswith("dist_cone")]
    adaptive_ok = bool(adaptive_cone) and all(r[2] is not None and r[2]["success"] for r in adaptive_cone)
    print("[demo] %d/%d runs reproduce the authors' outcome, %d/%d match their metrics exactly"
          % (n_outcome, n, n_exact, n))
    print("[demo] adaptive CVaR-BF (dist_cone) reaches the goal without collision in every scenario: %s"
          % ("yes" if adaptive_ok else "no"))
    passed = n > 0 and n_outcome == n and adaptive_ok
    print("[demo] RESULT: %s" % ("PASS" if passed else "FAIL"))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
