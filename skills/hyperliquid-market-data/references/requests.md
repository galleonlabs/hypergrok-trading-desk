# Requests

All of these are a POST with a JSON body to `https://api.hyperliquid.xyz/info`. None needs an account. Checked against live answers on 22 December 2026. The [official reference](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/info-endpoint) has the full list.

## Markets

| To read | Body |
| --- | --- |
| Price, funding, open interest and volume for every main perp | `{"type":"metaAndAssetCtxs"}` |
| The same for a builder-run exchange | `{"type":"metaAndAssetCtxs","dex":"xyz"}` |
| Names of the builder-run exchanges | `{"type":"perpDexs"}` |
| Which category each builder market is in | `{"type":"perpCategories"}` |
| Mid price for every market | `{"type":"allMids"}` |
| Spot pairs, prices and volume | `{"type":"spotMetaAndAssetCtxs"}` |

`metaAndAssetCtxs` returns two lists in the same order: the market descriptions in `universe`, then the live figures. Match them by position. It covers more than 200 markets, so keep only the ones you need.

- Description: `name`, `szDecimals` (decimals allowed in a size), `maxLeverage`, `marginTableId`, and `isDelisted` when it applies.
- Live figures: `midPx`, `markPx`, `oraclePx`, `prevDayPx`, `funding` (hourly, as a decimal), `openInterest` (in coins), `dayNtlVlm` (24-hour volume in USD).

The first entry in `perpDexs` is empty and stands for the main exchange. An unknown exchange name gives an error on most requests, but `allMids` returns an empty answer that looks like success. To find a ticker, search the names in `perpCategories`, then the main `universe`. `perpCategories` still lists markets that have closed, so check `isDelisted` in each exchange's `universe`.

Margin limits come from `marginTables` in the first list. Match `marginTableId`, then use the tier whose `lowerBound` is the largest one at or below the position's USD value. An id below 50 is not in the table: it means one tier, with that number as the maximum leverage.

## Order book and trades

| To read | Body |
| --- | --- |
| Book, finest prices | `{"type":"l2Book","coin":"ETH"}` |
| Book, wider reach | `{"type":"l2Book","coin":"ETH","nSigFigs":4}` |
| Latest trades | `{"type":"recentTrades","coin":"ETH"}` |

`levels` holds bids first, then asks. Each level has a price `px`, a size in coins `sz` and an order count `n`.

## History

| To read | Body |
| --- | --- |
| Hourly funding | `{"type":"fundingHistory","coin":"ETH","startTime":1797897600000}` |
| Funding on several venues | `{"type":"predictedFundings"}` |
| Candles | `{"type":"candleSnapshot","req":{"coin":"ETH","interval":"4h","startTime":1797897600000,"endTime":1797984000000}}` |

Times are milliseconds since 1 January 1970, UTC. Funding history returns up to 500 hours an answer: continue from the last time returned and drop the repeat. Candles have open time `t`, close time `T`, `o`, `h`, `l`, `c` and volume `v`. Intervals run from `1m` to `1M`. Only the latest 5,000 candles exist for each interval: about 3 days of `1m`, 208 days of `1h` and more than 2 years of `4h`.

## Outcome markets

`{"type":"outcomeMeta"}` lists yes-or-no markets. For outcome `95`, side `0` is the coin `#950` and side `1` is `#951`, and both work in `l2Book`. Prices run from 0 to 1. A price is what the market charges, not a probability you endorse.

## Limits

All requests from one internet address share 1,200 points a minute. `l2Book`, `allMids` and `clearinghouseState` cost 2, `userRole` costs 60, and most others cost 20, plus more for long histories. If the answer is "too many requests", stop and say so.
