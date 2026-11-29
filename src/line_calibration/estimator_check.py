"""Frozen ridge-policy diagnostic; no scenario labels enter fitted policies.

Run ``python -m line_calibration.estimator_check --profile full --out PATH``.
This supplements the published experiment without changing its estimators.
"""

import argparse
import csv
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import time

import numpy as np
from scipy.stats import t

from line_calibration.channel_value import ChannelConfig, seed_bank
from line_calibration.decision_model import (
    ACTIONS, BASELINE, DECISION_ORIGIN, PACKET_COST, SCENARIOS, STREAMS,
    History, Observation, available_view, fit_model, forecast_actions,
    make_history, schedule_updates, truth_actions,
)
from line_calibration.decision_study import _proportion_interval
from line_calibration.line import Status
from line_calibration.study import write_csv

TRAIN_SEEDS = tuple(range(4200, 4280))
RIDGE = 10.0
COST = 2.5
REFRESHES = (BASELINE, 110, 125, 145, 160)
CHARGE = 4 * PACKET_COST


@dataclass(frozen=True)
class EstimatorConfig:
    histories: int = 32
    forecast_particles: int = 24
    truth_particles: int = 96

    def __post_init__(self) -> None:
        if type(self.histories) is not int or not 2 <= self.histories <= 256:
            raise ValueError('histories must be an integer in [2, 256].')
        if type(self.forecast_particles) is not int or self.forecast_particles < 1:
            raise ValueError('forecast_particles must be a positive integer.')
        if type(self.truth_particles) is not int or self.truth_particles < 2:
            raise ValueError('truth_particles must be an integer >= 2.')


PROFILES = {'quick': EstimatorConfig(2, 4, 8), 'full': EstimatorConfig()}


def assert_disjoint(seeds: list[int]) -> None:
    if set(seeds) & set(TRAIN_SEEDS):
        raise ValueError('Train and test seed overlap.')


def test_bank(histories: int) -> list[dict]:
    """Deterministic prefix of each scenario in the new published seed bank."""
    bank = [row for row in seed_bank(ChannelConfig()) if row['replication'] < histories]
    assert_disjoint([row['seed'] for row in bank])
    return bank


def packet_features(view: Observation) -> tuple[list[str], list[float]]:
    """Read only delivered fields; no identifiers, labels or latent durations."""
    names, values = ['baseline_sink_rate'], [view.baseline_sink_rate]
    for segment in range(4):
        left = view.cutoffs['sink'] - 20 + 5 * segment
        names.append(f'sink_segment_{segment}_count')
        values.append(float(sum(left <= x < left + 5 for x in view.departures)))
    for station in range(3):
        durations = [x.finished_at - x.started_at for x in view.operations if x.station == station]
        names.extend((f'm{station + 1}_completed_count', f'm{station + 1}_duration_mean'))
        values.extend((float(len(durations)), float(np.mean(durations)) if durations else 0.))
        for status in (Status.IDLE, Status.PROCESSING, Status.BLOCKED):
            names.append(f'm{station + 1}_{status}_fraction')
            values.append(sum(s.machines[station].status == status for s in view.state_samples) / len(view.state_samples))
        names.extend((f'm{station + 1}_mean_age', f'm{station + 1}_last_age'))
        values.extend((float(np.mean([s.machines[station].elapsed for s in view.state_samples])),
                       view.snapshot.machines[station].elapsed))
    for queue in range(2):
        names.extend((f'q{queue + 1}_mean_length', f'q{queue + 1}_last_length'))
        values.extend((float(np.mean([len(s.queues[queue]) for s in view.state_samples])),
                       float(len(view.snapshot.queues[queue]))))
    return names, values


def delivered_features(packets: tuple[Observation, ...]) -> np.ndarray:
    if len(packets) != len(REFRESHES):
        raise ValueError('Expected free baseline and four periodic delivered packets.')
    return np.array([value for packet in packets for value in packet_features(packet)[1]])


def history_features(history: History, stream: str) -> np.ndarray:
    return delivered_features(tuple(available_view(history, stream, refresh) for refresh in REFRESHES))


def fit_ridge(x: np.ndarray, y: np.ndarray) -> dict:
    """Fixed penalty, train-only scaling, centered unpenalized intercept."""
    mean, scale, intercept = x.mean(axis=0), x.std(axis=0), y.mean(axis=0)
    scale = np.where(scale > 0, scale, 1.)
    standardized = (x - mean) / scale
    coefficients = np.linalg.solve(standardized.T @ standardized + RIDGE * np.eye(x.shape[1]),
                                   standardized.T @ (y - intercept))
    return {'mean': mean, 'scale': scale, 'intercept': intercept, 'coefficients': coefficients}


