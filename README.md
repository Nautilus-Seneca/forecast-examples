# Seneca Forecast Examples

Seneca publishes a probabilistic price forecast for **Bitcoin, Ethereum and Solana** at the close of every hourly bar: the full distribution of the return 1 to 4 hours ahead, not just a direction. These examples show different ways to use that distribution, and each one **tests the forecasts against what actually happened**, using Seneca's free public market data.

They are **starting points, not finished or optimized solutions**: each keeps the logic deliberately simple so it's easy to read, adapt and build on with your own rules, data and testing.

| # | Example | What it answers | Parts of the forecast it uses |
|---|---|---|---|
| 1 | [Binary direction](examples/01_binary_direction.py) | Is the up/down call right, and does "55 % up" mean 55 %? | `dir.p_up`, `confidence_pct`: hit rate, Brier score, reliability |
| 2 | [Trend turn picker](examples/02_trend_turn_picker.py) | When the forecast leans toward a top or bottom, does price turn? | `turn.p_top_2bars`, `turn.p_bottom_2bars` |
| 3 | [Quantile calibration](examples/03_quantile_calibration.py) | Does the whole distribution fit what happened? | `ret.q` quantiles, the 21-point return curve `ret.grid`: band coverage, PIT histogram, pinball loss |
| 4 | [Barrier touches & excursions](examples/04_barrier_touch_excursions.py) | How far will price run, for you and against you? | `excursion.p_touch`, `excursion.mfe_q`, `excursion.mae_q` (+ 15-minute bars) |
| 5 | [Volatility & tails](examples/05_volatility_and_tails.py) | Does it know how big and how extreme the move will be? | `ret.sd` (2nd moment), `ret.kurt` (4th), `dir.p_abs_gt_1sig` / `p_abs_gt_2sig` |
| 6 | [Skew & asymmetry](examples/06_skew_and_asymmetry.py) | Is the upside bigger than the downside, and was it? | `ret.skew` (3rd moment), `ret.mean` vs `ret.median`, `dir.e_move_up` / `e_move_down` |
| 7 | [Point forecast & model uncertainty](examples/07_point_forecast_and_uncertainty.py) | Which single number to use, and when to trust it less? | `ret.mean`, `ret.median`, `price.expected`, `disagreement` |
| 8 | [Prediction markets](examples/08_prediction_markets.py) | What is a "price above $X at the hour?" contract (e.g. Kalshi) worth? | the 1-hour return curve `ret.grid` read as P(above strike): fair price in cents, vs a market price, checked on outcomes |

