"""Build a PR-level snapshot. Raw actor identifiers stay out of the bundle."""

import csv, sqlite3, sys, subprocess, tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEEK = 604800
END = int(datetime(2025, 9, 1, tzinfo=timezone.utc).timestamp())


def build(path):
    with open(path) as f:
        reader = csv.DictReader(f)
        if "kind" not in (reader.fieldnames or []):
            raise ValueError("Invalid event download")
        events = sorted(reader, key=lambda r: int(r["ts"]))
    prior = Counter()
    rows = {}
    for r in events:
        num, ts, who = int(r["number"]), int(r["ts"]), r["actor"]
        if r["kind"] == "open" and ts < END and num not in rows:
            rows[num] = dict(
                number=num,
                ts=ts,
                actor=who,
                prior=prior[who],
                **{k: int(r[k]) for k in ["added", "removed", "files", "commits"]},
                wait=168.0
            )
            prior[who] += 1
        elif r["kind"] == "review" and num in rows:
            row = rows[num]
            if who != row["actor"] and 0 <= ts - row["ts"] < WEEK:
                row["wait"] = min(row["wait"], (ts - row["ts"]) / 3600)
    if not events or int(events[-1]["ts"]) < END + 6 * 86400:
        raise ValueError("Incomplete follow-up")
    return [{k: v for k, v in r.items() if k != "actor"} for r in rows.values()]


def database():
    with sqlite3.connect(ROOT / "data/pr.sqlite") as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS prs(number INTEGER PRIMARY KEY,ts INTEGER,prior INTEGER,added INTEGER,removed INTEGER,files INTEGER,commits INTEGER,wait REAL)"
        )
        with open(ROOT / "data/pr.csv") as f:
            db.execute("DELETE FROM prs")
            db.executemany(
                "INSERT INTO prs VALUES(:number,:ts,:prior,:added,:removed,:files,:commits,:wait)",
                csv.DictReader(f),
            )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as td:
        if len(sys.argv) > 1:
            path = sys.argv[1]
        else:
            path = td + "/events.csv"
            subprocess.run(
                [
                    "curl",
                    "-fsSG",
                    "--max-time",
                    "120",
                    "https://play.clickhouse.com/",
                    "--data-urlencode",
                    "user=play",
                    "--data-urlencode",
                    "query=" + (ROOT / "events.sql").read_text(),
                    "-o",
                    path,
                ],
                check=True,
            )
        rows = build(path)
        if len(rows) < 3000:
            raise ValueError("Unexpectedly small archive")
        with open(ROOT / "data/pr.csv", "w", newline="") as f:
            wr = csv.DictWriter(f, fieldnames=list(rows[0]))
            wr.writeheader()
            wr.writerows(rows)
        print(len(rows))
        database()
