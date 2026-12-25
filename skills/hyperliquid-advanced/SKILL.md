---
name: hyperliquid-advanced
description: Check which Hyperliquid actions the desk supports, including TWAP, trailing stops, scale and spot orders, HIP-3 markets, HIP-4 outcomes, priority fees, builder codes, the dead-man’s switch, nonces and raw L1 actions. Only the Execution Trader can write, on an approved ticket. The user handles main-wallet transfers, withdrawals, vault and staking moves and approvals.
license: MIT
metadata:
  version: "1.2.2"
  author: Galleon Labs
  category: hyperliquid
  network-default: testnet
---

# Hyperliquid advanced actions

Uses the header from `hyperliquid-orders` (`info`, `exchange`, `ACCOUNT`, `set_deadline`, `round_px`, `round_sz`, `bounded_px`, `new_cloid`). The desk supports every official action in one of two ways:

- **Ticket action.** Anything the API wallet signs that trades or manages a position: Risk PASS, approval by ticket id, one bounded send by the Execution Trader, reconciliation (`desk-execution-protocol`). A standing mandate covers none of the actions on this page unless [the mandate rules](../../docs/STANDING_MANDATE.md) name it.
- **Guided procedure.** Anything that moves funds out of the trading balances or needs the main wallet. The desk prepares the exact action and the user performs it (last section). This holds even where the API wallet could technically sign it.

## Raw L1 actions from Python

Python SDK 0.24.1 has no method for `twapOrder`, `twapCancel`, `trailingStop`, `userOutcome`, `topUpIsolatedOnlyMargin`, `reserveRequestWeight` or orders on outcome assets. Sign those with the SDK's own L1 signer; never hand-roll the hash. The hash depends on key order, so write keys in the order the [exchange docs](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/exchange-endpoint) list them.

```python
from hyperliquid.utils.signing import float_to_wire, get_timestamp_ms, sign_l1_action

def send_l1(action):
    """One signed L1 action the SDK has no method for."""
    set_deadline()                  # the header's client prints the nonce and deadline before it goes
    nonce = get_timestamp_ms()
    sig = sign_l1_action(exchange.wallet, action, exchange.vault_address, nonce,
                         exchange.expires_after, exchange.base_url == constants.MAINNET_API_URL)
    return exchange._post_action(action, sig, nonce)
```

TypeScript signs the same way with `signL1Action` from `@nktkas/hyperliquid/signing` and posts with `transport.request("exchange", {...})` (trailing stop below). A wrong field order or type is rejected as `User or API Wallet 0x... does not exist.`, which is a failed send, not a silent one; rehearse each raw action on testnet first.

## Dead-man's switch (`scheduleCancel`)

Cancels **all** of the account's open orders at a future time unless pushed out or cleared. The user asks for it explicitly; the report states the time.

```python
set_deadline(); res = exchange.schedule_cancel(get_timestamp_ms() + 10 * 60 * 1000)   # 10 minutes out; must be >= 5 s ahead
# to clear it later, as its own action: set_deadline(); res = exchange.schedule_cancel(None)
```

TypeScript: `await exchange.scheduleCancel({ time: Date.now() + 600_000 })`; omit `time` to clear. At most 10 triggers per day (reset 00:00 UTC). **It cancels protective stops too and is not position-aware.** It is for a desk with resting orders and no position, or for a user who accepted that outcome for this account. If it fires with a position open, that position is unprotected: declare it and run playbook D in `desk-incident-response`.

## TWAP

Splits a size into slices at least 30 seconds apart over `m` minutes (5 minutes to 7 days); minimum 100 USD total; each slice capped at 3% slippage; `t: true` randomises slice size by up to 20%. A slice that falls behind is caught up later, up to 3 times the normal slice. The exchange page does not document the app's TWAP trigger and max/min price, but the TypeScript SDK sends them as `details: {t, s}` and `twapHistory` returns them. Rehearse on testnet before using them. The TypeScript SDK caps `m` at 1440; longer runs use the raw action.

