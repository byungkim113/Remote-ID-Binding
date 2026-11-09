# Frozen validation of Remote ID carrier binding

Authorized by the user's request to create and execute a TDD plan, with all new work on the SSD. Workspace: `/Volumes/PortableSSD/rid-binding-validation-20261106`, branch `validation/frozen-20261106`. Original repository and manuscript inputs are preserved.

## Question and scope

Does fused v3 retain an advantage over a timing detector that explicitly models serial correlation, on environments not used for threshold calibration? Do thresholds recalibrated under changed propagation conditions control false alarms on new honest flights? Can every reported interval be regenerated from saved trial scores?

Keep the current simulator, fused method, timing fixes, and empirical threshold convention. Add an opt-in known-covariance timing comparator, a separate frozen evaluation runner, and paired environment-cluster uncertainty analysis. Do not reinterpret software tests as scientific validation. Earlier developmental experiments and their intervals remain provisional unless individually rerun; this evaluation supplies a new, clearly identified comparison.

## Alternatives considered

1. Extend the old radius/mismatch CLIs in place: fewer files, but their shared calibration/test sites and overwrite behavior make accidental leakage easier.
2. Add a frozen runner using the existing simulator (selected): preserves existing results, explicitly separates pools, and archives enough evidence for independent reanalysis.
3. Rebuild the simulator or tune a new fusion method: changes the scientific question and is outside this validation task.

## Timing comparator

For differences D_t = module_fix_t - aircraft_fix_t, the simulator implies per-coordinate covariance S = sigma2 * R, with sigma2 = (r_module^2 + r_aircraft^2)/2.448^2 and R_ij = a^abs(i-j), a = exp(-bin_s/tau_s), or a=0 for independent errors. For each prefix, q = R^-1 1, d_hat = (q' D)/(1' q), and Q = ||q' D||^2 / (sigma2 * 1' q). This is the Gaussian constant-displacement generalized likelihood-ratio statistic. Its covariance parameters are known simulator inputs, not fitted on evaluation flights; this is an intentionally strong model-informed comparator. It is specialized to the paper's constant-offset attack, not claimed optimal for arbitrary moving separations.

For n>=2, q has endpoint weights 1/(1+a) and interior weights (1-a)/(1+a). For n=1 use q=1. Return successive differences of Q so existing prefix averaging yields Q/n, which preserves fixed-window ranking. No additional random draws. Flag `timing_gls_enabled` defaults false. Existing detector scores and RNG sequences must be unchanged when enabled. Reference for GLS with a specified covariance: https://www.statsmodels.org/stable/generated/statsmodels.regression.linear_model.GLS.html . The statistic and AR(1) weights above are derived for this simulation, not quoted from that documentation.

## Frozen evaluation

Resolve all SimConfig/AttackConfig defaults, store package versions, original commit, source SHA-256s, complete protocol and seeds before simulation. Refuse resume after protocol/source drift or archive corruption. Persist calibration arrays and threshold values before any evaluation pool is generated. Calibration and evaluation environment seeds must differ; calibration, honest-test and attack-trial streams must be recorded. Honest and attack flights may share evaluation environments; all detector comparisons use identical flights.

Production: same 800 m site, 8 receivers, 300 map-training flights, 20 map holdouts, 60 s flights, 10/30/60 s windows, module r95 15/50/150 m; 400 calibration environments and 400 distinct evaluation environments, 4000 calibration flights, 4000 honest evaluation flights, 300 attack flights per positive separation. Separations 5/10/20/40/80/160/320 m; use the independent honest-test population as separation zero. Primary conditions are tau=0 and tau=5 s. Prespecified stress conditions are decorrelation 10 m, decorrelation 50 m, log-distance path loss, Rayleigh-like fading, antenna sigma 4 dB, receiver survey error 20 m, and altitude 120 m. Stress conditions use tau=0, matching the earlier supplementary scope. All nine conditions receive their own independent calibration and evaluation pools. Also evaluate each stress condition with the base-condition thresholds to show the effect of recalibration.

A small smoke protocol validates execution and archival only; its coarser geometry and sample counts cannot support manuscript conclusions. Benchmark full-resolution cost before launching production; do not silently replace production with smoke or lower sample counts after seeing results. Use four workers initially with single-threaded numerical libraries to limit memory pressure. Record progress and permit exact resume.

## Uncertainty and interpretation

Resample calibration environments and evaluation environments independently; inside each pool preserve all trials of each selected environment and reuse draws across detectors and separations. Re-estimate thresholds in every replicate. Store pointwise 95% percentile intervals for rates, radius estimates, and paired differences in radius (fusion minus GLS). Radius = first interpolated crossing of 0.9 detection probability, matching the existing estimator. Never interpolate through infinities; report an unbounded endpoint or an unidentified difference when the target is not reached. Widen rate intervals by the existing Clopper-Pearson floor to avoid all-zero/all-one collapse, explicitly describing this as an approximate cluster-bootstrap interval, not exact coverage under clustering.

The false-alarm target is 0.01. Prespecified practical check: the approximate 95% upper false-alarm bound is at most 0.02 for both compared detectors. Merely containing 0.01 is not proof of calibration. Report paired advantages only alongside this check; include negative and inconclusive results. Comparisons and intervals are pointwise, without a familywise claim across the condition grid. No publication guarantee.

## Artifacts and storage

Save compressed per-trial window scores, environment IDs, trial IDs and metadata; calibration scores and thresholds; resolved protocol/source manifest; archive checksums; reproducible JSON summaries; plots and a factual result report. All code, plans, caches, test temp files, logs and results go on the SSD. Reuse the existing SSD Python environment. The separate submission directory holds the original PDF and revised LaTeX/PDF inputs. Do not replace historical manuscript statistics with smoke outputs.
