"""Binary direction: is the up/down call right, and do its probabilities mean what they say?

Uses: the probability of an up move (metrics.horizons[k].dir.p_up) and the confidence (summary.per_horizon[k].confidence_pct,
|2·p_up − 1| × 100).

Scores every call against the actual close at the horizon: hit rate per horizon next to the best one-sided baseline,
the Brier score of p_up, hit rate by confidence (four equal groups, lowest to highest), and a reliability table
(forecasts grouped by p_up: when the forecast says 55 % up, does price go up about 55 % of the time?).

    python examples/01_binary_direction.py --asset Bitcoin --num 336
"""
import argparse
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import seneca  # noqa: E402

CONF_GROUPS = 4  # equal-sized groups by confidence
P_BUCKETS = [(0.0, 0.45), (0.45, 0.48), (0.48, 0.50), (0.50, 0.52), (0.52, 0.55), (0.55, 1.01)]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--asset', default='Bitcoin', choices=seneca.ASSETS)
    ap.add_argument('--num', type=int, default=336, help='forecasts to score (each costs a credit)')
    a = ap.parse_args()

    fs = seneca.forecasts(a.asset, a.num)
    bars = seneca.bars_by_close(seneca.market_data(a.asset, 'close', seneca.hours_to_cover(fs)))
    print(f'{a.asset}: {len(fs)} forecasts from {fs[0]["as_of"][:16]} to {fs[-1]["as_of"][:16]} UTC\n')

    print('horizon  calls  right   baseline   Brier (p_up)')
    by_conf = []  # (confidence, right) for the 1-hour calls
    reliability = defaultdict(lambda: [0.0, 0, 0])  # p bucket -> [sum p_up, ups, n]
    for k in (1, 2, 3, 4):
        right = calls = ups = 0
        brier = 0.0
        for f in fs:
            bar = bars.get(seneca.target(f, k))
            if bar is None or bar['close'] is None:
                continue  # the horizon hasn't closed yet
            h = seneca.horizon(f, k)
            went_up = bar['close'] > f['close']
            p_up = h['metrics']['dir']['p_up']
            calls += 1
            ups += went_up
            right += (p_up > 0.5) == went_up
            brier += (p_up - went_up) ** 2
            if k == 1:
                by_conf.append((h['summary']['confidence_pct'], (p_up > 0.5) == went_up))
                b = next(b for b in P_BUCKETS if b[0] <= p_up < b[1])
                reliability[b][0] += p_up
                reliability[b][1] += went_up
                reliability[b][2] += 1
        if calls:
            base = max(ups, calls - ups) / calls
            print(f'{k} h      {calls:5}  {seneca.pct(right / calls):>7}  {seneca.pct(base):>8}   {brier / calls:.4f}')

    print('\n1-hour calls by confidence (equal groups, lowest to highest):')
    by_conf.sort()
    size = len(by_conf) // CONF_GROUPS
    for i in range(CONF_GROUPS):
        g = by_conf[i * size:(i + 1) * size] if i < CONF_GROUPS - 1 else by_conf[(CONF_GROUPS - 1) * size:]
        if g:
            print(f'  confidence {g[0][0]:5.1f}-{g[-1][0]:5.1f}   {len(g):4} calls, right {seneca.pct(sum(r for _, r in g) / len(g))}')

    print('\n1-hour reliability (forecast p_up vs how often price went up):')
    print('  p_up group    forecasts   forecast says   went up')
    for b in P_BUCKETS:
        s, ups, n = reliability[b]
        if n:
            print(f'  {b[0]:.2f}-{min(b[1], 1):.2f}     {n:6}        {seneca.pct(s / n):>7}      {seneca.pct(ups / n):>7}')
    print('\nBrier: mean (p_up − outcome)²; 0.25 is a coin flip, lower is better. Baseline: always calling the side that '
          'happened most often in this window (known only afterwards). Reliable probabilities: "went up" tracks "forecast '
          'says" row by row.')


if __name__ == '__main__':
    main()
