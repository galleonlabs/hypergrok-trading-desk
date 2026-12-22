---
name: hyperliquid-strategy-test
description: "Use when someone has their own trading idea for Hyperliquid perps, or a claim they saw elsewhere, and wants it written as fixed rules or tested on past candles and funding. Keeps costs in, holds back unseen data and counts every attempt. Suggests no strategies."
license: MIT
compatibility: "Writing rules works anywhere. A test needs a session that can read public web data and run calculations. No account, key or wallet."
metadata:
  version: "2.0.1"
  author: "Andrew Wilkinson and Galleon Labs"
---

# Test a trading idea honestly

This helps someone find out whether their own idea holds up on past data. The idea is theirs. Never suggest a strategy, and never place an order.

**No calculation, no result.** If the session can't run code over real data, write the rules and the test plan, and say the test hasn't been run. Never estimate a win rate or a return.

## 1. Fix the rules first

Each of these needs one clear answer before a test. If the entry and exit are vague, ask. If both are clear, choose plain values for the rest, test once, and list every choice you made in the answer.

| Rule | Example |
| --- | --- |
| Markets | ETH, BTC and SOL perps on Hyperliquid |
| Data | 4-hour candles and hourly funding |
| Entry | When funding averaged over 8 hours is above 0.005% an hour, sell at the next 4-hour open |
| Exit | Funding at or below zero, or 72 hours, or the stop |
| Stop | A set price or formula, known at entry |
| Size | 0.5% of equity at risk to the stop |
| Overlap | One position per market, no adding |
| What would make you drop it | No gain after costs over the test period |

If a rule needs "it depends", it isn't a rule yet.

A claim from a post, a chart or a video is a starting point, not a result. Its published win rate counts for nothing here. If the source leaves a rule out, say what is missing and let the user decide it. Don't fill the gap with a likely guess.

## 2. Get the data

Send each body as a POST to `https://api.hyperliquid.xyz/info`, with no credentials.

- **Candles:** `{"type":"candleSnapshot","req":{"coin":"ETH","interval":"4h","startTime":1797897600000,"endTime":1797984000000}}`. Only the latest 5,000 exist for each interval, so `1h` reaches back about 208 days and `4h` a little over 2 years.
- **Funding:** `{"type":"fundingHistory","coin":"ETH","startTime":1797897600000}`. Up to 500 hours an answer: continue from the last time returned and drop the repeat.

Times are milliseconds since 1 January 1970, UTC. Count what arrived against what should have. If data is missing, give the gap and stop, or agree a shorter period with the user before looking at any result. Never fill a gap with invented candles or zero funding. Leave out the last candle if it hasn't closed.

## 3. Run it fairly

- **No looking ahead.** A signal uses only finished candles. The trade happens at the next open.
- **Costs in.** Charge the taker fee on both sides (0.045% is the base rate), funding for every hour held, and slippage on both sides. Use 5 bps a side, and 10 bps when a stop fills, unless the user gives better figures. Say which you used.
- **Stop inside a candle.** If a candle touches both the stop and the target, count the stop.
- **Hold back the latest 20%.** Don't look at it until the rules are final. Report it separately.
- **Looking spends it.** If the rules change after that, the held-back data is no longer unseen. Say so, and that only new data can test the idea now.
- **Count every attempt.** Each setting, market and timeframe tried is one. Give the total beside the result, because enough attempts will always find something that looked good by luck.

## 4. Try to break it

Report each of these:

- Do the same rules in the opposite direction also make money? Then it is measuring the market's drift.
- Do random entry dates do as well?
- Does it survive without its two best trades?
- Does it survive double the fees and slippage?
- Does it rest on one market or one month?

## 5. Answer

Lead with a verdict:

- **Not enough evidence:** fewer than 30 trades before the held-back part.
- **Fails:** no gain after costs, or it breaks in the checks above.
- **Unproven:** a gain that could be luck. Draw the trades again at random in runs of about 10, a few thousand times, and take the average result that 5% fall below. If that is zero or less, the idea is unproven, however good the average looks.
- **Holds up so far:** it passed all of this, and still only describes the past.

Then give, for each part of the data: the dates, number of trades, share that won, average win and loss in R, average result per trade in R, largest fall from a peak, costs as a share of gross profit, and the number of attempts. R is the amount risked on a trade. Don't give a yearly return.

An idea that fails is a useful answer. Say so plainly, without softening it.

## Related skills

`hyperliquid-stop-cost` prices the stop. `hyperliquid-market-data` has the full request list. Each also works alone.
