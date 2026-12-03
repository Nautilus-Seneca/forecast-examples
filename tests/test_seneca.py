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
    # 1,200 hourly forecasts; the client pages back 500 at a time.
    # As the API: newest first, at most `num`, and `before` keeps forecasts whose prediction_datetime (the bar one hour
    # before as_of) is strictly earlier.
    from datetime import timedelta
    t0 = datetime(2026, 10, 1, tzinfo=timezone.utc)
    all_f = [{'as_of': (t0 + timedelta(hours=h)).isoformat(), 'prediction_datetime': (t0 + timedelta(hours=h - 1)).isoformat()} for h in range(1200)]
    newest_first = sorted(all_f, key=lambda f: f['as_of'], reverse=True)
    requested = []

    def fake_get(path, params):
        requested.append(params['num'])
        rows = newest_first if 'before' not in params else [f for f in newest_first if f['prediction_datetime'] < params['before']]
        return {'forecasts': rows[:params['num']]}
    monkeypatch.setattr(seneca, '_get', fake_get)
    fs = seneca.forecasts('Bitcoin', 600)
    assert len(fs) == 600 and len({f['as_of'] for f in fs}) == 600
    assert [f['as_of'] for f in fs] == sorted(f['as_of'] for f in fs)  # oldest first
    assert fs[-1]['as_of'] == newest_first[0]['as_of']                  # ends at the newest
    # No overlap and no extra rows: the forecasts requested (and charged) add up to exactly num.
    assert requested == [500, 100] and sum(requested) == 600


def test_every_request_carries_the_same_view_id_and_retries_after_errors(monkeypatch):
    """A retry reuses the run's view id, so the API does not charge again for forecasts it already charged."""
    seen = []

    class Resp:
        def __init__(self, status):
            self.status_code, self.headers = status, {'Retry-After': '0'}

        def json(self):
            return {'forecasts': []}

        def raise_for_status(self):
            pass
    statuses = iter([503, 200])
    monkeypatch.setenv('SENECA_API_KEY', 'test-key')
    monkeypatch.setattr(seneca.requests, 'get', lambda url, params, headers, timeout: (seen.append(headers), Resp(next(statuses)))[1])
    monkeypatch.setattr(seneca.time, 'sleep', lambda s: None)
    seneca._get('/forecasts', {'asset': 'Bitcoin', 'num': 1})
    assert len(seen) == 2 and seen[0]['x-seneca-view'] == seen[1]['x-seneca-view'] == seneca.VIEW_ID


def test_forecasts_stops_when_history_runs_out(monkeypatch):
    rows = [{'as_of': '2026-10-01T02:00:00+00:00', 'prediction_datetime': '2026-10-01T01:00:00+00:00'}]
    calls = []
    monkeypatch.setattr(seneca, '_get', lambda path, params: (calls.append(params), {'forecasts': rows if 'before' not in params else []})[1])
    assert len(seneca.forecasts('Bitcoin', 50)) == 1 and len(calls) == 2


def test_hours_to_cover_is_capped_at_90_days():
    fs = [{'as_of': '2020-01-01T00:00:00+00:00'}]
    assert seneca.hours_to_cover(fs) == 2160
