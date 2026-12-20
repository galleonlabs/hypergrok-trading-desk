# Hyperliquid trading desk for the Grok Build app (formerly Cursor)

Cursor became the [Grok Build desktop app](https://grok.com/news/cursor-is-now-grok-build) on 30 November 2026. HyperGrok turns it into a Hyperliquid trading desk: seven roles and seventeen agent skills for research, risk, execution and review. It is open source (MIT), starts read-only on public market data, and sends an order only for a ticket you approve by id with an API wallet you provide, which cannot withdraw.

## Install

Clone the reviewed release into the app's local plugin folder:

```bash
git clone --depth 1 --branch v1.11.0 https://github.com/galleonlabs/hypergrok-trading-desk.git ~/.cursor/plugins/local/hypergrok
```

Restart the app or run **Developer: Reload Window**, then check the skills, roles and rule under **Customize**. On an Enterprise plan, an admin must allow local plugins. These steps follow the [plugin documentation](https://docs.grok.com/build/agents-window/plugins) and have not been tested in the app. The plugin is also listed on [cursor.directory](https://cursor.directory/plugins/hypergrok).

Load `desk-operating-model` before asking the roles to act.

## What loads

+ **Seventeen skills**: the bootstrap, Hyperliquid setup, market data, account state, orders, positions, WebSocket feeds, advanced actions and a compact API reference, plus the desk skills for the operating model, the trade lifecycle, risk limits and sizing, execution, monitoring, post-trade review, incidents and the strategy lab.
+ **Seven roles** from `agents/`: Desk Lead, Market Analyst, Research Analyst, Strategist, Risk Manager, Execution Trader and Trade Reviewer. Only the Execution Trader writes to the exchange.
+ **The desk rule** from `rules/hypergrok-team.mdc`: analysis is not approval, and a send needs your exact approval phrase with the ticket id.

The Claude Code exchange-write hook does not load in the app.

## First run, no keys

From `~/.cursor/plugins/local/hypergrok`, in the app's terminal:

```bash
python3 scripts/opening_bell.py --coin ETH
```

It reads Hyperliquid's public `/info` endpoint only: price, funding, open interest, spread and depth, with no wallet or account. Ask the agent for a market brief next, for example "Brief me on ETH".

## When you want to trade

Add a testnet API wallet first and practise with play money; add a mainnet one when you decide to trade real money. The desk only ever asks for an API wallet key from your own secret store, never a seed phrase or main-wallet key; see [`hyperliquid-setup`](../skills/hyperliquid-setup/SKILL.md). Every trade goes idea, evidence, Risk Manager sign-off, your approval by ticket id, one send, reconciliation, review. A [standing mandate](STANDING_MANDATE.md) is not honoured in the app: HyperGrok ships no check here that reads one, so every send keeps approval by ticket id.

Perpetual futures can liquidate an account. HyperGrok is documentation and instructions, not financial advice.

## More

+ [README](../README.md) and [how the desk works](ARCHITECTURE.md)
+ Other tools: [Claude Code](hyperliquid-claude-code.md) · [Codex](hyperliquid-codex.md) · [Gemini CLI](hyperliquid-gemini-cli.md) · [Grok Build terminal](hyperliquid-grok-build.md) · Grok Bot: [README Start](../README.md#start)
+ [FAQ](FAQ.md)