```ts
const twap = await exchange.twapOrder({ twap: { a, b: true, s: "10", r: false, m: 30, t: true } });
const twapId = (twap.response.data.status as { running: { twapId: number } }).running.twapId;
// to stop it later, as its own action: await exchange.twapCancel({ a, t: twapId });
```

Python: `send_l1({"type": "twapOrder", "twap": {"a": a, "b": True, "s": "10", "r": False, "m": 30, "t": True}})`, then `{"type": "twapCancel", "a": a, "t": twap_id}`. Response `{"status":{"running":{"twapId":N}}}` or `{"status":{"error":"..."}}`. Monitor with `twapStates`, `userTwapSliceFills` and `userTwapHistory` (`hyperliquid-websocket`); slice fills carry a zero hash. The ticket states size, minutes, randomisation, reduce-only and the worst case of 3% per slice.

## Trailing stop (`trailingStop`)

A market order that fires when the **mark** price retraces from its best level since activation by a fixed distance (`{"px": "25"}`) or a percentage (`{"pct": "1.5%"}`). A sell trailing stop tracks the highest mark and triggers at `high - distance` or `high x (1 - pct)`; a buy tracks the lowest mark. `activationPx` (optional) delays tracking until the mark reaches it. Perps only. Neither SDK has a method.

```python
coin = "ETH"
action = {"type": "trailingStop", "asset": info.name_to_asset(coin), "isBuy": False,
          "sz": float_to_wire(round_sz(coin, 0.51)), "reduceOnly": True,
          "retracement": {"pct": "1.5%"}, "activationPx": None}
res = send_l1(action)           # {"status":"ok","response":{"type":"trailingStop","data":{"oid":N}}}
```

```ts
import { signL1Action } from "@nktkas/hyperliquid/signing";
const action = { type: "trailingStop", asset: a, isBuy: false, sz: "0.51", reduceOnly: true,
                 retracement: { pct: "1.5%" }, activationPx: null };
const expiresAfter = defaultExpiresAfter(), nonce = nonceManager();   // from the hyperliquid-orders header; record both
const signature = await signL1Action({ wallet, action, nonce, isTestnet, expiresAfter });
const res = await transport.request("exchange", { action, signature, nonce, expiresAfter });
```

Desk rules: the action has **no cloid and no worst-price bound**, so a lost response is found by oid, asset, side and size in `frontendOpenOrders` and `historicalOrders`, and sizing assumes a stressed market fill. It is fixed-size, with no position-tied form. It is an extra exit, never the ticket's protective stop: the fixed reduce-only stop stays resting. To remove it, cancel by its oid and confirm it has left `frontendOpenOrders`. The docs show no cancel example and no sample of its open-order fields, so rehearse placement, the read-back and the cancel on testnet first.

## Scale orders

The app's scale order is several limit orders across a price range. On the API it is one `order` action with one leg per price, each with its own cloid, using `round_px`/`round_sz` per leg and `grouping: "na"`. One ticket lists every leg; Risk sizes the total as if all legs fill. Each leg counts once against the address rate limit, and each leg must clear the 10 USD minimum.

## HIP-4 outcome markets

Outcomes are fully collateralised contracts that settle between 0 and 1 quote token per share: no leverage, no liquidation, no funding. Each outcome has two sides (usually Yes and No, from `sideSpecs` in `outcomeMeta`). At settlement side 0 pays `settleFraction` and side 1 pays `1 - settleFraction`. The two books are merged: buying side 0 at `p` is the same as selling side 1 at `1 - p`. A *question* groups outcomes of which exactly one settles to Yes. Reads, ids and live precision are in `hyperliquid-market-data`.

- **Trade a side** with a normal `order` on asset `100000000 + 10 x outcome + side` (wire coin `#<encoding>`; balances show as `+<encoding>`). The worst loss of a buy is price x size plus fees; fees are charged on closing and settling, not on opening.
- **Split** `X` quote tokens into `X` of each side; **merge** `X` of each side back into `X` quote; **merge question** turns `X` Yes of every outcome in a question into `X` quote; **negate** turns `X` No of one outcome into `X` Yes of every other outcome in the question. `amount: null` merges the maximum.

