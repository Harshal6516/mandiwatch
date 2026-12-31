# Model card: the MandiWatch price-jump forecast

**In one line:** on each Monday it gives the chance that a mandi's price of tomato, onion or potato
will jump by over 30% within 14 days. It beats guessing for all three foods, but passed our own test
for potato only, and it saved no provable money.

| | |
|---|---|
| Model | LightGBM, one model for all three foods, 22 inputs, 200 trees of 15 leaves |
| Also gives | A price range for 7, 14 and 28 days ahead, meant to hold 8 prices in 10 |
| Learns from | Daily mandi prices from 2015, always from days whose outcome was known by then |
| Tested on | 80 Mondays, 1 January 2024 to 7 July 2025: 6,128 forecasts in 50 mandis |
| Code | [mandiwatch/model.py](mandiwatch/model.py), [mandiwatch/final.py](mandiwatch/final.py) |

## What it is for

Learning, and replaying past weeks on the [web page](docs/index.html). It is **not** live, and it is
not advice to buy, sell or store food.

## What counts as a jump

The price goes over 30% above the last 7 days' average within 14 days. It must show in the middle of
3 reports in a row, so one strange price does not count. There is no forecast when a mandi reported
fewer than 3 prices that week.

## What it looks at

Recent price changes in the mandi, its state and India, last year's change at the same time, how much
the price swings, the time of year, the next festival and the main harvest months. Every input is
known on the day of the forecast.

## Results

All choices were made on 2020 to 2023. The test on 2024 and 2025 was then run once.

PR-AUC says how well the risky weeks are ranked. It goes from 0 to 1, and higher is better.

| Food | Guessing | Month and mandi averages | LightGBM | Lead over the averages on quiet days | Verdict |
|---|---|---|---|---|---|
| Tomato | 0.262 | 0.460 | 0.574 | +0.072 (-0.045 to +0.192) | does not pass |
| Onion | 0.078 | 0.123 | 0.242 | +0.080 (-0.003 to +0.200) | does not pass |
| Potato | 0.045 | 0.104 | 0.287 | +0.153 (+0.081 to +0.219) | passes |

The pass rule was written before the test: beat the averages on all days **and** on quiet days, with
the whole 90% range above 0. Quiet days are those before a rise has begun. The scores in the table
are for all days, and on those LightGBM beats the averages for all three foods.

| Food | Alarms, at a chance of 1 in 3 or more | Alarms that were right | Jumps caught | Prices inside the range |
|---|---|---|---|---|
| Tomato | 655 | 50% | 62% of 529 | 83% to 88% |
| Onion | 86 | 37% | 20% of 160 | 81% to 84% |
| Potato | 16 | 44% | 8% of 93 | 84% to 85% |

## Where it loses

- **Potato passes, but it is a poor alarm.** It caught 7 of 93 jumps.
- **Simpler was as good or better.** Logistic regression beat it for tomato and was level for onion
  and potato. LightGBM stays the main model because that was decided before the test.
- **Chronos-3, a ready-made model, beat it for onion.** It may have seen part of the test period.
- **It is too sure about onion.** Chances of 20% to 33% came true 14% of the time.
- **It saved no provable money** for a canteen that buys a week early, if 5% of that food spoils:
  0.7% of the bill for tomato (-0.6% to +2.1%), and nothing for onion or potato. This test used its
  own, higher alarm levels, chosen on 2020 to 2023, and never bought onion or potato early.

## What it cannot do

- **See supply or policy.** It does not know how much food reached the mandi, or about export bans,
  stock limits or other sudden decisions.
- **Tell a dearer potato from a different one.** In 2020 to 2023, potato prices jumped on 10% of the
  454 Mondays when the varieties reported had changed, against 6% of the other Mondays in the same
  mandis. Some jumps may be a change of variety. This is a link, not proof, and its effect on the
  potato result above was not measured.
- **Use the weather.** Rain at the mandi was tested on 2020 to 2023 and did not help. Rain where the
  crop grows was not tested.
- **Speak for other places or foods.** It learned from the 30 mandis per food that report most often.
- **Judge silent weeks.** Outcomes are known only where a mandi reported. About 15% of mandi-Mondays
  had no forecast or no known outcome, and one mandi, Sanwer, had none scored.
- **Run today.** Mandi data is incomplete from September 2025.

## Before anyone relies on it

Test it again on new months, with no change to the model. Logistic regression should be tested
beside it: it beat the averages for all three foods, but we noticed that only after the test.

Every number, and the command behind it, is in [RESULTS.md](RESULTS.md).
