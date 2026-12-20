# Hyperliquid trading desk for the Grok Build terminal

HyperGrok turns the Grok Build terminal (`grok`) into a Hyperliquid trading desk: seven roles and seventeen agent skills for research, risk, execution and review. It is open source (MIT), starts read-only on public market data, and sends an order only for a ticket you approve by id with an API wallet you provide, which cannot withdraw. For the full seven-Bot desk with a shared Trading Floor, use [Grok Bot](../README.md#start).

## Install

Install the reviewed release:

```bash
grok plugin install galleonlabs/hypergrok-trading-desk@v1.11.1 --trust
```

Or register this repository's Grok marketplace, which pins the same release, and install by name:

```bash
grok plugin marketplace add galleonlabs/hypergrok-trading-desk
grok plugin install hypergrok --trust
```

On 2026-12-19, both routes installed the release that was current then with `grok` 1.0.98, which listed seventeen skills and seven agents. They have not been run on Grok Build 2.x.

Load `desk-operating-model` before asking the roles to act.

## What loads

+ **Seventeen skills**: the bootstrap, Hyperliquid setup, market data, account state, orders, positions, WebSocket feeds, advanced actions and a compact API reference, plus the desk skills for the operating model, the trade lifecycle, risk limits and sizing, execution, monitoring, post-trade review, incidents and the strategy lab.
+ **Seven roles** from `agents/`: Desk Lead, Market Analyst, Research Analyst, Strategist, Risk Manager, Execution Trader and Trade Reviewer. Only the Execution Trader writes to the exchange.

The desk rules in `rules/` are not a Grok Build plugin component, and the Claude Code exchange-write hook does not load. The desk's approval by ticket id still applies.

## First run, no keys

Ask for a market brief, for example "Brief me on ETH". The reads use Hyperliquid's public `/info` endpoint, with no wallet or account. The same read works from a terminal:

```bash
git clone --depth 1 --branch v1.11.1 https://github.com/galleonlabs/hypergrok-trading-desk.git
cd hypergrok-trading-desk
python3 scripts/opening_bell.py --coin ETH
```

## When you want to trade

Add a testnet API wallet first and practise with play money; add a mainnet one when you decide to trade real money. The desk only ever asks for an API wallet key from your own secret store, never a seed phrase or main-wallet key; see [`hyperliquid-setup`](../skills/hyperliquid-setup/SKILL.md). Every trade goes idea, evidence, Risk Manager sign-off, your approval by ticket id, one send, reconciliation, review. A [standing mandate](STANDING_MANDATE.md) is not honoured in Grok Build: HyperGrok ships no check here that reads one, so every send keeps approval by ticket id.

Perpetual futures can liquidate an account. HyperGrok is documentation and instructions, not financial advice.

## More

+ [README](../README.md) and [how the desk works](ARCHITECTURE.md)
+ Other tools: [Claude Code](hyperliquid-claude-code.md) · [Grok Build app](hyperliquid-cursor.md) · [Codex](hyperliquid-codex.md) · [Gemini CLI](hyperliquid-gemini-cli.md) · Grok Bot: [README Start](../README.md#start)
+ [FAQ](FAQ.md)
