"""What research has already answered about the rule and about the corpus — the
ONLY channel by which a measured result that is not a setting reaches the
Worker.

WHY THIS EXISTS. On 2026-10-11 the Worker wrote that "the selection is the weak
link" of the month's decision and named its "boundary fragility" — a slope 0.02
above its median. Two pre-registered tests had refused exactly that reading the
day before and that same morning: the branch it questioned does not cost, and
softening the threshold does nothing. It could not have known. The results sat
in research folders the repository ignores, and nothing carried them to its
context.

`rule_revision.describe_measured` is the neighbouring channel and cannot serve:
`revision_measurement` holds what `measure_revision` can express, a VALUE of a
knob the rule already has. Holding another book, blending two of them, sending
the flight somewhere else, judging a record against its era — those are
variants of the rule's structure or facts about the corpus, and no knob names
them.

A LIST IN THE CODE, not a table. A finding is a statement about the rule as it
is written here and about what was measured on it; it is reviewed, versioned
and deployed with that rule, and a change to the rule that makes a finding
stale is a change to this file in the same commit. The agent's database is
written by the agent alone (ADR-004), and research is read-only by design.

HOW A NEW RESULT GETS HERE. When an experiment concludes — a protocol written
before its figures, run once — its answer is added to `FINDINGS` with the
tracked document that records it. That is the last step of the experiment, not
an optional write-up: a result that is not here does not exist for the Worker,
which will then raise the question again, plausibly and at length.
"""

import dataclasses
import re
from datetime import date
from typing import Literal


@dataclasses.dataclass(frozen=True)
class Finding:
    """One question put to the history, and what it answered."""

    measured_on: date
    about: Literal["rule", "corpus", "indicators"]
    question: str
    answer: str  # the headline, a few words
    evidence: str  # the figures that carry it, with their window
    consequence: str  # what it means for a reading or a proposal
    record: str  # the tracked document that holds the full result


