---
name: hyperliquid-account
description: Read a Hyperliquid account from the desk computer - positions and margin, spot balances, open orders including trigger details, fills, funding paid, ledger updates, order status by oid or cloid, historical orders, portfolio history, fee tier, rate-limit budget, builder approvals, staking, lending, outcome balances, sub-accounts and vaults - with curl and Python SDK examples. Read-only, needs only the account address. Use for sizing inputs, book checks, reconciliation and reviews.
license: MIT
metadata:
  version: "1.0.5"
  author: Galleon Labs
  category: hyperliquid
  network-default: testnet
---

# Hyperliquid account reads

All reads are `POST /info`, unsigned. Use the **account** address (the main wallet the desk trades for), never the API wallet's address: queries on an agent address return empty results.

```bash
ADDR=$HYPERLIQUID_ACCOUNT_ADDRESS
BASE=$([ "$HYPERLIQUID_NETWORK" = mainnet ] && echo https://api.hyperliquid.xyz || echo https://api.hyperliquid-testnet.xyz)
hl() { curl -sS -m 15 -X POST "$BASE/info" -H 'Content-Type: application/json' -d "$1"; }
```

```python
import os
from hyperliquid.info import Info
from hyperliquid.utils import constants
from hyperliquid.utils.types import Cloid
NETWORK = os.environ.get("HYPERLIQUID_NETWORK", "testnet")
info = Info(constants.MAINNET_API_URL if NETWORK == "mainnet" else constants.TESTNET_API_URL, skip_ws=True, timeout=15)
ADDR = os.environ["HYPERLIQUID_ACCOUNT_ADDRESS"]
```

## Perp account state

```bash
hl "{\"type\":\"clearinghouseState\",\"user\":\"$ADDR\"}" | jq '{
  time, accountValue: .marginSummary.accountValue, totalNtlPos: .marginSummary.totalNtlPos,
  totalMarginUsed: .marginSummary.totalMarginUsed, withdrawable, crossMaintenanceMarginUsed,
  positions: [.assetPositions[].position | {coin, szi, entryPx, positionValue, unrealizedPnl, returnOnEquity,
              liquidationPx, marginUsed, leverage, maxLeverage, cumFunding: .cumFunding.sinceOpen}]}'
```

**HIP-3 dexs are separate.** Without `dex`, `clearinghouseState`, `openOrders` and `frontendOpenOrders` answer for the main dex only, and nothing says that positions and stops elsewhere are missing. Repeat all three for each HIP-3 dex the account uses, with `"dex":"xyz"` in the body or `dex="xyz"` in the Python calls. `python3 scripts/account_read.py --address "$ADDR"` (add `--testnet` there) lists the positions on every dex but not the orders, so also read the dex of every allowed market and open ticket.

Python: `info.user_state(ADDR)`. `szi` is signed size; `leverage` is `{type: cross|isolated, value, rawUsd?}`; `crossMarginSummary` mirrors `marginSummary` for the cross portion. Margin ratio for a book check: `crossMaintenanceMarginUsed / crossMarginSummary.accountValue` (`marginSummary` also counts isolated margin).

Read the account's abstraction mode first: `{"type":"userAbstraction","user":ADDR}` returns `default`, `disabled`, `unifiedAccount`, `portfolioMargin` or `dexAbstraction`. Record it with the sizing inputs. The separate spot/perp balance model must not be assumed for unified, portfolio-margin or DEX-abstraction accounts: unified and portfolio-margin accounts show all balances and holds in `spotClearinghouseState`, and their per-DEX `clearinghouseState` is not meaningful by itself.

