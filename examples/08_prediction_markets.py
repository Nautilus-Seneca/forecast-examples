"""Prediction markets: what is "will price be above $X at the hour?" worth?

Prediction markets such as Kalshi list contracts like "Bitcoin above $X at 5pm ET?" that pay $1 if yes and $0 if not.
The forecast's return distribution answers that question directly: the probability of finishing above a strike is
1 − CDF(strike) on the 1-hour return curve (metrics.horizons["1"].ret.grid). That probability, in cents, is the
contract's fair price according to the forecast.

This example:
  1. prints a fair-value ladder for strikes around the current price from the newest forecast;
  2. with --strike and --yes-price, compares the forecast with a market price you read off the exchange (minus a fee);
  3. checks the "above strike" probabilities against what actually happened, using the free market data.

A simple illustration of reading a distribution as a contract price: not a trading strategy or advice. Exchanges settle
on their own reference price, which can differ slightly from the bars used here.

    python examples/08_prediction_markets.py --asset Bitcoin
    python examples/08_prediction_markets.py --asset Bitcoin --strike <a strike near the price> --yes-price 0.42 --fee 0.02
"""
import argparse
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import seneca  # noqa: E402


def prob_above(f: dict, strike: float, k: int = 1) -> float:
    """The forecast's probability that the price k hours after f['as_of'] closes above `strike`."""
    grid = seneca.horizon(f, k)['metrics']['ret']['grid']
    return 1.0 - seneca.cdf(grid, math.log(strike / f['close']))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--asset', default='Bitcoin', choices=seneca.ASSETS)
    ap.add_argument('--strike', type=float, help='a contract strike in USD')
    ap.add_argument('--yes-price', type=float, help="the market's yes price for that strike, in dollars (0.42 = 42¢)")
    ap.add_argument('--fee', type=float, default=0.0, help='fee per contract in dollars, if any')
    ap.add_argument('--num', type=int, default=168, help='forecasts used for the check (each costs a credit)')
    a = ap.parse_args()

    fs = seneca.forecasts(a.asset, a.num)
    latest = fs[-1]
    close = latest['close']
    print(f'{a.asset}: newest forecast at {latest["as_of"][:16]} UTC, price {close:,.2f}; contracts settling one hour later\n')

    # 1. A fair-value ladder: strikes from 1 % below to 1 % above the price.
    step = 10 ** max(0, int(math.log10(close)) - 2) * 2.5  # a round strike spacing for the price level
    base = round(close / step) * step
    print('strike          P(above)   fair yes price')
    for i in range(-4, 5):
        strike = base + i * step
        p = prob_above(latest, strike)
        print(f'{strike:>12,.2f}    {seneca.pct(p):>7}    {p * 100:5.1f}¢')

    # 2. One contract against a market price.
    if a.strike and a.yes_price is not None:
        p = prob_above(latest, a.strike)
        print(f'\nAbove {a.strike:,.2f}: forecast {p * 100:.1f}¢, market {a.yes_price * 100:.1f}¢, fee {a.fee * 100:.1f}¢')
        print(f'  buying yes:  forecast value per contract {(p - a.yes_price - a.fee) * 100:+.1f}¢')
        print(f'  buying no:   forecast value per contract {((1 - p) - (1 - a.yes_price) - a.fee) * 100:+.1f}¢')

    # 3. Were the "above strike" probabilities right? Strikes at -0.5 %, 0 and +0.5 % around each forecast's price.
    bars = seneca.bars_by_close(seneca.market_data(a.asset, 'close', seneca.hours_to_cover(fs)))
    groups = [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)]
    stats = {g: [0.0, 0, 0] for g in groups}  # sum p, finished above, n
    brier, n = 0.0, 0
    for f in fs:
        bar = bars.get(seneca.target(f, 1))
        if bar is None or bar['close'] is None:
            continue
        for move in (-0.005, 0.0, 0.005):
            strike = f['close'] * (1 + move)
            p = prob_above(f, strike)
            above = bar['close'] > strike
            g = next(g for g in groups if g[0] <= p < g[1])
            stats[g][0] += p
            stats[g][1] += above
            stats[g][2] += 1
            brier += (p - above) ** 2
            n += 1
    print(f'\nCheck on {n} contracts (three strikes per forecast, settled on the actual close an hour later):')
    print('forecast P(above)   contracts   forecast says   finished above')
    for g in groups:
        s, up, m = stats[g]
        if m:
            print(f'   {g[0]:.1f}-{min(g[1], 1):.1f}          {m:6}        {seneca.pct(s / m):>7}         {seneca.pct(up / m):>7}')
    print(f'Brier score {brier / n:.4f} (lower is better; 0.25 = always saying 50 %).')


if __name__ == '__main__':
    main()
