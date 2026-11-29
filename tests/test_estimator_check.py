"""Leakage and matched-evaluation checks for the frozen estimator diagnostic."""

from dataclasses import replace
import csv
import json
from pathlib import Path

import numpy as np
import pytest

from line_calibration import estimator_check as ec
from line_calibration.decision_model import History, STREAMS, make_history
from line_calibration.line import Operation


@pytest.mark.parametrize('stream', STREAMS)
def test_features_cannot_see_hidden_post_origin_records(stream):
    history = make_history('bottleneck_shift', 4200)
    truncated = History(tuple(x for x in history.snapshots if x.time <= 160),
                        tuple(x for x in history.operations if x.finished_at < 160),
                        tuple(x for x in history.departures if x < 160))
    poisoned = replace(truncated,
                       operations=truncated.operations + (Operation(999999, 1, 160, 161),),
                       departures=truncated.departures + (160.01,) * 100)
    np.testing.assert_array_equal(ec.history_features(history, stream),
                                  ec.history_features(poisoned, stream))


def test_test_bank_is_disjoint_and_prefix_stable():
    bank = ec.test_bank(2)
    longer = ec.test_bank(3)
    assert bank == [x for x in longer if x['replication'] < 2]
    assert not ({x['seed'] for x in bank} & set(ec.TRAIN_SEEDS))
    with pytest.raises(ValueError, match='overlap'):
        ec.assert_disjoint([4200])


def test_ridge_scaling_is_fitted_on_training_only():
    x = np.array([[1., 2.], [3., 2.], [5., 2.]])
    y = np.array([[1., 2.], [3., 4.], [5., 6.]])
    model = ec.fit_ridge(x, y)
    before = model['mean'].copy()
    prediction = ec.predict_gains(model, np.array([[10000., -10000.]]))
    np.testing.assert_array_equal(model['mean'], before)
    np.testing.assert_allclose(model['mean'], [3., 2.])
    assert prediction.shape == (1, 2)
    assert np.isfinite(prediction).all()


def test_paired_interval_does_not_claim_certainty_from_constant_contrasts():
    ci = ec.paired_interval([0., 0., 0.])
    assert ci['mean'] == 0
    assert ci['lower'] is None and ci['upper'] is None
    assert ci['degenerate_sample']
    assert ec.paired_interval([1.])['lower'] is None
    varied = ec.paired_interval([-1., 0., 1.])
    assert varied['lower'] < 0 < varied['upper']


def test_realized_scoring_uses_matched_truth_and_frozen_cost():
    truth = np.array([[10., 13., 12.], [10., 14., 12.]])
    keep = ec.score_action(0, truth)
    intervene = ec.score_action(1, truth)
    assert intervene['utility'] - keep['utility'] == pytest.approx(1.)
    assert intervene['regret'] == 0
    assert keep['wrong_action']
    assert not intervene['wrong_action']
    assert ec.choose_gains(np.array([2.5, 2.5])) == 0


def test_tied_truth_actions_are_not_reported_wrong():
    truth = np.array([[10., 12.5, 12.5], [10., 12.5, 12.5]])
    assert not ec.score_action(1, truth)['wrong_action']


@pytest.mark.parametrize('stream', STREAMS)
def test_features_respect_lag_of_other_modalities(stream):
    history = make_history('abrupt_m2', 4201)
    hidden_snapshots = tuple(replace(s, queues=((1, 2, 3), (1, 2, 3)))
                             if s.time > 120 and stream != 'states' else s for s in history.snapshots)
    hidden_ops = history.operations + ((Operation(999999, 1, 120, 121),) if stream != 'stations' else ())
    hidden_sink = history.departures + ((121.,) * 100 if stream != 'sink' else ())
    poisoned = History(hidden_snapshots, hidden_ops, hidden_sink)
    np.testing.assert_array_equal(ec.history_features(history, stream), ec.history_features(poisoned, stream))


@pytest.mark.parametrize('stream', STREAMS)
def test_original_forecast_reproduces_published_periodic_evidence(stream):
    source = Path(__file__).resolve().parents[1] / 'docs/evidence/decision-full/decisions.csv'
    with source.open(newline='') as handle:
        row = next(r for r in csv.DictReader(handle)
                   if (r['scenario'], r['seed'], r['stream'], r['policy'], r['chooser'])
                   == ('stable', '4200', stream, 'periodic', 'simulation'))
    history = make_history('stable', 4200)
    view = ec.available_view(history, stream, 160)
    counts = ec.forecast_actions(view, ec.fit_model(view), 160, 24, 4200 + 160 * 10000).mean(axis=0)
    np.testing.assert_allclose(counts - [0., 2.5, 2.5],
                               [float(row[f'forecast_utility_{a.name}']) for a in ec.ACTIONS])


def test_quick_end_to_end_exports_matching_train_test_schema(tmp_path):
    source = Path(__file__).resolve().parents[1] / 'docs/evidence/decision-full/truth-futures.csv'
    alternative = tmp_path / 'alternative-training.csv'
    alternative.write_bytes(source.read_bytes())
    summary = ec.run_estimator_check(ec.EstimatorConfig(2, 1, 2), tmp_path, alternative)
    assert len(summary['conditions']) == 24
    assert len(summary['contrasts']) == 28
    with (tmp_path / 'features.csv').open(newline='') as handle:
        rows = list(csv.DictReader(handle))
    assert sum(row['split'] == 'train' for row in rows) == 320 * 3
    assert sum(row['split'] == 'test' for row in rows) == 8 * 3
    assert len(json.loads((tmp_path / 'feature-names.json').read_text())) == 150
    assert len(json.loads((tmp_path / 'models.json').read_text())['sink']['mean']) == 150
    protocol = json.loads((tmp_path / 'protocol.json').read_text())
    assert protocol['training_source'] == alternative.name
    assert str(tmp_path) not in json.dumps(protocol)


def test_training_source_label_preserves_actual_repo_relative_path():
    repo = Path(__file__).resolve().parents[1]
    assert ec.training_source_label(repo / 'docs/evidence/alternative/training.csv') == 'docs/evidence/alternative/training.csv'
