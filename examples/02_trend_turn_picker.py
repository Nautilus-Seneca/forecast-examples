"""Trend turn picker: when a top or bottom is forming, does price turn?

Each forecast gives the probability of a confirmed top (p_top_2bars) and of a confirmed bottom (p_bottom_2bars) within
the next two bars. A turn is "forming" when one side leads by at least 8 points and is at least 30 %. This checks every
such call: after a top, did price close lower two hours later; after a bottom, higher? Compared with all forecasts.

    python examples/02_trend_turn_picker.py --asset Ethereum --num 336
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import seneca  # noqa: E402

GAP_PTS = 8      # one side ahead by at least this many points
MIN_SIDE = 0.30  # and at least this likely


def turn_call(f: dict) -> str | None:
    t = f['summary'].get('turn') or {}
    top, bottom = t.get('p_top_2bars') or 0.0, t.get('p_bottom_2bars') or 0.0
    if top - bottom >= GAP_PTS / 100 and top >= MIN_SIDE:
        return 'top'
    if bottom - top >= GAP_PTS / 100 and bottom >= MIN_SIDE:
        return 'bottom'
    return None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--asset', default='Bitcoin', choices=seneca.ASSETS)
    ap.add_argument('--num', type=int, default=336, help='forecasts to scan (each costs a credit)')
    a = ap.parse_args()

    fs = seneca.forecasts(a.asset, a.num)
    bars = seneca.bars_by_close(seneca.market_data(a.asset, 'high,low,close', seneca.hours_to_cover(fs)))

    results = {'top': [], 'bottom': []}
    all_down = all_n = 0
    for f in fs:
        b1, b2 = bars.get(seneca.target(f, 1)), bars.get(seneca.target(f, 2))
        if not b1 or not b2 or b2['close'] is None:
            continue
        down = b2['close'] < f['close']
        all_down += down
        all_n += 1
        call = turn_call(f)
        if call:
            move = b2['close'] / f['close'] - 1
            results[call].append({'as_of': f['as_of'], 'right': down if call == 'top' else not down, 'move': move})

    print(f'{a.asset}: {len(fs)} forecasts scanned, {all_n} with both bars closed\n')
    for call, rows in results.items():
        if not rows:
            print(f'{call}: no calls in this window')
            continue
        right = sum(r['right'] for r in rows)
        base = (all_down if call == 'top' else all_n - all_down) / all_n
        avg = sum(r['move'] for r in rows) / len(rows)
        print(f'{call:6} calls {len(rows):3} | price turned {seneca.pct(right / len(rows))} of the time '
              f'(any forecast: {seneca.pct(base)}) | average 2-hour move after the call {avg * 100:+.2f} %')
        for r in rows[-5:]:
            print(f'         {r["as_of"][:16]}  {"right" if r["right"] else "wrong"}  {r["move"] * 100:+.2f} %')
    print('\nRight = after a top, the close two hours later is below the forecast close; after a bottom, above it.')


if __name__ == '__main__':
    main()
