---
name: desk-incident-response
description: What the desk does when something goes wrong on Hyperliquid - unknown send results, unexpected fills or positions, unprotected positions, stuck or orphaned orders, API outages, rate limiting, and suspected API wallet compromise. Contain first, reconcile from the exchange record, act only through approved tickets, then review. Use the moment anything does not match the ticket.
license: MIT
metadata:
  version: "1.2.4"
  author: Galleon Labs
  category: desk
---

# Incident response

An incident is any moment when the exchange record and the desk's expectation disagree, or when the desk cannot see the exchange at all. The reflex is: stop adding, look, contain with approval, then review. Never widen the harm by improvising.

## Declare

Any Bot can declare an incident. Post on the floor:

```
INCIDENT INC-20260817-01 | 11:40 UTC | HG-20260817-02 | send timeout, result unknown | owner: Execution Trader
```

The Desk Lead confirms an owner (usually the Execution Trader for order/position incidents, the Risk Manager for exposure incidents, the Desk Lead for access incidents). New proposals pause until the incident is contained.

## Playbooks

### A. Unknown send result (timeout, 5xx, unreadable reply, exception after send)

1. Do not resend.
2. `orderStatus` by cloid; `openOrders`; `userFills` since the send; `clearinghouseState`.
3. Found: continue reconciliation as normal; journal that the response was lost.
4. Not found: that is not proof. Wait until the signed `expiresAfter` deadline has passed, then reconcile again. Expiry prevents later acceptance; it does not cancel an order accepted before the deadline or remove its fills.
5. Without expiry, follow `desk-execution-protocol`: a `noop` needs an exact recovery ticket, Risk PASS, approval by id and native-gate coverage, and must use the original exact signed nonce, the same API wallet signer and network. Only the Execution Trader sends it, once. Confirm noop acceptance and reconcile the original; a newer nonce cannot invalidate it, and a nonce-reuse rejection does not prove what happened. Missing original nonce or an unconfirmed noop leaves the send reserved and new risk paused; escalate to the Desk Lead and user.
6. A replacement waits until later acceptance is impossible and existing exposure is reconciled, then needs a fresh ticket, Risk PASS and approval by id. If the exchange later shows the original order after a second one was sent: the desk has double exposure. Go to playbook C.

### B. Rejected order or partial fill

- Rejection string in the response (`error`): quote it, map it via `hyperliquid-api-reference` (price precision, minimum notional, insufficient margin, reduce-only would increase position, invalid tif...). Fix is a new ticket, not a tweak-and-resend.
- Partial fill on an IOC: the unfilled remainder is gone and the position is smaller than the ticket. Any `normalTpsl` children were **never placed** (children appear only when the parent fills fully, or is partially filled and then margin-cancelled), so the filled part is unprotected: report the actual size and get a stop for that size placed at priority (playbook D).
- For a partial fill on a resting order, the attached stop is inactive while the entry rests. Check for a separate active stop covering the filled size. If the fill is unprotected, follow playbook D. That added stop is temporary: once the entry has filled in full and its attached stop is confirmed active, or the filled part has closed, cancel the added one, or together they sell more than the ticket bought. Have that cancel approved with the added stop, or raise its ticket then. Manually cancelling the remainder cancels the attached orders too.

### C. Position does not match expectation (too big, wrong side, unexpected market)

1. Read `clearinghouseState` and `userFills` for the last hour; establish the exact state.
2. Risk Manager computes exposure and liquidation distance now.
3. If exposure breaches limits: an **emergency reduce ticket** (reduce-only IOC at a slippage bound for the excess size) is written by the Risk Manager, approved by the user by id, sent by the Execution Trader. Priority handling, same protocol.
4. Journal what happened and why the mismatch occurred once known.

### D. Unprotected position (no resting stop)

1. Risk Manager flags it; the Desk Lead treats it as priority.
2. Protective stop ticket (trigger, reduce-only, correct side, sized to the part of the live position that no active stop covers) through Risk PASS and user approval. This is also the path after any partial fill of an entry that carried `normalTpsl` children.
3. If the user has pre-authorised protective stops in `desk.md`, or a valid standing mandate covers this account and network, the Execution Trader places it under that authority and journals it. It uses the stop price on the ticket that opened that part, or on a stop the user placed on it. A part with neither, such as one the user opened by hand, needs a price from the user, and when a stop is resting but lies beyond `liquidationPx`, the closer stop is a new price: both need approval by id. Under a mandate this is an alert to the user, not a suspension of the mandate. This is the one standing approval the desk actively recommends the user grant at setup, on every network, because it can only ever reduce risk.
4. With or without that authority, alert the user at once with the exposure and the distance to liquidation, and start the deadline they set in `desk.md` (15 minutes by default). The app may still ask them before a pre-approved send, and an unprotected position does not become safe while it waits. Only a closed position, or stops confirmed resting that add up to the full position, ahead of `liquidationPx`, end the deadline. When it passes, tell the user plainly that the fastest fix is theirs: close or protect the position in the Hyperliquid app. Do not keep pinging a channel nobody is reading.

