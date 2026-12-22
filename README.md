# HyperGrok

**Read a Hyperliquid market, account or trade before you act on it.**

Five read-only skills for Hyperliquid perpetuals. Claude checks the live price, funding and order book, reads an account from its public address, works out what a stop would really cost, and tests an idea with the costs left in.

## What you can ask

> Brief me on ETH on Hyperliquid: price, funding, open interest, and how much would trade within 10 bps.

> Is anything at risk in [account address]? Show how far each position is from liquidation and whether it has a stop.

> I'm looking at an ETH long at 3,000 with a stop at 2,900. The account is $10,200 and I'd risk 0.5%. What size fits once slippage and fees are counted?

## Skills

| Skill | Use it to |
| --- | --- |
| `hyperliquid-market-data` | Read price, funding, open interest, spread and depth for any perp, including stocks and commodities |
| `hyperliquid-account` | Check positions, distance to liquidation and missing stops from a public address |
| `hyperliquid-stop-cost` | See what a stop would really cost, and the size that fits a risk budget |
| `hyperliquid-strategy-test` | Turn an idea into fixed rules and test it with costs and unseen data |
| `hyperliquid-trade-review` | Rebuild a finished trade from its fills: slippage, fees, funding and result |

## Where requests go

Claude asks Hyperliquid's public data address (`api.hyperliquid.xyz`) about markets and about the account addresses you give it. When a session can only open web pages, it uses CoinGecko's public data (`api.coingecko.com`) for prices instead. Neither needs an account. Nothing goes to Galleon Labs. An account address is public, but it can point to you, so share only one you are happy to use here. See [privacy](PRIVACY.md).

## Limits

The skills need a Claude session that can reach the web. They only read and explain. They hold no keys, connect to no wallet, and never place, change or cancel an order. This edition leaves out the order tools in the GitHub project. Prices move by the second, so every figure carries its time. Perpetuals can be liquidated. Nothing here is financial advice.

## Credit, licence and support

Made by Andrew Wilkinson and Galleon Labs, who have no connection with Hyperliquid, xAI or CoinGecko. [MIT licensed](LICENSE): keep the licence notice when you reuse the text. The [project is on GitHub](https://github.com/galleonlabs/hypergrok-trading-desk). Report a mistake in [GitHub issues](https://github.com/galleonlabs/hypergrok-trading-desk/issues) or email gm@galleonlabs.io.