```ts
const outcome = 70048, side = 0, question = 847;            // ids from outcomeMeta, read live
const asset = 100_000_000 + 10 * outcome + side;
// every send below is its own ticket: run ONE
const cOutcome = newCloid(); console.log("cloid", cOutcome);
await exchange.order({ orders: [{ a: asset, b: true, p: "0.34", s: "10", r: false, t: { limit: { tif: "Ioc" } }, c: cOutcome }], grouping: "na" });
await exchange.userOutcome({ splitOutcome: { outcome, amount: "10" } });
await exchange.userOutcome({ mergeOutcome: { outcome, amount: null } });
await exchange.userOutcome({ negateOutcome: { question, outcome, amount: "5" } });
await exchange.userOutcome({ mergeQuestion: { question, amount: null } });
```

Python: build outcome orders with `order_request_to_order_wire(request, 100_000_000 + encoding)` and `order_wires_to_order_action([wire])` from `hyperliquid.utils.signing`, then `send_l1`; split and merge are `send_l1({"type": "userOutcome", "splitOutcome": {"outcome": 70048, "amount": "10"}})` and the other three keys. The Python `Info` name map has no outcome coins. Order priority fees do not apply to outcome assets. A ticket names the outcome, side, its `description` and expiry, the settlement rule and the worst-case loss. Never infer the settlement source from the name alone.

## Order priority fees and builder codes

- **Priority:** `grouping: {"p": N}` on an order buys latency priority at `N / 1e8` of filled (IOC) or resting (ALO) notional. It is paid from undelegated staking HYPE and burned, needs a minimum delegatable balance of 10 HYPE, and prioritises the mempool only for accounts in Standard abstraction. It only applies when every order is IOC, or every order is a non-reduce-only ALO, and none is on an outcome. The ticket states the rate and its cost in USD. Python passes it as `bulk_orders(..., grouping={"p": N})`; TypeScript as `grouping: { p: N }`.
- **Builder fee:** `builder: {"b": address, "f": tenths_of_bp}` on an order pays that builder up to the cap the user approved with the main wallet (`approveBuilderFee`, a guided procedure; at most 0.1% on perps and 1% on spot; 10 approvals at a time). Read the cap with `maxBuilderFee` and the list with `approvedBuilders` before a builder ticket.

## Spot orders

Same `order` action; asset id is `10000 + index` in `spotMeta.universe`; size decimals are the **base token's** `szDecimals`; prices get `8 - szDecimals` decimals (still 5 significant figures); minimum 10 quote tokens. The Python SDK resolves `"PURR/USDC"` and unambiguous app names such as `"HYPE/USDC"`.

```python
from decimal import Decimal, ROUND_DOWN, ROUND_UP, ROUND_HALF_UP
from hyperliquid.utils.signing import float_to_wire
pair_name = "PURR/USDC"
spot = info.spot_meta()
pair = next(p for p in spot["universe"] if p["name"] == info.name_to_coin[pair_name])   # most pairs are listed as "@107", not by name
base_dec = next(t for t in spot["tokens"] if t["index"] == pair["tokens"][0])["szDecimals"]

def round_px_spot(px, rounding=ROUND_HALF_UP):
    value = Decimal(str(px))
    if not value.is_finite() or value <= 0:
        raise ValueError("spot price must be finite and positive")
    exponent = min(0, max(value.adjusted() - 4, -max(8 - base_dec, 0)))
    result = value.quantize(Decimal(1).scaleb(exponent), rounding=rounding)
    if result <= 0:
        raise ValueError("spot price rounds to zero")
    return result

def round_sz_spot(sz):
    value = Decimal(str(sz))
    if not value.is_finite() or value <= 0:
        raise ValueError("spot size must be finite and positive")
    result = value.quantize(Decimal(1).scaleb(-base_dec), rounding=ROUND_DOWN)
    if result <= 0:
        raise ValueError("spot size rounds to zero")
    return result

def bounded_px_spot(reference, slippage, is_buy):
    reference, slippage = Decimal(str(reference)), Decimal(str(slippage))
    if not reference.is_finite() or reference <= 0 or not slippage.is_finite() or not 0 <= slippage < 1:
        raise ValueError("reference must be positive and slippage a fraction in [0, 1)")
    bound = reference * (1 + slippage if is_buy else 1 - slippage)
    return round_px_spot(bound, rounding=ROUND_DOWN if is_buy else ROUND_UP)

sz, px = round_sz_spot("120"), bounded_px_spot("0.1234", 0, True)   # True: a buy
assert sz * px >= 10, "below the 10 quote-token minimum"
sdk_sz, sdk_px = float(sz), float(px)
assert Decimal(float_to_wire(sdk_sz)) == sz and Decimal(float_to_wire(sdk_px)) == px, "SDK changed the approved size or price"
cloid = new_cloid(); print("cloid", cloid.to_raw())
set_deadline(); res = exchange.order(pair_name, True, sdk_sz, sdk_px, {"limit": {"tif": "Gtc"}}, cloid=cloid)
```

