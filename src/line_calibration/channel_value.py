"""Confirmatory paired value of periodic state versus station telemetry.

Run ``python -m line_calibration.channel_value --profile full --out PATH``.
The original simulator, estimators and evidence are reused without alteration.
"""

import argparse
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from math import isfinite, sqrt
from pathlib import Path
from statistics import fmean, stdev
from tempfile import TemporaryDirectory
import time

import numpy as np
from scipy.stats import t

from line_calibration.decision_model import (
    ACTIONS, BASELINE, DECISION_ORIGIN, HORIZON, PACKET_COST, SCENARIOS,
    available_view, fit_model, forecast_actions, make_history, schedule_updates,
    truth_actions,
)
from line_calibration.decision_study import _proportion_interval
from line_calibration.study import write_csv

ROOT_SEED = 2026112901
COSTS = (1.5, 2.5, 3.5)
PRIMARY_COST = 2.5
PACKETS = 4
MARGIN = 0.20
PRIMARY_ALPHA = 0.05 / len(SCENARIOS)
MIN_DISAGREEMENTS = 20


@dataclass(frozen=True)
class ChannelConfig:
    replications: int = 256
    forecast_particles: int = 48
    truth_particles: int = 96

    def __post_init__(self) -> None:
        for name in ('replications', 'forecast_particles', 'truth_particles'):
            value = getattr(self, name)
            minimum = 1 if name == 'forecast_particles' else 2
            if type(value) is not int or value < minimum:
                raise ValueError(f'{name} must be an integer >= {minimum}.')


PROFILES = {'quick': ChannelConfig(4, 4, 8), 'full': ChannelConfig()}


def seed_bank(config: ChannelConfig) -> list[dict]:
    """Disjoint histories across scenarios; quick is a prefix of the full bank."""
    bank = []
    for scenario, namespace in zip(SCENARIOS, np.random.SeedSequence(ROOT_SEED).spawn(len(SCENARIOS))):
        # Spawn by history index, rather than drawing an n-dependent array.
        for index, history_seed in enumerate(namespace.spawn(config.replications)):
            seed = int(history_seed.generate_state(1, dtype=np.uint64)[0])
            bank.append({'scenario': scenario, 'replication': index, 'seed': seed})
    seeds = [row['seed'] for row in bank]
    if len(seeds) != len(set(seeds)) or set(seeds) & set(range(4200, 4280)):
        raise RuntimeError('Seed-bank collision with another history or original bank.')
    return bank


def select_action(counts: np.ndarray, cost: float) -> int:
    """Reselect at each intervention price; deterministic ties keep, M2, M3."""
    return int(np.argmax(counts - np.array([0., cost, cost])))


def paired_value(states: np.ndarray, stations: np.ndarray, truth: np.ndarray, cost: float) -> dict:
    left, right = select_action(states, cost), select_action(stations, cost)
    charges = np.array([0., cost, cost])
    differences = truth[:, left] - charges[left] - truth[:, right] + charges[right]
    delta = float(differences.mean())
    return {
        'states_action': ACTIONS[left].name, 'stations_action': ACTIONS[right].name,
        'different_decisions': left != right,
        'states_utility': float(truth[:, left].mean() - charges[left] - PACKETS * PACKET_COST),
        'stations_utility': float(truth[:, right].mean() - charges[right] - PACKETS * PACKET_COST),
        'utility_difference': delta, 'premium_per_packet': delta / PACKETS,
        'truth_mc_se': float(differences.std(ddof=1) / sqrt(len(differences))),
    }


def interval(values: list[float], alpha: float = .05, *, guard_degenerate: bool = False) -> dict:
    mean = fmean(values)
    sd = stdev(values)
    # Observed equal choices give exactly zero contrast, but do not rule out
    # unobserved rare decision differences in the population of histories.
    half = float(t.ppf(1 - alpha / 2, len(values) - 1)) * sd / sqrt(len(values))
    available = not guard_degenerate or sd > 0
    return {'mean': mean, 'lower': mean - half if available else None,
            'upper': mean + half if available else None, 'n': len(values),
            'confidence': 1 - alpha, 'degenerate_sample': sd == 0}


