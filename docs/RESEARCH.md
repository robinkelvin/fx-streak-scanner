# How the reversal rating was chosen

Version 2 flagged any pair with three or more weekly candles in one direction and
rated it 0 to 100. Neither the flag nor the score had been tested. This is the test.

**Method.** 28 major and cross pairs, weekly candles from Yahoo with the repairs described at the
end, roughly 2001 to December 2026. For every closed week: bet against the move at the next weekly open, close
4 weeks later. Results are in ATR (one normal week's range). Costs assumed: 2 bp for USD
majors, 3.5 bp for crosses, 15 bp for exotics, round trip. The t-statistic treats all pairs
in the same week as one observation and allows for overlapping weeks. Above 2 is unlikely
to be luck.

## The rating

| Bet on a reversal | Cases | Turned back after 4 weeks | After costs | t |
|---|--:|--:|--:|--:|
| **High**: cross 2.5+ ATR out, or 2+ ATR out with a 3+ week streak | 1,468 | 59.0% | +0.27 | 3.2 |
| **Medium**: any other cross 2+ ATR out | 974 | 55.9% | +0.15 | 1.9 |
| **Low**: USD major 1.5+ ATR out, or cross 1.5 to 2 ATR out | 4,646 | 52.4% | +0.02 | 0.6 |
| 3+ week streak, under 1.5 ATR out | 3,428 | 51.2% | 0.00 | 0.5 |
| Exotics, 3+ week streak | 16,678 | 48.2% | −0.14 | −2.2 |
| Ordinary weeks, under 1 ATR out | 19,026 | 50.1% | −0.02 | 0.0 |

"Out" means distance from the 20-week average. Any 3+ week streak, the version 2 rule, turned
back 52.7% of the time (t 1.8). A streak is only useful on top of distance.

Traded one week at a time (1% risk per ATR, 4% cap), the version 2 rule had a Sharpe ratio of
−0.03 and a 62% drawdown. High and Medium together had 0.51 and a 27% drawdown. The app
recalculates these on every scan, so its figures drift slightly.

### Does it hold in every period?

| Years | High | Medium | Low |
|---|--:|--:|--:|
| 2001 to 2007 | 56% | 59% | 53% |
| 2008 to 2013 | 52% | 48% | 52% |
| 2014 to 2019 | 66% | 63% | 55% |
| 2020 to 2026 | 64% | 55% | 51% |

No. From 2008 to 2013 it did nothing.

### Why three groups and not a score per pair

A model that gave each pair its own probability was trained on past years and tested on the
next one, 2008 to 2026. Its top pick each week reversed 53 to 54% of the time, no better than the
other stretched pairs, and its high probabilities were too optimistic. So pairs inside one
group are sorted by distance, but that order is a convenience, not a finding.

Groups did separate pairs within the same week. Against all other pairs that week, crosses 2.5+
ATR out did better by 0.19 ATR (t 2.8), and crosses 2+ ATR out with a streak by 0.19 (t 2.9). Both
were positive before and after 2014. Reversal candles, long wicks, RSI extremes and 52-week
extremes did not reliably help.

## The old score

Measured with version 2's own scoring code, on an earlier download of the same data:

- The score did not rank setups (rank correlation with the result about 0.02).
- "Strong" (60 to 79) was the worst band over 4 to 8 weeks. "Prime" (80+) never occurred in
  5,215 major and cross signals.
- Of its six parts, only distance from the average, and RSI, which moves with it, had any
  signal. MACD fade, streak length, structure and divergence had none.

## The default stop and target

Stop half an ATR beyond the 3-week extreme, target halfway back to the average, out after
4 weeks. If a day touched both, the stop counts.

| | Trades | Average | t | Hit target | Stopped |
|---|--:|--:|--:|--:|--:|
| All | 3,374 | +0.11R | 2.3 | 36% | 47% |
| Crosses | 2,437 | +0.12R | 2.3 | 36% | 46% |
| USD majors | 937 | +0.09R | 1.4 | 34% | 49% |

## Is it a data artefact?

Crosses 2+ ATR out made +0.21 ATR before costs (t 2.7). Rebuilding every cross from its two USD
legs gives +0.20 (t 2.5), and dropping every week where the two versions disagree gives +0.20
(t 2.6). The effect survives.

## Reasons to distrust it

- The rating rules, including the split between crosses and majors, were picked after looking at this
  same history. There is no untouched sample behind them.
- Overnight swap and slippage are not included. Swap can erase the edge on high-yield pairs.
- A Sharpe ratio near 0.5 with a 27% drawdown is not a strategy to run by itself. Use it to
  decide where to look.

## Yahoo's prices need checking

Yahoo's weekly candles, which version 2 used as they came, are often wrong. For each pair and
week since March 2024 (4,004 in all) the weekly, daily and hourly feeds were compared. A feed counts
as wrong when it is more than 15% of that week's range away from the middle one.

| | Weekly | Daily | Hourly |
|---|--:|--:|--:|
| High | 2.4% | 0.5% | 1.6% |
| Low | 8.6% | 1.2% | 4.6% |
| Close | 14% | not usable | 1.7% |

- The weekly "close" is often Friday's opening price: in 43% of weeks in 2010, 87% in 2011 and
  44% in 2015. Daily closes repeat the open on most days since 2012.
- Some weekly lows are hundreds of pips too deep. EUR/AUD's low was wrong in 39 weeks of 2026.
- Hourly lows run a few pips low on some crosses (AUD/CAD 7.5), and the 17:00 New York rollover
  leaves false wicks.
- Daily and weekly candles stop before the New York close and miss late Friday moves.

**The repair.** Since March 2024 each weekly high, low and close is the middle of three sources,
extended by the last hours of the day where only the hourly feed has them. Before that, highs and
lows come from daily candles, and a close that disagrees with both Friday's range and Monday's open
is replaced. That cuts closes more than 30% of a week's range off from 8.7% to 1.4%.

**Checked against TradingView** (20 weekly and 9 daily candles, 8 pairs): weekly highs within 6 pips,
lows within 8 (one was 14 off) and closes within 16. Daily highs and lows were within 3 pips, apart
from one low 10 pips off. Weekly opens can differ more, because Yahoo has no prices for the first two
hours of the week.

The ratings barely moved (High 59.7% to 59.0%, Low 53.2% to 52.4%), but single pairs did. In the week
of 14 December 2026, EUR/JPY went from High to Medium, AUD/JPY from Medium to Low, and GBP/AUD
appeared as Low after being hidden by a wrong close.