The helpers keep Decimal values until the SDK boundary and reject nonfinite or zero results. For a bounded spot IOC use `bounded_px_spot`: buys round down within the ceiling, sells round up within the floor. Never widen a bound to get a fill. Spot has no leverage and no liquidation; read balances with `spotClearinghouseState`. Under `unifiedAccount` or `portfolioMargin` balances behave differently; the desk stays in the default mode unless the user changes it.

## expiresAfter and nonces

- Every signed action carries a `nonce` (unix ms), tracked per **signer**: two processes on one API wallet collide, so the desk runs one Execution Trader process at a time.
- `expiresAfter` (ms) voids an action that arrives later. Python `exchange.set_expires_after(...)` stores one fixed time, not a rolling minute, so a second action a minute later is refused; `set_deadline()` in the `hyperliquid-orders` header sets it afresh, and `send_l1` calls it for you. TypeScript takes `{ expiresAfter }` per call, or the header's `defaultExpiresAfter`, which runs for every send. User-signed actions do not support it, and the exchange docs do not list it for `userOutcome`, so rehearse that one on testnet. A stale rejection costs 5x rate-limit weight, so allow about a minute.
- Hyperliquid keeps the highest 100 nonces per signer and accepts out-of-order nonces within that window; a newer nonce does not invalidate lower ones.
- `noop` marks its own nonce used. To invalidate an unknown in-flight action, a recovery ticket binds it to the **original exact signed nonce**, the same signer and network; Risk PASS, approval by id and the native gate still apply, and only the Execution Trader sends it, once. Confirm the noop was accepted, then reconcile the original order and the account. A nonce-reuse rejection proves neither. If the original nonce is unavailable or the noop result is unconfirmed, keep the reservation, pause new risk and escalate (`desk-execution-protocol`).

## Sub-accounts, vaults and HIP-3 dexs

- **Trading for** a sub-account or a vault the user leads is a ticket action: set `vaultAddress` (Python `Exchange(..., vault_address="0x...")`; TypeScript `defaultVaultAddress` or per call). The user records that account in `desk.md` first; reads use that address as `user`. One API wallet signing for several accounts shares one nonce set, so use one wallet per account in parallel work.
- **HIP-3 dexs** (`perpDexs`): coins are `dex:COIN`, asset ids `100000 + 10000 x dex index + index`, margin is often isolated-only, reads take `dex`. Off by default; when the user opts in, everything above applies with the prefixed name and that dex's `meta`. The Python header knows only the main dex: add `perp_dexs=["", "xyz"]` to both `Info(...)` and `Exchange(...)`, build `SZ_DECIMALS` from `info.meta("xyz")`, and pass the dex to every `all_mids`, `user_state`, `open_orders` and `frontend_open_orders` read, or its positions and stops are missing from the answer. TypeScript: `SymbolConverter.create({ transport, dexs: ["xyz"] })`.

## Rate limits and `reserveRequestWeight`

