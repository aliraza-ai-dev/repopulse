from pathlib import Path
import json, sqlite3, joblib
import numpy as np
from sklearn.linear_model import Ridge, Lasso, LinearRegression, ElasticNet
from sklearn.tree import DecisionTreeRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.svm import SVR
from sklearn.neighbors import KNeighborsRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.dummy import DummyRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from collect import database, ROOT, WEEK
from model import *

D = ROOT / "data"


def stamp(x):
    return int(datetime.fromisoformat(x).replace(tzinfo=timezone.utc).timestamp())


def candidates():
    yield "Median", "training median", DummyRegressor(strategy="median")
    yield "Mean", "training mean", DummyRegressor()
    yield "Linear", "OLS", LinearRegression()
    for a in [0.1, 1, 10]:
        yield "Ridge", f"α={a}", Ridge(alpha=a)
        yield "Lasso", f"α={a}", Lasso(alpha=a)
        yield "Elastic Net", f"α={a}, ratio=0.5", ElasticNet(alpha=a)
    for a in [15, 60]:
        yield "KNN", f"k={a}", KNeighborsRegressor(a)
    for d in [3, 6]:
        yield "Decision tree", f"depth={d}", DecisionTreeRegressor(
            max_depth=d, min_samples_leaf=20, random_state=42
        )
        yield "Random forest", f"depth={d}", RandomForestRegressor(
            max_depth=d, n_estimators=80, min_samples_leaf=10, random_state=42, n_jobs=1
        )
    for c in [10, 100]:
        yield "SVR", f"RBF, C={c}", SVR(C=c)


def split(ts, start, end):
    return ts < stamp(start) - WEEK, (ts >= stamp(start)) & (ts < stamp(end))


def metrics(y, p):
    return dict(
        mae=round(mean_absolute_error(y, p), 3),
        rmse=round(mean_squared_error(y, p) ** 0.5, 3),
        r2=round(r2_score(y, p), 4),
    )


def train():
    database()
    with sqlite3.connect(D / "pr.sqlite") as db:
        db.row_factory = sqlite3.Row
        rows = list(db.execute("select * from prs order by ts,number"))
    ts = np.array([r["ts"] for r in rows])
    y = np.array([r["wait"] for r in rows])
    X = np.array([vector(inputs(r)) for r in rows])
    folds = [
        split(ts, a, b)
        for a, b in [
            ("2024-01-01", "2024-05-01"),
            ("2024-05-01", "2024-09-01"),
            ("2024-09-01", "2024-12-25"),
        ]
    ]
    tr, te = split(ts, "2025-01-01", "2025-09-01")
    best = {}
    models = {}
    trials = []
    for name, params, est in candidates():
        m = make_pipeline(StandardScaler(), est)
        scores = []
        for t, v in folds:
            m.fit(X[t], y[t])
            scores.append(mean_absolute_error(y[v], np.clip(m.predict(X[v]), 0, 168)))
        rec = dict(name=name, params=params, cv=float(np.mean(scores)), folds=scores)
        trials.append(rec)
        if name not in best or best[name]["cv"] > rec["cv"]:
            best[name] = rec
            models[name] = m
    ranked = sorted(best.values(), key=lambda r: r["cv"])
    winner = ranked[0]["name"]
    for r in ranked:
        m = models[r["name"]].fit(X[tr], y[tr])
        pred = np.clip(m.predict(X[te]), 0, 168)
        r.update(metrics(y[te], pred))
        print(r["name"], r["params"], r["cv"], r["mae"], r["r2"])
    m = models[winner]
    ref = dict(
        zip(
            FIELDS,
            [int(np.median([r[k] for r, t in zip(rows, tr) if t])) for k in FIELDS[:5]]
            + [1, 12],
        )
    )
    report = dict(
        winner=winner,
        ranked=ranked,
        reference=ref,
        total=len(rows),
        train=int(sum(tr)),
        test=int(sum(te)),
        avg=y[tr].mean(),
        median=float(np.median(y[tr])),
        capped=float(np.mean(y == 168)),
        slices=[],
        trials=trials,
    )
    pred = np.clip(m.predict(X[te]), 0, 168)
    for label, idx in [
        ("No prior PRs", X[te, 5] == 1),
        ("Returning", X[te, 5] == 0),
        ("Weekend", X[te, 6] == 1),
        ("Weekday", X[te, 6] == 0),
        ("Capped", y[te] == 168),
        ("Reviewed", y[te] < 168),
    ]:
        report["slices"].append(
            dict(
                label=label,
                n=int(sum(idx)),
                mae=mean_absolute_error(y[te][idx], pred[idx]),
                bias=float(np.mean(pred[idx] - y[te][idx])),
            )
        )
    print(report["reference"], report["capped"], report["slices"])
    joblib.dump(m, D / "model.joblib", compress=3)
    (D / "report.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    train()