def assess_priority(values: list[float], disagreements: list[bool], *, alpha: float, price: float) -> dict:
    """Price is state packet cost minus station packet cost, in item equivalents."""
    utility = interval(values, alpha, guard_degenerate=True)
    premium = {**utility, **{key: utility[key] / PACKETS if utility[key] is not None else None
                           for key in ('mean', 'lower', 'upper')}}
    net = {**utility, **{key: utility[key] - PACKETS * price if utility[key] is not None else None
                       for key in ('mean', 'lower', 'upper')}}
    adequate = sum(disagreements) >= MIN_DISAGREEMENTS and utility['lower'] is not None
    priority = 'unresolved'
    if adequate and net['lower'] > 0:
        priority = 'states'
    elif adequate and net['upper'] < 0:
        priority = 'stations'
    equivalent = adequate and utility['lower'] > -MARGIN and utility['upper'] < MARGIN
    return {'utility_difference': utility, 'break_even_premium_per_packet': premium,
            'external_price_premium_per_packet': price, 'net_difference': net,
            'priority': priority, 'equivalence': 'within_prespecified_margin' if equivalent else 'unresolved',
            'disagreements': sum(disagreements),
            'disagreement_rate': _proportion_interval([float(x) for x in disagreements]),
            'minimum_disagreements_for_direction_or_equivalence': MIN_DISAGREEMENTS}


def _fmt(ci: dict) -> str:
    if ci['lower'] is None:
        return f"{ci['mean']:+.3f}; uncertainty unresolved (constant sample)"
    return f"{ci['mean']:+.3f} [{ci['lower']:+.3f}, {ci['upper']:+.3f}]"


def _write_report(output: Path, report: dict) -> None:
    lines = [
        '# State versus station telemetry value', '',
        f"Frozen protocol: [channel-value.md](../../channel-value.md). Profile: {report['profile']}. "
        f"{report['config']['replications']} independent histories per scenario; "
        f"{report['config']['forecast_particles']} forecast / {report['config']['truth_particles']} matched independent truth particles. "
        f"Runtime {report['runtime_seconds']:.1f}s.", '',
        'Positive paired utility and break-even premium favor states. Premium is the extra acquisition cost per state packet '
        'relative to a station packet, in completed-item equivalents. Each stream buys four packets; equal base telemetry '
        'charges cancel. Prices exclude installation/bytes unless those costs are amortized into the external price.', '',
        '## Primary periodic comparison at intervention cost 2.50', '',
        'Intervals are 98.75% Student t intervals across independent histories, providing nominal Bonferroni 95% simultaneous '
        'coverage across the four scenarios. They include finite truth Monte Carlo noise and describe this '
        f"{report['config']['forecast_particles']}-particle forecast procedure, not an exact-forecast limit.", '',
        '| Scenario | States minus stations utility | Break-even premium / packet | Different decisions (95% Wilson interval) | Economic direction at supplied price | Equivalence |',
        '|---|---|---|---:|---|---|',
    ]
    for row in report['primary']:
        disagreement = row['disagreement_rate']
        lines.append(f"| {row['scenario']} | {_fmt(row['utility_difference'])} | {_fmt(row['break_even_premium_per_packet'])} | "
                     f"{row['disagreements']}/{row['utility_difference']['n']} "
                     f"[{disagreement['lower']:.1%}, {disagreement['upper']:.1%}] | {row['priority']} | {row['equivalence']} |")
    if all(row['priority'] == 'unresolved' for row in report['primary']):
        lines += ['', 'No stream meets the prespecified prioritization criteria at the supplied acquisition price. '
                  'Unresolved comparisons do not establish equality of the sensors or of their population policy values.']
    lines += ['', f"Supplied external state-minus-station price: {report['price_premium_per_packet']:+.3f} per packet. "
              'Compare that price to the entire break-even interval, rather than just its mean. No price was fitted to these outcomes.', '',
              'Equivalence means the entire interval is inside ±0.20 items per decision (±0.05 per packet), an explicitly '
              'illustrative decision tolerance. This is not equality or a factory-derived economic threshold. '
              'Direction/equivalence requires at least 20 observed different decisions. Constant samples have no economic '
              'CI or equivalence verdict; zero sample differences cannot establish zero population value.', '',
              '## Intervention-cost sensitivity (exploratory)', '',
              'Actions are reselected from saved forecast counts at each price, and matched truth counts are rescored with '
              'the same price. Merely subtracting a different charge from the original chosen actions would answer a different question. '
              'These are unadjusted 95% intervals, not extra confirmatory tests.', '',
              '| Scenario | Intervention cost | Utility difference | Break-even premium / packet | Different decisions | Direction | Equivalence (exploratory) |',
              '|---|---:|---|---|---:|---|---|']
    for row in report['sensitivity']:
        lines.append(f"| {row['scenario']} | {row['intervention_cost']:.2f} | {_fmt(row['utility_difference'])} | "
                     f"{_fmt(row['break_even_premium_per_packet'])} | {row['disagreements']} | {row['priority']} | {row['equivalence']} |")
    lines += ['', '## Early forecast loss and finite horizon', '',
              'MAE is the average absolute count error at origins 120 and 140 against the shared no-action history. '
              'The paired difference below is states minus stations (negative favors states). It is a diagnostic, not an economic ranking.', '',
              '| Scenario | Early MAE difference (95% CI) |', '|---|---|']
    for row in report['early_forecast_loss']:
        lines.append(f"| {row['scenario']} | {_fmt(row['difference'])} |")
    lines += ['', 'The decision occurs only at minute160 and counts output until190. No interventions are made at the early '
              'forecast origins; the first three packets therefore support diagnostics but do not incur avoided-loss benefits '
              'from earlier action. Starting queues, delayed state initialization, and end-of-window work affect this ranking. '
              'No value is assigned to work completed after190; a long-run operating or acquisition decision may rank streams differently.', '',
              '## Limits and audit', '',
              'This follows up the unresolved state/event contrast in an earlier exploratory experiment using a new independent '
              'seed bank. Only the periodic policy and these two streams are rerun. It does not retest sink controls, fluid rules, '
              'or refresh policies. Scenarios remain synthetic and the estimators remain those of the original study. '
              'Station packets contain service start/finish records; state packets contain coarse machine ages plus buffer state, '
              'so this comparison bundles different information and different reconstruction methods.', '',
              'The target is difference in policy value, evaluated with independent matched action futures. No maximum over truth '
              'means is taken, avoiding finite-oracle selection bias. A per-history truth Monte Carlo SE is exported; particles are '
              'never treated as independent histories. History CIs still rely on a t approximation and may be fragile with rare '
              'discordance; the prespecified 20-disagreement gate is a conservative reporting rule, not a coverage theorem. '
              'Wilson disagreement intervals are descriptive 95% intervals. Unresolved comparisons remain unresolved.', '',
              '`protocol.json` and `seed-bank.csv` are written before simulation; `action-counts.csv`, `truth-futures.csv`, '
              '`paired-values.csv` and `forecasts.csv` allow direct audit and cost rescoring. `summary.json` contains all intervals. '
              'Quick is a smoke check and shares a prefix of the full bank; never pool quick and full. '
              'Timestamps and elapsed runtime are execution metadata; reproducibility refers to seeds, simulated counts, '
              'chosen actions and numerical summaries. Normal repeated runs replace only generated artifacts after '
              'successful simulation in a temporary staging directory; failure leaves the prior complete set intact.', '']
    (output / 'report.md').write_text('\n'.join(lines), encoding='utf-8')


