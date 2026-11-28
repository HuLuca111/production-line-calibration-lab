# Holdout replication protocol (version 1)

Frozen before running the full holdout experiment, 2026-11-28. This is an
internal confirmatory replication of a synthetic experiment, not preregistration
with an independent registry and not evidence from a real factory.

## Question and fixed analysis

The primary estimand is the paired shift-level difference in threshold-policy
mean absolute output-count error: constant 30-minute operation-log delay minus
constant zero delay, averaged over forecast origins 360, 390, 420 and 450 minutes.
A positive difference indicates worse early forecasts with delayed records.
The forecast horizon is 30 minutes. Average the four errors within each shift
first; the independent statistical unit is a virtual shift, never an origin,
operation, or Monte Carlo rollout. Report the mean paired difference and a
two-sided 95% Student t interval across shifts, without selecting origins,
policies, seeds, or contrasts after viewing results.

The full experiment uses exactly seeds 50000 through 50031 (32 shifts) and 16
rollouts per forecast. A separate software smoke profile uses seeds 49000 and
49001 and four rollouts; its intervals are not used for conclusions. Both sets
are disjoint from the original study (1000-series), quick demo (2000-series),
and full demo (3000-series). No stopping rule or tuning uses full outcomes.

## Generator, policies and availability sensitivity

Reuse the original three-machine line, buffers (3,3), nominal processing means
(0.95,1.0,1.10), lognormal truth CV 0.30 and Gamma forecast CV 0.30. In the drift
scenario only M2 operations starting at or after minute 360 have mean 1.4.
The stable control retains nominal means throughout. Calibrators start at mean
1.0 and update at the original 30-minute schedule from minute 120 through 450,
with window 20, minimum 10 new visible records, periodic interval 60 minutes,
and threshold 15%. Only the four evaluation origins require forecast rollouts;
earlier origins still update every policy. Simulate truth through minute 480.

Evaluate fixed, periodic and threshold policies under immediate records,
constant 30-minute delays, and heterogeneous mean-30 delays. Heterogeneous
delays are independent Uniform[0,60] draws keyed by shift seed and M2 job ID.
They match the constant-30 condition in population mean; their finite realized
mean can differ from 30 and is reported. Delivery can be out of completion
order, and delays are exogenous to durations, policy, and outcomes. The delay
RNG uses a distinct SeedSequence namespace. Do not
renormalize delays using observed durations or future event counts.

Every policy sees identical records within a shift/availability condition.
Records must satisfy available_at < origin; their window is the latest 20 by
completion time, as in the original estimator, even when delivery is reordered.
Calibrator means use these visible completed records only. All policies and
availability conditions share the same truth trajectory, observable snapshot
and origin-specific forecast seed. Rollouts remain Monte Carlo approximations;
common random inputs reduce noise but do not imply identical trajectories once
estimated means differ. Independent shifts receive independent seeds.

## Elementary output-count comparator

The last-window baseline predicts the number of final-sink departures observed
in [origin-30, origin). It has immediate, exact access to the final-output
counter; this is a separate stated sensor, available at every origin in every
availability condition. It has no future departures or service-time records.
Model policies additionally receive the original immediate machine/buffer
snapshot. This is a practical comparator under a richer immediate output
sensor, not a claim of equal information across all methods. It is invariant
to M2 log delivery by construction. Score all forecasts against departures in
[origin, origin+30), excluding both boundary events at the right endpoint.

## Fixed secondary contrasts and audit

For each drift/stable scenario report threshold heterogeneous-minus-constant30
and heterogeneous-minus-immediate contrasts; each log availability also reports
threshold-minus-periodic, threshold-minus-fixed, and threshold-minus-last-window
error. The same constant30-minus-immediate contrast in the stable control tests
whether sensitivity also appears without drift. These are descriptive sensitivity
analyses with unadjusted 95% intervals, not additional confirmatory tests. Report
paired SD, SE, marginal SDs and within-shift correlation to make pairing and
variance visible. Individual policy summaries use the same shift-level unit.

Export all scored forecasts, per-shift errors, per-shift contrasts, summary
intervals, per-seed truth/delay fingerprints, and first-seed M2 record logs and
calibration windows. The generated manifest includes this protocol's SHA-256,
source hashes, dependency versions, fixed seed sets, design constants and audit
counts. Tests independently rebuild primary intervals from CSV, verify strict
visibility and completion ordering, verify departure-window boundaries, check
common actuals/fixed predictions across availability and nonzero between-shift
variance, and establish deterministic repeated quick outputs. No plot, decision
intervention study, long-run post-change claim, external-data validation, or
optimization of the policy is included.