def predict_gains(model: dict, x: np.ndarray) -> np.ndarray:
    return (x - model['mean']) / model['scale'] @ model['coefficients'] + model['intercept']


def choose_gains(gains: np.ndarray) -> int:
    return int(np.argmax(np.r_[0., gains - COST]))


def paired_interval(values: list[float]) -> dict:
    """History-level descriptive t interval; constant samples stay unresolved."""
    mean = float(np.mean(values)) if values else None
    sd = float(np.std(values, ddof=1)) if len(values) > 1 else 0.
    half = float(t.ppf(.975, len(values) - 1)) * sd / sqrt(len(values)) if sd else None
    return {'mean': mean, 'lower': mean - half if half is not None else None,
            'upper': mean + half if half is not None else None, 'n': len(values),
            'confidence': .95, 'degenerate_sample': len(values) > 1 and sd == 0}


def score_action(action: int, truth: np.ndarray) -> dict:
    utility = truth.mean(axis=0) - np.array([0., COST, COST]) - CHARGE
    oracle = int(np.argmax(utility))
    order = np.argsort(-utility, kind='stable')
    gaps = truth[:, order[0]] - truth[:, order[1]]
    gap_se = float(gaps.std(ddof=1) / sqrt(len(truth)))
    return {'chosen_action': ACTIONS[action].name, 'utility': float(utility[action]),
            'wrong_action': bool(utility[oracle] - utility[action] > 1e-10),
            'regret': float(utility[oracle] - utility[action]),
            'finite_mc_oracle': ACTIONS[oracle].name,
            'oracle_unresolved': float(utility[order[0]] - utility[order[1]]) <= 1.96 * gap_se}


def _load_targets(source: Path) -> tuple[dict, int]:
    values: dict[tuple[str, int], list] = {}
    with source.open(newline='', encoding='utf-8') as handle:
        for row in csv.DictReader(handle):
            key = (row['scenario'], int(row['seed']))
            values.setdefault(key, []).append([float(row[a.name]) for a in ACTIONS])
    expected = {(s, seed) for s in SCENARIOS for seed in TRAIN_SEEDS}
    if set(values) != expected or any(len(v) != 128 for v in values.values()):
        raise ValueError('Training evidence must contain precisely 80 old seeds x four scenarios x 128 truth particles.')
    return {key: np.mean(v, axis=0)[1:] - np.mean(v, axis=0)[0] for key, v in values.items()}, 128


def _feature_row(identity: dict, stream: str, split: str, x: np.ndarray) -> dict:
    return {**identity, 'stream': stream, 'split': split,
            **{f'f{i:03d}': float(value) for i, value in enumerate(x)}}


def _fmt(ci: dict) -> str:
    if ci['lower'] is None:
        return f"{ci['mean']:+.3f} [unresolved]"
    return f"{ci['mean']:+.3f} [{ci['lower']:+.3f}, {ci['upper']:+.3f}]"


def _report(stage: Path, summary: dict) -> None:
    lines = ['# Estimator sensitivity on independent histories', '',
             'Protocol: [estimator-check.md](../../estimator-check.md). '
             'This is a descriptive estimator diagnostic with offline simulated-family training. '
             'All policies pay four packet charges and intervention cost 2.5. '
             'Positive utility differences favor the first policy. Intervals are unadjusted 95% history-level t intervals; '
             'they include truth Monte Carlo noise, condition on the frozen training set, and do not establish field causality.', '',
             '| Scenario | Stream | Policy | Expected realized utility [95% CI] | Finite-oracle wrong action [Wilson 95% CI] | Finite-oracle regret [95% CI] | Unresolved oracle fraction |',
             '|---|---|---|---|---|---|---|']
    for row in summary['conditions']:
        rate = row['wrong_action']
        lines.append(f"| {row['scenario']} | {row['stream']} | {row['policy']} | {_fmt(row['utility'])} | "
                     f"{rate['mean']:.1%} [{rate['lower']:.1%}, {rate['upper']:.1%}] | {_fmt(row['regret'])} | "
                     f"{row['oracle_unresolved_rate']:.1%} |")
    lines += ['', '| Scenario | Comparison | Paired utility difference [95% CI] | Paired wrong-action difference [95% CI] | Paired regret difference [95% CI] | Different choices |',
              '|---|---|---|---|---|---|']
    for row in summary['contrasts']:
        lines.append(f"| {row['scenario']} | {row['comparison']} | {_fmt(row['utility'])} | {_fmt(row['wrong_action'])} | "
                     f"{_fmt(row['regret'])} | {row['different_actions']}/{row['utility']['n']} |")
    lines += ['', 'Utility contrasts use identical truth particles and avoid maximizing over truth to define the policy value. '
              'Wrong action and regret use a finite-Monte-Carlo oracle and can be unstable when its top actions are close; '
              'oracle maximization can bias regret upward. Constant contrast samples have unresolved interval bounds. '
              'The learned policy has access to past delivered packets and an offline training advantage from known simulated families. '
              'These comparisons cannot establish inherent information value or a factory acquisition ranking. '
              'Quick and full share a test prefix and must not be pooled.', '',
              'Audit: [protocol.json](protocol.json), [seed-bank.csv](seed-bank.csv), [training-targets.csv](training-targets.csv), '
              '[features.csv](features.csv), [feature-names.json](feature-names.json), [models.json](models.json), '
              '[action-values.csv](action-values.csv), [truth-futures.csv](truth-futures.csv), '
              '[decisions.csv](decisions.csv), [paired-values.csv](paired-values.csv), [summary.json](summary.json).', '']
    (stage / 'report.md').write_text('\n'.join(lines), encoding='utf-8')


