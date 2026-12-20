# 13 · Evidence search and citations

**Lesson 75** · Build the retrieval and evidence checks behind a policy assistant. A local handbook supplies the exact sentences returned to employees. No model, network, API key or package download is needed.

## Run a search

Use Python 3.10 or later in this folder. Save the files together in UTF-8.

```sh
python3 app.py --demo
python3 app.py --test
python3 app.py --ask "hotel Jaipur"
python3 app.py --ask "audit committee" --role finance
python3 app.py --ask "audit committee" --role staff
```

The demo ends with `Correct decisions = 7/7`. The tests report `OK`. Look for source T4 and the ₹1,000 limit in the first query. Finance sees F7. Staff receives `No supporting passage`.

## Follow the decision

Each record in `handbook.json` has a unique ID, an audience and English and Hindi passages. Choose the passage language with `--lang en` or `--lang hi`. Staff can read public passages. Finance can also read its own passages. These roles are simulations that you select locally.

The ranker filters unauthorized text before counting words. It weights rare terms more heavily, then divides matched weight by total query weight. A score below 0.6 causes abstention. Equal scores sort by ID. Before display the program checks that the quoted text still matches the permitted source. Invalid roles, empty questions and duplicate IDs fail validation.

Exact quotes make citations easy to inspect. Word overlap can miss paraphrases or select irrelevant facts. These seven examples measure top-result and abstention decisions on a tiny fixture. Production needs authenticated identities, current document versions, an index and independent relevance testing.

## Extend it

1. Add one bilingual policy and two labeled queries. Keep the original seven decisions correct and reach 9/9.
2. Add an expiry date and test a policy immediately before and after expiry. The old passage must disappear from search and verification.
3. Run the same labeled queries at thresholds 0.4 and 0.8. Report incorrect matches and missed answers separately.
