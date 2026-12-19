---
venue: IROS
year: 2025
repo: Lawliet9666__Adaptive-CVaR-Barrier-Function
url: https://github.com/Lawliet9666/Adaptive-CVaR-Barrier-Function
commit: d83af80
paper: Safe Navigation in Uncertain Crowded Environments Using Risk Adaptive CVaR Barrier Functions
languages: Python
ros: none
upstream_docker: none
replication_files: Dockerfile, .dockerignore, docker/run_demo.py, docker/benchmark.py
base_image: python:3.9-slim-bookworm
gpu_required: "no"
data: synthetic (bundled YAML scenarios one_obs and 20obs; benchmark configs generated from 20obs)
demo: upstream main.py for one_obs and 20obs with cvarbf/dist, adap_cvarbf/dist, adap_cvarbf/dist_cone, metrics compared with the authors' shipped JSON files; optional 5-obstacle randomized benchmark (SR/FR/CR/ATL/ATT)
run_command: docker build -t osrr/lawliet9666__adaptive-cvar-barrier-function:demo . && docker run --rm --cpus=3 osrr/lawliet9666__adaptive-cvar-barrier-function:demo
result: partial
result_detail: "6/6 bundled runs match the authors' shipped metrics exactly (adaptive dist_cone succeeds: one_obs 21.282 m/14.7 s, 20obs 13.720 m/16.6 s, margin 0.100 m); own 30-config 5-obstacle sigma=0.05 benchmark: proposed SR 0.667 vs CBF(Cone) 0.367, CVaR(Dist) b=0.99 0.267, b=0.01 0.067 (paper Table I: 0.917/0.450/0.575/0.008); paper's 120 configs not released"
fixes: run each scenario in a temp copy of the tree with the hard-coded config_folder line replaced (main.py writes into config/); GIF writing skipped by default (DEMO_SAVE_GIF=1 restores it); benchmark only - copy of object_base.py patched so a lone obstacle does not pick itself as nearest neighbour (SFM division by zero -> NaN); benchmark feeds newlines to a debug input("NaN in h_k")
image_size: 629 MB
build_minutes: 1.5
work_minutes: 60
date: "2026-12-19"
---

