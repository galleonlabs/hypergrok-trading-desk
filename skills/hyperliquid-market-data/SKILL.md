---
name: hyperliquid-market-data
description: "Use when someone asks about a Hyperliquid market: price, funding, open interest, spread, order book depth, what a size would cost to fill, or where a ticker trades, including stock, commodity and index perps. Read-only public data."
license: MIT
compatibility: "Needs a session that can read public web data. No account, key or wallet."
metadata:
  version: "2.0.0"
  author: "Andrew Wilkinson and Galleon Labs"
---

# Hyperliquid market data

Read the market live, show where each figure came from, and say what could not be read. This skill only reads and explains. It never places, changes or cancels an order.

## How to read

Send a POST with a JSON body to `https://api.hyperliquid.xyz/info`. Send no credentials, follow no redirects, wait at most 15 seconds and don't retry automatically. Numbers arrive as text. [Requests](references/requests.md) lists each body, its fields and its limits.

If your tools can only open web pages, say once that the live book is out of reach. Then read CoinGecko's public copy at `https://api.coingecko.com/api/v3/derivatives/exchanges/hyperliquid?include_tickers=unexpired` for last price, open interest in USD and 24-hour volume. Label it second-hand. Its funding figure is a percentage per hour rounded to three decimals, too coarse to annualise.

Never answer from memory. A failed read is "not available", not zero.

## Market brief

1. **Settle which market.** A plain name such as `ETH` is on the main exchange. A prefix such as `xyz:TSLA` names a builder-run exchange with its own book, price source and funding. The same ticker on two of them is two markets: list them with 24-hour volume and let the user choose, unless the question already settles it. To find every one, search the names in `{"type":"perpCategories"}` as well as the main list. Closed markets stay in both lists, marked `isDelisted` and with no mid price, so leave them out. Until you have checked, don't say how many there are.
2. **Read** `metaAndAssetCtxs` for price, funding, open interest and volume, and `l2Book` for spread and depth.
3. **Work out**, showing the formula when it matters:
   - spread in bps = (best ask - best bid) ÷ mid × 10,000
   - open interest in USD = `openInterest` × `markPx`
   - 24-hour change = `markPx` ÷ `prevDayPx` - 1
   - funding per hour in percent = `funding` × 100
   - simple yearly funding in percent = `funding` × 24 × 365 × 100
4. **Answer** in one sentence first, then the figures, then anything not read. Keep your reading of the market on one labelled line. Don't forecast, and don't suggest buying or selling.

## Depth and the cost to fill

- The book returns at most 20 levels a side, which on a busy market reaches only a few bps. If 20 levels came back and the furthest is nearer than the band you want, the total is a floor: write "at least".
- To reach further, ask again with `nSigFigs` 4, then 3. Take each band from the finest page that reaches it, because a coarse page moves the edges by up to one price step.
- To price a size, walk the side it would hit, adding levels until the size is filled. Give the average price against the mid in bps. If the size runs past the last level, say so instead of guessing.
- A book is one moment. Read it again when the question comes back minutes later.

## Funding

- Funding is paid every hour. When the rate is positive, longs pay shorts.
- One payment = position size × oracle price × hourly rate.
- `predictedFundings` lists other venues too, and each has its own interval. Divide every rate by its own `fundingIntervalHours` before comparing. A missing interval is unknown, and an empty venue means the coin isn't listed there. Never assume eight hours.
- For a trend, read `fundingHistory` and say how many of the hours were positive. One hourly rate stretched over a year is an illustration, not a forecast, so say that when you quote it.

## Stock, commodity and index perps

- They trade all day, every day. On the weekend of 19 and 20 December 2026, `xyz:GOLD`, `xyz:TSLA` and `xyz:SP500` traded in every hour. `prevDayPx` is the perp's own price a day earlier, not an official close. Compare with a close only when you have one from a named source, with its date.
- Show `markPx` against `oraclePx` together with volume. A gap on thin volume doesn't prove that either price is wrong.
- Fees on builder-run exchanges can differ from the main one.

## Worked example

Synthetic figures, to show the arithmetic. They are not live quotes.

Best bid 2,999.50, best ask 3,000.50, mark 3,001.90, `prevDayPx` 2,985.00, `funding` 0.0000125, `openInterest` 412,300.

- spread = 1.00 ÷ 3,000.00 × 10,000 = 3.33 bps
- open interest = 412,300 × 3,001.90 = $1.24 billion
- 24-hour change = +0.57%
- funding = 0.00125% an hour, or 10.95% a year at that single rate

## Related skills

`hyperliquid-stop-cost` sizes a planned trade from these figures. `hyperliquid-account` reads positions. Each also works alone.
