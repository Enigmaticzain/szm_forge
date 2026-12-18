# Original #84 job errors (preserved 2026-12-18 via GitHub API)

Head: 6c89ea7b9f2013a88797ccb5a8ef85075208d378 (#84 head)

## Run 50130664679 (SET_7 'frontend E2E')
{"conclusion":"failure","head_sha":"6c89ea7b9f2013a88797ccb5a8ef85075208d378","name":"SZM Forge Pipeline","url":"https://github.com/Enigmaticzain/szm_forge/actions/runs/50130664679"}
{"conclusion":"failure","failed_steps":[{"name":"Test UI (E2E)","number":8}],"name":"Build React Frontend","started_at":"2026-12-17T18:49:43Z"}

## Run 50130655084 (SET_7 'Linux Workshop UI')
{"conclusion":"failure","head_sha":"6c89ea7b9f2013a88797ccb5a8ef85075208d378","name":"Full App Build \u0026 Release","url":"https://github.com/Enigmaticzain/szm_forge/actions/runs/50130655084"}
{"conclusion":"failure","failed_steps":[{"name":"Build and test new ui (Workshop 3D)","number":8}],"name":"Build Full App (Linux x86_64)","started_at":"2026-12-17T18:49:40Z"}

## Job sibling conclusions in each run
{"conclusion":"success","name":"Test Python AI Engine"}
{"conclusion":"success","name":"Build C++ Engine"}
{"conclusion":"failure","name":"Build React Frontend"}
{"conclusion":"failure","name":"Build Full App (Linux x86_64)"}
{"conclusion":"skipped","name":"Publish verified tag release"}

## Log archive availability (re-checked 2026-12-18)
gh api .../jobs/<id>/logs -> HTTP redirect to productionresultssa*.blob.core.windows.net (host not reachable from this sandbox); annotations endpoint returns 404. Same inaccessible-log condition recorded in SET_7.
