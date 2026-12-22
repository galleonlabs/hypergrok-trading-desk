---
name: hyperliquid-stop-cost
description: "Use when someone gives an entry, a stop and an account size, or asks how big a Hyperliquid position could be. Works out what the stop would really cost after slippage and fees, the size that fits the risk budget, and whether liquidation would come first. Arithmetic only."
license: MIT
compatibility: "Works from figures the user gives. Live prices need a session that can read public web data. No account, key or wallet."
metadata:
  version: "2.0.0"
  author: "Andrew Wilkinson and Galleon Labs"
---

# What a stop really costs

A stop is a trigger, not a promised price. When it fires, it becomes a market order that takes the next prices in the book and pays the taker fee. A size worked out from the distance on the chart therefore loses more than planned every time the stop fires. This skill does the arithmetic. It never places, changes or cancels an order.

## 1. Collect the inputs

- **From the user:** market, entry, stop, account equity, and the risk as a percentage or an amount. A stop below the entry means a long, above it a short. Ask for a missing one. Never choose the risk for them.
- **From the market:** maximum leverage, size decimals, mark price, spread and depth. Read these live before any arithmetic if your tools can. `hyperliquid-market-data` explains how. If the entry is far from the current price, say so.
- **Never guess the maximum leverage.** Read it, or ask.
- **Taker fee:** 0.045% is Hyperliquid's base rate for perps, checked on 22 December 2026. Use the account's own `userCrossRate` if the user shares an address. Builder-run exchanges such as `xyz` can charge differently, so ask or mark it as assumed.

## 2. Check liquidation before the size

Do this whenever the user names a leverage. For an isolated position in the market's first margin tier:

- rate = 1 ÷ (2 × maximum leverage)
- spare margin = entry ÷ leverage - entry × rate
- long: liquidation = entry - spare margin ÷ (1 - rate)
- short: liquidation = entry + spare margin ÷ (1 + rate)

If the price would reach liquidation before the stop, the stop can't protect the position. That becomes the first sentence of the answer, above any size. A lower leverage or a nearer stop changes it, and the choice is the user's.

For a cross position, liquidation depends on the whole account. Use the price the exchange reports once the position exists. In a higher margin tier, call this an estimate.

## 3. Work out the size

1. risk = equity × risk percentage
2. slippage = entry × slippage in bps ÷ 10,000
3. stop fill = stop - slippage for a long, or stop + slippage for a short
4. fees per unit = (entry + stop fill) × taker fee
5. real distance = the gap between entry and stop fill + fees per unit
6. size = risk ÷ real distance, rounded down to the market's size decimals

For slippage, take the largest of 10 bps, the current spread, and the book's own cost of filling this size. Say which one applied.

Then check two more things:

- **Smallest order:** size × entry is at least $10. If it isn't, say the budget is too small for this stop. Never round a size up.
- **Margin:** size × entry ÷ leverage, against what the account has free. Leverage changes the margin and where liquidation sits. It doesn't change the loss at the stop.

## Check your arithmetic first

Work these through before giving a result. If you can't reproduce them, don't give one.

| Input | Result |
| --- | --- |
| Long, entry 3,000, stop 2,900, equity 10,200, risk 0.5%, 10 bps, fee 0.045%, 4 decimals | Risk 51.00. Stop fill 2,897.00. Fees 2.65365. Real distance 105.65365. Size 0.4827, losing 51.00 |
| The same, sized on the drawn distance of 100 | Size 0.5100, losing 53.88, or 0.528% of equity |
| Short, entry 110,000, stop 112,000, equity 25,000, risk 1%, 10 bps, fee 0.045%, 5 decimals | Risk 250.00. Stop fill 112,110. Fees 99.9495. Real distance 2,209.9495. Size 0.11312, losing 249.99 |
| Isolated long at 3,000, 10x, maximum 25x, stop 2,900 | Liquidation 2,755.10. The stop comes first |
| Isolated long at 3,000, 25x, maximum 25x, stop 2,900 | Liquidation 2,938.78. Liquidation comes first |

## Answer

1. If liquidation comes before the stop, say that first, with both prices.
2. The size, and the loss if the stop fills where you assumed. Give it as a result, such as "0.4827 ETH fits that budget", never as an instruction to buy or sell.
3. What a size taken from the chart distance alone would have lost.
4. The slippage, fee and maximum leverage you used, with the time of any live figure.

Say plainly that the loss is an assumption, not a limit. A gap, a thin book or a wave of liquidations can fill far past the stop. Don't say whether to take the trade.