FINDINGS: tuple[Finding, ...] = (
    Finding(
        measured_on=date(2026, 10, 4),
        about="rule",
        question=(
            "Should a fast rise of the 10-year yield (more than 20 bp in 30 days) send the "
            "bond sleeves, IEF and VCIT, to cash?"
        ),
        answer="refused",
        evidence=(
            "1993-2026: CAGR -0.70 point a year, Sortino -0.086 [90%: -0.167, -0.023], "
            "maximum drawdown unchanged. Thresholds of 10 and 30 bp do not rescue it."
        ),
        consequence=(
            "A separate duration brake on a rates signal lost; the trend overlay already "
            "takes the bond sleeves out when their own price says so."
        ),
        record="docs/V1_STRATEGY.md",
    ),
    Finding(
        measured_on=date(2026, 10, 5),
        about="rule",
        question=(
            "Should a private-credit boom (credit/GDP up more than 10 points in three "
            "years) cut the equity sleeves by a fifth?"
        ),
        answer="not validated",
        evidence=(
            "1993-2026: -0.30 point of CAGR a year for +0.012 of Sortino "
            "[90%: -0.025, +0.053]; a constant reduction of the same size does as well; "
            "the signal was on in ONE episode, 2000-2010."
        ),
        consequence=(
            "The equities it would cut are the ones the trend overlay had kept because "
            "they were rising; it removes return, not risk."
        ),
        record="docs/V1_STRATEGY.md",
    ),
    Finding(
        measured_on=date(2026, 10, 10),
        about="rule",
        question=(
            "Does the tight-steep branch cost — would the stack do better holding its "
            "tight-flat book (SPY 60 / GLD 40) wherever it holds the bond book "
            "(then VCIT 50 / IEF 40 / IWN 10)?"
        ),
        answer="no — it does not cost",
        evidence=(
            "Stack minus that variant, Sortino: 1977-2026 +0.072 [90%: -0.015, +0.180]; "
            "1977-1993, never used to build the rule, +0.179 (0.4% of resamples against); "
            "1993-2026 +0.021, noise. Fourteen stays in the bond book: thirteen closed, "
            "+22.2 log points; the fourteenth, open since 2025-07, -14.6, the worst in "
            "49 years."
        ),
        consequence=(
            "The stay that began in 2025-07 is a bad stay, not evidence that the branch "
            "is the weak link. Dropping the bond book is not to be proposed without new "
            "data."
        ),
        record="docs/V1_STRATEGY.md",
    ),
    Finding(
        measured_on=date(2026, 10, 17),
        about="rule",
        question=(
            "Should the bond book's 10% equity sleeve (then VCIT 50 / IEF 40 / IWN 10) hold "
            "another asset of the project, or nothing, rather than small-cap value?"
        ),
        answer="no — not distinguishable",
        evidence=(
            "Alternative minus stack, Sortino, 1977-2026: GLD -0.008 [90%: -0.032, +0.013], "
            "SPY -0.004, no sleeve -0.005, cash -0.014, VTI -0.008; on shorter windows TLT, "
            "DJP, SHY, EFA, QQQ, IWM, IYR, EEM, TIP within +/-0.02. Only DBC (2007-2026) "
            "+0.061 passes an uncorrected 5%, not the 0.05/13 bar, and half of it is the "
            "2008 commodity spike; DJP from 1992 shows +0.011. Dropping the sleeve saves "
            "about one order a year."
        ),
        consequence=(
            "No asset in that seat changes anything measurable, so the tie went to the "
            "simpler book: VCIT 50 / IEF 50 since 2026-10-17. Do not propose restoring the "
            "sleeve or filling it with another asset without new data."
        ),
        record="docs/V1_STRATEGY.md",
    ),
    Finding(
        measured_on=date(2026, 10, 11),
        about="rule",
        question=(
            "Is the slope's threshold fragile — should the stack hold half of each "
            "same-spread book when the slope is within 0.10 point of its ten-year median?"
        ),
        answer="no — it does nothing",
        evidence=(
            "Blend minus stack, Sortino: 1977-2026 -0.005 [90%: -0.027, +0.014]; the same "
            "on every window and with bands of 0.05 and 0.20. In the 2025-07 stay the "
            "22-point gap to the tight-flat book was earned while the slope was 0.13 to "
            "0.28 ABOVE its median, not at the edge."
        ),
        consequence=(
            "A slope a few hundredths from its median is not a weakness of the decision. "
            "A band, a dead zone or a blend around that median is not to be proposed "
            "again."
        ),
        record="docs/V1_STRATEGY.md",
    ),
    Finding(
        measured_on=date(2026, 10, 11),
        about="rule",
        question=(
            "When the haven IEF is itself below its trend, should the weight bound for "
            "cash go to the sleeves that are still fully in trend?"
        ),
        answer="no — it costs",
        evidence=(
            "Variant minus stack, Sortino: 1977-2026 -0.051 [90%: -0.099, -0.013], 0.7% "
            "of resamples at or above zero; negative on every window. Eighteen runs, "
            "twelve against, the largest losses in 1978 and 1994; over 2026-08 to 2026-10 "
            "the variant lost too."
        ),
        consequence=(
            "Cash while SPY is still rising is the rule working as measured: a falling "
            "Treasury market is a rate shock, and what still trends at its start seldom "
            "does for long. The overlay removes and never replaces — by measurement."
        ),
        record="docs/V1_STRATEGY.md",
    ),
    Finding(
        measured_on=date(2026, 10, 11),
        about="rule",
        question=(
            "The spread has sat under its ten-year median four decisions in five since "
            "2014, so the equity-heavy books almost never fire: should the medians be "
            "read on a shorter or a longer window?"
        ),
        answer="no — ten years stays",
        evidence=(
            "median_window_years at 3, 5, 7 and 15 over 1977-2026 and four sub-windows. "
            "Shorter is WORSE where it was expected to help: 2009-2026 CAGR 10.35% falls "
            "to 6.50% (3 years), 8.38% (5), 8.56% (7), because a short median reads the "
            "still-falling spread of 2010 as tight and leaves equities mid-recovery. Five "
            "years adopts on 1977-1993 only; fifteen moves nothing."
        ),
        consequence=(
            "The stack trailing SPY since 2014 (9.3% against 15.4% a year over ten years, "
            "same Sortino, drawdown -16.5% against -33.7%) is the price of its drawdown "
            "control in a bull market, not a mis-set window."
        ),
        record="docs/V1_STRATEGY.md",
    ),
    Finding(
        measured_on=date(2026, 10, 11),
        about="rule",
        question=(
            "Does the 60% cap hold the stack back — would more SPY in the tight-flat "
            "book (SPY 60 / GLD 40) earn more?"
        ),
        answer="no — and the peak at 60 is not real",
        evidence=(
            "The book at SPY 50 to 100 over 1977-2026. Sortino against the rule: 50 "
            "+0.006, 70 -0.026, 80 -0.070, 90 -0.130, none proven; 100 -0.198, proven "
            "worse. Since 2009 more SPY buys NO return (10.39% at 60, 10.36% at 90: gold "
            "earned as much inside this book) and costs 1.2 point of drawdown a notch; "
            "over 1977-1993 it costs 0.8 point of return a notch."
        ),
        consequence=(
            "Where the cap sits is a choice of risk, not of return: from 50 to 70 the "
            "Sortino does not choose but the drawdown differs, about a point a notch. The "
            "stack trailing SPY since 2014 is not its share of equity: it is the trend "
            "overlay leaving at each fall and re-entering after the recovery began, the "
            "price of its drawdown control."
        ),
        record="docs/V1_STRATEGY.md",
    ),
    Finding(
        measured_on=date(2026, 10, 11),
        about="rule",
        question=(
            "What does the trend overlay cost a year, and what does it pay — would the "
            "stack do better holding only part of it?"
        ),
        answer="a price list, no verdict",
        evidence=(
            "Over a whole cycle it costs nothing: 1993-2026 returns 11.46% without it "
            "and 11.49% with it, for a maximum drawdown of -40.9% against -16.5%. Since "
            "2009, between two crashes, it costs 4.2 points a year (proven), about one "
            "per quarter of intensity. Half the overlay stays inside the -25% rule "
            "(-20.7%) and takes 2007-09 at -20.7% instead of -6.0%. It does nothing for "
            "1987 or 1980-82 and little for 2020 and 2022. With one unit invested a month "
            "for 20 years from every start month, the stack with NO overlay ends ahead of "
            "the rule on 28% of starts (median wealth 0.85 of the rule's, worst 0.48); at "
            "three quarters of the overlay, 33% and 0.97."
        ),
        consequence=(
            "The stack trailing SPY since 2014 is 2.7 points from the books and 3.3 from "
            "the overlay, an insurance premium paid in quiet years. Over an accumulation "
            "horizon the overlay is worth MORE, not less: what it saves in a long bear "
            "market compounds to the end. Do not argue that a long horizon makes the "
            "overlay too cautious; the history says the opposite."
        ),
        record="docs/V1_STRATEGY.md",
    ),
    Finding(
        measured_on=date(2026, 10, 11),
        about="rule",
        question=(
            "Should the overlay's two lines be far apart — a fast exit on six months and "
            "a slow one on four years, instead of 150 and 300 days?"
        ),
        answer="no — the pair changes nothing",
        evidence=(
            "ma_windows [126, 1008] against the rule over 1977-2026: Sortino +0.010 "
            "[90%: -0.08, +0.10], return +0.12 point a year. With one unit invested a "
            "month it ends ahead of the rule on 55% of 15-year starts and 43% of 20-year "
            "ones. The slow line alone takes the short falls in full (2020 -22.8%); the "
            "fast line alone leaves too often."
        ),
        consequence=(
            "The overlay's result comes from having a trend exit, not from where its "
            "lines sit. Another pair of windows is not to be proposed without a reason "
            "these did not cover. A single four-year line halves the number of orders "
            "for the same return and a deeper drawdown, which matters only if turnover "
            "does."
        ),
        record="docs/V1_STRATEGY.md",
    ),
    Finding(
        measured_on=date(2026, 10, 10),
        about="corpus",
        question="Is an invariant's record evidence about its condition, or about the era?",
        answer="partly the era",
        evidence=(
            "A moment is confirmed against the handle's median over the WHOLE sample. "
            "Judged against the ten years around each moment, the corpus's edge over its "
            "placebo falls from +1.56 to +0.87 point and is no longer distinguishable. "
            "Gold carries most of it: 'low real yields favor gold' is 54/83 on the whole "
            "sample and 43/85 inside its era."
        ),
        consequence=(
            "A long record on gold or on bonds may say only that its condition held in "
            "that asset's good years. The short records of rare conditions keep their "
            "rate inside their era."
        ),
        record="docs/INVARIANT_TASKS.md",
    ),
    Finding(
        measured_on=date(2026, 10, 10),
        about="corpus",
        question=(
            "Do the invariants, grouped by idea and judged on what follows, separate the "
            "next quarter or the next year from an ordinary one?"
        ),
        answer="no",
        evidence=(
            "178 ideas from 247 invariants. Twelve-week return +0.05 point gross and "
            "-0.14 net of trading cost; twelve-month return -0.03; drawdown +0.01 "
            "(twelve weeks) and -0.08 (twelve months). None distinguishable from the same "
            "conditions moved to dates where they mean nothing."
        ),
        consequence=(
            "A lighthouse describes the present and raises a question; it does not "
            "forecast. Do not present one as a prediction of the next months."
        ),
        record="docs/INVARIANT_TASKS.md",
    ),
    Finding(
        measured_on=date(2026, 11, 1),
        about="rule",
        question=(
            "Does it cost the stack that the owner places the monthly order the Monday after "
            "the Sunday digest, rather than on the decision date the backtest trades on?"
        ),
        answer="no, but the backtest is optimistic",
        evidence=(
            "1977-2026. Sunday path minus an order placed on the decision date: -0.09 pp a "
            "year [-0.42, +0.23], Sortino -0.014, 30% of resamples at or above zero. That "
            "weekday order minus the backtest: -0.62 pp a year, Sortino -0.091 [-0.143, "
            "-0.046]; since 1993 -0.83 pp, Sortino -0.132. The backtest trades at the very "
            "close its decision reads, which no hand-placed order can; the cost is broad "
            "(34 of 50 years)."
        ),
        consequence=(
            "Do not propose publishing the order on a weekday: it buys nothing measurable. "
            "Since this finding every signal-driven NAV (the stack, ms-trend-baseline, "
            "AAAF-R) is priced on the session after its decision, so today's figures already "
            "carry the cost. Measured that way, the stack's lead over its best frozen book "
            "(tight-flat) is +0.125 Sortino on 1977-2026 (16% of resamples at or below zero) "
            "and +0.052 since 1993 (36%): positive, established on no window."
        ),
        record="docs/V1_STRATEGY.md",
    ),
    Finding(
        measured_on=date(2026, 11, 1),
        about="rule",
        question=(
            "Would SPY 60 / GLD 40 held without the trend overlay, never sold and steered "
            "with purchases only, do as well as the stack for less in fees?"
        ),
        answer="no: cheaper, much riskier",
        evidence=(
            "1977-2026, never traded: 10.53% a year against the stack's 12.19%, Sortino "
            "0.629 against 1.071 (0% of resamples at or above), max drawdown -47.8% against "
            "-29.0%, worst year -31.7% against -11.3%. Since 1993: 10.34% against 10.51%, "
            "Sortino 0.747 against 1.170, drawdown -47.1% against -15.3%. Rebalanced yearly: "
            "Sortino 0.719, drawdown -35.5%. The stack's fees, already in its figures: "
            "1.06-1.19 points a year."
        ),
        consequence=(
            "The overlay sells the drawdown and pays for its fees. Do not propose dropping "
            "it to save trading costs; the stack's edge over a book under the same overlay "
            "is the open question, not the overlay."
        ),
        record="docs/V1_STRATEGY.md",
    ),
    Finding(
        measured_on=date(2026, 11, 1),
        about="rule",
        question=(
            "Is a frozen book a better choice than the stack, given that its edge over the "
            "best frozen book is not established?"
        ),
        answer="no: the best book is hindsight",
        evidence=(
            "Chosen each January with the data of the time: 7.53% a year against the "
            "stack's 10.61% from 1987, Sortino 0.642 against 1.059 (+0.415, 0% of resamples "
            "at or below zero). Picked once and held, it loses for all 30 start years "
            "1987-2016. The best frozen book (tight-flat) is known only in hindsight; it was "
            "the worst of four on 1977-1993."
        ),
        consequence=(
            "Do not propose replacing the stack with one frozen book: which book is best "
            "is not knowable in advance, and the switching is what protects against picking "
            "the wrong one."
        ),
        record="docs/V1_STRATEGY.md",
    ),
    Finding(
        measured_on=date(2026, 11, 1),
        about="rule",
        question=(
            "Should a steep curve whose 10-year yield is rising fast (a bear steepener) read "
            "as flat, so the stack holds SPY 60 / GLD 40 instead of the bond book?"
        ),
        answer="refused on 48 years",
        evidence=(
            "SLOPE_BEAR_VETO at 0.10, 0.15, 0.20, 0.30 on 1977-07 to 2025-06, the 2025 stay "
            "excluded: Sortino -0.010 to +0.018 (32-56% of resamples at or below zero); "
            "since 1993 -0.018 to +0.008. Its gain is the episode that prompts it: +8.2 "
            "points a year from 2025-07 at 0.10."
        ),
        consequence=(
            "The bear steepener is detectable but acting on it is noise in the history. Do "
            "not propose it again on the strength of the 2025-26 stay."
        ),
        record="docs/V1_STRATEGY.md",
    ),
    Finding(
        measured_on=date(2026, 11, 8),
        about="indicators",
        question=(
            "Do the digest's metal indicators — the gold switch and its two legs, the silver "
            "and copper trends, the gold/silver and copper/gold ratios against their "
            "12-month average — foretell the next 12 weeks as their customary readings say?"
        ),
        answer="no — none of the eight readings holds",
        evidence=(
            "2004-01 to 2026-07, 99 non-overlapping 12-week outcomes, ON minus OFF: gold "
            "switch on GLD -0.64% [90%: -3.80%, +2.28%]; real-yield leg -0.59%; GLD trend "
            "+0.86% [-2.05%, +3.66%]; silver and copper trends on themselves +1.08%, +0.02%. "
            "Closest: copper/gold rising on SPY minus IEF +2.07% [-0.28%, +4.50%], p=0.07, "
            "one offset of four negative. Timing GLD on the switch: CAGR 4.84% against "
            "9.96% held, Sortino 0.37 against 0.73, drawdown -45.4% against -45.6%."
        ),
        consequence=(
            "Read them as a description of the present, not a forecast: none earns a "
            "forecast, a tilt or an invariant on its own. Timing gold on the switch halved "
            "its return without cutting its drawdown. The one lead, copper/gold on equities "
            "over bonds, did not replicate out of sample (next finding)."
        ),
        record="docs/METAL_INDICATORS.md",
    ),
    Finding(
        measured_on=date(2026, 11, 8),
        about="indicators",
        question=(
            "Does copper/gold above its 12-month average favour equities over bonds out of "
            "sample, and does it say copper will keep beating gold?"
        ),
        answer="no to both",
        evidence=(
            "1993-2003, monthly IMF copper, 48 outcomes: SPY minus IEF +1.75% "
            "[90%: -2.13%, +5.48%], one offset of four reversed. Copper minus gold: "
            "2004-2026 +2.57% [-1.62%, +6.83%]; 1993-2003 -4.60% [-9.97%, +0.71%]. Held "
            "outright 2004-2026: gold +10.44% a year, drawdown -44.4%; copper +8.06%, -69.4%."
        ),
        consequence=(
            "The copper/gold ratio describes the growth mood; it does not time equities "
            "against bonds or copper against gold. Do not propose trading on it, or "
            "swapping gold for copper, without new data."
        ),
        record="docs/METAL_INDICATORS.md",
    ),
    Finding(
        measured_on=date(2026, 11, 8),
        about="indicators",
        question=(
            "Read without hindsight — copper/gold more than one standard deviation from its "
            "5-year relation — is the ratio's cycle tradable: does cheap copper then beat "
            "gold, and rich copper lag it?"
        ),
        answer="cheap side yes at 6 months, rich side no",
        evidence=(
            "1997-2026, IMF monthly copper knowable three months on: from cheap, copper "
            "minus gold +17.1% over 6 months [90%: +6.7%, +28.0%], p=0.002, both halves and "
            "all offsets; 12 months +25.4% but the second half -2.9%. From rich -1.5% at 6 "
            "months, nothing. About seven episodes carry it (2003, 2009, 2016, 2020 rebounds "
            "against 2002, 2015, 2019, 2025 failures)."
        ),
        consequence=(
            "Copper cheap on its 5-year range has preceded copper beating gold over six "
            "months; that is worth naming when it holds, never as a sure thing. It does not "
            "hold today: the last cheap episode ended in 2026-05 and z sits near -0.5 to -0.7."
        ),
        record="docs/METAL_INDICATORS.md",
    ),
    Finding(
        measured_on=date(2026, 11, 8),
        about="indicators",
        question=(
            "The owner's channel rule on copper/gold — switch gold to copper at a touch of "
            "the falling channel's lower band, back at the upper band, nothing between — "
            "with the channel rebuilt monthly from the past ten years only?"
        ),
        answer="consistent, on one completed trade",
        evidence=(
            "2010-09 to 2026-11: copper 2020-03 to 2021-02 +81.5% against gold; copper "
            "since 2025-09 +25.4%, open; CAGR 13.1% against 7.6% for gold held, same "
            "-44.4% drawdown. Upper band today about 2.13 against a ratio of 1.53."
        ),
        consequence=(
            "A rule worth naming beside the cycle reading, not a measured edge: two entries "
            "in sixteen years. Between the bands it says to do nothing."
        ),
        record="docs/METAL_INDICATORS.md",
    ),
    Finding(
        measured_on=date(2026, 11, 8),
        about="indicators",
        question=(
            "Does following the copper/gold momentum — copper while the ratio trends up, "
            "gold otherwise — beat holding gold?"
        ),
        answer="no alone; barely as an exit",
        evidence=(
            "2001-2026: above its 200-day, 252-day average or a rising 6 months gave +2.9%, "
            "+6.7%, +5.8% a year against +11.3% for gold, drawdowns -65% to -70%, 230-280 "
            "switches. Cheap entry then 200-day exit (2005-2026): +12.3% against +11.2%, "
            "+12.2% against +10.0% since 2014 but +12.6% against +13.0% before, drawdown "
            "-54% against -44%."
        ),
        consequence=(
            "Do not propose trading the ratio's trend. Its only use measured here is as the "
            "exit of a position opened when copper was cheap, for about a point a year and a "
            "deeper drawdown."
        ),
        record="docs/METAL_INDICATORS.md",
    ),
    Finding(
        measured_on=date(2026, 11, 8),
        about="indicators",
        question=(
            "Played both ways — long copper against gold, or the reverse — does the "
            "copper/gold spread pay on momentum, on its extremes, or on the channel's bands?"
        ),
        answer="momentum ruinous; channel, 3 legs",
        evidence=(
            "Momentum both ways 2001-2026: -8.6% to -14.6% a year, drawdowns -93% to -99%. "
            "Extremes with a 200-day exit: +0.8% against +1.8% cash. Channel rebuilt from "
            "the past ten years, from its first touch in 2020-03: long, short from 2021-02, "
            "long from 2025-09, +21.9% a year against 3.0% cash, drawdown -23%."
        ),
        consequence=(
            "Never propose trading the spread on its trend. The channel's band touches, both "
            "ways, are the one rule that earned, on three legs: name it as a lead, never as "
            "an edge."
        ),
        record="docs/METAL_INDICATORS.md",
    ),
    Finding(
        measured_on=date(2026, 11, 13),
        about="indicators",
        question=(
            "Does the policy path the 2-year yield prices above the fed funds rate "
            "(fed_path_2y) foretell the Fed, and does it time equities or bonds?"
        ),
        answer="foretells the Fed; times no asset",
        evidence=(
            "1992-2026, 146 non-overlapping 12-week outcomes: when positive, fed funds "
            "+0.40 pt more over 12 weeks [90%: +0.27, +0.54], both halves, every offset. "
            "SPY +0.70% [-1.39, +2.91], IEF -0.90% [-1.94, +0.12]. SPY only while no hike "
            "priced, else IEF: 3.80% a year against 10.56% held. Positive 77% of the time."
        ),
        consequence=(
            "Read fed_path_2y as the market's forecast of the Fed's next moves, which it "
            "has been. Do not read it as a reason to sell equities or bonds: neither "
            "followed it, and above zero is its usual state, not an alarm."
        ),
        record="docs/DOLLAR_AND_FED_INDICATORS.md",
    ),
    Finding(
        measured_on=date(2026, 11, 13),
        about="indicators",
        question=(
            "Does a dollar above its 200-session average weigh on gold, on commodities, "
            "or on equities against bonds over the next twelve weeks?"
        ),
        answer="commodities yes, gold no",
        evidence=(
            "1992-2026, 146 outcomes: DJP -2.92% [90%: -5.08, -0.76], p=0.012, both halves "
            "and all offsets; GLD +0.36% [-1.65, +2.38], halves of opposite signs; SPY minus "
            "IEF -1.68% [-3.94, +0.57]. GLD only while the dollar is below its average: "
            "3.38% a year against 7.02% held."
        ),
        consequence=(
            "A strong dollar has preceded weaker commodities, short of the corrected bar. "
            "'Strong dollar, weak gold' is not in this history at twelve weeks: do not "
            "propose trimming gold on the dollar's trend."
        ),
        record="docs/DOLLAR_AND_FED_INDICATORS.md",
    ),
    Finding(
        measured_on=date(2026, 11, 13),
        about="indicators",
        question=(
            "Does the Fed's net liquidity (balance sheet less the Treasury's account and "
            "the reverse repo), rising over a quarter, precede better equities?"
        ),
        answer="no",
        evidence=(
            "2003-2026, 99 non-overlapping 12-week outcomes: SPY -0.56% [90%: -2.91, +1.70] "
            "when rising, SPY minus IEF -2.27% [-4.92, +0.30], halves of opposite signs. "
            "SPY only while it rises, else IEF: 6.69% a year against 11.47% held."
        ),
        consequence=(
            "Net liquidity describes the Fed's plumbing; it has not timed equities outside "
            "2020-2024. Do not cite its direction as a reason for more or less risk."
        ),
        record="docs/DOLLAR_AND_FED_INDICATORS.md",
    ),
    Finding(
        measured_on=date(2026, 11, 14),
        about="indicators",
        question=(
            "Does gold answer the level of real rates, or their direction — negative short "
            "real rate, or a real yield lower than a quarter earlier — over the next 12 weeks?"
        ),
        answer="neither times gold",
        evidence=(
            "Real yield falling: GLD +2.54% on the first grid, negative on the three "
            "shifted grids. Negative short real rate: +0.54% against the median, halves of "
            "opposite signs, 13 episodes. TIPS yield falling: GLD -1.93%. 1992-2026, 145 "
            "non-overlapping 12-week outcomes, intervals by episode. GLD held 6.95% a year; "
            "only while the real yield falls 2.02%, only while the short real rate is "
            "negative 4.43%."
        ),
        consequence=(
            "Do not cite the level or the recent direction of real rates as a reason for "
            "more or less gold over a quarter. The corpus's 'negative real rates favour "
            "gold' counts many windows of a few long episodes; its record is not evidence "
            "of timing."
        ),
        record="docs/GOLD_AND_REAL_RATES.md",
    ),
    Finding(
        measured_on=date(2026, 11, 14),
        about="corpus",
        question=(
            "Should an invariant's verdict count each episode of its condition once "
            "rather than each 12-week window, so that a multi-year condition does not "
            "pass for many independent proofs?"
        ),
        answer="no: the verdict already absorbs it",
        evidence=(
            "On a placebo moving every episode, the rule in force integrates a claim that "
            "knows nothing 0.15% of the time over a life, 0.41% on dense conditions. "
            "Counting episodes: 0.07%, for 0.58 of the power on a true 0.70 claim. "
            "271 invariants, 400 lives each; one of 27 dense records at 7.25%, the "
            "10-year real-yield gold claim."
        ),
        consequence=(
            "Do not propose counting by episode for the verdict. Dependence is real and "
            "sits in the dense records; the gold real-yield claim, proposed at 54/83, is "
            "the one whose record most overstates its evidence."
        ),
        record="docs/EPISODE_COUNTING.md",
    ),
    Finding(
        measured_on=date(2026, 11, 14),
        about="corpus",
        question=(
            "The integrated claim 'rates falling while growth rises, equities beat the "
            "rest' reads the 3-month bill yield: does it rest on the Fed's cuts or on the "
            "bill market's anticipation?"
        ),
        answer="the anticipation",
        evidence=(
            "Bill yield falling, growth rising: 46/69 (null 0.48). Without any actual cut "
            "in the month: 42/67. After an actual cut: 9/23, equities did worse. A cut "
            "while growth rises: 7/14, too rare to read."
        ),
        consequence=(
            "Read the integrated claim as the bill market pricing easier money in an "
            "expanding economy, not as the Fed financing a bubble. A Fed cut is not "
            "evidence for equities: cuts arrive in downturns."
        ),
        record="docs/FED_CUTS_AND_EQUITIES.md",
    ),
    Finding(
        measured_on=date(2026, 12, 13),
        about="indicators",
        question=(
            "Should the policy rate (fed_funds) be the FOMC's target instead of the median "
            "of 20 effective-rate prints, and does it change what the history says?"
        ),
        answer="the target: 13 days faster",
        evidence=(
            "106 target changes 1991-2026: the median read each a median 13 days late "
            "(p90 16), the target the day it is known. Records: the integrated bill-yield "
            "claim unchanged at 46/69; the bill market falling with growth rising and no "
            "cut 47/72 (integrated, was 42/68); after a cut 13/29, equities still below the "
            "null 0.48; a cut with growth rising 3/11; hikes then bonds fall 1/7, was 7/22."
        ),
        consequence=(
            "fed_funds now reads the FOMC's target: a decision shows the day it is known. "
            "A cut is still no evidence for equities, and a hike no evidence against bonds."
        ),
        record="docs/FED_POLICY_RATE_TIMING.md",
    ),
    Finding(
        measured_on=date(2026, 12, 13),
        about="rule",
        question=(
            "What does the stack's trend filter (150/300-day lines, out to IEF or cash) do "
            "to each static portfolio, applied to every sleeve it holds?"
        ),
        answer="helps all six over 33 years",
        evidence=(
            "1993-2026: Sortino up for all six (SPY 0.71 to 0.95, permanent 0.90 to 1.00), "
            "maximum drawdown roughly halved (SPY -55% to -22%), CAGR -0.3 to +0.4 point. "
            "Over the last three years five of six do worse filtered (all-weather Sortino "
            "0.63 to 0.11). The stack arms still lead filtered books: 1.13 and 1.10 against "
            "1.03 at best."
        ),
        consequence=(
            "The filter, not the book, is most of what separates the stack from a static "
            "portfolio; the stack's own book still adds to it. A bad three years for a "
            "filtered book is the insurance premium, not evidence against the filter. "
            "Applied 2026-12-13 (ADR-018): the six static portfolios run the filter in "
            "place, SPY and MSCI ACWI are ranked both raw and filtered."
        ),
        record="docs/SAME_RULES_TREND_FILTER.md",
    ),
    Finding(
        measured_on=date(2026, 11, 15),
        about="rule",
        question=(
            "Should a permanent-style portfolio drop its long bonds while their trend is "
            "down (TLT below its 10-month average), the rising-rate fix that 1986-2026 "
            "suggests?"
        ),
        answer="refused out of sample",
        evidence=(
            "1968-1986, a 20-year bond priced from DGS20: Sortino -0.077 [90%: -0.211, "
            "+0.051] against the plain permanent, maximum drawdown -16.2% against -12.2%. "
            "Its 1986-2026 gain came almost entirely from 2021-2023. Holding no bonds at all "
            "earned 3 points a year more over 1975-81, then gave it back from 1981."
        ),
        consequence=(
            "A decade of rising rates rewards holding no bonds only in hindsight; the bond's "
            "own trend does not detect it in real time. The overlay already takes the bond "
            "sleeves out on their own price; do not propose a rates-driven bond exit again."
        ),
        record="docs/PERMANENT_AND_RISING_RATES.md",
    ),
    Finding(
        measured_on=date(2026, 11, 16),
        about="corpus",
        question=(
            "Measured from 1968 instead of 1991, on the fixed moment grid, do the best "
            "invariant candidates confirm out of sample, and does a record persist from one "
            "era to the other?"
        ),
        answer="one idea holds; records do not persist",
        evidence=(
            "Real yield above 3% -> bonds outperform: 20/23 and 21/25 before 1991 (p < 0.001 "
            "and 0.002), after 16/21 and 16/19. The other five candidates fail before 1991; "
            "pooled 89/159 = 0.560 vs 0.509, p 0.11. 122 invariants, rate minus null before vs "
            "after 1991: Spearman -0.35."
        ),
        consequence=(
            "Read an invariant's record as a fact about its era, with one exception: a high "
            "real yield has been followed by bonds beating the other classes in both eras, "
            "the one corpus idea confirmed out of sample. On 58 years it would integrate; "
            "production measures 35."
        ),
        record="docs/INVARIANTS_1968.md",
    ),
    Finding(
        measured_on=date(2026, 11, 16),
        about="corpus",
        question=(
            "Does the invariant engine find an effect that is there — oracle signals of known "
            "accuracy, planted and matured by its own machinery?"
        ),
        answer="not until the sampler was fixed",
        evidence=(
            "Before: oracles right 70% of the time measured 0.55, 0 of 40 integrated; the "
            "sampler took the next active day after each horizon, so a flickering condition "
            "drew a moment per horizon in good times and bad. Fixed grid: 0.70 measured "
            "0.704, 20 of 20 integrated, 0 of 40 uninformative ones."
        ),
        consequence=(
            "Every invariant record measured before 2026-11-16 understated conditions that "
            "flicker, and so did the findings built on them (corpus against noise, ideas "
            "judged, the 1968 history): read them as provisional until the records are "
            "re-measured on the fixed grid."
        ),
        record="docs/INSTRUMENT_POSITIVE_CONTROL.md",
    ),
    Finding(
        measured_on=date(2026, 11, 17),
        about="corpus",
        question=(
            "Does 'a real yield above 3% is followed by bonds outperforming' hold outside the "
            "US, and is there data to measure claims across countries?"
        ),
        answer="yes, weakly in each, clearly pooled",
        evidence=(
            "GB, DE, CA, FR since the 1960s, quarterly: bonds beat cash in the next quarter "
            "258/464 = 0.556 (p 0.009), each country 0.53-0.58; bonds vs equities 0.537 "
            "(p 0.06). Japan's yields too short."
        ),
        consequence=(
            "The real-yield idea is a law of bond markets, not a US accident, but a modest "
            "one: expect 55-58% hit rates per quarter, not 85%. Claims on yields, inflation, "
            "short rates and equity prices can be measured across countries; gold and credit "
            "spreads cannot."
        ),
        record="docs/INTERNATIONAL_FEASIBILITY.md",
    ),
    Finding(
        measured_on=date(2026, 11, 17),
        about="corpus",
        question=(
            "Measured in five countries (US, GB, DE, CA, FR) with the production engine, "
            "do the 71 translatable invariants integrate once the evidence is pooled?"
        ),
        answer="no single one; nine where 3.6 expected",
        evidence=(
            "Date-clustered pooled test, 71 claims: 9 with p < 0.05 (chance 3.6), none at a "
            "10% false discovery rate (best p 0.006). Real rate above 3% -> bonds outperform: "
            "0.641 vs 0.518, every country 0.61-0.66; equities below their 10-month average -> "
            "bonds outperform: 0.626 vs 0.517."
        ),
        consequence=(
            "The corpus holds real but modest regularities (about 0.60 against 0.51), visible as "
            "a set and consistent across countries, none strong enough to stand alone. Lean on "
            "the bond claims (high real rates, equities in a downtrend) as the most robust; do "
            "not propose cross-country measurement to integrate more."
        ),
        record="docs/INTERNATIONAL_INVARIANTS.md",
    ),
    Finding(
        measured_on=date(2026, 11, 22),
        about="indicators",
        question=(
            "Can the option-adjusted credit spreads (high yield BAMLH0A0HYM2, investment grade "
            "BAMLC0A0CM) be added, to read credit stress earlier than BAA10Y?"
        ),
        answer="no: three years of history only",
        evidence=(
            "FRED serves both from 2023-11-21 only (794 points each on 2026-11-22): ICE "
            "restricted redistribution of the history. Checked 2026-08-07, 2026-08-14 and "
            "2026-11-22; proposed four times. Baa minus Aaa, the obtainable purer spread, "
            "replaced BAA10Y in the rule and lowered its Sortino, 1.237 to 1.081 over 1991-2026."
        ),
        consequence=(
            "No lead over BAA10Y can be measured on three years, and no invariant on these "
            "series can mature over 35. Do not propose them again; a credit claim reads "
            "`credit_spread` (BAA10Y)."
        ),
        record="src/investment/db/seed_data.py",
    ),
    Finding(
        measured_on=date(2026, 12, 20),
        about="rule",
        question=(
            "Do trend crosses read on the year-end close, a thin session distorted by window "
            "dressing, reverse at the next decision more often than crosses on other "
            "month-ends?"
        ),
        answer="no",
        evidence=(
            "1993-11 to 2026-07, the live rule: a year-end cross reversed at the next decision "
            "25.6% of 43 times, other closes 24.9% of 373, +0.6 point [90%: -11.1, +13.7]; "
            "1993-2009 -8.3 points, 2010-2026 +7.1, neither excluding zero. Quarter-ends -1.6 "
            "points [-10.7, +8.9]."
        ),
        consequence=(
            "The January order is read on December's last close like every other order. Do "
            "not propose skipping, delaying or confirming the year-end decision."
        ),
        record="docs/V1_STRATEGY.md",
    ),
    Finding(
        measured_on=date(2026, 12, 6),
        about="rule",
        question=(
            "Should the haven ask for a clearance band before it counts as in trend, so a "
            "hairline cross (IEF +0.10% over its 150-day line on 2026-11-30) does not move "
            "the whole redirected share into it?"
        ),
        answer="no — it costs",
        evidence=(
            "IEF counted above a line only at 1.005x or 1.01x of it, 1993-11 to 2026-07: "
            "Sortino -0.010 [90%: -0.034, +0.011] and -0.048 [-0.084, -0.015], Calmar "
            "-0.03 and -0.11, deepest drawdown 0.6 and 2.3 points worse, more orders, not "
            "fewer. 1993-2008 rejects both bands; 2009-2026 is insufficient for both."
        ),
        consequence=(
            "A hairline cross is not a whipsaw the rule pays for on average: waiting for "
            "clearance sends the flight to cash while bonds are already recovering. Do not "
            "propose a band or a confirmation on the haven again; the decision is monthly "
            "on one close, so a second-session confirmation has no session to read."
        ),
        record="docs/V1_STRATEGY.md",
    ),
    Finding(
        measured_on=date(2026, 12, 6),
        about="rule",
        question=(
            "Are the haven's one-month round trips (IEF bought at one decision, sold at the "
            "next) worth their fees, and would a stricter entry — above both lines, or both "
            "lines to enter and both broken to leave — do better?"
        ),
        answer="0.05% a year; no stricter entry better",
        evidence=(
            "1993-2026: 19 one-month round trips in 393 decisions, 9 gained; net of fees "
            "-1.67% of capital in all, -0.05% a year (3 on a hairline, -0.27%). Entry above "
            "both lines: Sortino -0.018 [90%: -0.061, +0.021], 1993-2008 rejects it. Two lines "
            "to enter, both broken to leave: Sortino +0.015 [-0.012, +0.043], fewer orders "
            "(turnover 66.5 to 63.8), insufficient on the whole and on 1993-2008, adopted on "
            "2009-2026 only."
        ),
        consequence=(
            "The whipsaw is real and small: about 0.05% a year. A stricter entry does not "
            "remove it at a measured gain; the hysteresis variant is the only one not worse, "
            "and it is not established, so the simpler rule stays. Do not propose an entry "
            "band, a both-lines entry or this hysteresis again without new evidence."
        ),
        record="docs/V1_STRATEGY.md",
    ),
    Finding(
        measured_on=date(2026, 12, 19),
        about="indicators",
        question=(
            "Does the regime detector's label today forecast the label 3, 6 or 12 months on "
            "— could the digest publish a 'chance of still being in this season in a year'?"
        ),
        answer="3 months yes; 12 months no",
        evidence=(
            "Point-in-time labels 1992-2026, conditional against plain frequencies, log loss "
            "on the other half, both ways: 3 months better (1.331 vs 1.472; 1.485 vs 1.604), "
            "6 months barely (1.453 vs 1.462; 1.553 vs 1.602), 12 months WORSE (1.582 vs "
            "1.462; 1.884 vs 1.626). A quadrant is still in force 12 months on in 8-13% of "
            "months, uncertain in 46%."
        ),
        consequence=(
            "The label speaks to the next quarter, not the next year: a one-year transition "
            "probability read off it is worse than the plain frequency of each season. Do "
            "not forecast the season a year ahead from today's label, and do not propose "
            "regime transition probabilities beyond six months."
        ),
        record="docs/research/2026-12-19-regime-seasons/README.md",
    ),
    Finding(
        measured_on=date(2026, 12, 19),
        about="indicators",
        question=(
            "Within a regime, does the asset that won in that regime before (SPY, IEF, GLD or "
            "cash) win again — or, since the rankings change between eras, lose, so that "
            "betting on the inversion pays?"
        ),
        answer="neither — equal weight beats both",
        evidence=(
            "Walk-forward 2001-2026, 23 bps per order: past winner 8.11% a year, Sortino "
            "0.697, maxDD -45.9%; past loser 5.09%, 0.483, -37.4%; 25% each 6.64%, 1.252, "
            "-13.2%. Loser minus equal Sortino -0.77 [90%: -1.46, -0.10], negative on "
            "2001-2013 and 2014-2026; winner minus equal -0.56 [-1.12, -0.03]."
        ),
        consequence=(
            "The detector's label says nothing usable about WHICH asset wins next, in either "
            "direction: an unstable ranking is not an inverted one. Do not propose holding a "
            "regime's past winner, or its past loser, as a tilt or a strategy."
        ),
        record="docs/research/2026-12-19-regime-seasons/README.md",
    ),
    Finding(
        measured_on=date(2026, 12, 19),
        about="indicators",
        question=(
            "Do risk gauges foretell a fall of SPY — trend breadth (half or more of eight "
            "sleeves redirected by the overlay rule), an oil shock (Charles Gave's two rules), "
            "contagion (four of SPY, GLD, IEF, DJP, IYR below cash over a quarter)?"
        ),
        answer="trend breadth only, next quarter only",
        evidence=(
            "Weekly 1995-2026: trend breadth ON, a 10% fall within 63 sessions 27.4% against "
            "14.5% usual (1.9x), ON-OFF [90%: +0.027, +0.278], both halves; not at 99%. A 20% "
            "fall within a year: 13.8% against 15.1%. Oil shock 1.3x [-0.031, +0.139]; "
            "contagion 1.4x [-0.038, +0.226]: neither holds."
        ),
        consequence=(
            "Broad trend breaks mean a rougher next quarter, not a coming bear market: the "
            "gauge reads turbulence under way. Oil shocks and contagion do not foretell falls "
            "on this history. None of the three is a reason to change a book."
        ),
        record="docs/research/2026-12-19-risk-and-liquidity-gauges/README.md",
    ),
    Finding(
        measured_on=date(2026, 12, 19),
        about="indicators",
        question=(
            "Does liquidity drive risk-on — global liquidity, net liquidity, the Fed's balance "
            "sheet, M2 growth or credit growth rising, a dollar below its 200-session average, "
            "or a falling real yield, against SPY minus IEF over the next 60 sessions?"
        ),
        answer="no — none of seven, not even alongside",
        evidence=(
            "Weekly 1992/2003-2026, ON minus OFF: global liquidity -1.22pp, net liquidity "
            "-0.97pp, Fed balance sheet -2.01pp [90%: -4.81, -0.02] (the wrong way), M2 +0.46pp, "
            "credit +0.29pp, weak dollar +1.54pp [-0.09, +3.37] (closest, both halves), real "
            "yield falling -0.64pp and a 10% fall 16.8% vs 13.4%. Over the SAME 13 weeks no "
            "gauge's rise goes with equities beating bonds."
        ),
        consequence=(
            "On this history liquidity does not foretell, nor accompany, the move from bonds "
            "to equities; the Fed's balance sheet grows in crises, after the fall. Do not "
            "read a liquidity rise as a risk-on signal or propose a liquidity tilt."
        ),
        record="docs/research/2026-12-19-risk-and-liquidity-gauges/README.md",
    ),
    Finding(
        measured_on=date(2026, 12, 19),
        about="rule",
        question=(
            "Would a market-priced season dial — S&P/oil and Treasuries/gold against 7-year "
            "averages, with Charles Gave's asset map (SPY 60/GLD 40, SPY 60/IEF 40, GLD "
            "40/cash 60, IEF 100) — do better than the stack?"
        ),
        answer="no — not distinguishable",
        evidence=(
            "1999-2026, same fill, 23 bps: dial 9.38% a year, Sortino 1.032, maxDD -22.6%; "
            "stack 10.18%, 1.154, -15.3%; trend baseline 9.51%, 1.055. Dial minus stack "
            "-0.123 [90%: -0.444, +0.311]. The dial keeps its label 12 months later in 70% of "
            "months (7-year averages), against 8-13% for the detector's quadrants."
        ),
        consequence=(
            "A slower, more decisive season label does not allocate better: the dial is as "
            "good as the stack within noise, with a deeper drawdown. Do not propose replacing "
            "the credit-spread/slope signal by a season dial."
        ),
        record="docs/research/2026-12-19-cadran-and-meta-regimes/README.md",
    ),
    Finding(
        measured_on=date(2026, 12, 19),
        about="indicators",
        question=(
            "Is the era — bonds hedging equities (3-year stock-bond correlation below 0) or "
            "not, the policy rate below 1% or not — a meta-regime that, read live, makes a "
            "regime's past winner among SPY, IEF, GLD and cash win again?"
        ),
        answer="no — equal weight still beats it",
        evidence=(
            "Walk-forward 2001-2026, 23 bps, against 25% each (Sortino 1.252): correlation era "
            "0.761 with the label, 0.775 alone (-0.48 [90%: -1.13, +0.04]); zero-rate era "
            "0.598 and 0.458 (-0.79 [-1.30, -0.29]); negative on both sub-periods."
        ),
        consequence=(
            "The rankings that differ between eras do not become predictable by reading the "
            "era live. Do not propose an era-conditioned asset ranking."
        ),
        record="docs/research/2026-12-19-cadran-and-meta-regimes/README.md",
    ),
    Finding(
        measured_on=date(2026, 12, 19),
        about="rule",
        question=(
            "Would a quadrant read on the economy's speed (growth composite above 100, CPI "
            "above 2.5%) instead of its acceleration — never uncertain — allocate better than "
            "the stack, with Charles Gave's asset map?"
        ),
        answer="no — about 3 points a year less",
        evidence=(
            "1993-2026, same fill, 23 bps: speed 7.14% a year, Sortino 0.721, maxDD -18.7%; "
            "acceleration (the detector) 6.51%, 0.728; stack 10.32%, 1.126, -15.3%. Speed "
            "minus stack -0.404 [90%: -0.731, +0.008]; it loses to the trend baseline "
            "[-0.645, -0.059]; speed minus acceleration -0.013, the same."
        ),
        consequence=(
            "A quadrant that always answers is clearer to read, not better to allocate on: "
            "by speed or by acceleration, the macro quadrant trails the credit-spread/slope "
            "signal. Do not propose allocating on the quadrant, whichever way it is read."
        ),
        record="docs/research/2026-12-19-speed-quadrant/README.md",
    ),
    Finding(
        measured_on=date(2026, 12, 20),
        about="indicators",
        question=(
            "Is S&P 500 / oil (SPY/WTI) above its 7-year median a growth indicator — does it "
            "go with, or foretell, US output growth and unemployment?"
        ),
        answer="no — neither coincident nor leading",
        evidence=(
            "1998-2026, 337 months, STRONG minus WEAK: industrial production y/y now -0.06pp "
            "[90%: -1.91, +2.09], 12 months later +0.00pp [-2.22, +2.08]; unemployment change "
            "next 12 months -0.37pp [-1.13, +0.41]; halves change sign. Oil alone: cheap oil "
            "goes with WEAKER output now (-2.3pp [-4.6, -0.7]), since oil falls in recessions."
        ),
        consequence=(
            "On 1999-2026 the ratio says nothing of output or unemployment. Over 1953-2026 it "
            "does go with recessions (see the 70-year finding), no better than the S&P alone."
        ),
        record="docs/research/2026-12-20-spy-oil-growth/README.md",
    ),
    Finding(
        measured_on=date(2026, 12, 20),
        about="indicators",
        question=(
            "Does the US oil bill as a share of GDP (WTI x 20 mb/d / nominal GDP) foretell "
            "growth — above 5%, up 1 point in 12 months, or at its 36-month high?"
        ),
        answer="no — none of the three readings",
        evidence=(
            "1993-2026, 12 months later, flagged minus not: above 5% (10 months, none after "
            "2013) industrial production y/y -9.7pp [90%: -14.3, +2.0]; at a 36-month high "
            "-2.6pp [-6.0, +0.5], unemployment +0.6pp [-0.3, +1.5], halves differ; up 1 point "
            "-2.5pp [-6.7, +2.1]. Today 1.9%, median 2.1%. A high bill goes with stronger "
            "output NOW (+2.4pp [+1.1, +3.8]): demand lifts oil."
        ),
        consequence=(
            "The oil bill rises with growth before it hurts it, and its one damaging level "
            "(2008) is a single episode. Do not read a rising oil bill as a growth warning; "
            "above 5% of GDP it is a hypothesis, not a measurement."
        ),
        record="docs/research/2026-12-20-oil-bill-share/README.md",
    ),
    Finding(
        measured_on=date(2026, 12, 20),
        about="indicators",
        question=(
            "Over 1953-2026, does S&P 500 / oil below its 7-year mean (Charles Gave's growth "
            "axis) SEE recessions, with almost no false signal, better than the S&P alone?"
        ),
        answer="coincident yes; not better than S&P",
        evidence=(
            "887 months, 11 NBER recessions. WEAK minus STRONG: months in recession +19.5pp "
            "[90%: +8.0, +32.5], industrial production y/y -2.6pp [-4.3, -0.9], both halves. "
            "Against the S&P alone -0.04 [-0.22, +0.13]. 4 false spells in 10 (2013, 2022-23); "
            "7 of 11 recessions seen (missed 1953, 1957, 1960, 2020). As an equity exclusion "
            "rule: 11.1% a year, max drawdown -26% against -49% held; a 10-month trend rule "
            "12.0%, -19%."
        ),
        consequence=(
            'It describes the cycle at the time, as Gave says ("we predict nothing"); it '
            "neither foretells growth nor beats the S&P's own trend. Read it as a coincident "
            "label, never as a lead or as an allocation rule beside the trend overlay."
        ),
        record="docs/research/2026-12-20-gave-growth-axis-long/README.md",
    ),
    Finding(
        measured_on=date(2026, 12, 20),
        about="indicators",
        question=(
            "Over 1975-2026, does 10-year Treasuries / gold below its 7-year mean (Charles "
            "Gave's money axis) describe inflation, better than gold alone, and does his "
            "four-quadrant dial (S&P, gold, cash, bonds) allocate better than plain mixes?"
        ),
        answer="coincident yes; not better than gold",
        evidence=(
            "622 months. PRINTED minus SOLID: CPI y/y +2.0pp [90%: +0.4, +3.5], both halves; "
            "its 12-month change -0.2pp [-1.1, +0.6]; real bill rate 2.0pp lower. Against gold "
            "alone +0.24 [-0.19, +0.74]. 2 false spells in 5. Dial 9.69% a year, max drawdown "
            "-26.0%; 60/40 10.06%, -27.0%; the four equally 7.55%, -13.0%."
        ),
        consequence=(
            "It labels the inflation LEVEL and negative real rates at the time, not their "
            "turns, and gold's own trend says as much. Read it as a coincident label; do not "
            "propose the dial as an allocation: it is a 60/40 with a lower return."
        ),
        record="docs/research/2026-12-20-gave-money-axis-long/README.md",
    ),
    Finding(
        measured_on=date(2026, 12, 20),
        about="indicators",
        question=(
            "Which reading, dated when it was knowable, sees a US recession first with few "
            "false alarms: the Sahm rule, jobless claims, the Baa credit spread, or the S&P "
            "against its 7-year median?"
        ),
        answer="none qualifies; Sahm closest",
        evidence=(
            "1960-2026, 9 recessions, median months after the start: Sahm 3 (false 2 of 14, "
            "missed the two-month 2020 recession by one month); claims -2.5 (false 6 of 16); "
            "credit 0 (false 7 of 22); S&P below its 7-year median missed 5 of 9. The NBER "
            "announced 3-11 months after the start (median 6). Curve inverted before 7 of 9, "
            "4 of 13 spells false."
        ),
        consequence=(
            "A recession is seen from unemployment about 3 months in, not from equity or oil "
            "prices; claims and credit react earlier but cry wolf a third of the time. Do not "
            "read the S&P against a multi-year average as a recession signal."
        ),
        record="docs/research/2026-12-20-recession-detectors/README.md",
    ),
    Finding(
        measured_on=date(2026, 12, 22),
        about="indicators",
        question=(
            "When the non-bank lenders (BDCs and private-credit managers) or the banks fall "
            "(20% under their 1-year high and under both trend lines), does the next domino "
            "follow within a year: banks, then the Baa credit spread, then the Sahm rule?"
        ),
        answer="no link established; it stops early",
        evidence=(
            "2006-2026: lenders -> banks 5/6 (base rate 0.61, p 0.25); banks -> credit 5/7 "
            "(base 0.38, p 0.074, median 66 days); credit -> Sahm 2/7 (2008, 2020). XLF -> "
            "credit 7/8 from 2000 (p 0.002, a secondary link). HYG's median further fall after "
            "a bank fall -7.6% against -5.4% on any day; worse than -20% only in 2008 and 2020."
        ),
        consequence=(
            "A fall of lenders and banks is a risk-off that the credit spread joins within "
            "weeks, not a forecast of a 2008: the economy followed in 2 of 7. Do not read a "
            "lender or bank fall as a systemic crash under way; the stack's credit spread "
            "already reads the systemic leg."
        ),
        record="docs/research/2026-12-22-lender-dominoes/README.md",
    ),
    Finding(
        measured_on=date(2026, 12, 26),
        about="rule",
        question=(
            "Should 10 points of the tight-flat book's gold (SPY 60 / GLD 40) go to "
            "commodities, crude oil or energy equities, always or only during an oil shock?"
        ),
        answer="no — not distinguishable, all behind",
        evidence=(
            "Sortino against the stack: DJP -0.040 [90%: -0.079, -0.001] and -0.39pp a year "
            "(1993-2026); USO -0.071 [-0.174, +0.021]; XLE -0.019 [-0.084, +0.048]; DJP only "
            "in an oil shock -0.003, on 9 decisions. Monthly correlation with SPY 2006-2026: "
            "GLD 0.09, DJP 0.43, USO 0.33, XLE 0.61; in SPY's worst tenth of months GLD "
            "+1.8%, DJP -4.6%, USO -9.9%."
        ),
        consequence=(
            "Commodities and oil diversify the S&P less than gold does and fall with it. Do "
            "not propose them in gold's place, nor on a geopolitical oil shock, without new "
            "data. The history holds no 1973 or 1979, so it cannot price that insurance."
        ),
        record="docs/research/2026-12-26-commodity-sleeve/README.md",
    ),
)

