# Treasury concepts

## What a bank treasury does

Customers can usually withdraw deposits at short notice, while mortgages and business loans are repaid over years. That mismatch is how banks make money and also how they run out of cash. Treasury manages the gap: it holds a buffer, plans funding, and steers capital.

Two different problems are easy to confuse:

- **Liquidity:** can the bank pay what is due today?
- **Capital:** can the bank absorb losses?

A bank can have plenty of one and too little of the other.

## Liquidity coverage ratio (LCR)

**Question it answers:** if a severe stress lasted 30 days, is there enough ready cash?

**Everyday version:** you expect $500 of bills this month that your income will not cover, and you have $670 in savings. You are covered 1.34 times, or 134%.

```text
LCR = high-quality liquid assets / total net cash outflows over 30 days
```

| Part | Meaning |
|---|---|
| High-quality liquid assets (HQLA) | Cash, central bank reserves, and bonds that sell quickly with little loss |
| Cash outflows | Money expected to leave. Each deposit type gets a run-off rate set by the regulator |
| Cash inflows | Money expected to arrive, such as loan repayments. The amount counted is normally capped at 75% of outflows |
| Net cash outflows | Outflows minus inflows |

The usual minimum is 100%. The **surplus**, HQLA minus net outflows, shows the same thing in dollars.

Worked example, Group at 30 June 2026:

```text
Net outflows = 740.1 - 205.6 = 534.5     (US$ billions)
LCR          = 713.7 / 534.5 = 133.5%    (published as 134%)
Surplus      = 713.7 - 534.5 = 179.2
```

**Why the business cares:** a low LCR is a warning sign. A very high one has a cost, because liquid assets usually earn less than loans.

## Net stable funding ratio (NSFR)

**Question it answers:** over a full year, are long-term assets paid for with money that will stay?

**Everyday version:** buying a house with a credit card works until the bill arrives. NSFR checks that the bank is not doing that.

```text
NSFR = available stable funding / required stable funding
```

Available stable funding weights each funding source by how likely it is to stay. Required stable funding weights each asset by how hard it is to sell. The usual minimum is 100%.

LCR looks at 30 days and NSFR looks at one year, so they should be read together.

## What moved a ratio

**Question it answers:** LCR fell by 6 points. Was that the buffer, the need for cash, or both?

**Everyday version:** your savings went up, but your bills went up more. You want to know how much each one mattered.

Change one part at a time and see what the ratio does. The catch is that the order matters a little: changing savings first gives a slightly different split from changing bills first. This project averages both orders, so neither part is favoured and nothing is left unexplained.

```text
Effect of liquid assets = change in HQLA x average of (1 / old net outflows, 1 / new net outflows)
Effect of net outflows  = change in (1 / net outflows) x average of (old HQLA, new HQLA)
```

Group LCR, June 2025 to June 2026:

| Driver | Change | Effect on LCR |
|---|---|---|
| Liquid assets | +US$35.6bn | +7.0 points |
| Cash outflows | +US$70.7bn | -19.0 points |
| Cash inflows | +US$21.7bn | +5.8 points |
| **Total** | | **-6.1 points** |

The total is -6.1 rather than the published -6 because it uses the underlying amounts, not the rounded ratios. The rows may not add exactly, because each is rounded.

This is arithmetic, not cause. It shows which figure moved the ratio, not why that figure changed.

**Points and percent.** A fall from 140% to 134% is 6 percentage **points**. It is also a 4.3 **percent** fall. The project always reports ratio changes in points.

## Stress testing

**Question it answers:** how much worse could things get before the buffer is no longer enough?

**Everyday version:** you have $670 saved and $500 of bills. What if the bills were 20% higher and your savings were worth 10% less? You would have $603 to cover $600. You would just about manage.

```text
Stressed HQLA         = HQLA x (1 - reduction)
Stressed net outflows = net outflows x (1 + increase)
Stressed LCR          = stressed HQLA / stressed net outflows
```

