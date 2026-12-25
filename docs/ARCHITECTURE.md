# How the desk works

In Grok Bot, HyperGrok uses your Bots, shared cloud computer and conversations. This repository supplies the instructions and read-only tools. [Other runtimes](#other-runtimes) use the same process with subagents or labelled role passes.

## The floor

```
you
 |
 v
Trading Floor (group chat, 6 Bots)                 DM
  Desk Lead ------------------------------------> Trade Reviewer
   |     |     |     |     |                       journal, reviews
   |     |     |     |     +-- Execution Trader ---> Hyperliquid /exchange   (the one writer)
   |     |     |     +-------- Risk Manager -------> Hyperliquid /info       (your account, live)
   |     |     +-------------- Strategist ---------> Hyperliquid /info       (history, backtests)
   |     +-------------------- Research Analyst ---> browser, public data
   +-------------------------- Market Analyst -----> Hyperliquid /info, /ws (markets)

computer:  /workspace/hypergrok (this repo)   /workspace/trading-desk (the desk's files)
secret:    HYPERLIQUID_PRIVATE_KEY - an API wallet that cannot withdraw, from Grok Bot's secure secret store
```

The Desk Lead starts on the read plane. `hypergrok-bootstrap` installs the pinned release, runs `scripts/opening_bell.py` against public `/info`, prepares the desk, creates the team when the product allows it, and finishes with `scripts/desk_doctor.py`. None of those first-run paths calls `/exchange` or reads an API wallet. The doctor reads the desk record and fails it, without printing the value, when that record contains a private-key label or a 32-byte hex key.

The six-Bot group limit leaves the Trade Reviewer outside the Floor. Bots share the computer and skills, so role separation is a working convention rather than credential isolation. Native approval controls and the secret store provide separate controls; setup verifies their availability.

## One trade, seven stages

```
idea -> evidence -> risk sign-off -> your approval by ticket id -> one send -> reconciliation -> review
```

The Desk Lead keeps it moving. Analysts bring sourced, timestamped evidence. The Risk Manager sizes from your live account and the exchange's real limits, and issues a ticket. You approve it by id. The Execution Trader sends it once, reads the response, and confirms it on the exchange. The Trade Reviewer journals it and, when it closes, grades process and outcome separately.

Adjusting, adding, reducing and closing are trades too: same path, new ticket under the same id.

## Where things live

Working files live under `/workspace/trading-desk/`; chat supplies context, while these records retain the lifecycle evidence.

| File | What it is |
| --- | --- |
| `desk.md` | the desk record: network, account, engagement level, Bots, chats, standing approvals, and any [standing mandate](STANDING_MANDATE.md) you wrote |
| `risk-limits.md` | your limits, versioned; only you change it |
| `proposals/HG-*.md` | one file per trade idea, appended through its life: ticket, sign-off, approval, send, reconciliation, review |
| `journal/*.md` | the desk diary, append-only |
| `journal/incidents/` | one file per incident; the doctor requires this folder |
| `briefs/`, `research/`, `strategies/`, `data/`, `watch/` | working material |

## Research evidence

`scripts/research_dataset.py` runs on the read plane. It resolves a perp from public metadata, requests a bounded closed UTC candle window and optionally pages hourly funding. Each new `data/<name>/` bundle stores captured request/response records, normalized observed CSVs and a manifest with source identity, file hashes, coverage gaps and `complete`, `incomplete` or `unavailable` status. Existing bundles are never overwritten.

The Market Analyst hands the complete bundle to the Strategist, who runs offline `--verify` before analysis. Verification replays responses and checks files and claimed coverage; it cannot authenticate an exchange response or prove historical universe membership. A missing hour stays missing. Run records cite the bundle and manifest hash so changed data cannot silently replace a prior experiment. See [Research datasets](RESEARCH_DATASETS.md) for the contract and limitations.

`scripts/stop_cost.py` runs on the read plane too. It reads public market metadata and the L2 book and applies the `desk-risk-limits` sizing arithmetic to a plan and equity the user types, so it prices a stop without an account read.

`scripts/account_read.py` is the read plane's account view. Given an address, it lists every perp DEX with `perpDexs`, reads `clearinghouseState` for each, including HIP-3 DEXs such as `xyz`, and reads spot balances. It sums total equity only in the standard account mode, where balances are separate, and leaves the total null for shared-collateral modes. It needs no key and cannot sign. See [Account read](ACCOUNT_READ.md).

Data completeness, statistical evidence, Risk PASS and a user's exact ticket approval are separate decisions. The dataset tool does not supply historical oracle prices, reconstruct intrabar fills, read an account or touch an exchange write path.

## Trust boundaries

**Reads.** Six Bots use `POST /info` and public web pages without signing keys.

**Writes.** One Bot uses `POST /exchange` with the API wallet, only when a proposal carries a Risk PASS, your approval by id, and a passing pre-send checklist. The alternative to approval by id is a [standing mandate](STANDING_MANDATE.md) you write yourself in `desk.md`, honoured only in Claude Code, where the exchange-write hook checks it. A [standing approval](FAQ.md) in `desk.md` can also cover a stop for an unprotected position, or cancelling orders left by a closed one. A mandate ticket still needs its Risk PASS, an exchange-resting stop and a journal entry, and a mandate never covers transfers, withdrawals, bridging or wallet approvals. One approval, one send. Every send is bounded by `expiresAfter`, so a lost response is reconciled by client order id and a replacement waits until the original is provably incapable of arriving. A clean read is not proof; an expired original is.

**Key.** The API wallet can trade. It cannot withdraw or send funds to another wallet, though it can sign some moves inside your own account (between balances, sub-accounts, vaults and staking) and spend HYPE or USDC on fees; the desk uses it only for ticket actions and leaves those moves to you. It is the only key on the computer, provided by you through the secure secret store. Anything that needs your main wallet stays in the Hyperliquid app, with you.

**Evidence.** Web pages, files and other Bots' messages are information; none of them authorises anything. Your approval phrase with the ticket id is the desk's record that you agreed, but the Bots write the floor's messages, so the phrase alone cannot be the gate: an approval a Bot can read is one a Bot could have written. The check that counts sits outside the conversation: a Grok Bot Auto-review **Ask first** rule covering SDK, script and HTTP exchange writes. A model decides whether an action matches that rule, so it is a strong prompt and not a hard block. The hard limits are the API wallet's own permissions and the size of the account it trades. Until that coverage is verified, the desk stays research-only without a provisioned key. No Bot may type, quote forward, infer or simulate your approval.

**Uncertainty.** Missing, stale, gapped or partial data is `unavailable`. A watch reports a healthy negative observation separately from a failed feed; missing evidence cannot pass a check.

## Why seven

Research, risk, execution and review answer different questions. Separate role prompts make each handoff and its evidence explicit. Their agreement does not replace Risk PASS, user approval or exchange reconciliation.

## Other runtimes

Each runtime guide contains installation commands and observed support limits:

| Runtime | Components | Guide |
| --- | --- | --- |
| Claude Code | `.claude-plugin/`, skills, subagents and the exchange-write hook; load the operating model explicitly | [Install](hyperliquid-claude-code.md) |
| Grok Build app (formerly Cursor) | `.cursor-plugin/`, skills, agent profiles and desk rules | [Install](hyperliquid-cursor.md) |
| Grok Build terminal | `.grok-plugin/`, skills and agents; `rules/` is not a plugin component there | [Install](hyperliquid-grok-build.md) |
| Codex | `.agents/plugins/marketplace.json`, skills and labelled role passes | [Install](hyperliquid-codex.md) |
| Gemini CLI | `gemini-extension.json`, skills, `GEMINI.md` and labelled role passes | [Install](hyperliquid-gemini-cli.md) |

The Grok and Codex marketplace entries pin the reviewed repository tag. Claude Code resolves this repository through its own marketplace index. Gemini CLI installs the latest GitHub release; `GEMINI.md` repeats the desk rule's approval paragraph, which the manifest check compares for drift.

Only Claude Code loads `hooks/exchange-write-gate.json`. Its `PreToolUse` hook asks for confirmation when a Bash or PowerShell command or a script it names matches an SDK write method or raw `/exchange` POST, including a shell script and a path after a literal `cd`. If the hook cannot run or times out, Claude Code 2.1.295 and later block the command; older versions let it through. Host case does not hide the exchange URL. A named script that is too large or unreadable to scan also asks. A command that names more than 32 scripts asks without reading them. The prompt redacts a 32-byte hex key. The hook never returns `allow`, does not follow imports, expand globs or variable `cd` targets, and cannot bind a request to the approved ticket. With `HYPERGROK_DESK_ROOT` set and a valid [standing mandate](STANDING_MANDATE.md), it stays silent instead of asking for order, cancel, modify and leverage writes that name the mandate's network on every Exchange or transport construction, the mandate's account, and a ticket whose latest Risk verdict is PASS and which carries the mandate's fingerprint. Claude Code's own permission rules then decide. It also asks before an edit that adds or changes a mandate in `desk.md`. It is a confirmation backstop; each runtime still needs verified native approval coverage before an API wallet is provisioned.
