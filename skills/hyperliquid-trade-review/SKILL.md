---
name: hyperliquid-trade-review
description: "Use when someone asks how a finished Hyperliquid trade went, what it cost, or why the result differs from the plan. Rebuilds it from public fills: average prices, slippage, fees, funding, result in R and whether a stop was in place."
license: MIT
compatibility: "Needs a session that can read public web data, or fills the user pastes in. No account, key or wallet."
metadata:
  version: "2.0.0"
  author: "Andrew Wilkinson and Galleon Labs"
---

# Hyperliquid trade review

Rebuild the trade from what the exchange recorded, not from memory. This skill only reads and explains. It never places, changes or cancels an order, and it never needs a key.

## What to ask for

The main wallet address, the market and roughly when. Two more things make the review better, and only the user has them: the price they planned to get, and the amount they meant to risk. If they don't have them, leave out slippage and R. Never work them out backwards from the result.

## What to read

Send each body as a POST to `https://api.hyperliquid.xyz/info`, with no credentials. Times are milliseconds since 1 January 1970, UTC.

| Read | Body | Limit |
| --- | --- | --- |
| Fills, oldest first | `{"type":"userFillsByTime","user":"0x...","startTime":1797897600000,"endTime":1797984000000}` | 2,000 an answer, latest 10,000 in all |
| Funding | `{"type":"userFunding","user":"0x...","startTime":1797897600000,"endTime":1797984000000}` | 500 an answer |
| Past orders | `{"type":"historicalOrders","user":"0x..."}` | Latest 2,000 |

If an answer is full, continue from its last time and drop the repeats. Two fills are the same only when `time`, `coin` and `tid` all match. If your tools can only open web pages, ask the user to paste their fills.

## Find the trade

Keep one `coin`, in the order the fills arrived. Many fills share the same time, so sorting them again can scramble the trade. It starts at the fill whose `startPosition` is zero and ends when the position is back to zero. If the first fill you have doesn't start at zero, the trade began earlier, so read further back or say the start is missing. Each `startPosition` should equal the position after the fill before it. If one doesn't, a fill is missing, so say the figures are incomplete. A fill marked `Long > Short` or `Short > Long` closes one trade and opens another: split it at zero.

## Work out

- **Average entry** = sum of `px` × `sz` ÷ sum of `sz`, over the fills that made the position bigger. **Average exit** is the same over the fills that made it smaller.
- **Gross result** = sum of `closedPnl`. It leaves out fees.
- **Fees** = sum of `fee` over every fill, entry included. Check `feeToken` is `USDC`. A fill with `crossed` true paid the taker rate.
- **Funding** = sum of `usdc` for that coin while the position was open. Above zero was received, below zero was paid. The latest week or so comes hour by hour. An older day comes as one total, stamped 00:00 UTC on the day it covers, with its number of hours in `nSamples`. So start the funding read at 00:00 UTC on the day the trade opened. If the coin was traded more than once on an older day, say its total can't be split.
- **Net result** = gross result - fees + funding.
- **Slippage in bps** = (average price - planned price) ÷ planned price × 10,000. For a sell, flip the sign. Above zero means worse than planned.
- **R** = net result ÷ the amount the user meant to risk.
- **Stop** = from past orders, those with `isTrigger` and `reduceOnly` true and an `orderType` starting with "Stop". `timestamp` is when it was placed and `statusTimestamp` when it ended. Give the time the position had none. If the trade is older than the orders returned, say the stop can't be checked.

## Check your arithmetic first

Work this through before giving a result. Synthetic figures.

Long 0.4827 ETH, in at 3,000.0 as maker (0.015%), out at 3,089.6 as taker (0.045%), funding -0.31, planned risk 48.27.

Gross 43.25. Fees 0.22 + 0.67 = 0.89. Net 42.05, which is 0.87R.

## Answer

1. One sentence with the net result, in USD and in R if known.
2. A short table: entry, exit, size, time held, gross, fees, funding, net.
3. What the user controlled, kept apart from how it turned out: was there a stop throughout, and did the size and prices match the plan? A loss that followed the plan isn't a mistake, and a win without a stop isn't a success.
4. One thing worth repeating or changing. Only one.

For several trades, give the count, the share that won, the average win and loss, the average result per trade, and fees and funding as a share of gross profit. Under 30 trades, say it is too few to judge.

Don't guess what would have happened with a different exit, and don't suggest the next trade.

## Related skills

`hyperliquid-account` covers positions that are still open. `hyperliquid-stop-cost` prices a stop before the trade. Each also works alone.