**Unified account**, the mode Hyperliquid recommends for most users: work per collateral token (USDC for the main dex and `xyz`; `collateralToken` in that dex's `meta` for others).

- Equity is that token's `total` in `spotClearinghouseState`, minus what the account has borrowed of it (`borrow.value` in `borrowLendUserState`). `total` already includes open PnL, so add nothing to it. `accountValue` can be a small fraction of it, and is near zero on a flat account. (In standard mode `accountValue` is the equity, less any borrowed USDC that was moved to the perp side.)
- Free margin is the smaller of `total - hold` and `activeAssetData`'s `availableToTrade` for the side being opened.
- Margin ratio is `crossMaintenanceMarginUsed` added up over every dex that uses the token, divided by `total` minus the `marginUsed` of its isolated positions.
- With positions in several collateral tokens, size each trade on its own token's equity, check total open risk against the smallest of those equities, and report the highest ratio.

For portfolio margin and DEX abstraction, check the mode's documented collateral basis and compare with `activeAssetData` for trading capacity. Do not add spot USDC to perp equity or use `spot total - hold` as free margin in any other mode: collateral can be shared, and a balance alone does not establish capacity. If the mode's equity or margin interpretation cannot be verified, report it as unavailable and reject new risk.

## Spot balances

```bash
hl "{\"type\":\"spotClearinghouseState\",\"user\":\"$ADDR\"}" | jq '.balances[] | {coin, token, total, hold, entryNtl}'
```

Python: `info.spot_user_state(ADDR)`. `hold` is the amount locked in open orders. HIP-4 outcome shares appear here as `+<encoding>` balances; their orders and fills use the `#<encoding>` coin.

## Open orders

```bash
hl "{\"type\":\"openOrders\",\"user\":\"$ADDR\"}" | jq '.[] | {coin, side, limitPx, sz, oid, timestamp}'
hl "{\"type\":\"frontendOpenOrders\",\"user\":\"$ADDR\"}" | jq '.[] | {coin, side, limitPx, sz, origSz, oid, cloid, orderType, tif, reduceOnly, isTrigger, triggerPx, triggerCondition, isPositionTpsl, children}'
```

`side` is `B` (bid/buy) or `A` (ask/sell). Use `frontendOpenOrders` whenever you need to know whether an order is a stop or take-profit and whether it is position-tied. Python: `info.open_orders(ADDR)`, `info.frontend_open_orders(ADDR)`.

## Order status by oid or cloid

```bash
hl "{\"type\":\"orderStatus\",\"user\":\"$ADDR\",\"oid\":1839201122}" | jq '{status, order: .order.status, ts: .order.statusTimestamp, o: .order.order}'
hl "{\"type\":\"orderStatus\",\"user\":\"$ADDR\",\"oid\":\"0x9f3e0c1a2b3c4d5e6f708192a3b4c5d6\"}"
```

Returns `{"status":"order","order":{"order":{...},"status":"...","statusTimestamp":...}}` or `{"status":"unknownOid"}`. Status vocabulary: `open`, `filled`, `canceled`, `triggered`, `rejected`, `marginCanceled`, `reduceOnlyCanceled`, `siblingFilledCanceled`, `scheduledCancel`, `liquidatedCanceled`, plus rejection reasons such as `tickRejected`, `minTradeNtlRejected`, `perpMarginRejected`, `badTriggerPxRejected`, `iocCancelRejected`, `marketOrderNoLiquidityRejected`. Python: `info.query_order_by_oid(ADDR, oid)`, `info.query_order_by_cloid(ADDR, Cloid.from_str("0x..."))`.

This is the reconciliation call after any send whose response was lost.

## Fills

```bash
hl "{\"type\":\"userFills\",\"user\":\"$ADDR\"}" | jq '.[:20][] | {time, coin, side, px, sz, dir, closedPnl, fee, feeToken, crossed, oid, cloid, tid, hash}'
START=$(( $(date +%s000) - 86400000 ))
hl "{\"type\":\"userFillsByTime\",\"user\":\"$ADDR\",\"startTime\":$START}" | jq 'length'
```

`crossed: true` means taker; `fee` includes any builder fee and is negative for a rebate; `dir` reads like `Open Long`, `Close Short`; `startPosition` is the size before the fill; `closedPnl` is realised on that fill. `userFills` returns the most recent 2000; `userFillsByTime` returns up to 2000 per call from the last 10,000. Paginate with `startTime` = the last `time` you received (inclusive, because many fills share one millisecond) and de-duplicate by account/network plus `(time, coin, tid)`. A full page that cannot advance beyond a shared timestamp is incomplete coverage; never skip that boundary to force progress. Python: `info.user_fills(ADDR)`, `info.user_fills_by_time(ADDR, start_ms, end_ms)`.

## Funding paid and ledger

```bash
hl "{\"type\":\"userFunding\",\"user\":\"$ADDR\",\"startTime\":$START}" | jq '.[] | {time, coin: .delta.coin, usdc: .delta.usdc, rate: .delta.fundingRate, szi: .delta.szi}'
hl "{\"type\":\"userNonFundingLedgerUpdates\",\"user\":\"$ADDR\",\"startTime\":$START}" | jq '.[] | {time, type: .delta.type, delta}'
```

Funding `usdc` is signed from the account's point of view. Both reads return at most 500 rows, oldest first, and do not say when more are left: three markets held for a week already pass that. Repeat with `startTime` = the last `time` received until a page is short, and drop the repeated rows. Ledger updates cover deposits, withdrawals, transfers, liquidations and vault flows. Python: `info.user_funding_history(ADDR, start_ms)`, `info.user_non_funding_ledger_updates(ADDR, start_ms)`.

## Historical orders and TWAP fills

```bash
hl "{\"type\":\"historicalOrders\",\"user\":\"$ADDR\"}" | jq '.[:20][] | {status, statusTimestamp, o: (.order | {coin, side, limitPx, sz, origSz, oid, cloid, orderType, tif, reduceOnly, isTrigger, triggerPx})}'
hl "{\"type\":\"userTwapSliceFills\",\"user\":\"$ADDR\"}" | jq '.[:5]'
```

Up to 2000 recent orders with their current/final status. This bounded history helps reconstruct protection; proving that a stop covered the position throughout also needs the journal and contemporaneous order/position evidence. Python: `info.historical_orders(ADDR)`, `info.user_twap_slice_fills(ADDR)`.

## Portfolio history, fees, rate limit, role

```bash
hl "{\"type\":\"portfolio\",\"user\":\"$ADDR\"}" | jq '.[] | select(.[0]=="day" or .[0]=="week") | {period: .[0], pnl: .[1].pnlHistory[-1], value: .[1].accountValueHistory[-1], vlm: .[1].vlm}'
hl "{\"type\":\"userFees\",\"user\":\"$ADDR\"}" | jq '{userCrossRate, userAddRate, userSpotCrossRate, userSpotAddRate, activeReferralDiscount, activeStakingDiscount}'
hl "{\"type\":\"userRateLimit\",\"user\":\"$ADDR\"}" | jq .
hl "{\"type\":\"userRole\",\"user\":\"$ADDR\"}" | jq .
hl "{\"type\":\"extraAgents\",\"user\":\"$ADDR\"}" | jq '.[] | {address, name, validUntil}'
```

`portfolio` gives PnL and account-value history per period (`day`, `week`, `month`, `allTime`, and perp-only variants); `userFees` gives the account's base taker (`userCrossRate`) and maker (`userAddRate`) rates; apply the documented referral, collateral, stable-pair and HIP-3 modifiers for the chosen market before estimating costs (HIP-3: read `deployerFeeScale` and `growthMode` in that dex's `meta`; multiply the rate by the scale plus 1 below 1.0, or by twice the scale from 1.0 up, then by 0.1 if growth mode is `enabled`, so `xyz:GOLD` at 1.0 pays 0.09% where BTC pays 0.045%), then reconcile actual `fee` and `feeToken` from fills; `userRateLimit` shows the address's action budget (`nRequestsUsed`, `nRequestsCap`, `cumVlm`); `userRole` classifies an address (`user`, `agent`, `vault`, `subAccount`, `missing`); `extraAgents` lists approved API wallets with expiry. Python: `info.portfolio(ADDR)`, `info.user_fees(ADDR)`, `info.user_rate_limit(ADDR)`, `info.user_role(ADDR)`, `info.extra_agents(ADDR)`.

