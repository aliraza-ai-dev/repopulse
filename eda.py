from collect import ROOT
import sqlite3, statistics as st

with sqlite3.connect(ROOT / "data/pr.sqlite") as db:
    rows = db.execute(
        'select strftime("%Y-%m",ts,"unixepoch"), wait, files from prs order by ts'
    ).fetchall()
lines = [
    "# Monthly EDA",
    "",
    "Seven-day capped wait, hours. A cap can mean a missing event or no qualifying review.",
    "",
    "|Month|Opened|Mean|Median|Capped|Median files|",
    "|---|---:|---:|---:|---:|---:|",
]
for month in sorted(set(r[0] for r in rows)):
    w = [r[1] for r in rows if r[0] == month]
    files = [r[2] for r in rows if r[0] == month]
    lines.append(
        f"|{month}|{len(w)}|{st.mean(w):.2f}|{st.median(w):.2f}|{w.count(168)/len(w):.1%}|{st.median(files)}|"
    )
(ROOT / "EDA.md").write_text("\n".join(lines) + "\n")
