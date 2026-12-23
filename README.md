# Market Lab scores

`review.txt` is written each weekday evening by an AI (Claude) after it has read the news. The app Market Lab reads it. It holds opinions as numbers, for a practice game with no real money. It is not investment advice.

Each line: force | score for Turkish stocks | score for the lira | reason | source. Scores run from -100 (very bad) to 100 (very good). A score may move by 15 points a day at most, and the app enforces that too. Two more lines hold official figures, `fact | rate | 36` (policy rate of the central bank, %) and `fact | inflation | 30.08` (yearly consumer inflation, %). `check.py` checks the file. The history of this repository is the record of past reviews.

`trader.txt` holds Claude's calls for the AI trader in the same app: for 12 perpetual futures at Gate, how likely (30 to 70%) each one stands higher after so many days, with a reason and a source. The app turns them into long and short positions with made-up money. Nothing here is an order, and nothing is sent to an exchange. `check_trader.py` checks the file.

Line: call | market | odds that it stands higher, % | days | reason | source.

`sheet.py` prepares what Claude reads before: public prices of Gate, what fixed rules make of them, headlines grouped by story with what the markets did since, and the record of the calls so far. A workflow puts the newest sheet on the branch `sheet`.
