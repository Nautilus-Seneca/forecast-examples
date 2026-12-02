"""Barrier touches and excursions: how far will price run, for you and against you?

Uses: the path features of each horizon (metrics.horizons[k].excursion):
  * p_touch: the probability that price reaches +0.25 / 0.5 / 1 / 2 % (and the same below) at an hourly close within the
    horizon: the numbers behind take-profit and stop placement;
  * mfe_q: the maximum favorable excursion (the highest return reached at an hourly close), its 50 and 90 % quantiles;
  * mae_q: the maximum adverse excursion (the lowest), its 10 and 50 % quantiles.

Checked against the actual hourly closes. A last column shows how often the level traded between closes too, from the
15-minute bars (interval=15m): intrabar wicks reach further than closes, worth knowing when a stop is a resting order.

    python examples/04_barrier_touch_excursions.py --asset Bitcoin --num 336 --horizon 4
"""
import argparse
import os
import sys
from datetime import timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import seneca  # noqa: E402

ORDER = ['+0.25%', '+0.5%', '+1%', '+2%', '-0.25%', '-0.5%', '-1%', '-2%']


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--asset', default='Bitcoin', choices=seneca.ASSETS)
    ap.add_argument('--num', type=int, default=336, help='forecasts to score (each costs a credit); 15-minute bars reach back 30 days')
    ap.add_argument('--horizon', type=int, default=4, choices=(1, 2, 3, 4), help='hours ahead')
    a = ap.parse_args()
    K = a.horizon

    fs = seneca.forecasts(a.asset, min(a.num, 700))
    hours = seneca.hours_to_cover(fs)
    hourly = seneca.bars_by_close(seneca.market_data(a.asset, 'close', hours))
    q15 = seneca.bars_by_close(seneca.market_data(a.asset, 'high,low', min(720, hours), interval='15m'))

    touch = {b: [0.0, 0, 0, 0] for b in ORDER}  # predicted sum, touched at a close, touched intrabar, n
    mfe_in = mae_in = mfe_med = mae_med = n = 0
    for f in fs:
        closes = [hourly.get(seneca.target(f, i)) for i in range(1, K + 1)]
        if any(c is None or c['close'] is None for c in closes):
            continue
        rets = [seneca.log_return(f, c['close']) for c in closes]
        top, bottom = max(rets), min(rets)
        start = seneca.ts(f['as_of'])
        wick = [q15.get(start + timedelta(minutes=15 * i)) for i in range(1, K * 4 + 1)]
        has_wick = all(w is not None and w['high'] is not None for w in wick)
        x = seneca.horizon(f, K)['metrics']['excursion']
        n += 1
        mfe_in += top <= x['mfe_q']['90']
        mae_in += bottom >= x['mae_q']['10']
        mfe_med += top <= x['mfe_q']['50']
        mae_med += bottom >= x['mae_q']['50']
        for b, p in x['p_touch'].items():
            if b not in touch:
                continue
            lvl = float(b.strip('+-%')) / 100
            up = b.startswith('+')
            at_close = (max(c['close'] for c in closes) >= f['close'] * (1 + lvl)) if up else (min(c['close'] for c in closes) <= f['close'] * (1 - lvl))
            t = touch[b]
            t[0] += p
            t[1] += at_close
            t[3] += 1
            if has_wick:
                t[2] += (max(w['high'] for w in wick) >= f['close'] * (1 + lvl)) if up else (min(w['low'] for w in wick) <= f['close'] * (1 - lvl))

    print(f'{a.asset}: {n} forecasts with every hourly close in the next {K} h\n')
    print('barrier   forecast   at an hourly close   between closes too (15-minute bars)')
    for b in ORDER:
        p, c, w, m = touch[b]
        if m:
            print(f'{b:>7}   {seneca.pct(p / m):>8}   {seneca.pct(c / m):>18}   {seneca.pct(w / m):>12}')
    print('\nExcursions (should hold about 90 % / 50 % of outcomes):')
    print(f'  highest close at or below the forecast mfe 90 %: {seneca.pct(mfe_in / n)}   below the mfe median: {seneca.pct(mfe_med / n)}')
    print(f'  lowest close at or above the forecast mae 10 %:  {seneca.pct(mae_in / n)}   above the mae median: {seneca.pct(mae_med / n)}')
    print('\nCalibrated touches: "at an hourly close" close to "forecast". The 15-minute column is context, not the forecast\'s '
          'definition: levels trade between closes more often.')


if __name__ == '__main__':
    main()