## Summary
Pure-Python CasADi/IPOPT simulation of a double-integrator robot crossing a crowd of social-force obstacles with uncertain positions, controlled by a discrete-time CVaR barrier function whose risk level beta is adapted online (the paper's method, `adap_cvarbf` with the dynamic-zone barrier `dist_cone`). The repo ships two scenarios and, for each, the metrics JSON + GIF of three runs. The Docker demo reruns those six runs headless on CPU and reproduces the authors' metrics exactly (6/6, bit-identical lengths, times and margins). The paper's quantitative results (Table I/II, 120 random configurations, 5 obstacles, sigma 0.05; Fig. 4 sweeps) have no script or config list in the repo, so I wrote a small benchmark in that spirit: the proposed method has the highest success rate, as in the paper, but the absolute numbers are lower (SR 0.667 vs 0.917) and the protocol is my own approximation, hence `partial`.

## Repository
- `main.py` (click CLI), `environment/` (env, robot, obstacles, barrier functions), `controller/` (CBF, fixed-beta CVaR-BF, adaptive CVaR-BF, SFM and nominal obstacle policies), `util/` (crowd generation, animation and metrics), `config/{one_obs,20obs}` with YAML and reference `figures/*.json|gif`.
- requirements.txt pins Python 3.9-era packages: numpy 1.20.3, casadi 3.6.7, scipy 1.10.1, matplotlib 3.6.2, click 8.1.8, pyyaml 6.0.2. All install from wheels on python:3.9.
- No tests, no benchmark script, no Docker files. No neural networks (CrowdNav baselines of the paper are not in the repo).

## Steps
1. Read README, main.py, env/controller code. `main.py` hard-codes `config_folder = SCRIPT_DIR + '/config/' + 'one_obs/'` (20obs line commented) and writes GIF+JSON into the repo's own `config/<scenario>/figures/`, overwriting the shipped references. Runs are seeded (`random_seed` in YAML -> `np.random.seed`), so exact comparison with the shipped JSON is possible.
2. `Dockerfile`: python:3.9-slim-bookworm, `pip install -r requirements.txt`, non-root `USER demo`, CMD `python docker/run_demo.py`. Built in 1.5 min; image 629 MB. Built with MAKEFLAGS=-j3 (no compilation needed) and every container run with `--cpus=3 -e NVIDIA_VISIBLE_DEVICES=void` (host GPU unavailable; none needed).
3. `docker/run_demo.py`: copies the tree (without .git, docker/, shipped gif/json) to a temp dir (or `DEMO_OUT`), replaces only the `config_folder` line per scenario, removes the `animate(...)` call unless `DEMO_SAVE_GIF=1` (metrics are still computed by upstream `performance_metrics`), runs `main.py --ctrl-type X --htype Y` via subprocess for the three shipped run types, and compares the JSON with the authors' file. PASS = all outcomes reproduced and the adaptive dist_cone controller succeeds in both scenarios. First run: 6/6 exact matches, ~1 min.
4. `docker/benchmark.py` (Table I-like): configs derived from `config/20obs` (12 m x 12 m, SFM obstacles) with 2 crossing + 3 wandering obstacles, position noise 0.05, seeds 1..N, S=20 samples (paper L=20), time limit 50 s; methods: proposed (adap_cvarbf, dist_cone), CVaR(Dist) beta 0.99 and 0.01, CBF(Cone) (cbf, dist_cone). First 3-seed try: every run infeasible / `Aborted!`.
   - Cause 1: `ObjectBase.update_local_objects` falls back to the nearest obstacle when none is within 5 m, but does not exclude the caller, so a lone SFM obstacle "sees" itself at distance 0: `sfm.py:62: RuntimeWarning: invalid value encountered in double_scalars`, then `CasADi ... NaN detected for output g` and `Optimization failed`. Never triggered in the dense shipped scenarios. Fixed in the benchmark's copy only (`min([o for o in obstacles if o is not self] or obstacles, ...)`).
   - Cause 2: `cvar_cbf_controller_nlp_beta_dt.py:118` calls `input("NaN in h_k")`; with no stdin, click prints `Aborted!`. The benchmark feeds newlines on stdin (what an interactive user pressing Enter would do) and counts the prompts; after fix 1 none occurred.
5. 30-seed benchmark (120 runs, ~13 min on 3 CPUs). Final rebuild; demo rerun (PASS), GIF option checked (3 GIFs written for one_obs), 2-seed benchmark smoke test. pyflakes/flake8 clean (one long line), bandit only B404/B603 lows, marked `# nosec` with reasons.

## Result
```
[demo] scenario  controller/h                      outcome   len[m]  time[s]  min_margin[m] | reference (authors' JSON)
[demo] one_obs   cvarbf_beta0.99_hdist             no-goal         -        -             - | no-goal         -        -             -  [MATCH]
[demo] one_obs   adap_cvarbf_beta0.99_hdist        collision       -        -             - | collision       -        -             -  [MATCH]
[demo] one_obs   adap_cvarbf_beta0.99_hdist_cone   success    21.282   14.700         0.581 | success    21.282   14.700         0.581  [MATCH]
[demo] 20obs     cvarbf_beta0.99_hdist             collision       -        -             - | collision       -        -             -  [MATCH]
[demo] 20obs     adap_cvarbf_beta0.99_hdist        collision       -        -             - | collision       -        -             -  [MATCH]
[demo] 20obs     adap_cvarbf_beta0.99_hdist_cone   success    13.720   16.600         0.100 | success    13.720   16.600         0.100  [MATCH]
[demo] 6/6 runs reproduce the authors' outcome, 6/6 match their metrics exactly
[demo] adaptive CVaR-BF (dist_cone) reaches the goal without collision in every scenario: yes
[demo] RESULT: PASS
```
Benchmark (own protocol, 30 configs, 5 obstacles, sigma 0.05):
```
[bench] method                                       SR     FR     CR      ATL      ATT
[bench] Proposed (adaptive CVaR-BF, dist_cone)    0.667  0.833  0.133   12.662   11.755
[bench] CVaR(Dist) beta=0.99                      0.267  0.400  0.133   11.767    9.725
[bench] CVaR(Dist) beta=0.01                      0.067  0.067  0.000   11.786    9.250
[bench] CBF(Cone)                                 0.367  0.467  0.100   11.807    9.927
[bench] proposed SR 0.667 vs best baseline SR 0.367
[bench] RESULT: PASS
```
Paper Table I (120 configs): Proposed SR 0.917 / FR 1.000 / CR 0.058 / ATL 13.036 / ATT 13.092; CVaR(Dist) 0.99: 0.575 / 0.683 / 0.108; 0.01: 0.008 / 0.008 / 0.000; CBF(Cone): 0.450 / 0.750 / 0.300. Same ranking and same qualitative pattern (beta 0.01 almost always infeasible, proposed longest/slowest trajectories), lower absolute success rates in my configurations.

## How to reproduce
```
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/Lawliet9666__Adaptive-CVaR-Barrier-Function.git
cd Lawliet9666__Adaptive-CVaR-Barrier-Function
docker build -t osrr/lawliet9666__adaptive-cvar-barrier-function:demo .
docker run --rm --cpus=3 osrr/lawliet9666__adaptive-cvar-barrier-function:demo
# with GIFs written to a host folder:
docker run --rm --cpus=3 -e DEMO_SAVE_GIF=1 -e DEMO_OUT=/out -v <outdir>:/out osrr/lawliet9666__adaptive-cvar-barrier-function:demo
# randomized 5-obstacle benchmark (about 13 min for 30 seeds on 3 CPUs):
docker run --rm --cpus=3 -e BENCH_SEEDS=30 osrr/lawliet9666__adaptive-cvar-barrier-function:demo python docker/benchmark.py
```
(`<outdir>` must be writable by uid 1000.) On a host whose default Docker runtime is nvidia, add `-e NVIDIA_VISIBLE_DEVICES=void`.

## Limitations / notes
- The paper's 120 obstacle configurations, the Table I/II and Fig. 4 scripts, and the ORCA/CrowdNav/RCBF baselines are not in the repo; the benchmark here is my approximation (obstacle mix, start/goal generation and the self-exclusion fix are my choices), so absolute numbers are not comparable.
- Upstream observations: (a) lone-obstacle self-selection in `environment/object_base.py` (`nearest_obs = min(obstacles, ...)`) gives distance 0 and NaN in SFM; (b) debug `input("NaN in h_k")` in `controller/cvar_cbf_controller_nlp_beta_dt.py` blocks or aborts headless runs; (c) obstacle ids restart at 0 per YAML block and self-exclusion is by id, so obstacles of different blocks with the same id ignore each other (kept as is, the shipped 20obs results depend on it); (d) the adaptive controller ignores `--beta` (fixed candidate set 0.05..0.5).
- README says to run `main.py` with the default scenario; switching to 20obs requires editing `main.py`.
- CPU only; no GPU needed. Paper identified from the README title/citation and arXiv:2504.06513.

## Reviewer note (2026-12-19)
Verified: the run log, line 16, `6/6 runs reproduce the authors' outcome, 6/6 match their metrics exactly`, and line 18, `[demo] RESULT: PASS`. The end of the benchmark log gives SR 0.667 (proposed), 0.267 (beta=0.99), 0.067 (beta=0.01), 0.367 (CBF cone). The leftover `input("NaN in h_k")` is at `controller/cvar_cbf_controller_nlp_beta_dt.py:118`. Partial stands: the shipped reference runs match exactly, but the paper's 120-configuration benchmark is not released; the agent's own 30-configuration benchmark preserves the ranking, with the proposed SR well below Table I (0.667 vs 0.917).
