# Market Lab scores

`review.txt` is written each weekday evening by an AI (Claude) after it has read the news. The app Market Lab reads it. It holds opinions as numbers, for a practice game with no real money. It is not investment advice.

Each line: force | score for Turkish stocks | score for the lira | reason | source. Scores run from -100 (very bad) to 100 (very good). A score may move by 15 points a day at most, and the app enforces that too. Two more lines hold official figures, `fact | rate | 36` (policy rate of the central bank, %) and `fact | inflation | 30.08` (yearly consumer inflation, %). `check.py` checks the file. The history of this repository is the record of past reviews.
