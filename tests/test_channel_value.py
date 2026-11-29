"""Economic contrast, honest ties, and independent seed-bank checks."""

import csv

import numpy as np
import pytest

from line_calibration.channel_value import (
    ChannelConfig, PROFILES, assess_priority, paired_value, run_channel_value,
    seed_bank, select_action,
)


def test_cost_changes_choice_and_rescores_paired_utility():
    states = np.array([10., 13., 11.])
    stations = np.array([10., 12., 11.])
    truth = np.array([[10., 14., 11.], [11., 14., 12.]])
    low = paired_value(states, stations, truth, 2.5)
    high = paired_value(states, stations, truth, 3.5)
    assert low['states_action'] == 'm2'
    assert low['stations_action'] == 'keep'
    assert low['utility_difference'] == pytest.approx(1.)
    assert low['premium_per_packet'] == pytest.approx(.25)
    assert high['states_action'] == high['stations_action'] == 'keep'
    assert high['utility_difference'] == 0
    assert high['truth_mc_se'] == 0
    assert select_action(np.array([10., 12.5, 12.5]), 2.5) == 0


def test_identical_sample_decisions_cannot_prove_population_equivalence():
    result = assess_priority([0.] * 256, [False] * 256, alpha=.0125, price=0.)
    assert result['priority'] == 'unresolved'
    assert result['equivalence'] == 'unresolved'
    assert result['utility_difference']['lower'] is None
    assert result['disagreement_rate']['upper'] > 0


def test_price_is_external_and_direction_is_states_minus_stations():
    values = [.9, 1., 1.1] * 20
    at_zero = assess_priority(values, [True] * 60, alpha=.0125, price=0)
    expensive = assess_priority(values, [True] * 60, alpha=.0125, price=.5)
    assert at_zero['priority'] == 'states'
    assert expensive['priority'] == 'stations'
    assert expensive['net_difference']['mean'] == pytest.approx(-1.)


def test_new_seed_bank_is_frozen_unique_and_disjoint_from_original():
    full = seed_bank(PROFILES['full'])
    quick = seed_bank(PROFILES['quick'])
    assert full == seed_bank(PROFILES['full'])
    identifiers = [row['seed'] for row in full]
    assert len(identifiers) == len(set(identifiers)) == 4 * 256
    assert not set(identifiers) & set(range(4200, 4280))
    for scenario in {row['scenario'] for row in full}:
        assert [r for r in quick if r['scenario'] == scenario] == [r for r in full if r['scenario'] == scenario][:4]


def test_small_end_to_end_exports_rescorable_evidence(tmp_path):
    config = ChannelConfig(replications=2, forecast_particles=2, truth_particles=4)
    report = run_channel_value(config, tmp_path)
    assert len(report['primary']) == 4
    assert all(row['utility_difference']['n'] == 2 for row in report['primary'])
    with (tmp_path / 'paired-values.csv').open(newline='') as file:
        paired = list(csv.DictReader(file))
    assert len(paired) == 4 * 2 * 3
    assert (tmp_path / 'protocol.json').exists()
    assert (tmp_path / 'action-counts.csv').exists()
    assert (tmp_path / 'truth-futures.csv').exists()
    assert (tmp_path / 'forecasts.csv').exists()
    assert (tmp_path / 'report.md').exists()
    assert all(float(row['premium_per_packet']) * 4 == pytest.approx(float(row['utility_difference'])) for row in paired)
    with (tmp_path / 'action-counts.csv').open(newline='') as file:
        predictions = list(csv.DictReader(file))
    with (tmp_path / 'truth-futures.csv').open(newline='') as file:
        futures = list(csv.DictReader(file))
    for row in paired:
        actions = {}
        utility = {}
        cost = float(row['intervention_cost'])
        truth = [future for future in futures if (future['scenario'], future['seed']) == (row['scenario'], row['seed'])]
        for stream in ('states', 'stations'):
            group = [p for p in predictions if (p['scenario'], p['seed'], p['stream']) == (row['scenario'], row['seed'], stream)]
            forecast = [sum(int(p[action]) for p in group) / len(group) - (cost if action != 'keep' else 0.) for action in ('keep', 'm2', 'm3')]
            action = ('keep', 'm2', 'm3')[int(np.argmax(forecast))]
            actions[stream] = action
            utility[stream] = sum(int(p[action]) for p in truth) / len(truth) - (cost if action != 'keep' else 0.) - .2
            assert action == row[f'{stream}_action']
            assert utility[stream] == pytest.approx(float(row[f'{stream}_utility']))
        assert utility['states'] - utility['stations'] == pytest.approx(float(row['utility_difference']))


def test_economic_equivalence_needs_a_margin_and_enough_disagreements():
    result = assess_priority([-.02, .02] * 128, [True] * 256, alpha=.0125, price=0.)
    assert result['equivalence'] == 'within_prespecified_margin'
    assert result['priority'] == 'unresolved'
    rare = assess_priority([-.02, .02] * 128, [True] * 19 + [False] * 237, alpha=.0125, price=0.)
    assert rare['equivalence'] == 'unresolved'


def test_repeated_quick_run_replaces_only_generated_artifacts(tmp_path):
    config = PROFILES['quick']
    unrelated = tmp_path / 'user-notes.txt'
    unrelated.write_text('retain me')
    first = run_channel_value(config, tmp_path)
    deterministic_files = ('seed-bank.csv', 'action-counts.csv', 'truth-futures.csv', 'paired-values.csv', 'forecasts.csv')
    before = {name: (tmp_path / name).read_bytes() for name in deterministic_files}
    second = run_channel_value(config, tmp_path)
    assert before == {name: (tmp_path / name).read_bytes() for name in deterministic_files}
    assert first['primary'] == second['primary']
    assert first['protocol']['frozen_at_utc'] != second['protocol']['frozen_at_utc']
    assert unrelated.read_text() == 'retain me'
    assert not list(tmp_path.glob('.channel-value-*'))


def test_partial_failed_run_keeps_prior_complete_evidence(tmp_path, monkeypatch):
    import line_calibration.channel_value as channel

    config = ChannelConfig(2, 2, 4)
    run_channel_value(config, tmp_path)
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    original = channel.make_history
    calls = 0

    def fail_second_history(scenario, seed):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError('injected second-history failure')
        return original(scenario, seed)

    monkeypatch.setattr(channel, 'make_history', fail_second_history)
    with pytest.raises(RuntimeError, match='second-history'):
        run_channel_value(config, tmp_path)
    assert calls == 2
    assert before == {p.name: p.read_bytes() for p in tmp_path.iterdir()}


def test_retry_after_preexisting_partial_protocol_succeeds(tmp_path):
    (tmp_path / 'protocol.json').write_text('interrupted earlier attempt')
    report = run_channel_value(ChannelConfig(2, 2, 4), tmp_path)
    assert len(report['primary']) == 4
    assert (tmp_path / 'summary.json').exists()


@pytest.mark.parametrize('price', [float('nan'), float('inf')])
def test_external_price_must_be_finite(tmp_path, price):
    with pytest.raises(ValueError, match='finite'):
        run_channel_value(ChannelConfig(replications=2), tmp_path, price_premium=price)