Day PnL for a daily loss stop comes from the same history. `day` and `perpDay` are rolling windows that end now, so their last value is not today's result; measure from 00:00 UTC:

```bash
W=perpDay   # standard mode; use W=day under unifiedAccount or portfolioMargin
hl "{\"type\":\"portfolio\",\"user\":\"$ADDR\"}" | jq --arg w "$W" '((now/86400|floor)*86400000) as $midnight | .[] | select(.[0]==$w) | .[1]
  | (.pnlHistory | map({t: .[0], v: (.[1]|tonumber)})) as $pnl | (.accountValueHistory | map({t: .[0], v: (.[1]|tonumber)})) as $value
  | (($value | map(select(.t <= $midnight)) | last | select(. and .v > 0)) // ($value | map(select(.t > $midnight and .v > 0)) | first)) as $start
  | {equity: $start.v, equity_at: (if $start then ($start.t/1000|todate) else null end),
     day_pnl: [($pnl | map(select(.t <= $midnight)) | last), ($pnl | map(select(.t > $midnight)) | first) | select(.)
               | {since: (.t/1000|todate), pnl: ($pnl[-1].v - .v), pct: (if $start then ($pnl[-1].v - .v) / $start.v * 100 else null end)}]}'
```

Samples can be more than two hours apart, so it prints two figures: since the last sample before midnight and since the first one after. Neither is exact. The first can carry some of yesterday's result, and both can miss a move between the two samples. Take the worse one. When they fall on different sides of the stop, or the account traded or its markets moved sharply between the samples, settle the figure before a PASS on new risk or a suspension:

