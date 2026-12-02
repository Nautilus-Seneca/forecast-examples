"""Quantile calibration: does the whole distribution fit what happened?

Uses: the return quantiles (metrics.horizons[k].ret.q: 5, 10, 25, 50, 75, 90, 95 %) and the full 21-point return curve
(ret.grid: the 0 %, 5 % … 100 % points), in cumulative log-return.

Three checks on every closed horizon:
  1. Band coverage: an honest 50 / 80 / 90 % band holds the actual return 50 / 80 / 90 % of the time.
  2. PIT histogram: where each actual return fell on its own forecast curve (the probability integral transform).
     A calibrated forecast spreads outcomes evenly over ten 10 % bins; a U-shape means bands too narrow, a hump too wide.
  3. Pinball (quantile) loss of the forecast quantiles next to a no-skill benchmark that uses the same quantiles of all
     returns in the window for every hour (it knows the window's spread, but nothing hour by hour). Lower is better.

    python examples/03_quantile_calibration.py --asset Solana --num 336
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import seneca  # noqa: E402

BANDS = {'50 %': ('25', '75'), '80 %': ('10', '90'), '90 %': ('05', '95')}
QS = ['05', '10', '25', '50', '75', '90', '95']


def pinball(q: float, tau: float, y: float) -> float:
    return max(tau * (y - q), (tau - 1) * (y - q))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--asset', default='Bitcoin', choices=seneca.ASSETS)
    ap.add_argument('--num', type=int, default=336, help='forecasts to score (each costs a credit)')
    a = ap.parse_args()

    fs = seneca.forecasts(a.asset, a.num)
    bars = seneca.bars_by_close(seneca.market_data(a.asset, 'close', seneca.hours_to_cover(fs)))
    print(f'{a.asset}: {len(fs)} forecasts\n')
    print('horizon  closed  ' + '  '.join(f'inside {b:>4}' for b in BANDS) + '   pinball: forecast  no-skill')
    pit_1h = []
    for k in (1, 2, 3, 4):
        obs = []
        for f in fs:
            bar = bars.get(seneca.target(f, k))
            if bar is None or bar['close'] is None:
                continue
            obs.append((seneca.horizon(f, k)['metrics']['ret'], seneca.log_return(f, bar['close'])))
        if not obs:
            continue
        inside = {b: sum(r['q'][lo] <= y <= r['q'][hi] for r, y in obs) / len(obs) for b, (lo, hi) in BANDS.items()}
        ys = sorted(y for _, y in obs)
        clim = {qq: ys[min(len(ys) - 1, int(int(qq) / 100 * len(ys)))] for qq in QS}  # the window's own quantiles
        loss_f = sum(pinball(r['q'][qq], int(qq) / 100, y) for r, y in obs for qq in QS) / len(obs)
        loss_c = sum(pinball(clim[qq], int(qq) / 100, y) for _, y in obs for qq in QS) / len(obs)
        print(f'{k} h      {len(obs):6}  ' + '  '.join(f'{seneca.pct(inside[b]):>11}' for b in BANDS)
              + f'   {loss_f * 1e4:15.2f}  {loss_c * 1e4:8.2f}')
        if k == 1:
            pit_1h = [seneca.cdf(r['grid'], y) for r, y in obs]

    print('\n1-hour PIT histogram (share of outcomes per tenth of the forecast curve; even = 10 % each):')
    for i in range(10):
        share = sum(1 for p in pit_1h if i / 10 <= p < (i + 1) / 10 or (i == 9 and p == 1.0)) / len(pit_1h)
        print(f'  {i * 10:3d}-{(i + 1) * 10:3d} %  {"█" * round(share * 100)} {seneca.pct(share)}')
    print('\nPinball loss in basis points of return, summed over the 7 quantiles. Ideal coverage: 50 / 80 / 90 %.')


if __name__ == '__main__':
    main()
