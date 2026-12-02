"""Skew and asymmetry: is the upside bigger than the downside, and does it turn out that way?

Uses: the shape of each horizon's return distribution:
  * ret.skew: skewness (3rd moment; > 0 = a longer upside tail);
  * ret.mean vs ret.median: a mean above the median also points to a longer upside tail;
  * dir.e_move_up and dir.e_move_down: the expected size of the move if it goes up, and if it goes down: their ratio is
    the forecast payoff asymmetry, independent of which way is more likely.

Groups hours by forecast skew, and by the up/down move ratio, and checks whether the actual up moves were larger than
the actual down moves where the forecast said so.

    python examples/06_skew_and_asymmetry.py --asset Bitcoin --num 500 --horizon 4
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import seneca  # noqa: E402


def thirds(rows, key):
    rows = sorted(rows, key=lambda r: r[key])
    n = len(rows) // 3
    return [('lowest ', rows[:n]), ('middle ', rows[n:2 * n]), ('highest', rows[2 * n:])]


def avg(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float('nan')


def report(label, g):
    ups = [r['y'] for r in g if r['y'] > 0]
    downs = [-r['y'] for r in g if r['y'] < 0]
    ratio = avg(ups) / avg(downs) if ups and downs else float('nan')
    print(f'   {label}  forecast up/down {avg(r["ratio"] for r in g):.2f} | skew {avg(r["skew"] for r in g):+.2f} | '
          f'mean − median {avg(r["mean_med"] for r in g) * 1e4:+.1f} bp || actual: avg up move {avg(ups) * 100:.3f} %, '
          f'avg down move {avg(downs) * 100:.3f} %, ratio {ratio:.2f}')


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--asset', default='Bitcoin', choices=seneca.ASSETS)
    ap.add_argument('--num', type=int, default=500, help='forecasts to use (each costs a credit)')
    ap.add_argument('--horizon', type=int, default=4, choices=(1, 2, 3, 4), help='hours ahead')
    a = ap.parse_args()

    fs = seneca.forecasts(a.asset, a.num)
    bars = seneca.bars_by_close(seneca.market_data(a.asset, 'close', seneca.hours_to_cover(fs)))
    rows = []
    for f in fs:
        bar = bars.get(seneca.target(f, a.horizon))
        if bar is None or bar['close'] is None:
            continue
        m = seneca.horizon(f, a.horizon)['metrics']
        up, down = m['dir']['e_move_up'], -m['dir']['e_move_down']
        rows.append({'skew': m['ret']['skew'], 'mean_med': m['ret']['mean'] - m['ret']['median'],
                     'ratio': up / down if down > 0 else 1.0, 'y': seneca.log_return(f, bar['close'])})
    if len(rows) < 30:
        sys.exit('Too few closed horizons: ask for more forecasts.')
    print(f'{a.asset}: {len(rows)} closed {a.horizon}-hour horizons\n')
    print('Grouped by the forecast up/down move ratio (dir.e_move_up / |dir.e_move_down|):')
    for label, g in thirds(rows, 'ratio'):
        report(label, g)
    print('\nGrouped by forecast skew (ret.skew):')
    for label, g in thirds(rows, 'skew'):
        report(label, g)
    print('\nInformative asymmetry: the actual up/down ratio rises with the forecast one. Moves are cumulative log-returns '
          'from the forecast close to the horizon close.')


if __name__ == '__main__':
    main()
