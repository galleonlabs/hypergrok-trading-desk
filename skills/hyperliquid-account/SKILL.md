---
name: hyperliquid-account
description: "Use when someone shares a Hyperliquid account address or asks how an account stands: equity, positions, distance to liquidation, missing stops, open orders, funding paid or recent fills. Reads public records from an address and never asks for a key."
license: MIT
compatibility: "Needs a session that can read public web data. No account, key or wallet."
metadata:
  version: "2.0.1"
  author: "Andrew Wilkinson and Galleon Labs"
---

# Hyperliquid account check

Positions on Hyperliquid are public, so an address is all this needs. It only reads and explains. It never places, changes or cancels an order.

Never ask for a private key or recovery phrase. If someone pastes one, don't use it or repeat it. Tell them it is now exposed and should be replaced.

## Before reading

- Ask for the main wallet address: `0x` and 40 more characters. The address of an API wallet reads as an empty account.
- If a read comes back empty, check `{"type":"userRole","user":"0x..."}`. It answers `user`, `vault`, `subAccount`, `agent` or `missing`. For `agent`, tell the user this is an API wallet and ask for the main address.
- Send the address to Hyperliquid only. In your answer, shorten it to the first and last four characters.

## What to read

Send each body as a POST to `https://api.hyperliquid.xyz/info`, with no credentials and a 15-second limit.

| Read | Body | Why |
| --- | --- | --- |
| Account type | `{"type":"userAbstraction","user":"0x..."}` | Decides whether balances can be added up |
| Positions and margin | `{"type":"clearinghouseState","user":"0x..."}` | Main exchange |
| The same on a builder-run exchange | `{"type":"clearinghouseState","user":"0x...","dex":"xyz"}` | Each one keeps its own positions |
| Orders and stops | `{"type":"frontendOpenOrders","user":"0x..."}` | Add `dex` for a builder-run exchange |
| Spot balances | `{"type":"spotClearinghouseState","user":"0x..."}` | Needed for total equity |
| Mark prices | `{"type":"metaAndAssetCtxs"}` | Distance to liquidation |
| Funding paid | `{"type":"userFunding","user":"0x...","startTime":1797897600000}` | Above zero was received. Days older than about a week come as one total each |
| Recent fills | `{"type":"userFills","user":"0x..."}` | Latest 2,000, newest first. To rebuild a trade, use `hyperliquid-trade-review` |
| Fee rates | `{"type":"userFees","user":"0x..."}` | `userCrossRate` is the taker rate |

`{"type":"perpDexs"}` names the builder-run exchanges. A main-exchange read misses positions on the others, so read each one, or say which you skipped.

If your tools can only open web pages, an account can't be read. Say so, and offer to work from figures the user copies in.

## Equity

- `default` or `disabled`: each exchange and spot hold separate money. Add `accountValue` from each exchange to the USD value of the spot balances. `accountValue` already includes unrealised profit.
- `unifiedAccount` or `portfolioMargin`: one balance backs everything and appears in the spot read. Adding the exchange figures would count it twice. Report the balances and positions, and leave out a single total.

## Positions

- `szi` above zero is a long, below zero a short.
- Distance to liquidation in percent = (mark - `liquidationPx`) ÷ mark × 100 for a long, and the opposite sign for a short. Use the exchange's `liquidationPx`. If it is empty, say no price is reported; that doesn't mean there is no risk.
- Cross positions share the account's margin and can be liquidated together. An isolated position risks its own margin.
- Margin in use = `crossMaintenanceMarginUsed` ÷ `crossMarginSummary.accountValue`. Liquidation starts when it reaches 100%.

## Does each position have a stop?

A working stop is an open order with all of these:

- `isTrigger` and `reduceOnly` are true, and `orderType` starts with "Stop". A "Take Profit" order isn't a stop.
- It is on the opposite side: `A` (sell) for a long, `B` (buy) for a short.
- It covers the whole position: `sz` is at least the position's size, or `isPositionTpsl` is true and `sz` is `0.0`.
- Its `oid` isn't listed in another open order's `children`. A listed one is still waiting for an entry to fill.

If a position has none, say "no stop found" and how far away liquidation is. If a stop covers only part of the position, give the part left uncovered. Someone may plan to close by hand, so state the fact without assuming a mistake.

## Answer

Lead with what most needs attention, such as the nearest liquidation or a position without a stop. Then one row per position: market, side, size, entry, mark, unrealised profit, leverage and mode, distance to liquidation, stop. Then equity, the UTC time, and anything not read.

A failed or late read is "not available", never "no positions". An empty `assetPositions` list in a good answer does mean none on that exchange, as long as `userRole` shows this is a main address. Don't tell the user what to trade.

## Related skills

`hyperliquid-trade-review` explains a finished trade. `hyperliquid-stop-cost` prices a stop. Each also works alone.
