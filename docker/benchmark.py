#!/usr/bin/env python3
"""Small randomized benchmark in the spirit of Table I of the paper.

The repository ships no benchmark script and no list of the paper's 120
obstacle configurations, so this script builds its own: the 12 m x 12 m
crowd of config/20obs/config.yaml reduced to 5 social-force obstacles
(2 crossing + 3 wandering), position noise sigma = 0.05, one random seed per
configuration. Each controller is run through upstream main.py (GIF writing
removed) and SR / FR / CR / ATL / ATT are computed from the metrics JSON that
upstream code writes.

Environment variables: BENCH_SEEDS (default 30), BENCH_JOBS (default 3),
BENCH_S (samples, default 20 as in the paper), DEMO_OUT (output directory).
"""
import json
import os
import shutil
import subprocess  # nosec B404 - runs upstream main.py with fixed arguments
import sys
import tempfile
from multiprocessing import Pool

import yaml

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIG_LINE = "config_folder = SCRIPT_DIR + '/config/' + 'one_obs/'"
METHODS = [
    ("Proposed (adaptive CVaR-BF, dist_cone)", "adap_cvarbf", "dist_cone", 0.99),
    ("CVaR(Dist) beta=0.99", "cvarbf", "dist", 0.99),
    ("CVaR(Dist) beta=0.01", "cvarbf", "dist", 0.01),
    ("CBF(Cone)", "cbf", "dist_cone", 0.99),
]


def prepare_tree(out_dir):
    work = os.path.join(out_dir, "src")
    shutil.copytree(REPO, work, ignore=shutil.ignore_patterns(
        ".git", "__pycache__", "docker", "*.gif", "*.json"))
    main_py = os.path.join(work, "main.py")
    with open(main_py) as f:
        src = f.read()
    if ORIG_LINE not in src:
        raise RuntimeError("main.py layout changed: config_folder line not found")
    src = src.replace(ORIG_LINE, "config_folder = os.environ['ACVARBF_CONFIG']")
    src = src.replace("        animate(env, controllers, filename, save_ani=save_ani)\n", "")
    with open(main_py, "w") as f:
        f.write(src)
    # Fix in the copy only: when no other obstacle is within the 5 m sensing
    # range, ObjectBase.update_local_objects falls back to the nearest
    # obstacle without excluding the caller itself, so a lone social-force
    # obstacle "sees" itself at distance 0 and SFM divides by zero (NaN state,
    # then NaN constraints for the robot). This happens often with 5 obstacles
    # (not in the bundled one_obs/20obs scenarios). Exclude self in the fallback.
    obj_py = os.path.join(work, "environment", "object_base.py")
    with open(obj_py) as f:
        src = f.read()
    old = "nearest_obs = min(obstacles, key="
    if old not in src:
        raise RuntimeError("object_base.py layout changed: fallback line not found")
    src = src.replace(old, "nearest_obs = min([o for o in obstacles if o is not self] or obstacles, key=")
    with open(obj_py, "w") as f:
        f.write(src)
    return work


def make_config(out_dir, seed):
    with open(os.path.join(REPO, "config", "20obs", "config.yaml")) as f:
        cfg = yaml.safe_load(f)
    cfg["random_seed"] = seed
    for block, number in zip(cfg["obstacles"], (2, 3)):
        block["number"] = number
        block["noise"][0] = [0.05, 0.05]
    folder = os.path.join(out_dir, "configs", "seed%03d" % seed)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "config.yaml"), "w") as f:
        yaml.safe_dump(cfg, f)
    return folder + "/"


def run_one(job):
    work, folder, ctrl, htype, beta, samples = job
    env = dict(os.environ, ACVARBF_CONFIG=folder)
    # The adaptive controller calls input("NaN in h_k") when a barrier value
    # is NaN; feed newlines on stdin so a headless run continues as an
    # interactive user pressing Enter would, and count how often it happened.
    proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, "main.py", "--ctrl-type", ctrl, "--htype", htype,
         "--beta", str(beta), "--S", str(samples)],
        cwd=work, env=env, input="\n" * 100000, capture_output=True, text=True, check=False)
    nan_prompts = proc.stdout.count("NaN in h_k")
    res = os.path.join(folder, "figures", "%s_beta%s_h%s.json" % (ctrl, beta, htype))
    if proc.returncode != 0 or not os.path.exists(res):
        return job, None
    with open(res) as f:
        metrics = json.load(f)[0]
    metrics["nan_prompts"] = nan_prompts
    return job, metrics


def main():
    out_dir = os.environ.get("DEMO_OUT") or tempfile.mkdtemp(prefix="acvarbf_bench_")
    os.makedirs(out_dir, exist_ok=True)
    seeds = range(1, int(os.environ.get("BENCH_SEEDS", "30")) + 1)
    samples = int(os.environ.get("BENCH_S", "20"))
    work = prepare_tree(out_dir)
    folders = {s: make_config(out_dir, s) for s in seeds}
    jobs = [(work, folders[s], c, h, b, samples) for s in seeds for (_, c, h, b) in METHODS]
    print("[bench] %d configurations x %d methods, output in %s" % (len(seeds), len(METHODS), out_dir), flush=True)
    with Pool(int(os.environ.get("BENCH_JOBS", "3"))) as pool:
        results = pool.map(run_one, jobs)
    print("[bench] %-40s %6s %6s %6s %8s %8s" % ("method", "SR", "FR", "CR", "ATL", "ATT"))
    summary = {}
    for label, c, h, b in METHODS:
        rs = [r for (j, r) in results if j[2:5] == (c, h, b)]
        n = len(rs)
        crashed = sum(1 for r in rs if r is None)
        ok = [r for r in rs if r is not None]
        sr = sum(r["success"] for r in ok) / n
        fr = sum(bool(r["feasible"]) for r in ok) / n
        cr = sum(r["collision"] for r in ok) / n
        succ = [r for r in ok if r["success"]]
        atl = sum(r["trajectory_length"] for r in succ) / len(succ) if succ else float("nan")
        att = sum(r["trajectory_time"] for r in succ) / len(succ) if succ else float("nan")
        summary[label] = sr
        nan_runs = sum(1 for r in ok if r["nan_prompts"])
        extra = "  (%d runs crashed)" % crashed if crashed else ""
        if nan_runs:
            extra += "  (%d runs hit NaN in h_k)" % nan_runs
        print("[bench] %-40s %6.3f %6.3f %6.3f %8.3f %8.3f%s" % (label, sr, fr, cr, atl, att, extra))
    proposed = METHODS[0][0]
    others = max(v for k, v in summary.items() if k != proposed)
    print("[bench] proposed SR %.3f vs best baseline SR %.3f" % (summary[proposed], others))
    passed = summary[proposed] > 0 and summary[proposed] >= others
    print("[bench] RESULT: %s" % ("PASS" if passed else "FAIL"))


if __name__ == "__main__":
    main()