def run_channel_value(config: ChannelConfig, output: Path, *, price_premium: float = 0., profile: str = 'custom', show_progress: bool = False) -> dict:
    """Publish completed generated artifacts; preserve prior output on failure."""
    if not isfinite(price_premium):
        raise ValueError('External price premium must be finite.')
    output.mkdir(parents=True, exist_ok=True)
    # Match operations.py: stage inside the requested directory and replace
    # generated files only after every simulation/report step succeeds.
    # TemporaryDirectory cleans up only the directory created by this call.
    with TemporaryDirectory(prefix='.channel-value-', dir=output) as staging:
        stage = Path(staging)
        report = _run_channel_value_staged(config, stage, price_premium=price_premium,
                                           profile=profile, show_progress=show_progress)
        for artifact in stage.iterdir():
            artifact.replace(output / artifact.name)
    return report


def _run_channel_value_staged(config: ChannelConfig, output: Path, *, price_premium: float, profile: str, show_progress: bool) -> dict:
    bank = seed_bank(config)
    protocol = {
        'frozen_at_utc': datetime.now(timezone.utc).isoformat(), 'config': asdict(config),
        'root_seed': ROOT_SEED, 'policy': 'periodic', 'streams': ['states', 'stations'],
        'refreshes': [110, 125, 145, 160], 'primary_intervention_cost': PRIMARY_COST,
        'sensitivity_intervention_costs': [1.5, 3.5], 'primary_alpha_per_scenario': PRIMARY_ALPHA,
        'equivalence_margin_items_per_decision': MARGIN, 'minimum_disagreements': MIN_DISAGREEMENTS,
        'external_price_premium_per_packet': price_premium,
        'statistical_unit': 'independent history; disjoint scenarios',
        'contrast': 'states minus stations; net conditional expected output, no selected truth oracle',
        'code_modules_unchanged': ['decision_model', 'line'],
    }
    (output / 'protocol.json').write_text(json.dumps(protocol, indent=2) + '\n', encoding='utf-8')
    write_csv(output / 'seed-bank.csv', bank)
    started = time.perf_counter()
    paired, action_counts, futures, forecasts = [], [], [], []
    for identity in bank:
        scenario, seed = identity['scenario'], identity['seed']
        history = make_history(scenario, seed)
        snapshot = next(state for state in history.snapshots if state.time == DECISION_ORIGIN)
        truth = truth_actions(scenario, snapshot, config.truth_particles, seed)
        futures.extend({'scenario': scenario, 'seed': seed, 'particle': particle,
                        **{a.name: int(counts[i]) for i, a in enumerate(ACTIONS)}} for particle, counts in enumerate(truth))
        estimated, early_losses = {}, {}
        for stream in ('states', 'stations'):
            schedule = schedule_updates(history, stream, 'periodic')
            if len(schedule) != PACKETS:
                raise RuntimeError('Primary packet count changed.')
            losses = []
            for origin in (120, 140, DECISION_ORIGIN):
                refresh = max((x for x in schedule if x <= origin), default=BASELINE)
                view = available_view(history, stream, refresh)
                actions = ACTIONS if origin == DECISION_ORIGIN else (ACTIONS[0],)
                counts = forecast_actions(view, fit_model(view), origin, config.forecast_particles,
                                          seed + origin * 10000, actions=actions)
                if origin == DECISION_ORIGIN:
                    estimated[stream] = counts.mean(axis=0)
                    for particle, sample in enumerate(counts):
                        action_counts.append({'scenario': scenario, 'seed': seed, 'stream': stream, 'particle': particle,
                                              **{a.name: int(sample[i]) for i, a in enumerate(ACTIONS)},
                                              **{f'{k}_cutoff': v for k, v in view.cutoffs.items()}})
                else:
                    actual = sum(origin <= departure < origin + HORIZON for departure in history.departures)
                    error = abs(float(counts[:, 0].mean()) - actual)
                    losses.append(error)
                    forecasts.append({'scenario': scenario, 'seed': seed, 'stream': stream, 'origin': origin,
                                      'forecast': float(counts[:, 0].mean()), 'actual': actual, 'absolute_error': error,
                                      **{f'{k}_cutoff': v for k, v in view.cutoffs.items()}})
            early_losses[stream] = fmean(losses)
        for cost in COSTS:
            paired.append({'scenario': scenario, 'seed': seed, 'intervention_cost': cost,
                           **paired_value(estimated['states'], estimated['stations'], truth, cost),
                           'early_mae_difference': early_losses['states'] - early_losses['stations']})
        if show_progress and ((identity['replication'] + 1) % 32 == 0 or identity['replication'] + 1 == config.replications):
            print(f"{scenario}: {identity['replication'] + 1}/{config.replications}; elapsed {time.perf_counter() - started:.1f}s", flush=True)
    primary, sensitivity, early = [], [], []
    for scenario in SCENARIOS:
        for cost in COSTS:
            group = [row for row in paired if row['scenario'] == scenario and row['intervention_cost'] == cost]
            alpha = PRIMARY_ALPHA if cost == PRIMARY_COST else .05
            result = {'scenario': scenario, 'intervention_cost': cost,
                      **assess_priority([row['utility_difference'] for row in group], [row['different_decisions'] for row in group],
                                        alpha=alpha, price=price_premium),
                      'evaluation_mc_se_of_mean_difference': sqrt(sum(row['truth_mc_se']**2 for row in group)) / len(group)}
            (primary if cost == PRIMARY_COST else sensitivity).append(result)
            if cost == PRIMARY_COST:
                early.append({'scenario': scenario, 'difference': interval([row['early_mae_difference'] for row in group])})
    report = {'config': asdict(config), 'profile': profile, 'protocol': protocol,
              'price_premium_per_packet': price_premium, 'primary': primary, 'sensitivity': sensitivity,
              'early_forecast_loss': early, 'runtime_seconds': time.perf_counter() - started}
    for name, rows in [('paired-values', paired), ('action-counts', action_counts), ('truth-futures', futures), ('forecasts', forecasts)]:
        write_csv(output / f'{name}.csv', rows)
    (output / 'summary.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    _write_report(output, report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', choices=tuple(PROFILES), default='full')
    parser.add_argument('--out', type=Path, default=Path('results/channel-value'))
    parser.add_argument('--price-premium', type=float, default=0., help='Externally chosen state-minus-station acquisition cost per packet, in item equivalents.')
    args = parser.parse_args()
    run_channel_value(PROFILES[args.profile], args.out, price_premium=args.price_premium, profile=args.profile, show_progress=True)
    print(f'Results written to {args.out.resolve()}')


if __name__ == '__main__':
    main()