_HEADINGS = {
    "rule": "about the rule",
    "corpus": "about the lighthouses",
    "indicators": "about the indicators",
}


# THE RECENT ONES IN FULL, THE OLDER ONES BY THEIR CONCLUSION (owner,
# 2026-11-17). At 33 findings the section was a fifth of the Worker's context,
# printed whole every week whatever the market was doing. What keeps the Worker
# from raising a settled question again is the answer and what follows from it;
# the question and the figures of an older finding are in its record.
FULL_FINDING_DAYS = 21


def describe_findings(
    findings: tuple[Finding, ...] = FINDINGS, today: date | None = None
) -> list[str]:
    """The findings as prompt lines, the rule's first, each with its date: those
    measured in the last `FULL_FINDING_DAYS` with their question and figures,
    older ones as their answer and consequence."""
    if not findings:
        return []
    today = today or date.today()
    lines = [
        "WHAT STRUCTURAL TESTS ALREADY ANSWERED — questions about the rule, the "
        "lighthouses and the indicators that are not a setting of the rule, each put to a "
        "protocol written before its figures. They weigh as much as the settings above. "
        "Before you call a part of the rule its weak link, or propose one of these repairs, "
        "read here: the question may have been asked and answered. Do not raise one again "
        f"without saying what new data, or what different mechanism, yours brings. Findings "
        f"older than {FULL_FINDING_DAYS} days are given by their conclusion; their figures "
        "are in their record.",
    ]
    for about, heading in _HEADINGS.items():
        selected = sorted((f for f in findings if f.about == about), key=lambda f: f.measured_on)
        if not selected:
            continue
        lines.append(f"  {heading}:")
        for finding in selected:
            if (today - finding.measured_on).days <= FULL_FINDING_DAYS:
                lines += [
                    f"    [{finding.measured_on.isoformat()}] {finding.question}",
                    f"      ANSWER: {finding.answer.upper()}. "
                    f"{headline_evidence(finding.evidence)}",
                    f"      SO: {finding.consequence}",
                ]
            else:
                lines.append(
                    f"    [{finding.measured_on.isoformat()}] {finding.answer.upper()}: "
                    f"{finding.consequence}"
                )
    return lines


