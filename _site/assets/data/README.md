# TrueSight 网站数据

此目录可随 TrueSight 项目上传 GitHub，供静态网站读取。内容为赛事覆盖和数据质量的汇总统计。

## 文件

- overview.json 包含采集范围、样本数量、有效性和缺失情况。
- tournament-coverage.json 按赛事阶段或组别统计系列赛及局数。

数字为本轮采集快照。前端可读取 assets/data/overview.json 和 assets/data/tournament-coverage.json。
同一赛事不同阶段分别计数。日期使用 UTC，显示到中国时间时应转换为 Asia/Shanghai。

## 使用口径

catalog_series 为目录可见数量。
finished_series 为已保存的已结束系列赛数量。
valid_series 为其中由 API 标记为有效的系列赛数量。
structurally_complete_games 为通过当前结构筛选的局数，不能视为官方单局有效性认证。
player_game_records 是选手逐局条目数量，不是选手人数。
distinct_players 按 API 选手 ID 去重计数。
game_validity_not_requested 表示本轮兼容查询没有请求单局有效性。
全部选手位置缺失。伤害对象口径与历史十五分钟快照尚未确认。

## 发布说明

根据项目提供的条款，公开内容采用研究覆盖与质量汇总。
赛事原始 JSON 和逐局数据库保存在本地 .local-data/grid，受项目 Git 忽略规则保护。
正式网页展示 GRID 数据时，按其文档提供的形式加入 GRID 标志，并清晰显示以下署名和非背书声明。

Official Riot Esports Data powered by GRID

TrueSight and any product on it are not endorsed or sponsored by Riot Games or GRID.

项目用于非商业研究，遵循数据及 AI 使用限制。
