"""A small client for the Seneca Forecasts API, shared by the examples.

    export SENECA_API_KEY=...        # your key: https://dash.nautilus.finance (Settings / API)

Forecasts are charged in credits (one per hourly forecast delivered). Market data is free.
"""
from __future__ import annotations

import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone

import requests

BASE = os.environ.get('SENECA_API_BASE', 'https://api.nautilus.finance/api/v1')
ASSETS = ('Bitcoin', 'Ethereum', 'Solana')
HOUR = timedelta(hours=1)
# One view id per run, sent as x-seneca-view: a forecast already charged under this id is not charged again, so a retry
# after a lost response (or a page fetched twice) costs nothing. The API keeps view ids for two days.
VIEW_ID = uuid.uuid4().hex


def _key() -> str:
    key = os.environ.get('SENECA_API_KEY', '').strip()
    if not key:
        sys.exit('Set SENECA_API_KEY to your Seneca API key (dash.nautilus.finance → Settings).')
    return key


def _get(path: str, params: dict) -> dict:
    """GET with the key, retrying briefly on rate limits and transient errors (retries are never charged twice: VIEW_ID)."""
    for attempt in range(5):
        r = requests.get(f'{BASE}{path}', params=params, headers={'x-api-key': _key(), 'x-seneca-view': VIEW_ID}, timeout=60)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(int(r.headers.get('Retry-After', 2 ** attempt)))
            continue
        if r.status_code == 402:
            sys.exit('Out of credits: top up at dash.nautilus.finance/billing, or ask for fewer forecasts.')
        r.raise_for_status()
        return r.json()
    r.raise_for_status()
    return r.json()


def ts(value: str) -> datetime:
    """An API timestamp as an aware UTC datetime."""
    return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(timezone.utc)


def forecasts(asset: str, num: int = 168) -> list[dict]:
    """The last `num` hourly forecasts for an asset, oldest first, paging back 500 at a time.

    Never asks for more than `num` forecasts in total, so `num` is also the most credits this call can spend.
    `before` returns forecasts whose prediction_datetime is strictly earlier, so pages don't overlap.
    """
    out: dict[str, dict] = {}
    before = None
    while len(out) < num:
        params = {'asset': asset, 'interval': '1h', 'num': min(500, num - len(out))}
        if before:
            params['before'] = before
        page = _get('/forecasts', params).get('forecasts') or []
        new = [f for f in page if f['as_of'] not in out]
        if not new:
            break  # no older forecasts
        for f in new:
            out[f['as_of']] = f
        before = page[-1]['prediction_datetime']  # newest first: the last one is the oldest
    return sorted(out.values(), key=lambda f: f['as_of'])


def market_data(asset: str, fields: str = 'open,high,low,close,volume', hours: int = 168, interval: str = '1h') -> list[dict]:
    """Actual bars from Seneca's public market data, oldest first. t = the bar close (UTC). Free."""
    return _get(f'/public/market-data/{asset}', {'fields': fields, 'hours': hours, 'interval': interval})['rows']


def hours_to_cover(fs: list[dict], extra: int = 6) -> int:
    """How many hours of bars reach back to the oldest forecast, plus a few, capped at the 90 days available."""
    oldest = min(ts(f['as_of']) for f in fs)
    return min(2160, int((datetime.now(timezone.utc) - oldest) / HOUR) + extra)


def bars_by_close(rows: list[dict]) -> dict[datetime, dict]:
    """Bars keyed by their close time, to look up the bar that ends at a forecast's target time."""
    return {ts(r['t']): r for r in rows}


def horizon(f: dict, k: int) -> dict:
    """A forecast's k-hour horizon: summary (direction, p_direction, confidence_pct, ...) and metrics (quantiles, touches)."""
    summary = next(p for p in f['summary']['per_horizon'] if p['horizon_bars'] == k)
    return {'summary': summary, 'metrics': f['metrics']['horizons'][str(k)]}


def target(f: dict, k: int) -> datetime:
    """When the k-hour horizon closes: the forecast's as_of (its last closed bar) plus k hours."""
    return ts(f['as_of']) + k * HOUR


GRID_PROBS = [i / 20 for i in range(21)]  # the return curve: the 0 %, 5 %, 10 % … 100 % points of the distribution


def cdf(grid: list[float], x: float) -> float:
    """The forecast's probability that the return is at or below x, read off its 21-point curve (linear between points)."""
    if x <= grid[0]:
        return 0.0
    if x >= grid[-1]:
        return 1.0
    for i in range(20):
        lo, hi = grid[i], grid[i + 1]
        if lo <= x <= hi:
            return GRID_PROBS[i] + (0.05 * (x - lo) / (hi - lo) if hi > lo else 0.0)
    return 1.0


def log_return(f: dict, close: float) -> float:
    """The realized cumulative log-return from the forecast's close: the unit every return field uses."""
    import math
    return math.log(close / f['close'])


def pct(x: float) -> str:
    return f'{x * 100:.1f} %'