[Seneca MCP](https://github.com/Nautilus-Seneca/seneca-mcp) · [Developer Community](https://github.com/orgs/Nautilus-Seneca/discussions)

## Quick start

```bash
git clone https://github.com/Nautilus-Seneca/forecast-examples.git
cd forecast-examples
pip install -r requirements.txt
export SENECA_API_KEY=your_key          # dash.nautilus.finance → Settings
python examples/01_binary_direction.py --asset Bitcoin --num 168
```

Every example takes `--asset` (Bitcoin, Ethereum or Solana) and `--num` (how many recent forecasts to use); some take `--horizon` (1-4 hours). Run any of them with `--help`.

**Credits.** Each hourly forecast fetched costs one credit, so `--num 168` (a week) costs 168 credits a run. Market data is free.

## The two endpoints

[`seneca.py`](seneca.py) wraps both:

```python
import seneca

fs = seneca.forecasts('Bitcoin', num=168)                                  # GET /api/v1/forecasts
bars = seneca.market_data('Bitcoin', 'close', hours=200)                    # GET /api/v1/public/market-data/{asset}
q15 = seneca.market_data('Bitcoin', 'high,low', hours=48, interval='15m')   # 15-minute bars
```

- **Forecasts** (`/api/v1/forecasts`), newest first, up to 500 per request; `seneca.forecasts` pages back for more. Each forecast's `as_of` is the hourly close it was made at, and `close` is the price then.
- **Market data** (`/api/v1/public/market-data/{asset}`), free: hourly bars (`interval=1h`, up to 90 days) or 15-minute bars (`interval=15m`, up to 30 days). Fields include OHLC, VWAP, volume, taker buy/sell flow, perpetuals (open interest, funding, mark price) and order book quality; `GET /api/v1/public/market-data` lists them all. 60 requests a minute per key.

## Lining a forecast up with what happened

Horizon *k* of a forecast made at `as_of` ends at `as_of + k hours`. The hourly bar whose close time `t` equals that is the outcome:

```python
bars = seneca.bars_by_close(seneca.market_data('Bitcoin', 'close', hours=200))
for f in fs:
    bar = bars.get(seneca.target(f, 1))          # the bar closing 1 hour after the forecast
    if bar:
        realized = seneca.log_return(f, bar['close'])
```

Returns in the forecast are **cumulative log-returns as fractions** (0.01 ≈ 1 %), measured from the forecast's `close`. Every timestamp is UTC.

## Where the numbers live

Per horizon `k` (`"1"` … `"4"`), `metrics.horizons[k]` holds:

- `ret`: the return distribution: `mean`, `median`, `sd`, `skew`, `kurt`, quantiles `q` (5 to 95 %), and `grid`, the 21-point curve at 0 %, 5 % … 100 %.
- `dir`: `p_up`, the expected size of an up move and of a down move (`e_move_up`, `e_move_down`), and the chance of a move beyond one or two typical moves (`p_abs_gt_1sig`, `p_abs_gt_2sig`, with `sigma_k` the typical move).
- `price`: the same distribution in price: quantiles, `median`, `expected`.
- `excursion`: the path within the horizon: probabilities of touching ±0.25 % to ±2 % (`p_touch`), and the best and worst point reached (`mfe_q`, `mae_q`).
- `disagreement`: how much the ensemble's models disagree.

`summary.per_horizon` restates the headline numbers in percent (direction, probability, confidence, expected price, 80 % range), and `summary.turn` gives the chance of a confirmed top or bottom within two bars.

## For AI agents

[`AGENTS.md`](AGENTS.md) tells an AI agent how to connect (REST or the MCP server), read every forecast field and answer well. The same file is packaged as a Claude skill in [`skills/seneca-forecasts/SKILL.md`](skills/seneca-forecasts/SKILL.md), and can be downloaded from the dashboard (API, MCP, Excel).

## Seneca MCP & agent workflows

The companion [Seneca MCP repository](https://github.com/Nautilus-Seneca/seneca-mcp) provides hosted MCP integration guides, client configurations, six MCP tools and twelve quantitative agent workflows. Use MCP for agent-native research and the Python examples here for reproducible evaluation against actual market data.

| Python research example | Companion MCP workflow |
| :--- | :--- |
| [Binary direction](examples/01_binary_direction.py) | [Agent workflow](https://github.com/Nautilus-Seneca/seneca-mcp/blob/main/workflows/binary-direction.md) |
| [Trend turn picker](examples/02_trend_turn_picker.py) | [Agent workflow](https://github.com/Nautilus-Seneca/seneca-mcp/blob/main/workflows/trend-turn-picker.md) |
| [Quantile calibration](examples/03_quantile_calibration.py) | [Agent workflow](https://github.com/Nautilus-Seneca/seneca-mcp/blob/main/workflows/quantile-calibration.md) |
| [Barrier touches & excursions](examples/04_barrier_touch_excursions.py) | [Agent workflow](https://github.com/Nautilus-Seneca/seneca-mcp/blob/main/workflows/barrier-touch-excursions.md) |
| [Volatility & tails](examples/05_volatility_and_tails.py) | [Agent workflow](https://github.com/Nautilus-Seneca/seneca-mcp/blob/main/workflows/volatility-and-tails.md) |
| [Skew & asymmetry](examples/06_skew_and_asymmetry.py) | [Agent workflow](https://github.com/Nautilus-Seneca/seneca-mcp/blob/main/workflows/skew-and-asymmetry.md) |
| [Point forecast & model uncertainty](examples/07_point_forecast_and_uncertainty.py) | [Agent workflow](https://github.com/Nautilus-Seneca/seneca-mcp/blob/main/workflows/point-forecast-and-uncertainty.md) |
| [Prediction markets](examples/08_prediction_markets.py) | [Agent workflow](https://github.com/Nautilus-Seneca/seneca-mcp/blob/main/workflows/prediction-markets.md) |

[Getting started with MCP](https://github.com/Nautilus-Seneca/seneca-mcp/blob/main/docs/getting-started.md) · [Forecast verification guide](https://github.com/Nautilus-Seneca/seneca-mcp/blob/main/docs/forecast-verification.md)

## Developer community

Discuss research methods, forecast interpretation, integration questions and applications with the [Nautilus Labs developer community](https://github.com/orgs/Nautilus-Seneca/discussions).

- [Eight ways to analyze Seneca forecasts](https://github.com/Nautilus-Seneca/seneca-mcp/discussions/6)
- [Understanding forecast calibration](https://github.com/Nautilus-Seneca/seneca-mcp/discussions/5)
- [The forecast is a distribution](https://github.com/Nautilus-Seneca/seneca-mcp/discussions/4)
- [Developer support & troubleshooting](https://github.com/Nautilus-Seneca/seneca-mcp/discussions/11)
- [Share what you are building](https://github.com/Nautilus-Seneca/seneca-mcp/discussions/7)

For reproducible bugs in the Python examples, open an [issue](https://github.com/Nautilus-Seneca/forecast-examples/issues). Remove credentials and confidential data before sharing code or logs.

## Notes

- The examples print what they measure over the window you choose. A week of hourly data is a small sample: before drawing conclusions, run a longer window (`--num 500` or more) and more than one asset.
- These are statistical forecasts and examples of how to evaluate them, not trading strategies or financial advice.

---

Seneca by [Nautilus Labs](https://nautilus.finance) · API key and docs: [dash.nautilus.finance](https://dash.nautilus.finance)
