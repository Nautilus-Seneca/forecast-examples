"""Trend turn picker: when the forecast leans toward a top or a bottom, does price turn?

Uses: the probability of a confirmed top (summary.turn.p_top_2bars) and of a confirmed bottom (p_bottom_2bars) within
the next two bars.

Sorts every forecast by its turn lean (P(top) − P(bottom)) into five equal groups, from the strongest bottom lean to the
strongest top lean, and checks each group against the close two hours later: after a top lean price should tend to fall,
after a bottom lean to rise. No cutoff is assumed: pick your own from what the groups show.

    python examples/02_trend_turn_picker.py --asset Ethereum --num 500
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import seneca  # noqa: E402

GROUPS = 5


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--asset', default='Bitcoin', choices=seneca.ASSETS)
    ap.add_argument('--num', type=int, default=500, help='forecasts to scan (each costs a credit)')
    a = ap.parse_args()

    fs = seneca.forecasts(a.asset, a.num)
    bars = seneca.bars_by_close(seneca.market_data(a.asset, 'close', seneca.hours_to_cover(fs)))

    rows = []
    for f in fs:
        b2 = bars.get(seneca.target(f, 2))
        if b2 is None or b2['close'] is None:
            continue
        t = f['summary'].get('turn') or {}
        top, bottom = t.get('p_top_2bars') or 0.0, t.get('p_bottom_2bars') or 0.0
        rows.append({'lean': top - bottom, 'top': top, 'bottom': bottom, 'move': b2['close'] / f['close'] - 1})
    if len(rows) < GROUPS * 10:
        sys.exit('Too few closed forecasts: ask for more.')
    rows.sort(key=lambda r: r['lean'])
    n = len(rows) // GROUPS
    print(f'{a.asset}: {len(rows)} forecasts with the close two hours later\n')
    print('group                     P(top) − P(bottom)   P(top)   P(bottom)   price fell   avg 2-hour move')
    for i in range(GROUPS):
        g = rows[i * n:(i + 1) * n] if i < GROUPS - 1 else rows[(GROUPS - 1) * n:]
        label = 'strongest bottom lean' if i == 0 else 'strongest top lean   ' if i == GROUPS - 1 else ' ' * 21
        avg = lambda k: sum(r[k] for r in g) / len(g)  # noqa: E731
        fell = sum(r['move'] < 0 for r in g) / len(g)
        print(f'{i + 1} {label}   {avg("lean") * 100:+15.1f} pts   {seneca.pct(avg("top")):>6}   {seneca.pct(avg("bottom")):>8}   '
              f'{seneca.pct(fell):>10}   {avg("move") * 100:+12.2f} %')
    print('\nInformative turns: "price fell" and the average move go from rising (bottom-lean groups) to falling (top-lean '
          'groups). Groups are equal-sized; run a longer window for steadier numbers.')


if __name__ == '__main__':
    main()
