# RepoPulse | Predicting time to first pull request review

Can opening metadata help an engineering team anticipate long waits for external review? This reproducible regression study uses 3,688 public pull requests from scikit-learn/scikit-learn. The result is a research demo, unsuitable for promising review times or evaluating individual engineers.

![Dashboard](preview.png)

## Try it

Open **static/index.html** in a modern browser. No server, GitHub token or installation is needed for archived examples. Click **Try another** for held-out PRs or change an input and recalculate. The model runs in JavaScript using the exported support vectors. The FastAPI service independently provides matching inference for integrations.

For a PR outside the snapshot the browser can request current metadata from the public GitHub API for this repository only. Requests can fail due to network or rate limits. Current diff counts can differ from opening counts. Supply the original counts and prior history manually in this case. This is a scenario, not a verified live forecast. No automatic refresh or support for other repos.

## Run locally

Python 3.12. From the extracted project directory on Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

On macOS or Linux use python3.12 -m venv .venv and .venv/bin/python for the following commands. Open http://127.0.0.1:8000 and http://127.0.0.1:8000/docs. Load only trusted joblib artifacts. The included artifact was trained from data/pr.csv. To build it yourself run python train.py before starting the service.

Docker option (requires Docker, not tested in the development environment):

```sh
docker build -t repopulse .
docker run --rm -p 127.0.0.1:8000:8000 repopulse
```

The static directory can also be hosted by itself. The API is a local demo without authentication or rate limits. Add access controls and operational monitoring before exposing it.

## API

- GET /api/health and /api/report
- GET /api/pr?url=https://github.com/scikit-learn/scikit-learn/pull/32058 performs an exact local lookup. 404 for unavailable PRs.
- POST /api/predict accepts this JSON (Monday is day 0, time in UTC).

```json
{"added":14,"removed":8,"files":1,"commits":1,"prior":1,"day":5,"hour":13}
```

The response includes 95.95 predicted hours for this example and grouped reference differences. Each difference equals the original forecast minus the forecast after replacing a group with training medians or Tuesday noon UTC. These differences overlap. They are neither additive contributions nor causal effects.

## Data and target

Source: [ClickHouse public playground](https://play.clickhouse.com/) github_events table, via events.sql, plus a small [GitHub REST](https://docs.github.com/en/rest/pulls/reviews) audit. Opening window 2023-01-01 through 2025-08-31 UTC. Seven additional observation days. The fixed CSV contains only derived numeric fields with PR number and event timestamp. No titles, comments, tokens or account names. Public identifiers can still be linked to source PRs. Review source terms before redistributing.

- Start at the archived opened event. Drafts are included. Ignore reviews from the opener and logins ending in [bot] or -bot. This heuristic cannot guarantee the reviewer is human.
- End at the earliest recorded external submitted review event (approved, changes requested or commented). Issue comments do not count.
- Target = min(elapsed hours, 168). No recorded review within seven days gets 168, including closures and archive gaps. This models a bounded wait, not the uncapped time conditional on eventual review. The displayed timestamp is measured from opening, not now.
- Predictors are opening additions, deletions, files, commits, earlier observed openings by author since 2023, UTC weekday and hour. Derived features include log counts, zero history, weekend, hour sin/cos and one-hot weekdays. No final diff, eventual comments, target or close/merge timestamps enter X. Earlier observed PR counts are updated online and need no future outcomes.
- Author history is truncated in 2023. Deleted accounts, missing events, drafts, automated reviewers, large diffs and repository policy changes can bias outcomes. See [monthly EDA](EDA.md).

## Evidence

Three expanding-window validation folds start in January, May and September 2024, ending on May 1, September 1 and December 25 respectively (exclusive). Remove seven days before each validation and final test boundary from training to let outcomes mature. Fit scaling inside each fold. Selection metric is mean fold MAE. Predicted values clipped to [0,168]. Eight regressors and two constant baselines, with 20 total settings. See data/report.json for every trial, slice and residual bias. Hyperparameters were selected before testing.

Final fit uses 2,966 rows through December 24, 2024. 13 rows in the final gap. 709 test PRs January–August 2025.

|Model|Validation MAE (h)|Test MAE (h)|Test R²|
|---|---:|---:|---:|
|Training median|64.78|74.00|−0.4978|
|RBF SVR, C=10|57.57|59.52|−0.0635|
|Random forest, depth 6|60.07|59.99|0.1491|

SVR improves held-out MAE by 19.6% against the median. Negative R² means it loses in squared error to the test-set mean. The forest is competitive and has lower RMSE. No claim of superiority beyond these windows. In particular, 306/709 test observations hit the cap. For those, SVR underestimated by 92.88 h on average. The result is not ready for an SLA or staffing decision.

**Source audit.** data/audit.json compares six late-August PRs against GitHub REST. For #32058 the first archive wait is 114.494 h while REST gives 46.744 h. Reasons may include incomplete events and differences between event timestamps and review submission times. This small convenience sample is not a population error rate. Next priority is to reconcile labels across a stratified sample of months, collect verified opening snapshots with complete review follow-up, then re-evaluate on a fresh future window. Do not tune to the reported test.

## Reproduce

1. Optional refresh with python collect.py (requires curl and access to the public playground). For exact results keep the bundled snapshot. The upstream database can change. The collector temporarily uses pseudonymous actor IDs and emits the CSV plus SQLite.
2. python eda.py and python train.py rebuild diagnostics and model from CSV. Fit may take several seconds.
3. python export.py rebuilds static/index.html for the bundled SVR selection. A different winning model needs a matching browser exporter and updated copy. Restart the API after retraining.
4. python -m unittest -v runs six checks. Optional UI smoke test: install playwright, run python -m playwright install chromium and python browser_test.py. Set CHROME_PATH for an existing executable. Tests on the fixed snapshot check archived URLs, manual changes, Python/JS parity and desktop/mobile widths.
5. Optional online spot check: python audit.py 32058 32059 32054 32056 32057 32060

## Code map

```mermaid
flowchart TD
  A[GitHub events] --> B[collect.py]
  B --> C[CSV and SQLite]
  C --> D[train.py]
  D --> E[Model and report]
  E --> F[FastAPI]
  E --> G[Browser export]
  C --> G
  C --> F
```

In the notebook-free workflow, start with collect.py for target construction, model.py for feature definitions and train.py for temporal validation. Then inspect app.py, export.py and ui.html.

## Related work

[BuildSense](https://github.com/aliraza-ai-dev/buildsense) examines waiting time for automated workflows in the same repository.
