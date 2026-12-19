# Fork review

Public forks are read for changes worth bringing upstream. The last sweep was on 19 December 2026. It covered 170 forks and 207 branches; three forks could not be reached. Seventeen branch heads had commits that `main` lacks.

Forks are read, never run. No account was read and no order was placed. Reading a fork's source does not show that it is ready to trade.

Earlier sweeps, with every reviewed head, are in [an earlier version of this page](https://github.com/galleonlabs/hypergrok-trading-desk/blob/57d4d7b2f6ccd194a451dc2d70620ffe690cce44/docs/FORK_REVIEW.md).

## What came from forks

The desk instructions and the write gate are original text and code built on these ideas. The release script began as a fork's pull request.

| From | What it improved | Where it lives |
| --- | --- | --- |
| [thysmans](https://github.com/thysmans/hypergrok-iterated/commit/a54c5e40c4610fcaf2185caf235d79c01be11104) | Plain conclusions, quiet successful checks that keep their evidence, and the original idea carried onto adjustment tickets | `desk-operating-model`, `desk-monitoring`, `desk-trade-lifecycle` |
| [thysmans](https://github.com/thysmans/hypergrok-iterated/commit/3372e289) | A confirmation at the tool layer before an exchange write | [`exchange_write_gate.py`](../hooks/exchange_write_gate.py) |
| jawndiego: [admission design](https://github.com/jawndiego/hypergrok-trading-desk/blob/067b4d0ecdc37aa6f24fae1b21f2adf4189ab66c/docs/trading_harness_spec.md#L1066-L1074), [reservation tests](https://github.com/jawndiego/hypergrok-trading-desk/blob/067b4d0ecdc37aa6f24fae1b21f2adf4189ab66c/tests/test_execution_store.py#L3017-L3028) | Pending, resting and unknown risk counts toward the cap, survives partial fills and restarts, and is refreshed at send time | `desk-risk-limits`, `desk-execution-protocol`, Execution Trader |
| jawndiego: [WebSocket recovery](https://github.com/jawndiego/hypergrok-trading-desk/blob/067b4d0ecdc37aa6f24fae1b21f2adf4189ab66c/src/trading_harness/qualification_websocket.py) | After a reconnect, the desk rereads the account and overlapping fills before it trusts the feed | `hyperliquid-websocket`, `desk-incident-response`, `desk-execution-protocol` |
| jawndiego: [account validation](https://github.com/jawndiego/hypergrok-trading-desk/blob/067b4d0ecdc37aa6f24fae1b21f2adf4189ab66c/src/trading_harness/hyperliquid_account.py), [wallet binding](https://github.com/jawndiego/hypergrok-trading-desk/blob/067b4d0ecdc37aa6f24fae1b21f2adf4189ab66c/src/trading_harness/testnet_entry_role_attestation.py) | Explicit account mode, wallet-to-account mapping, and approved order terms that cannot change before the send | `hyperliquid-account`, `desk-risk-limits`, `desk-execution-protocol`, Execution Trader |
| shadowslayerai (fork since removed) | No fallback to chat-only approval when the runtime's own approval control cannot be verified | `SETUP.md`, `SECURITY.md`, `desk-operating-model`, `hypergrok-bootstrap`, `hyperliquid-setup` |
| espada1201, taichenjie ([#47](https://github.com/galleonlabs/hypergrok-trading-desk/pull/47), [#49](https://github.com/galleonlabs/hypergrok-trading-desk/pull/49)) | Release pins and template hashes updated by one script that stays inside the repository | [`release_bump.py`](../scripts/release_bump.py) |
| [77TheMob77](https://github.com/77TheMob77/hypergrok-trading-desk/commit/36c7f3c5b8a9) | That script writes every file or none | [`release_bump.py`](../scripts/release_bump.py) |
| [PappaBaloo](https://github.com/PappaBaloo/TradingDesk/commit/588f2f5fc31e) | A check for frontmatter that strict YAML loaders would skip | `scripts/check.sh` |
| [igor-olikh](https://github.com/igor-olikh/hypergrok-trading-desk/commit/c820c3bd) | Ignore rules for environment files and local desk state | `.gitignore` |

## What stayed out

These are separate products or wider scopes, not faults in the forks.

- **Other venues.** Interactive Brokers ([igor-olikh](https://github.com/igor-olikh/hypergrok-trading-desk)), Coinbase (shadowslayerai), Bybit ([hmw8hn7pvt-beep](https://github.com/hmw8hn7pvt-beep/hypergrok-trading-desk)), Binance ([erenuludemir](https://github.com/erenuludemir/hypergrok-trading-desk)) and a multi-asset simulator ([Ahmnonymous](https://github.com/Ahmnonymous/hypergrok-trading-desk/tree/feature/halal-demo-multi-asset)). This repository covers Hyperliquid only.
- **Code that signs or sends.** [jawndiego](https://github.com/jawndiego/hypergrok-trading-desk) builds a signing runtime, [traderswift-io](https://github.com/traderswift-io/signals-desk) a delegated signer that works without approval per order, and [ktnolesman78-inContact](https://github.com/ktnolesman78-inContact/hypergrok-trading-desk) a capped send wrapper. HyperGrok ships instructions and read-only tools; none of its scripts signs or sends.
- **Strategies and signals.** Playbooks with trade signals or fixed settings (thysmans) and bundled strategy engines ([k9nevienna](https://github.com/k9nevienna/GROKBOT)). Users bring their own ideas.
- **Automatic allows.** The thysmans hook approved commands that looked protective. The gate here only asks, or stays silent under a [standing mandate](STANDING_MANDATE.md) the user wrote.
- **Paper-only desks.** [skip4570gov](https://github.com/skip4570gov/hypergrok-trading-desk/tree/paper-only) and [Asunaa-ctrl](https://github.com/Asunaa-ctrl/hypergrok-trading-desk/tree/cursor/local-paper-sim-2ee7) remove or simulate live trading. The desk here rehearses on testnet instead.
- **One operator's data feed.** [peepo-squid](https://github.com/galleonlabs/hypergrok-trading-desk/pull/56) proposed a weekend gap board run by its author, who said so. Naming it in a skill would make one unaudited service part of the desk's evidence.

To bring a change upstream, open a pull request. [CONTRIBUTING.md](../CONTRIBUTING.md) has the ground rules and the checks.
