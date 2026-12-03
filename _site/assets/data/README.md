# TrueSight 公开数据

本目录保存可随项目提交的赛事覆盖与质量汇总，日期使用 UTC。

| 文件 | 用途 |
| --- | --- |
| overview.json | 采集范围、原始与清理后样本数量 |
| data-quality.json | 清理规则版本、异常与排除计数 |
| tournament-coverage.json | 按原始赛事阶段/组别汇总覆盖 |
| region-stage-summary.json | 按赛事赛区标签、届次、赛段及组别汇总 |
| manifest.json | 上述 JSON 的 SHA-256 校验值 |

当前规则 2.0 的分析样本为 2,356 局、23,560 条选手记录；完整 BP 为 2,318 局，另保留 38 局部分 BP。1 局占比异常单独标记。排除原因可重叠。

competition_region 指 GRID 赛事标签；Worlds 为国际赛事，队伍所属赛区需要额外映射。覆盖为采集快照，不能推断完整赛季表现。单局官方有效性未知。位置仅通过外部 Worlds 2026 阵容补充，伤害对象口径仍待确认。

具体结构、规则与 RStudio 用法见项目根目录 DATABASE_SCHEMA.md。逐局数据与原始响应保存在被 Git 忽略的 .local-data/grid。

依据项目提供条款发布研究汇总。正式展示 GRID 数据时须按其文档加入 GRID 标志，并清晰显示：

Official Riot Esports Data powered by GRID

TrueSight and any product on it are not endorsed or sponsored by Riot Games or GRID.
