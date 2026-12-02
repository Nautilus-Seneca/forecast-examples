"""Point forecasts and model uncertainty: which single number to use, and when to trust it less.

Uses:
  * ret.mean and ret.median (1st moment and the 50 % point) and price.expected / price.median (the same in price);
  * disagreement (how much the ensemble's members and random seeds disagree): share_of_width is that spread as a share
    of the forecast's 80 % width, member_sd_of_mean and seed_sd_of_mean the spread of their means.

Two checks: the absolute error of each point forecast next to the no-change forecast (price stays at the last close),
and the error grouped by model disagreement: when the ensemble disagrees more, are the misses larger?

    python examples/07_point_forecast_and_uncertainty.py --asset Ethereum --num 336
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import seneca  # noqa: E402


def avg(xs):
    xs = list(xs)
    return sum(xs) / len(xs)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--asset', default='Bitcoin', choices=seneca.ASSETS)
    ap.add_argument('--num', type=int, default=336, help='forecasts to use (each costs a credit)')
    a = ap.parse_args()

    fs = seneca.forecasts(a.asset, a.num)
    bars = seneca.bars_by_close(seneca.market_data(a.asset, 'close', seneca.hours_to_cover(fs)))
    print(f'{a.asset}: {len(fs)} forecasts\n')
    print('1. Mean absolute error of the point forecasts, in basis points of return (lower is better):')
    print('   horizon  closed   mean   median   expected price   no change')
    one_hour = []
    for k in (1, 2, 3, 4):
        errs = {'mean': [], 'median': [], 'price': [], 'none': []}
        for f in fs:
            bar = bars.get(seneca.target(f, k))
            if bar is None or bar['close'] is None:
                continue
            m = seneca.horizon(f, k)['metrics']
            y = seneca.log_return(f, bar['close'])
            errs['mean'].append(abs(y - m['ret']['mean']))
            errs['median'].append(abs(y - m['ret']['median']))
            errs['price'].append(abs(bar['close'] - m['price']['expected']) / f['close'])
            errs['none'].append(abs(y))
            if k == 1:
                d = m.get('disagreement') or {}
                if d.get('share_of_width') is not None:
                    one_hour.append({'share': d['share_of_width'], 'err': abs(y - m['ret']['median']), 'sd': m['ret']['sd']})
        if errs['none']:
            print(f'   {k} h      {len(errs["none"]):6}  ' + '  '.join(f'{avg(errs[e]) * 1e4:6.1f}' for e in ('mean', 'median'))
                  + f'   {avg(errs["price"]) * 1e4:12.1f}   {avg(errs["none"]) * 1e4:9.1f}')

    if len(one_hour) >= 30:
        one_hour.sort(key=lambda r: r['share'])
        n = len(one_hour) // 3
        print('\n2. 1-hour misses by model disagreement (three equal groups):')
        for label, g in (('agree most    ', one_hour[:n]), ('middle        ', one_hour[n:2 * n]), ('disagree most ', one_hour[2 * n:])):
            print(f'   {label} disagreement {avg(r["share"] for r in g) * 100:5.1f} % of the 80 % width | '
                  f'miss of the median {avg(r["err"] for r in g) * 1e4:5.1f} bp | forecast sd {avg(r["sd"] for r in g) * 1e4:5.1f} bp')
    print('\nOn hourly crypto the no-change forecast is hard to beat on point error: the value of the forecast is mostly in its '
          'distribution (examples 3-6), not a single number. Disagreement is a second uncertainty read next to the sd.')


if __name__ == '__main__':
    main()
