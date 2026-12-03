---
name: seneca-forecasts
description: Probabilistic crypto price forecasts for Bitcoin, Ethereum and Solana from Seneca (Nautilus Labs), 1 to 4 hours ahead, by REST API or MCP. Use when the user asks where BTC, ETH or SOL is likely to go, how likely a move, range, top or bottom is, or how accurate the forecasts have been; and to test forecasts against actual market data.
---

# Seneca forecasts: guide for AI agents

Seneca publishes a probabilistic price forecast for **Bitcoin, Ethereum and Solana** at the close of every hourly bar (about two minutes after the hour): the full distribution of the return **1 to 4 hours ahead**, sampled from thousands of simulated price paths. Not a single target price, and not advice.

## Connect

You need a Seneca API key (the user gets one at https://dash.nautilus.finance, under Settings).

**MCP**: `https://api.nautilus.finance/mcp`, Streamable HTTP, six tools.

- Clients that let you set a header (Claude Code, Codex CLI, the OpenAI API): `Authorization: Bearer <key>`.
- Apps that connect by signing in (custom connectors in Claude.ai or ChatGPT): add the server URL and sign in with the Seneca key when asked (OAuth). Listings in the Anthropic and OpenAI app directories are not available yet.

| Tool | Use it for | Credits |
|---|---|---|
| `list_assets()` | Assets, bars, horizons, units, field glossary. Start here. | free |
| `latest_forecast(asset, detail='summary'\|'full')` | The newest forecast. `full` adds quantiles, touch probabilities and ensemble disagreement. | 1 |
| `forecast_at(asset, prediction_datetime)` | The forecast published at a given hour. | 1 |
| `forecast_history(asset, num, before)` | Recent forecasts as compact rows, newest first. | 1 per row |
| `realized_scores(asset)` | How the last week scored: band coverage, PIT, CRPS. | free |
| `market_data(asset, fields, hours, interval)` | Actual hourly or 15-minute bars, to check forecasts. | free |

**REST**: base `https://api.nautilus.finance/api/v1`, header `x-api-key: <key>`.

- `GET /forecasts?asset=Bitcoin&interval=1h&num=1` returns the newest forecasts first, up to 500 per request. To page back, pass `before=<the oldest forecast's prediction_datetime>`: it returns forecasts whose `prediction_datetime` is strictly earlier, so pages don't overlap. Add `&scores=1` for realized scores. Charged per forecast; send the same `x-seneca-view: <any id>` header on related requests and a forecast already charged under that id is not charged again (for retries).
- `GET /public/market-data/{asset}?fields=close,volume&hours=168&interval=1h` returns actual bars, oldest first; `interval=15m` for 15-minute bars. `GET /public/market-data` lists the fields. Free; 60 requests a minute.
- `GET /credits` returns the balance.

Assets: `Bitcoin`, `Ethereum`, `Solana` (tickers BTC, ETH, SOL also work on MCP and market data).

## Units and timing

- Returns are **cumulative log-returns as fractions** from the forecast's `close` (0.01 ≈ 1 %). Fields ending in `_pct` are already in percent.
- `as_of` is the hourly close the forecast was made at (UTC); horizon *k* ends at `as_of + k hours`.
- Every timestamp is ISO 8601 UTC. Prices are in USD.

## Reading a forecast

Per horizon, `summary.per_horizon` gives the headline and `metrics.horizons["k"]` the full distribution.

- **Direction**: `direction` with `p_direction`, and `confidence_pct` = |2·P(up) − 1| × 100. **When confidence is low, say "no lean"**: the direction is close to a coin flip, so give the 80 % range instead of calling up or down. On hourly bars confidence is usually small; never present a 52 % call as a prediction.
- **Range**: `range_80_pct` (summary), or the quantiles `ret.q` / `price.q` (5 to 95 %) for any band. The 21-point `ret.grid` is the whole curve at 0 %, 5 % … 100 %.
- **Size of the move**: `typical_move_pct`, `ret.sd`; tails via `ret.kurt` and `dir.p_abs_gt_1sig` / `p_abs_gt_2sig` (moves beyond one or two typical moves).
- **Asymmetry**: `ret.skew`, `ret.mean` vs `ret.median`, and `dir.e_move_up` vs `dir.e_move_down` (expected size of an up vs a down move).
- **Path**: `excursion.p_touch` (chance of reaching ±0.25 % to ±2 % at an hourly close within the horizon), `mfe_q` / `mae_q` (best and worst point reached).
- **Turns**: `summary.turn.p_top_2bars` and `p_bottom_2bars`, the chance of a confirmed top or bottom within two bars. Always give both numbers and the gap between them; a small gap is noise, so don't call a turn from it.
- **Model uncertainty**: `disagreement.share_of_width`, how much the ensemble's models disagree, as a share of the 80 % width.

## Answering well

- Lead with the outcome range and the probabilities, then the direction only if there is a lean.
- Quote probabilities as probabilities ("57 % likely higher by 15:00 UTC"), with the horizon's end time.
- Say how fresh the forecast is (its `as_of`) and that a new one comes every hour.
- For accuracy questions, use `realized_scores`, or fetch forecasts and `market_data` and compare: match each horizon's end time to the bar whose close time `t` equals it. Runnable examples: https://github.com/Nautilus-Seneca/forecast-examples
- These are statistical estimates, not financial advice. Do not recommend trades or position sizes.

## Errors

| Error | Meaning |
|---|---|
| 401 / "rejected the credentials" | Missing or inactive key. |
| 402 / out of credits | Top up at https://dash.nautilus.finance/billing. |
| Unknown asset | Only Bitcoin, Ethereum and Solana are forecast. |
| 429 | Rate limit; retry after the `Retry-After` seconds. |