### E. Orphaned or stuck orders

- Orphaned (position flat, stop still resting): cancel ticket, or the standing approval for orphan clean-up if written in `desk.md`. Confirm from `openOrders`.
- Stuck (order the exchange shows that the desk cannot cancel): read `orderStatus`; check whether it is a trigger child of a grouped order; try `cancelByCloid` if `cancel` by oid fails; if still stuck, report with the exact response and stop.

### F. Exchange unreachable, rate limited, or degraded

- `/info` failing or slow: mark the desk **blind**; no new tickets; watches log the outage; check `https://api.hyperliquid.xyz/info` with a tiny `allMids` call every minute; report when back.
- HTTP 429: back off (respect the response), reduce polling, prefer WebSocket for continuous data. This is the per-IP limit, so wait for the minute to roll over; `userRateLimit` reports a different budget, for actions.
- Blind with open positions: the user is told plainly that stops resting **on the exchange** still work while the desk cannot see; that is why stops are mandatory.
- Connectivity returning is only the start of recovery. Follow `hyperliquid-websocket`'s gap/restart procedure: restore account and detailed order snapshots, recover overlapping fills, reconcile reservations and protection, then let Risk recheck capacity before new risk resumes. A successful public price read or a restarted process cannot lift the account pause. Protection and exits still use verified live state and the normal approval gates.

### G. Suspected API wallet compromise or misuse

Signs: orders or fills the desk did not send, leverage changes nobody approved, unfamiliar `cloid`s.

1. The user revokes the API wallet immediately in the Hyperliquid app (the API page, `/API`) - the desk cannot do this for them and must not delay them.
2. Confirm the revocation by reads on the same network, never by a test send: `userRole` for the API wallet address no longer returns `agent`, and `extraAgents` no longer lists it. If it still shows `agent`, treat the key as live and have the user remove it again. What `userRole` returns after a revocation is not documented, so also have the user confirm on the API page that the wallet is gone. Check `extraAgents` for wallets the user does not recognise and `openOrders` for orders still resting.
3. Read the full `historicalOrders` and `userFills` since the last known-good time; Risk Manager assesses exposure; emergency reduce or protection tickets as needed after the user creates a fresh API wallet and re-provisions it through the secure secret store.
4. Rotate: new key through the secure secret card only; nothing pasted in chat; journal the rotation time.
5. Incident review with a timeline.

Remember the shared computer: every Bot could read the key's environment; that is why only an API wallet key (it cannot withdraw or send funds to another wallet, and the desk uses it only for ticket actions) is ever provisioned, and why testnet comes first.

### H. Daily loss stop hit

Not an incident, but handled like one: Risk Manager posts it, `desk.md` gets `status: no-new-risk`, protective and exit tickets continue, new risk waits for the user's written reset, and every resting or TWAP entry gets a cancel ticket at once (`desk-risk-limits` section 4). Under a mandate the cancels of resting entries go out before the suspension is journaled (section 5 there); a TWAP cancel still needs approval by id. A standing mandate's own daily loss stop suspends the mandate for the rest of the UTC day instead: the Trade Reviewer journals `mandate suspended  mandate <written>  reason daily-loss-stop`, the user is alerted, and new sends need approval by id until 00:00 UTC.

### I. Under a standing mandate

A rejected order, stale or unreadable data, or a position without a resting stop does not suspend a [standing mandate](../../docs/STANDING_MANDATE.md). Alert the user and handle the affected ticket with the playbooks above: a rejection voids its ticket, stale data REJECTs it for `missing input`, and a missing stop gets protection at priority. An unknown send result is never resent, whatever the mandate allows. Only the mandate's daily loss stop, its expiry, deleting the block or `standing mandate: revoked` end or suspend it.

## Containment rules

- Contain with the smallest reversible action. Reduce, don't flip. Cancel one, not all, unless the user has asked for a dead-man's switch and its condition has occurred.
- Every containment action is still a ticket with approval by id (or a pre-written standing approval in `desk.md`, or a valid standing mandate when the action is inside it).
- Never withdraw, transfer or bridge as an incident response.
- Never resend to "make sure".

## Close the incident

The Trade Reviewer writes the incident review (`desk-post-trade-review`), the Desk Lead lifts the proposal pause and records the corrective action and its owner in `desk.md`.
