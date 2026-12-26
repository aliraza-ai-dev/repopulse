import tempfile, unittest, csv
from fastapi.testclient import TestClient
from app import app, D
from collect import build, END
from train import split, stamp
from model import vector
import numpy as np

client = TestClient(app)


class Tests(unittest.TestCase):
    def test_api(self):
        self.assertEqual(client.get("/api/health").status_code, 200)
        self.assertEqual(client.get("/").status_code, 200)
        data = client.get(
            "/api/pr",
            params={"url": "https://github.com/scikit-learn/scikit-learn/pull/32058"},
        ).json()
        self.assertAlmostEqual(data["hours"], 95.9534, places=3)
        resp = client.post("/api/predict", json=data["features"]).json()
        self.assertEqual(resp["hours"], data["hours"])
        self.assertEqual(len(resp["impact_hours"]), 4)

    def test_bounds(self):
        from app import report

        for field in ["wait", "day", "hour", "added", "files", "commits"]:
            self.assertEqual(
                client.post(
                    "/api/predict", json={**report()["reference"], field: -1}
                ).status_code,
                422,
            )

    def test_reject_url(self):
        for url in [
            "https://github.com/foo/bar/pull/1",
            "http://localhost/",
            "https://github.com/scikit-learn/scikit-learn/pull/123?extra",
        ]:
            self.assertEqual(
                client.get("/api/pr", params={"url": url}).status_code, 422
            )

    def test_time_gap(self):
        t = stamp("2025-01-01")
        tr, te = split(
            np.array([t - 604801, t - 604800, t - 1, t]), "2025-01-01", "2025-09-01"
        )
        self.assertEqual(tr.tolist(), [True, False, False, False])
        self.assertEqual(te.tolist(), [False, False, False, True])

    def test_target(self):
        with tempfile.TemporaryDirectory() as d:
            p = d + "/test.csv"
            with open(p, "w") as f:
                f.write("number,ts,kind,actor,added,removed,files,commits\n")
                for num, ts, kind, actor in [
                    (1, 0, "open", "a"),
                    (1, 1, "review", "a"),
                    (1, 3600, "review", "b"),
                    (1, 4000, "review", "c"),
                    (2, 7200, "open", "a"),
                    (2, END + 600000, "review", "b"),
                ]:
                    f.write(f"{num},{ts},{kind},{actor},1,0,1,1\n")
            a, b = build(p)
            self.assertEqual(
                (a["wait"], b["wait"], a["prior"], b["prior"]), (1.0, 168.0, 0, 1)
            )

    def test_csv(self):
        with open(D / "pr.csv") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), len({r["number"] for r in rows}))
        self.assertTrue(all(0 <= float(r["wait"]) <= 168 for r in rows))
        self.assertEqual(len(rows), 3688)
