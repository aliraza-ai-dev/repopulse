"""Compare archive outcomes with public GitHub review records. Optional, needs curl."""

import json, subprocess, sys
from datetime import datetime
from app import lookup


def get(url):
    return json.loads(
        subprocess.check_output(["curl", "-fsS", "--max-time", "25", url])
    )


def check(number):
    url = "https://api.github.com/repos/scikit-learn/scikit-learn/pulls/" + str(number)
    pr = get(url)
    opened = datetime.fromisoformat(pr["created_at"])
    wait = 168.0
    for page in range(1, 101):
        rows = get(url + f"/reviews?per_page=100&page={page}")
        for row in rows:
            user = row.get("user") or {}
            if (
                user.get("type") == "User"
                and user["id"] != pr["user"]["id"]
                and row.get("submitted_at")
                and row["state"] in ["APPROVED", "CHANGES_REQUESTED", "COMMENTED"]
            ):
                hours = (
                    datetime.fromisoformat(row["submitted_at"]) - opened
                ).total_seconds() / 3600
                if hours >= 0:
                    wait = min(wait, hours)
        if len(rows) < 100:
            break
    else:
        raise ValueError("Incomplete review history")
    arch = lookup("https://github.com/scikit-learn/scikit-learn/pull/" + str(number))[
        "observed_capped_hours"
    ]
    return {
        "number": number,
        "archive_hours": round(arch, 3),
        "rest_hours": round(wait, 3),
    }


if __name__ == "__main__":
    print(json.dumps([check(int(x)) for x in (sys.argv[1:] or ["32058"])], indent=2))
