"""Export the selected SVR for completely offline, browser-side inference."""

from app import *


def export():
    scaler, svr = trained()
    if not hasattr(svr, "support_vectors_") or svr.kernel != "rbf":
        raise ValueError(
            "Offline export requires the RBF SVR snapshot. The Python API supports other models."
        )
    with sqlite3.connect(D / "pr.sqlite") as db:
        records = {
            r[0]: r[1:]
            for r in db.execute(
                "SELECT number,ts,prior,added,removed,files,commits,wait FROM prs"
            )
        }
    payload = dict(
        rows=records,
        model=dict(
            mean=scaler.mean_.tolist(),
            scale=scaler.scale_.tolist(),
            support=svr.support_vectors_.round(11).tolist(),
            dual=svr.dual_coef_[0].tolist(),
            gamma=float(svr._gamma),
            bias=float(svr.intercept_[0]),
        ),
        report=report(),
    )
    page = (
        (ROOT / "ui.html")
        .read_text()
        .replace(
            "/*DATA*/",
            json.dumps(payload, separators=(",", ":"), allow_nan=False).replace(
                "<", "\\u003c"
            ),
        )
    )
    (ROOT / "static").mkdir(exist_ok=True)
    (ROOT / "static/index.html").write_text(page)


if __name__ == "__main__":
    export()