Address limits: a 10,000 buffer plus 1 action per 1 USDC of cumulative volume, then 1 per 10 seconds; cancels get `min(limit + 100000, 2 x limit)`. A batch of n counts n times. Check `userRateLimit`. Buying more is a ticket action: `send_l1({"type": "reserveRequestWeight", "weight": W})` (TypeScript `exchange.reserveRequestWeight({ weight })`) costs `W x 0.0005` USDC from the perp balance, stated on the ticket. The optional `destination` pays for another account; that is a guided procedure.

## Guided procedures (the user performs them)

The desk never requests, holds or uses a main-wallet or withdraw-capable key, and never signs these with the API wallet even where it technically could. It writes a procedure block in the proposal file and the user acts in the Hyperliquid app or with their own wallet:

```
PROCEDURE HG-20261213-02 | mainnet | account 0xabc...def
action: usdClassTransfer  amount: 250 USDC  direction: perp -> spot
where: app > Portfolio > Transfer (signed by your main wallet)
check after: spotClearinghouseState and clearinghouseState for this account; userNonFundingLedgerUpdates entry
the desk will not: sign this, ask for your key or seed, or retry it
```

| Group | Actions | Signed by |
| --- | --- | --- |
| Withdraw and send | `withdraw3` (to Arbitrum, $1 fee), `usdSend`, `spotSend`, `sendAsset`, `sendToEvmWithData` | main wallet |
| Move between own balances | `usdClassTransfer`; `agentSendAsset` (to the same address only: perp dexs, spot, from a sub-account) | main wallet; agent-capable |
| Sub-accounts | `createSubAccount`, `subAccountTransfer`, `subAccountSpotTransfer`, `subAccountModify` | agent-capable |
| Vaults and HIP-3 backstops | `vaultTransfer` (any vault), `hip3LiquidatorTransfer` (multiples of 1,000 quote; principal only withdrawable); leader actions `createVault`, `vaultModify`, `vaultDistribute` | agent-capable |
| Staking | `cDeposit`, `cWithdraw` (7-day queue), `tokenDelegate` (1-day lockup); `cDeposit2` | main wallet; agent-capable |
| Account mode | `userSetAbstraction`, `userPortfolioMargin`, deprecated `userDexAbstraction`; `agentSetAbstraction`, deprecated `agentEnableDexAbstraction` | main wallet; agent-capable |
| Borrow and lend | `borrowLend` (supply, withdraw, borrow, repay); not on the exchange-endpoint page, shape from the TypeScript SDK | agent-capable, unverified |
| Keys and fees | `approveAgent` (`hyperliquid-setup` section 4), `approveBuilderFee`, `convertToMultiSigUser`; `multiSig` | main wallet; multi-sig signers |
| Spending and profile | `gossipPriorityBid` (HYPE from spot, burned); `reserveRequestWeight` with `destination`; `claimRewards` (referral and builder rewards); `setReferrer`, `registerReferrer`, `setDisplayName` | agent-capable |
| Roles the desk account does not hold | deployers (`perpDeploy`, `spotDeploy`, `outcomeDeploy`, `activateOutcomeDeployer`), validators (`validatorL1Stream`, `CSignerAction`, `CValidatorAction`), `authorizeAqav2Role` | role key |

"Agent-capable" means the action is L1-signed per the exchange docs, so an API wallet could sign it; the desk's rule is the guard, and the Claude Code gate asks before every one. Reads that confirm each procedure are in `hyperliquid-account`.

## Pitfalls

- A dead-man's switch that fires also removes stops. Re-arm protection.
- TWAP and trailing-stop errors come back inside `status` or as a top-level `err`, not as `resting`.
- A trailing stop has no cloid: record its oid from the response, and reconcile a lost response by asset, side and size.
- Outcome prices are probabilities in quote units; a buy at 0.34 risks 0.34 per share, not the notional of the underlying.
- Spot size decimals come from the base token, not the pair; ids differ per network.
- Reusing an agent address after revocation can replay old signed actions; generate fresh keys.
