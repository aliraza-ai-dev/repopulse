"""RepoPulse HTTP interface. Historical lookups are local and read only."""

from functools import lru_cache
import re, sqlite3, json, joblib
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, ConfigDict
from model import inputs, score, GROUPS
from collect import ROOT

D = ROOT / "data"
app = FastAPI(title="RepoPulse | first external review", version="0.1.0")


class Features(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    added: int = Field(ge=0, le=10000000)
    removed: int = Field(ge=0, le=10000000)
    files: int = Field(ge=0, le=100000)
    commits: int = Field(ge=1, le=100000)
    prior: int = Field(ge=0, le=100000)
    day: int = Field(ge=0, le=6, description="Monday=0, UTC")
    hour: int = Field(ge=0, le=23)


@lru_cache
def trained():
    return joblib.load(D / "model.joblib")


@app.get("/api/report")
def report():
    return json.loads((D / "report.json").read_text())


@app.get("/api/health")
def health():
    return {"ready": bool(trained()), "project": "scikit-learn/scikit-learn"}


@app.post("/api/predict")
def predict(x: Features):
    row = x.model_dump()
    ref = report()["reference"]
    variants = [{**row, **{f: ref[f] for f in fields}} for fields in GROUPS.values()]
    y = score(trained(), [row] + variants)
    return dict(
        hours=float(y[0]),
        horizon=168,
        impact_hours=dict(zip(GROUPS, map(float, y[0] - y[1:]))),
        comparison="Each group changed to reference independently. Non-additive.",
    )


@app.get("/api/pr")
def lookup(url: str):
    match = re.fullmatch(
        r"https://github.com/scikit-learn/scikit-learn/pull/([1-9][0-9]{0,8})/?", url
    )
    if not match:
        raise HTTPException(422, "Use a scikit-learn/scikit-learn GitHub PR URL")
    with sqlite3.connect(f"file:{D}/pr.sqlite?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        row = db.execute(
            "SELECT * FROM prs WHERE number=?", (int(match[1]),)
        ).fetchone()
    if not row:
        raise HTTPException(
            404, "Outside the archive. Use the browser importer or manual inputs."
        )
    x = Features(**inputs(row))
    return dict(
        features=x.model_dump(),
        opened=row["ts"],
        observed_capped_hours=row["wait"],
        **predict(x),
    )


@app.get("/")
def home():
    return FileResponse(ROOT / "static/index.html")
