"""Offline tests for the shared client: no key, no network."""
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import seneca  # noqa: E402

GRID = [-0.05, -0.01, -0.007, -0.005, -0.004, -0.003, -0.002, -0.001, -0.0005, -0.0002, 0.0,
        0.0002, 0.0005, 0.001, 0.002, 0.003, 0.004, 0.005, 0.007, 0.01, 0.05]


def test_cdf_reads_the_21_point_curve():
    assert seneca.cdf(GRID, -1) == 0.0 and seneca.cdf(GRID, 1) == 1.0
    assert seneca.cdf(GRID, 0.0) == 0.5            # the median
    assert abs(seneca.cdf(GRID, -0.01) - 0.05) < 1e-12
    assert abs(seneca.cdf(GRID, 0.006) - 0.875) < 1e-12  # halfway between the 85 % and 90 % points


def test_target_and_log_return():
    f = {'as_of': '2026-12-01T10:00:00+00:00', 'close': 100.0}
    assert seneca.target(f, 3) == datetime(2026, 12, 1, 13, tzinfo=timezone.utc)
    assert abs(seneca.log_return(f, 101.0) - 0.00995033) < 1e-8


def test_bars_by_close_keys_on_the_close_time():
    rows = [{'t': '2026-12-01T11:00:00+00:00', 'ds': '2026-12-01T10:00:00+00:00', 'close': 1.0}]
    assert seneca.bars_by_close(rows)[datetime(2026, 12, 1, 11, tzinfo=timezone.utc)]['close'] == 1.0


def test_forecasts_pages_back_without_duplicates(monkeypatch):
    # 1,200 hourly forecasts; pages of up to 500, newest first, the boundary repeated (as the API does).
    from datetime import timedelta
    t0 = datetime(2026, 10, 1, tzinfo=timezone.utc)
    all_f = [{'as_of': (t0 + timedelta(hours=h)).isoformat()} for h in range(1200)]
    by = {f['as_of']: f for f in all_f}
    order = sorted(by, reverse=True)

    def fake_get(path, params):
        start = 0 if 'before' not in params else order.index(params['before'])
        return {'forecasts': [by[k] for k in order[start:start + params['num']]]}
    monkeypatch.setattr(seneca, '_get', fake_get)
    fs = seneca.forecasts('Bitcoin', 600)
    assert len(fs) == 600 and len({f['as_of'] for f in fs}) == 600
    assert [f['as_of'] for f in fs] == sorted(f['as_of'] for f in fs)  # oldest first
    assert fs[-1]['as_of'] == order[0]                                 # ends at the newest


def test_hours_to_cover_is_capped_at_90_days():
    fs = [{'as_of': '2020-01-01T00:00:00+00:00'}]
    assert seneca.hours_to_cover(fs) == 2160