`day PnL = size now x mark - size at 00:00 x price at 00:00 + sells - buys - fees + funding`

Add it up over every market held or traded since 00:00 UTC, with short sizes negative. Sells and buys are price x size from `userFillsByTime`, fees come from the same fills and funding from `userFunding`. Size at 00:00 is `startPosition` on that market's first fill since then, or the size now if there is none; the price is the open of the 00:00 candle. Do not use `closedPnl` or `entryPx`: both count from the entry, not from midnight. With `W=day`, include spot: count each token once, take out tokens moved in or out since 00:00 (`userNonFundingLedgerUpdates`), and skip fees charged in that token, because the balance already shows them. If it cannot be settled, that is `missing input`.

`equity` is the last sample before midnight, or the first funded one after it when the account was empty then. A deposit later in the day does not change the base: the stop stays a percentage of start-of-day equity, and only the user resets it, in writing. A suspended mandate stays suspended until 00:00 UTC. Do not use the change in account value: deposits, withdrawals and collateral moves distort it. `perpDay` includes HIP-3 dexs and leaves out spot. `day` counts every coin the account holds, so on a unified account that base can be far above the equity the desk sizes on: divide the loss by the smaller of `equity` and the unified equity above.

Per-market account data (leverage setting, available to trade, max trade sizes) without opening a position: `hl "{\"type\":\"activeAssetData\",\"user\":\"$ADDR\",\"coin\":\"ETH\"}"`.

To verify signing scope, query `userRole` for the public **API wallet** address separately: require `role: agent` with `data.user` equal to the ticket's account, on the ticket's network, and check its unexpired approval in `extraAgents`. Record those fresh reads before sending. A successful unsigned `/info` account query works without a key and cannot attest to an API wallet's authority.

## Sub-accounts, vaults, staking, lending and builders

These reads confirm a guided procedure before and after the user performs it (`hyperliquid-advanced`); the desk itself never moves funds between these balances.

| Read | Body | Shows |
| --- | --- | --- |
| Sub-accounts | `{"type":"subAccounts","user":ADDR}` | each sub-account with its perp and spot state |
| Vaults | `{"type":"userVaultEquities","user":ADDR}`, `{"type":"vaultDetails","vaultAddress":"0x..."}` | deposits and equity; a vault's terms and followers |
| Staking | `delegations`, `delegatorSummary`, `delegatorHistory`, `delegatorRewards` with `user` | delegated HYPE, pending withdrawals, history and rewards |
| Lending | `{"type":"borrowLendUserState","user":ADDR}` | supplied and borrowed balances per token, `health`, `healthFactor` |
| Builders | `{"type":"approvedBuilders","user":ADDR}`, `{"type":"maxBuilderFee","user":ADDR,"builder":"0x..."}` | approved builders and each cap in tenths of a basis point |
| Referral | `{"type":"referral","user":ADDR}` | referrer, rewards and builder fees earned |

## Book check recipe (Risk Manager)

1. `clearinghouseState` for equity (unified account: the rule above), positions, margin, liquidation prices, on the main dex and each HIP-3 dex the account uses.
2. `frontendOpenOrders` on the same dexs for protection (reduce-only triggers per position) and orphans.
3. `metaAndAssetCtxs` for mark prices to compute liquidation distance.
4. `userFunding` since start of day for funding paid.
5. Day PnL since 00:00 UTC from `portfolio` (command above), against the daily loss stop.

Report per `desk-risk-limits` section 3.

## Pitfalls

- Querying the API wallet's address. Everything comes back empty and looks like "no positions".
- Assuming `openOrders` shows trigger details; it does not. Use `frontendOpenOrders`.
- Reading `userFills` and forgetting the 2000-item window; use `userFillsByTime` with pagination for reviews.
- Treating `withdrawable`, spot balances or `accountValue - totalMarginUsed` as universal trading capacity. Verify the abstraction mode, use its documented margin basis with headroom, and check `activeAssetData` and the notional tier.
- Mixing networks: a mainnet address on the testnet endpoint is a different (probably empty) account.
