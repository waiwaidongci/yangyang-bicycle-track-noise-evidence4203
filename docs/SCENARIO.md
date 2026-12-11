# 场地自行车馆网格化噪声监测记录的操作演示

在工程根目录对新库运行 `python3 -m service --db state/demo.sqlite3 demo`。输出逐步列出结构化响应。使用 `python3 -m service actions` 获取其余操作，`find-track-noise-study` 是一个可单独调用的业务入口。按下表准备前置状态后，再执行该动作。

| 步骤 | 动作 | 核对字段或状态 |
| --- | --- | --- |
| 1 | `open-evidence-shelf` | `clock` |
| 2 | `register-audience` | `epoch` |
| 3 | `stage-track-noise-bundle` | `accepted`、`rejected` |
| 4 | `stage-track-noise-bundle` | `replayed` |
| 5 | `publish-track-noise-bundle` | `generation` |
| 6 | `find-track-noise-study` | `decision`、`edition` |
| 7 | `open-track-noise-question` | `turn`、`decision` |
| 8 | `prepare-evidence-copy` | `status` |
| 9 | `issue-evidence-copy` | `status` |
| 10 | `stage-track-noise-bundle` | `accepted` |
| 11 | `find-track-noise-study` | `decision`、`generation` |
| 12 | `publish-track-noise-bundle` | `generation` |
| 13 | `read-current-evidence` | `changed`、`decision` |
| 14 | `issue-evidence-copy` | HTTP 410 |
| 15 | `diagnose-track-measurement-coverage` | `diagnostic`、`issuable`、`violation_count` |
| 16 | `record-evidence-diagnostic` | `diagnostic`、`issuable` |
| 17 | `stage-track-noise-bundle` | `accepted` |
| 18 | `publish-track-noise-bundle` | `generation` |
| 19 | `record-evidence-diagnostic` | `diagnostic`、`issuable` |
| 20 | `diagnose-track-measurement-coverage` | `diagnostic`、`issuable`、`violation_count` |
| 21 | `diagnostic-run-history` | `runs` |
| 22 | `refine-evidence-question` | `turn`、`decision` |
| 23 | `prepare-evidence-copy` | `status` |
| 24 | `issue-evidence-copy` | `status`、`edition` |
| 25 | `revoke-audience` | `epoch` |
| 26 | `read-current-evidence` | HTTP 403 |