def training_source_label(source: Path) -> str:
    """Record the actual input without publishing external directory names."""
    repo = Path(__file__).resolve().parents[2]
    try:
        return source.resolve().relative_to(repo).as_posix()
    except ValueError:
        return source.name


def run_estimator_check(config: EstimatorConfig, output: Path, source: Path, *, profile: str = 'custom', progress: bool = False) -> dict:
    """Stage complete artifacts; no input evidence or simulator is modified."""
    targets, train_particles = _load_targets(source)
    bank = test_bank(config.histories)
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.estimator-check-', dir=output) as folder:
        stage = Path(folder)
        protocol = {'config': asdict(config), 'profile': profile, 'train_seeds': list(TRAIN_SEEDS),
                    'train_histories': len(targets), 'train_truth_particles': train_particles,
                    'test_bank': 'prefix of each scenario in channel_value.seed_bank(ChannelConfig())',
                    'ridge_penalty': RIDGE, 'selection': 'fixed before heldout simulation; no hyperparameter search',
                    'intervention_cost': COST, 'packet_charge': CHARGE, 'refreshes': list(REFRESHES),
                    'training_source': training_source_label(source),
                    'training_source_sha256': sha256(source.read_bytes()).hexdigest(),
                    'source_sha256': sha256(Path(__file__).read_bytes()).hexdigest(),
                    'truth_tape': 'decision_model.truth_actions(scenario, snapshot160, particles, seed); SeedSequence([seed,303])',
                    'statistical_unit': 'independent heldout history within scenario; training set fixed',
                    'intervals': 'descriptive unadjusted 95% paired t; Wilson marginal wrong-action; constant contrasts unresolved'}
        (stage / 'protocol.json').write_text(json.dumps(protocol, indent=2) + '\n', encoding='utf-8')
        write_csv(stage / 'seed-bank.csv', [{**x, 'split': 'test'} for x in bank])
        started = time.perf_counter()
        features, target_rows, xs, ys = [], [], {s: [] for s in STREAMS}, []
        for (scenario, seed), target in sorted(targets.items()):
            history = make_history(scenario, seed)
            identity = {'scenario': scenario, 'replication': seed - TRAIN_SEEDS[0], 'seed': seed}
            for stream in STREAMS:
                x = history_features(history, stream)
                xs[stream].append(x)
                features.append(_feature_row(identity, stream, 'train', x))
            ys.append(target)
            target_rows.append({**identity, 'gain_m2': float(target[0]), 'gain_m3': float(target[1])})
        models = {s: fit_ridge(np.array(xs[s]), np.array(ys)) for s in STREAMS}
        (stage / 'models.json').write_text(json.dumps({s: {k: v.tolist() for k, v in model.items()} for s, model in models.items()}, indent=2) + '\n', encoding='utf-8')
        names = packet_features(available_view(history, 'sink', BASELINE))[0]
        (stage / 'feature-names.json').write_text(json.dumps([f'packet_{refresh}:{name}' for refresh in REFRESHES for name in names], indent=2) + '\n', encoding='utf-8')
        write_csv(stage / 'training-targets.csv', target_rows)
        decisions, action_values, futures, pairs = [], [], [], []
        for identity in bank:
            scenario, seed = identity['scenario'], identity['seed']
            history = make_history(scenario, seed)
            snapshot = next(x for x in history.snapshots if x.time == DECISION_ORIGIN)
            truth = truth_actions(scenario, snapshot, config.truth_particles, seed)
            futures.extend({'scenario': scenario, 'seed': seed, 'particle': i,
                            **{a.name: int(values[j]) for j, a in enumerate(ACTIONS)}} for i, values in enumerate(truth))
            chosen, scores = {}, {}
            for stream in STREAMS:
                schedule = schedule_updates(history, stream, 'periodic')
                if schedule != REFRESHES[1:]:
                    raise RuntimeError('Periodic delivery recipe changed.')
                view = available_view(history, stream, schedule[-1])
                x = history_features(history, stream)
                features.append(_feature_row(identity, stream, 'test', x))
                gains = predict_gains(models[stream], x[None, :])[0]
                counts = forecast_actions(view, fit_model(view), DECISION_ORIGIN, config.forecast_particles,
                                          seed + DECISION_ORIGIN * 10000).mean(axis=0)
                for policy, values, action in (('learned', np.r_[0., gains], choose_gains(gains)),
                                                ('original', counts - counts[0], int(np.argmax(counts - [0., COST, COST])))):
                    key = f'{policy}:{stream}'
                    chosen[key], scores[key] = action, score_action(action, truth)
                    decisions.append({**identity, 'stream': stream, 'policy': policy, **scores[key]})
                    action_values.append({**identity, 'stream': stream, 'policy': policy,
                                          **{f'gain_{a.name}': float(values[i]) for i, a in enumerate(ACTIONS)},
                                          **{f'{k}_cutoff': v for k, v in view.cutoffs.items()}})
            comparisons = [(f'learned:{s}', f'original:{s}') for s in STREAMS]
            comparisons += [(f'{p}:sink', f'{p}:{s}') for p in ('learned', 'original') for s in ('states', 'stations')]
            for left, right in comparisons:
                delta = truth[:, chosen[left]] - truth[:, chosen[right]]
                pairs.append({**identity, 'comparison': f'{left} minus {right}',
                              **{metric: float(scores[left][metric]) - float(scores[right][metric]) for metric in ('utility', 'wrong_action', 'regret')},
                              'different_actions': chosen[left] != chosen[right],
                              'truth_mc_se': float(delta.std(ddof=1) / sqrt(len(truth)))})
            if progress and ((identity['replication'] + 1) % 8 == 0 or identity['replication'] + 1 == config.histories):
                print(f"{scenario}: {identity['replication'] + 1}/{config.histories}; {time.perf_counter() - started:.1f}s", flush=True)
        conditions, contrasts = [], []
        for scenario in SCENARIOS:
            for stream in STREAMS:
                for policy in ('learned', 'original'):
                    group = [r for r in decisions if (r['scenario'], r['stream'], r['policy']) == (scenario, stream, policy)]
                    conditions.append({'scenario': scenario, 'stream': stream, 'policy': policy,
                                       **{m: paired_interval([r[m] for r in group]) for m in ('utility', 'regret')},
                                       'wrong_action': _proportion_interval([float(r['wrong_action']) for r in group]),
                                       'oracle_unresolved_rate': float(np.mean([r['oracle_unresolved'] for r in group]))})
            for label in dict.fromkeys(r['comparison'] for r in pairs):
                group = [r for r in pairs if r['scenario'] == scenario and r['comparison'] == label]
                contrasts.append({'scenario': scenario, 'comparison': label,
                                  **{m: paired_interval([r[m] for r in group]) for m in ('utility', 'wrong_action', 'regret')},
                                  'different_actions': sum(r['different_actions'] for r in group),
                                  'evaluation_mc_se_of_mean': sqrt(sum(r['truth_mc_se']**2 for r in group)) / len(group)})
        summary = {'config': asdict(config), 'profile': profile, 'conditions': conditions,
                   'contrasts': contrasts, 'runtime_seconds': time.perf_counter() - started}
        for name, rows in (('features', features), ('truth-futures', futures), ('action-values', action_values),
                           ('decisions', decisions), ('paired-values', pairs)):
            write_csv(stage / f'{name}.csv', rows)
        (stage / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
        _report(stage, summary)
        for artifact in stage.iterdir():
            artifact.replace(output / artifact.name)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', choices=PROFILES, default='quick')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--training-truth', type=Path, default=Path('docs/evidence/decision-full/truth-futures.csv'))
    parser.add_argument('--progress', action='store_true')
    args = parser.parse_args()
    result = run_estimator_check(PROFILES[args.profile], args.out, args.training_truth,
                                 profile=args.profile, progress=args.progress)
    print(f"Wrote {args.out}; runtime {result['runtime_seconds']:.1f}s")


if __name__ == '__main__':
    main()