# THE HEADLINE FIGURES, NOT THE WHOLE TABLE (owner, 2026-11-03: trim the
# context). The full evidence is in the record each finding names; the Worker
# needs enough of it to quote the result right.
EVIDENCE_CHARS = 220


def headline_evidence(evidence: str) -> str:
    """`evidence` cut to about `EVIDENCE_CHARS`, the sentences that carry figures
    kept first, then the others while they fit, in their own order; an
    ellipsis marks the cut. A first figure-bearing sentence longer than the
    budget is cut at a word."""
    if len(evidence) <= EVIDENCE_CHARS:
        return evidence
    sentences = re.split(r"(?<=[.;])\s+", evidence)
    # A measured figure: a decimal, a percentage or a count of n/m.
    figured = [
        i for i, sentence in enumerate(sentences) if re.search(r"\d\.\d|\d%|\d/\d", sentence)
    ]
    order = figured + [i for i in range(len(sentences)) if i not in figured]
    kept: list[int] = []
    for i in order:
        if sum(len(sentences[j]) + 1 for j in kept) + len(sentences[i]) <= EVIDENCE_CHARS:
            kept.append(i)
    if not kept or (figured and not set(kept) & set(figured)):
        return sentences[order[0]][:EVIDENCE_CHARS].rsplit(" ", 1)[0] + " …"
    return " ".join(sentences[i] for i in sorted(kept)) + " …"
