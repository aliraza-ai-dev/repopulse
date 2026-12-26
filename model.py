import numpy as np
from datetime import datetime, timezone

FIELDS = ["added", "removed", "files", "commits", "prior", "day", "hour"]
GROUPS = {
    "Diff size": ["added", "removed"],
    "Files & commits": ["files", "commits"],
    "Prior PRs": ["prior"],
    "Opening time": ["day", "hour"],
}


def inputs(row):
    dt = datetime.fromtimestamp(row["ts"], timezone.utc)
    return {**{k: row[k] for k in FIELDS[:5]}, "day": dt.weekday(), "hour": dt.hour}


def vector(r):
    size = np.log1p([r[k] for k in FIELDS[:5]])
    angle = np.pi * r["hour"] / 12
    return [
        *size,
        int(r["prior"] == 0),
        int(r["day"] >= 5),
        np.sin(angle),
        np.cos(angle),
        *np.eye(7)[r["day"]],
    ]


def score(m, records):
    return np.clip(m.predict(np.array([vector(r) for r in records])), 0, 168)
