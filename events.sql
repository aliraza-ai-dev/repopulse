SELECT number, toUnixTimestamp(created_at) AS ts,
 if(event_type='PullRequestEvent','open','review') AS kind,
 toString(cityHash64(actor_login)) AS actor,
 if(kind='open',additions,0) AS added, if(kind='open',deletions,0) AS removed,
 if(kind='open',changed_files,0) AS files, if(kind='open',commits,0) AS commits
FROM github_events
WHERE repo_name='scikit-learn/scikit-learn'
 AND ((event_type='PullRequestEvent' AND action='opened')
 OR (event_type='PullRequestReviewEvent' AND action='created' AND review_state IN ('approved','changes_requested','commented')))
 AND created_at >= '2023-01-01' AND created_at < '2025-09-08'
 AND actor_login!='' AND NOT endsWith(lower(actor_login),'[bot]')
 AND NOT endsWith(lower(actor_login),'-bot')
ORDER BY ts,number
FORMAT CSVWithNames
