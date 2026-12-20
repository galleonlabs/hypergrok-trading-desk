---
name: hyperliquid-api-reference
description: Compact reference for the whole Hyperliquid API - endpoints and envelopes, every documented /info request type, every /exchange action with its signing scheme and how the desk supports it (ticket, read or guided user procedure), order and status vocabularies, asset ids including HIP-4 outcomes, tick and lot rules, rate limits, every WebSocket subscription, error strings, and where the official docs are. Use to look up an exact field, request type or limit before writing a call, and to map an error string to its cause.
license: MIT
metadata:
  version: "1.1.1"
  author: Galleon Labs
  category: hyperliquid
  docs: https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api
---

# Hyperliquid API reference (desk edition)

Every documented request type, action and subscription was inventoried against the official docs, both SDKs and unsigned mainnet reads on 2026-12-13 ([evidence](../../docs/PROVENANCE.md#full-api-coverage---2026-12-13)); funding and mark-price facts were rechecked on 2026-11-12 ([evidence](../../docs/PROVENANCE.md#hyperliquid-factual-recheck---2026-11-12)). When in doubt, fetch the page: append `.md` to any docs URL for raw markdown, for example `https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/exchange-endpoint.md`.

## Endpoints

| | Mainnet | Testnet |
| --- | --- | --- |
| REST | `https://api.hyperliquid.xyz` | `https://api.hyperliquid-testnet.xyz` |
| WebSocket | `wss://api.hyperliquid.xyz/ws` | `wss://api.hyperliquid-testnet.xyz/ws` |
| HyperEVM RPC | `https://rpc.hyperliquid.xyz/evm` (chain 999) | `https://rpc.hyperliquid-testnet.xyz/evm` (chain 998) |

- `POST /info` body `{"type": "<request>", ...}`, unsigned; response is the bare payload. Unknown `type` or missing field: HTTP 422; invalid JSON: HTTP 400; unknown `dex`: HTTP 500, except `allMids`, which returns `null` with HTTP 200.
- `POST /exchange` body `{"action": {...}, "nonce": <ms>, "signature": {"r","s","v"}, "vaultAddress"?: "0x...", "expiresAfter"?: <ms>}`; response `{"status":"ok","response":{"type":"order"|"cancel"|"default"|..., "data"?: {...}}}` or `{"status":"err","response":"<string>"}`, both HTTP 200.
- Header `Content-Type: application/json`.

## /info request types

| type | params | returns |
| --- | --- | --- |
| `allMids` | `dex?` | `{coin: midPx}` |
| `meta` | `dex?` | `{universe:[{name, szDecimals, maxLeverage, marginTableId?, onlyIsolated?, marginMode?, isDelisted?}], marginTables:[[id,{description, marginTiers:[{lowerBound, maxLeverage}]}]], collateralToken}` |
| `metaAndAssetCtxs` | `dex?` | `[meta, [{funding, openInterest, prevDayPx, dayNtlVlm, dayBaseVlm, premium, oraclePx, markPx, midPx, impactPxs}]]` |
| `spotMeta` | | `{tokens:[{name, szDecimals, weiDecimals, index, tokenId, ...}], universe:[{name, tokens:[base,quote], index}]}` |
| `spotMetaAndAssetCtxs` | | `[spotMeta, [{coin, dayNtlVlm, dayBaseVlm, markPx, midPx, prevDayPx, circulatingSupply, totalSupply}]]` |
| `l2Book` | `coin, nSigFigs? (2-5), mantissa? (1,2,5; only with nSigFigs 5)` | `{coin, time, levels:[[{px,sz,n}...bids],[...asks]]}` up to 20 a side |
| `recentTrades` | `coin` | `[{coin, side, px, sz, time, hash, tid, users}]` |
| `candleSnapshot` | `req:{coin, interval, startTime, endTime}` | `[{t,T,s,i,o,c,h,l,v,n}]`, most recent 5000 only |
| `fundingHistory` | `coin, startTime, endTime?` | `[{coin, fundingRate (hourly), premium, time}]` |
| `predictedFundings` | | `[[coin, [[venue, {fundingRate, nextFundingTime, fundingIntervalHours?}]]]]`; venue is `HlPerp`, `BinPerp` or `BybitPerp`, payload `null` when unlisted there. Normalise by `fundingIntervalHours` (HlPerp always 1; CEX venues 1, 4 or 8 per coin, or omitted), never by a fixed 8 |
| `perpsAtOpenInterestCap` | `dex?` | `[coin]` |
| `perpDexs` | | `[null, {name, fullName, deployer, ...}]` |
| `clearinghouseState` | `user, dex?` | `{assetPositions:[{type, position:{coin, szi, entryPx, leverage{type,value,rawUsd?}, liquidationPx, marginUsed, positionValue, unrealizedPnl, returnOnEquity, cumFunding, maxLeverage}}], marginSummary{accountValue,totalNtlPos,totalRawUsd,totalMarginUsed}, crossMarginSummary, crossMaintenanceMarginUsed, withdrawable, time}` |
| `spotClearinghouseState` | `user` | `{balances:[{coin, token, hold, total, entryNtl}]}` |
| `openOrders` | `user, dex?` | `[{coin, side (A/B), limitPx, sz, oid, timestamp}]` |
| `frontendOpenOrders` | `user, dex?` | adds `origSz, cloid, orderType, tif, reduceOnly, isTrigger, triggerPx, triggerCondition, isPositionTpsl, children` |
| `orderStatus` | `user, oid (number or cloid hex)` | `{status:"order", order:{order, status, statusTimestamp}}` or `{status:"unknownOid"}` |
| `historicalOrders` | `user` | `[{order, status, statusTimestamp}]` up to 2000 |
| `userFills` | `user, aggregateByTime?` | `[{coin, px, sz, side, time, startPosition, dir, closedPnl, hash, oid, crossed, fee, feeToken, builderFee?, tid, cloid?, twapId}]` up to 2000 |
| `userFillsByTime` | `user, startTime, endTime?, aggregateByTime?` | same, up to 2000 per call from the last 10000 |
| `userFunding` | `user, startTime, endTime?` | `[{time, hash, delta:{type:"funding", coin, usdc, szi, fundingRate, nSamples}}]` |
| `userNonFundingLedgerUpdates` | `user, startTime, endTime?` | deposits, withdrawals, transfers, liquidations, vault flows |
| `userTwapSliceFills` | `user` | `[{fill, twapId}]` |
| `portfolio` | `user` | `[["day",{accountValueHistory, pnlHistory, vlm}], ["week",...], ["month",...], ["allTime",...], perp variants]` |
| `userFees` | `user` | `{userCrossRate, userAddRate, userSpotCrossRate, userSpotAddRate, feeSchedule, activeReferralDiscount, activeStakingDiscount}` |
| `userRateLimit` | `user` | `{cumVlm, nRequestsUsed, nRequestsCap, nRequestsSurplus}` |
| `userRole` | `user` | `{role: missing\|user\|agent\|vault\|subAccount, data?}` |
| `extraAgents` | `user` | `[{address, name, validUntil}]` |
| `activeAssetData` | `user, coin` | `{leverage, maxTradeSzs:[buy,sell], availableToTrade:[buy,sell], markPx}` |
| `maxBuilderFee` | `user, builder` | integer (tenths of a bp) |
| `subAccounts` | `user` | `[{name, subAccountUser, master, clearinghouseState, spotState}]` |
| `vaultDetails` | `vaultAddress, user?` | vault info |
| `userVaultEquities` | `user` | `[{vaultAddress, equity}]` |
| `userAbstraction` | `user` | `"default"`, `"disabled"`, `"unifiedAccount"`, `"portfolioMargin"` or `"dexAbstraction"`; the docs still list `userDexAbstraction`, which returned HTTP 422 on 2026-12-13 |
| `approvedBuilders` | `user` | `[builderAddress]` |
| `referral` | `user` | referrer, referral and builder reward state |
| `delegations`, `delegatorSummary`, `delegatorHistory`, `delegatorRewards` | `user` | staking positions, totals, history and rewards |
| `borrowLendUserState` | `user` | `{tokenToState:[[token,{borrow:{basis,value},supply:{basis,value}}]], health, healthFactor}` |
| `borrowLendReserveState` / `allBorrowLendReserveStates` | `token` / none | `{borrowYearlyRate, supplyYearlyRate, balance, utilization, oraclePx, ltv, totalSupplied, totalBorrowed}` |
| `allPerpMetas` | | one `meta` per perp dex (shape varies; see `PROVENANCE.md` 2026-11-22) |
| `perpDexStatus` / `perpDexLimits` | `dex` (`""` is the first dex; limits need a HIP-3 name) | `{totalNetDeposit}` / `{totalOiCap, oiSzCapPerPerp, maxTransferNtl, coinToOiCap}` |
| `userStarState` | `user` | `{dexToState: {dex: {isReduceOnly, isBackstopLiquidatorDepositAllowed} \| null}}`, the user's approval on each HIP-3\* venue; `null` if the user may not trade them |
| `perpAnnotation` / `perpConciseAnnotations` / `perpCategories` | `coin` / none / none | `{category, description, displayName?, keywords?}` or `null` / `[[coin,{category,keywords?}]]` / `[[coin, category]]` |
| `outcomeMeta` | | `{outcomes:[{outcome, name, description, sideSpecs, quoteToken, venue?, deployerFeeScale?}], questions:[{question, name, description, fallbackOutcome, namedOutcomes, settledNamedOutcomes}], deployers, feeScale}` |
| `outcomeTemplates` / `settledOutcome` / `outcomeDeployerLimits` | none / `outcome` / `venue` | templates with `{keyword}` placeholders / `{spec, settleFraction, details}` / `{nDailyOutcomesRemaining, nActiveOutcomesRemaining}` (500 for an unknown venue) |
| `tokenDetails` | `tokenId` | supply, prices, genesis and deploy details |
| `perpDeployAuctionStatus`, `spotPairDeployAuctionStatus`, `spotDeployState` | `user` for the last | deploy gas auctions and a deployer's state |
| `gossipPriorityAuctionStatus` | | `[[currentWinnerIps], [auction per slot {startTimeSeconds, durationSeconds, startGas, currentGas, endGas}]]` |
| `exchangeStatus`, `extraAgents`, `maxMarketOrderNtls`, `twapHistory`, `userTwapSliceFillsByTime`, `webData2`, `vaultSummaries`, `leadingVaults`, `userToMultiSigSigners`, `validatorSummaries` | | not on the info pages; each answered an unsigned mainnet read on 2026-12-13. Verify the shape live before relying on one |

Pagination for time-ranged reads: 500 items per response for ledger/funding style queries; use the last `time` as the next `startTime`.

## /exchange actions

L1 actions are signed by the API wallet (an "agent") or the account; user-signed actions carry `hyperliquidChain` and `signatureChainId` and need the account's main wallet, which the desk never has. Desk column: **ticket** = Execution Trader send on an approved ticket; **procedure** = the user performs it (`hyperliquid-advanced`, guided procedures); **role** = needs a deployer, validator or multi-sig role. No action below is covered by a standing mandate except `order` (perps and spot, without a priority fee or builder fee), `cancel`, `cancelByCloid`, `modify`, `batchModify` and cross-margin `updateLeverage`, within [its rules](../../docs/STANDING_MANDATE.md).

| action | params | scheme | desk |
| --- | --- | --- | --- |
| `order` | `orders:[{a,b,p,s,r,t,c?}], grouping: na\|normalTpsl\|positionTpsl\|{p}, builder?: {b, f, s?}` | L1 | ticket |
| `cancel` / `cancelByCloid` | `cancels:[{a,o}]` / `cancels:[{asset, cloid}]`, each with `f?: true` (fast). `f` is rejected on a stop or take-profit; leave it out rather than sending false | L1 | ticket |
| `modify` / `batchModify` | `oid (or cloid), order, a?` / `modifies:[{oid, order}], a?`; without `a` (always_place, omitted when false) the new order must be non-trigger and rest (`Alo`, or a non-executable `Gtc` overridden to `Alo`) | L1 | ticket, resting limits only |
| `scheduleCancel` | `time? (ms >= now+5s)` | L1 | ticket, on request |
| `updateLeverage` | `asset, isCross, leverage` | L1 | ticket |
| `updateIsolatedMargin` / `topUpIsolatedOnlyMargin` | `asset, isBuy, ntli (USD x 1e6, negative removes)` / `asset, leverage (string)` | L1 | ticket |
| `twapOrder` / `twapCancel` | `twap:{a,b,s,r,m,t}` / `a, t (twapId)`; 5 min to 7 days, min 100 USD | L1 | ticket |
| `trailingStop` | `asset, isBuy, sz, reduceOnly, retracement: {pct: "1.5%"} \| {px}, activationPx: string\|null`; returns `{oid}` | L1 | ticket |
| `userOutcome` | one of `splitOutcome:{outcome, amount}`, `mergeOutcome:{outcome, amount\|null}`, `mergeQuestion:{question, amount\|null}`, `negateOutcome:{question, outcome, amount}` | L1 | ticket |
| `noop` | | L1 | recovery ticket |
| `reserveRequestWeight` | `weight, destination?` | L1 | ticket for self; procedure with `destination` |
| `agentSendAsset`, `cDeposit2`, `agentSetAbstraction`, `agentEnableDexAbstraction` (deprecated), `vaultTransfer`, `hip3LiquidatorTransfer`, `claimRewards`, `gossipPriorityBid` | see the exchange docs | L1 | procedure |
| `subAccountTransfer`, `subAccountSpotTransfer`, `createSubAccount`, `subAccountModify`, `createVault`, `vaultModify`, `vaultDistribute`, `borrowLend`, `setReferrer`, `registerReferrer`, `setDisplayName` | SDK-defined; not on the exchange page | L1 | procedure |
| `usdSend`, `spotSend`, `sendAsset`, `sendToEvmWithData`, `withdraw3`, `usdClassTransfer` | `destination`, `amount`, `token`... | user | procedure |
| `cDeposit`, `cWithdraw`, `tokenDelegate`, `userSetAbstraction`, `userDexAbstraction` (deprecated), `userPortfolioMargin` | | user | procedure |
| `approveAgent`, `approveBuilderFee`, `convertToMultiSigUser` | `agentAddress, agentName?` / `maxFeeRate, builder` | user | procedure |
| `perpDeploy`, `spotDeploy`, `outcomeDeploy`, `activateOutcomeDeployer`, `validatorL1Stream`, `authorizeAqav2Role`, `CSignerAction`, `CValidatorAction` | | L1 | role |
| `multiSig` | the inner action and its signatures | user-signed envelope (`SendMultiSig`); inner signatures follow the inner action | role |
| `evmUserModify` | `usingBigBlocks` | L1 | procedure |
| `finalizeEvmContract` | `token, input` | L1 | role |
| `StakingLinkDisableTradingUser` | `tradingUser`; irreversible, and it locks that user's funds for a year | user | procedure |

Order fields: `a` asset index, `b` isBuy, `p` price string, `s` size string, `r` reduceOnly, `t` `{"limit":{"tif":"Alo"|"Ioc"|"Gtc"}}` or `{"trigger":{"isMarket":bool,"triggerPx":"...","tpsl":"tp"|"sl"}}`, `c` cloid (`0x` + 32 hex). `grouping: {"p": N}` is an order priority fee of `N / 1e8` of notional, paid in burned HYPE (IOC-only or non-reduce-only-ALO-only batches, no outcome assets). `builder.f` is in tenths of a basis point, capped by the user's `approveBuilderFee`. Order statuses: `{"resting":{"oid"}}`, `{"filled":{"totalSz","avgPx","oid"}}`, `"waitingForTrigger"`, `"waitingForFill"`, `{"error":"..."}`. Cancel statuses: `"success"` or `{"error":"..."}`.

Order status vocabulary (`orderStatus`, `historicalOrders`, WS `orderUpdates`): `open, filled, canceled, triggered, rejected, marginCanceled, vaultWithdrawalCanceled, openInterestCapCanceled, selfTradeCanceled, reduceOnlyCanceled, siblingFilledCanceled, delistedCanceled, liquidatedCanceled, scheduledCancel, tickRejected, minTradeNtlRejected, perpMarginRejected, reduceOnlyRejected, badAloPxRejected, iocCancelRejected, badTriggerPxRejected, marketOrderNoLiquidityRejected, positionIncreaseAtOpenInterestCapRejected, positionFlipAtOpenInterestCapRejected, tooAggressiveAtOpenInterestCapRejected, openInterestIncreaseRejected, insufficientSpotBalanceRejected, oracleRejected, perpMaxPositionRejected`.

## Signing (what the SDKs do for you)

- **L1 actions:** msgpack the action, append nonce, vault flag/address and optional expiresAfter, keccak it, sign an EIP-712 `Agent {source, connectionId}` under domain `Exchange` (chainId 1337) where `source` is `a` for mainnet and `b` for testnet.
- **User-signed actions:** EIP-712 typed data under domain `HyperliquidSignTransaction` with the action's `hyperliquidChain` (`Mainnet`/`Testnet`) and `signatureChainId`; the action's `nonce`/`time` must equal the outer nonce.
- Nonce: unix ms; per signer; must exceed the 100th-highest used and lie within (now - 2 days, now + 1 day).
- A bad signature surfaces as `User or API Wallet 0x<recovered> does not exist.`, not as "bad signature".
- Addresses lowercase; numbers as strings without trailing zeros; `-0` becomes `0`.

## Asset ids and coin names

- Perp: index in `meta.universe` (default dex). Read it live; never hardcode.
- Spot: `10000 + index` in `spotMeta.universe`; coin name `PURR/USDC` or `@<index>`; size decimals from the base token.
- HIP-3 perps: `100000 + 10000 x dex index + index`; name `dex:COIN`.
- HIP-4 outcomes: `100000000 + encoding`, where `encoding = 10 x outcome + side` (side 0 or 1); wire coin `#<encoding>`, balance token `+<encoding>`. The docs publish no outcome tick or lot table; on 2026-12-13 every observed outcome price was in (0, 1) with at most 5 decimals and 5 significant figures, and every size was whole.
- Ids differ between mainnet and testnet.

## Tick and lot

- Price: at most 5 significant figures **and** at most `6 - szDecimals` decimals (perps) or `8 - szDecimals` (spot). Integer prices are always valid.
- Size: rounded to `szDecimals`. Round down on the desk.
- Minimum order value: 10 USD (perps) / 10 quote tokens (spot). Max market order value is $30,000,000 when max leverage is at least 25, $5,000,000 for [20, 25), $2,000,000 for [10, 20), otherwise $500,000; limit orders are 10x that.
- Open orders per account: 1000 + 1 per 5M USDC volume, cap 5000; at 1000 open orders new reduce-only and trigger orders are rejected.

## Rate limits

- Per IP: 1200 weight per minute across REST. `/exchange` weight `1 + floor(n/40)`. `/info` weight 2 for `l2Book, allMids, clearinghouseState, orderStatus, spotClearinghouseState, exchangeStatus`; 60 for `userRole`; 20 for the rest; +1 per 20 items for list queries; `candleSnapshot` +1 per 60 candles.
- Per address (actions): 10,000 buffer + 1 per 1 USDC cumulative volume; when exhausted, 1 action per 10 s; cancels get `min(limit + 100000, 2 x limit)`. Stale `expiresAfter` rejections cost 5x. A batch of n orders or cancels counts once against the IP limit and n times against the address limit. Unified and portfolio-margin accounts are also capped at 50k user actions per day.
- WebSocket per IP: 10 connections, 30 new per minute, 1000 subscriptions, 10 distinct users, 2000 messages per minute, 100 in-flight posts.

## WebSocket

`{"method":"subscribe","subscription":{...}}`; heartbeat `{"method":"ping"}` / `{"channel":"pong"}`; the server closes a connection it has not sent a message to in 60 s. Types: `notification, webData3, twapStates, clearinghouseState, openOrders, candle, l2Book, trades, orderUpdates, userEvents (channel "user"), userFills, userFundings, userNonFundingLedgerUpdates, activeAssetCtx, activeAssetData, userTwapSliceFills, userTwapHistory, bbo, spotState, allDexsClearinghouseState, outcomeMetaUpdates, fastAssetCtxs, l2 (diff book), pac, sac`, plus deprecated `allMids` (use `fastAssetCtxs`) and `allDexsAssetCtxs` (use `pac`). `fastAssetCtxs`, `pac`, `sac` and `l2` diffs under `c` are base64 raw-DEFLATE JSON (`hyperliquid-websocket`). Post `/info` or signed actions over the socket with `{"method":"post","id":n,"request":{"type":"info"|"action","payload":{...}}}`.

## Error strings

`Price must be divisible by tick size.` | `Order must have minimum value of $10.` | `Insufficient margin to place order.` | `Reduce only order would increase position.` | `Post only order would have immediately matched, bbo was ...` | `Order could not immediately match against any resting orders.` | `Invalid TP/SL price.` | `No liquidity available for market order.` | `Order price too far from oracle` | `Order would cause position to exceed margin tier limit at current leverage` | `Order was never placed, already canceled, or filled.` | `User or API Wallet 0x... does not exist.` | `Must deposit before performing actions. User: 0x...` | `Invalid TWAP duration: ...` | `TWAP was never placed, already canceled, or filled.` | `Order must have minimum value of 10 {quote_token}.` (spot) | `Order would increase open interest while open interest is capped`

## Trading facts the desk quotes

- Funding: hourly, peer to peer, computed from an 8h formula paid 1/8 each hour, capped at 0.5% per hour independent of the asset, paid on **oracle** price; API rates are hourly.
- Mark price is the median of (oracle + 150s EMA of mid minus oracle), the median of best bid, best ask and last trade, and the median of Binance, OKX, Bybit, Gate IO and MEXC perp mids (weights 3, 2, 2, 1, 1). When only two of those inputs exist, the 30s EMA of the Hyperliquid median is included too. It drives margining, liquidation, unrealized PnL and TP/SL triggers.
- Maintenance margin = half the initial margin at the tier's max leverage; partial liquidations first for large positions; cross liquidation price ignores the leverage setting.
- Fees: base taker 0.045% / maker 0.015% perps, 0.07% / 0.04% spot, tiered by 14-day volume, staking and referral discounts; outcome trades pay only on closing or settling, not on opening; account base rates via `userFees`; apply referral, aligned-quote, stable-pair and HIP-3 deployer/growth modifiers for the market. Actual fill fees remain the reconciliation source.
- Testnet: same API; faucet at `app.hyperliquid-testnet.xyz/drip` (needs an address that has deposited on mainnet); much tighter margin tiers; asset ids differ.

## Official pages worth fetching

`for-developers/api/info-endpoint`, `.../info-endpoint/perpetuals`, `.../info-endpoint/spot`, `.../exchange-endpoint`, `.../signing`, `.../nonces-and-api-wallets`, `.../rate-limits-and-user-limits`, `.../tick-and-lot-size`, `.../asset-ids`, `.../error-responses`, `.../websocket/subscriptions`, `.../websocket/post-requests`; `trading/order-types`, `trading/take-profit-and-stop-loss-orders-tp-sl`, `trading/margining`, `trading/margin-tiers`, `trading/liquidations`, `trading/funding`, `trading/fees`, `trading/contract-specifications`, `trading/robust-price-indices`, `trading/sub-accounts`, `trading/builder-codes`, `trading/account-abstraction-modes`, `trading/portfolio-margin`; `hyperliquid-improvement-proposals-hips/hip-4-outcome-markets`, `.../api/priority-fees`, `support/faq/trailing-stops`, `support/faq/manual-borrows`; `onboarding/testnet-faucet`. All under `https://hyperliquid.gitbook.io/hyperliquid-docs/`.