Each shock stands for something real:

- **Higher net outflows:** more depositors withdraw, companies draw on credit lines, or expected repayments do not arrive.
- **Lower HQLA:** bond prices fall, or some assets stop counting as high quality.

**Break-even points** turn the question round. Instead of choosing a shock, they find the one that brings LCR to exactly 100%. This is a simple form of reverse stress testing.

```text
Outflow break-even = HQLA / net outflows - 1        = 33.5%
HQLA break-even    = 1 - net outflows / HQLA        = 25.1%
```

The two differ because they are percentages of different amounts. Both describe the same US$179bn surplus.

### How the scenarios were chosen

- **Another year like the last** uses a 10% rise because net outflows rose 10.1% from June 2025 to June 2026.
- **Mild, moderate and severe** are evenly spaced steps: 10% and 5%, then double, then triple.
- **Market shock** moves the buffer alone, to show its effect separately.

They are round numbers chosen to be easy to follow. They are not calibrated to any past crisis, and no probability is attached to them.

### Assumptions

1. The starting point is the published 12-month average, not the position on one day.
2. Each shock applies evenly. All types of deposit and all types of asset are hit by the same percentage.
3. The two shocks are independent. In a real crisis, one often makes the other worse.
4. Everything happens at once. There is no day-by-day path.
5. Nobody reacts. The bank does not borrow, sell other assets, slow lending or use central bank facilities.

### Limitations

- **The LCR already contains a stress.** These are shocks on top of a severe scenario, so the result is not the LCR a bank would report in ordinary times.
- **Below 100% does not mean failure.** The buffer exists to be used, and regulators allow for that in a real stress. Here, 100% is a reference line.
- **Entity results are not predictions.** Applying one shock to every entity ignores how different their customers and markets are.
- **Group results assume the surplus can be used where it is needed.** In practice cash can be trapped in one country, although HSBC's Group figure already removes liquidity that cannot be freely transferred.
- **This is not a regulatory calculation** and not an official HSBC model.

## Capital ratios

**Question they answer:** how large a loss could shareholders absorb before depositors are at risk?

```text
CET1 ratio          = CET1 capital / risk-weighted assets
Tier 1 ratio        = Tier 1 capital / risk-weighted assets
Total capital ratio = total capital / risk-weighted assets
Leverage ratio      = Tier 1 capital / total exposure, with no risk weights
```

Risk-weighted assets count risky loans more heavily than safe ones. The leverage ratio ignores those weights, so it acts as a backstop if the weights are wrong.

Capital ratios are context in this project. The stress engine will change liquidity only.

## Group and entity figures

The Group LCR is not an average of the entity LCRs, and the entity amounts do not add up to the Group amount. Cash in one country cannot always be moved to another. HSBC therefore removes liquidity that is not freely transferable before calculating the Group ratio.

At 30 June 2026 the entities held US$867bn of HQLA, while US$714bn counted towards the Group LCR (Interim Report 2026, p. 73).

Entity LCRs follow local rules, except for the UAE branch, which uses the UK regulator's (PRA) basis. Entity NSFRs all use PRA rules. Compare entity LCRs with care.

## Comparability

- **Averages.** LCR is an average over the preceding 12 months and NSFR over the preceding four quarter-ends. A sudden change appears slowly.
- **A method change.** HSBC enhanced its liquidity consolidation process in the second quarter of 2024. Because the ratios are averages, the effect fed in gradually. HSBC puts the effect by June 2025 at about 5% on LCR and 10% on NSFR, and says it was the main reason for the year-on-year rise (Pillar 3 at 30 June 2025, p. 4, note 2). The note does not say whether these are percentages or percentage points.
- **How this project treats it.** June 2025 onwards is used as the main trend window. This is the project's own judgement: by then, the 12-month averages mostly cover the period after the change. Earlier quarters are shown with a warning.
