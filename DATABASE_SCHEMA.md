# TrueSight 数据与清理口径

清理规则版本 2.0。所有计数对应本地采集快照；不同赛区、赛段的覆盖并不完整。

## 文件分层

| 位置 | 内容 | GitHub |
| --- | --- | --- |
| `.local-data/grid/raw/` | 原始响应 | 忽略 |
| `.local-data/grid/analysis.sqlite` | 原始整理数据库，清理过程只读 | 忽略 |
| `.local-data/grid/clean.sqlite` | 原始表、清理视图与审计标记 | 忽略 |
| `.local-data/grid/clean-player-games.json` | RStudio 可读取的干净选手逐局表 | 忽略 |
| `.local-data/grid/cleaning-audit.json` | 各局保留及排除原因 | 忽略 |
| `assets/data/` | 公开覆盖、质量、赛区赛段汇总与校验清单 | 提交 |
| `metadata/` | 外部阵容位置与来源链接 | 提交 |
| `scripts/` | 数据采集、清理、读取脚本 | 提交 |

## 样本规则

每局必须属于有效系列赛，没有明确的单局无效标记，有正数时长，有两队各五名已选英雄的不同选手；选手键不能重复。击杀、死亡、助攻、总经济、每分钟经济必须为非负有限数，每分钟经济须与总经济除以时长一致，容差为 0.01。

本轮 2,422 局保留 2,356 局，覆盖 965 个系列赛、23,560 条选手逐局记录。排除原因可重叠，须按局去重后计数。单局官方有效性未取得，保留未知标记；结构检查通过不能解释为官方认证。

占比按队检查经济与伤害之和是否分别为 100，容差为 0.01；1 局异常仍保留基础指标。分析占比时筛选 `share_metrics_valid == 1`。

完整 BP 要求 20 个动作、顺序 1–20、10 pick、10 ban、20 个不同英雄。2,318 局完整，38 局部分缺失；保留合计 47,053 个动作。完整 BP 分析筛选 `bp_complete == 1`；部分动作不进入完整 BP 分母。Fearless 可用池分析另须验证系列赛此前各局 BP 与具体赛制规则。

零伤害不作为删除依据。伤害对象口径仍待核验，现阶段避免直接将 damageDealt 解释为对英雄伤害。

## 本地表与字段

`clean_games` 为每局一行，键为 `(series_id, game_id)`；`clean_players` 每局十行，键加上 `team_id, player_id`；`clean_drafts` 保存已保留比赛的全部 BP 动作。`cleaning_flags` 覆盖原始全部局，`excluded_reasons` 保存排除原因。数据库保留旧的 `analysis_*` 视图供追溯，新工作统一使用 `clean_*`。

RStudio 读取的逐局 JSON 另拆出 `competition_region`、`edition`、`stage`、`stage_group`。competition_region 为 GRID 赛事标签，国际赛事标作 Worlds；国籍与 Worlds 队伍所属赛区不能由此字段推断。

`external_roster_role` 和 `role_source_id` 来自 `metadata/worlds-2026-roles.json` 与 `metadata/sources.json`。80 名选手的阵容位置只用于 Worlds 2026，可能覆盖其他赛段的部分选手；它不能证明某局实际分路。缺失位置保留为空，不跨年度或跨赛事填补。

## 复现与发布

在 RStudio 打开项目后执行 `source("scripts/update_data.R")`，从本地快照重建清理文件和公开汇总；执行 `source("scripts/read_data.R")` 可单独读取。首次使用需要 jsonlite 包及 Python 3。公开克隆可读取汇总，逐局分析需使用者自行获取获授权的本地数据。

`assets/data/manifest.json` 保存公开 JSON 的 SHA-256。公开内容遵循项目提供的数据条款，采用覆盖及研究汇总；原始响应、逐局数据和密钥留在本地。数据署名与非背书声明见 `assets/data/README.md`。
