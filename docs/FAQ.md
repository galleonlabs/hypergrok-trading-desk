# FAQ

**What do I actually get?**
The release contains seven role profiles, seventeen skills and read-only Python tools. In Grok Bot, setup builds seven Bots, a six-Bot Trading Floor and a desk record. Other runtimes load the roles as subagents or labelled passes. Ask for a market brief, a sized ticket, a backtest or a review; each role reports its evidence.

**What do I need to start?**
For a terminal demo, run the [keyless Opening Bell](../README.md#try-it-now-no-keys) with Python 3. For Grok Bot, paste the [release-pinned setup prompt](../README.md#start) into your Bot. There is no current shared template. Some shares of releases 1.4 to 1.7 still open in Grok Bot; do not add them, because they install superseded instructions. See [Grok Bot template](GROK_BOT_TEMPLATE.md).

**What does the desk doctor inspect?**
The release version, the SETUP tag pin, the presence of every published skill and role, each skill's bytes against the release manifest, the desk folders and record when `--desk-root` is set, and a public Hyperliquid `allMids` response. When it reads that record, a private-key label or a 32-byte hex key fails the check, and the doctor does not print the value. An account address, a commit or a bare hash still passes. It does not read environment variables, the secret store or account state, and it never calls the exchange write endpoint.

**How does the desk trade?**
Through a Hyperliquid API (agent) wallet you create in the Hyperliquid app and hand over through Grok Bot's secure secret card. It can place, modify and cancel orders. It cannot withdraw, bridge or send funds to another wallet. It can sign some moves inside your own account, such as perp-to-spot, sub-account, vault and staking transfers, but the desk never uses it for them: those stay with you in the app, alongside withdrawals and bridging.

**How do I approve a trade?**
The Risk Manager posts a ticket with an id like `HG-20260816-01`. You type `approve HG-20260816-01`. The phrase records your approval of that exact ticket. A separate Grok Bot Auto-review **Ask first** rule must cover the exchange write path, because Bots can also write chat messages. A model applies that rule, so treat it as a strong prompt and not a hard block. Setup verifies that control before provisioning an API wallet. No Bot may type, quote forward or infer your approval.

**Where do the ideas come from?**
From you. The Strategist turns your idea into rules and tests it on Hyperliquid history with fees, funding and an out-of-sample split; the desk then paper-trades it on testnet if you like. The Market and Research Analysts give you the picture; you decide.

**Can I verify the history behind a backtest?**
Yes. The [research dataset tool](RESEARCH_DATASETS.md) saves requests, decoded responses, CSVs and a manifest with file hashes and coverage gaps. `--verify` replays that bundle offline. A missing candle or funding hour prevents complete coverage; absent funding is never assumed to be zero. Integrity and coverage do not prove source authenticity, strategy edge or exact USD funding costs without historical oracle prices.

**Why do the Bots use a "computer"?**
That is Grok Bot's cloud VM, shared by your Bots. Public reads use `/info`; the Execution Trader uses an SDK there to sign approved orders with the API wallet. The browser reads pages; it does not execute trades.

**Why six on the floor and one off it?**
Grok Bot group chats hold six Bots. The Trade Reviewer receives execution reports by DM and reviews them from the journal and exchange records.

**Can I rename the Bots or add my own?**
Yes. Names and avatars are yours. To add a role, copy the shape of a file in `agents/`. Keep one writer: only one Bot has the exchange write skills.

**Can it run while I sleep?**
Routines can brief you, watch prices and funding, check the book and alert you. By default, sending waits for your approval by id. In Claude Code you can opt in to a [standing mandate](STANDING_MANDATE.md). This is a block you write in `desk.md` with your own markets and limits, and under it the desk may place orders without asking. Grok Bot and the other runtimes keep per-ticket approval.

**Which network does market data come from?**
The default public research source is mainnet, even when execution uses testnet. The Python tools accept `--testnet` for an explicit testnet read. Every report names its source network; testnet data never substitutes for mainnet execution checks.

**What if a send times out?**
The Execution Trader treats the result as unknown and does not resend. It checks by client order id; a missing order is insufficient because the original request may still arrive. It waits until the send's `expiresAfter` deadline has passed, checks again and reports whether execution is confirmed or remains unconfirmed. Any replacement requires fresh approval. Without an expiry, it cannot prove the original is incapable of arriving.

**How do I set Grok Bot's own approvals?**
Settings, General, Auto-review: add an **Ask first** rule for financial actions and for commands that call the Hyperliquid exchange endpoint. **Ask first** wins over **Allow automatically**.

**Does it work outside Grok Bot?**
Yes. Use the guide for [Claude Code](hyperliquid-claude-code.md), the [Grok Build app, formerly Cursor](hyperliquid-cursor.md), the [Grok Build terminal](hyperliquid-grok-build.md), [Codex](hyperliquid-codex.md) or [Gemini CLI](hyperliquid-gemini-cli.md). The [runtime table](../README.md#other-runtimes) shows which roles, rules and hooks each loads. The ticket process and verified native approval requirement apply in all runtimes. Skills alone do not enforce exchange permissions.

**<a id="token"></a>Does HyperGrok have a token?**
HyperGrok has no token and will not launch one. Coins using the name were launched by third parties and are not part of this project.

**<a id="what-it-is-not"></a>Is there a `hypergrok` command, or a version that trades for me?**
There is no `hypergrok` command. HyperGrok is instructions, role profiles and read-only Python scripts. You load them into Grok Bot or another agent tool and run the scripts with `python3`, such as `python3 scripts/opening_bell.py`. It installs no `hypergrok` binary, so commands like `hypergrok --global` do not exist. By default a send needs a ticket with a Risk PASS and your approval by that ticket's id, or a standing approval you wrote yourself in `desk.md`, which can cover only a stop for an unprotected position or cancelling orders left behind by a closed one. If you want the desk to trade without asking each time, you can opt in, in Claude Code only, by writing a [standing mandate](STANDING_MANDATE.md) yourself. It names the network, account, markets and your own risk, leverage and daily loss limits. Every order under it still needs a Risk PASS, an exchange-resting stop and a journal entry, and you can revoke it with one line. HyperGrok ships no signing code or key storage, contains no strategies or signals, and makes no profit or return claim. Automated trading can lose the whole amount you allocate, and you are responsible for orders placed under your mandate. Videos or posts that show other commands or promise returns do not come from this project; check them against this repository.

**Where can I get help or report a bug?**
Check the runtime guide and run `python3 scripts/desk_doctor.py --offline --json`. [Open an issue](https://github.com/galleonlabs/hypergrok-trading-desk/issues/new/choose) with your release, runtime, failing command and sanitized output. Follow the [security policy](../SECURITY.md) for sensitive reports.

**Is this financial advice?**
It is documentation and instructions. Perpetual futures can liquidate an account.
