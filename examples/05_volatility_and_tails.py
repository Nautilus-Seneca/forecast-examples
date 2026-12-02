"""Volatility and tails: does the forecast know how big and how extreme the next move will be?

Uses: the spread and tail shape of each horizon:
  * ret.sd: the standard deviation of the return (2nd moment);
  * ret.kurt: kurtosis (4th moment; 3 = normal, higher = fatter tails);
  * dir.p_abs_gt_1sig and dir.p_abs_gt_2sig: the probability of a move larger than one / two typical moves, where the
    typical move dir.sigma_k is the recent realized volatility for that horizon.

Three checks: hours grouped by forecast sd (do the wildest-looking hours move most?), the tail probabilities against
how often moves beyond 1σ and 2σ actually happened, and forecast kurtosis against how often 2σ moves happened.

    python examples/05_volatility_and_tails.py --asset Ethereum --num 336 --horizon 1
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import seneca  # noqa: E402


def groups(rows: list[dict], key: str, n: int) -> list[list[dict]]:
    rows = sorted(rows, key=lambda r: r[key])
    size = len(rows) // n
    return [rows[i * size:(i + 1) * size] if i < n - 1 else rows[(n - 1) * size:] for i in range(n)]


def mean(xs) -> float:
    xs = list(xs)
    return sum(xs) / len(xs)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--asset', default='Bitcoin', choices=seneca.ASSETS)
    ap.add_argument('--num', type=int, default=336, help='forecasts to use (each costs a credit)')
    ap.add_argument('--horizon', type=int, default=1, choices=(1, 2, 3, 4), help='hours ahead')
    a = ap.parse_args()

    fs = seneca.forecasts(a.asset, a.num)
    bars = seneca.bars_by_close(seneca.market_data(a.asset, 'close', seneca.hours_to_cover(fs)))
    rows = []
    for f in fs:
        bar = bars.get(seneca.target(f, a.horizon))
        if bar is None or bar['close'] is None:
            continue
        m = seneca.horizon(f, a.horizon)['metrics']
        y = seneca.log_return(f, bar['close'])
        rows.append({'sd': m['ret']['sd'], 'kurt': m['ret']['kurt'], 'p1': m['dir']['p_abs_gt_1sig'], 'p2': m['dir']['p_abs_gt_2sig'],
                     'abs': abs(y), 'gt1': abs(y) > m['dir']['sigma_k'], 'gt2': abs(y) > 2 * m['dir']['sigma_k']})
    if len(rows) < 30:
        sys.exit('Too few closed horizons: ask for more forecasts.')
    print(f'{a.asset}: {len(rows)} closed {a.horizon}-hour horizons\n')

    print('1. Forecast sd vs actual move size (five equal groups):')
    print('   group         forecast sd   actual |move|')
    for i, g in enumerate(groups(rows, 'sd', 5)):
        tag = '(quietest)' if i == 0 else '(wildest) ' if i == 4 else '          '
        print(f'   {i + 1} {tag}    {mean(r["sd"] for r in g) * 100:.3f} %      {mean(r["abs"] for r in g) * 100:.3f} %')

    print('\n2. Tail probabilities vs how often it happened:')
    print(f'   move beyond 1σ: forecast {seneca.pct(mean(r["p1"] for r in rows))}, actual {seneca.pct(mean(r["gt1"] for r in rows))}')
    print(f'   move beyond 2σ: forecast {seneca.pct(mean(r["p2"] for r in rows))}, actual {seneca.pct(mean(r["gt2"] for r in rows))}')

    print('\n3. Forecast kurtosis vs 2σ moves (three equal groups):')
    for i, g in enumerate(groups(rows, 'kurt', 3)):
        print(f'   {"thinnest" if i == 0 else "fattest " if i == 2 else "middle  "} tails: kurtosis {mean(r["kurt"] for r in g):.2f}, '
              f'2σ moves forecast {seneca.pct(mean(r["p2"] for r in g))}, happened {seneca.pct(mean(r["gt2"] for r in g))}')
    print('\nInformative volatility: actual |move| rises from the quietest group to the wildest. σ here is the recent realized '
          'volatility (dir.sigma_k), the scale the tail probabilities are stated in.')


if __name__ == '__main__':
    main()
