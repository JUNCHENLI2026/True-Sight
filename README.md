# TrueSight: 英雄联盟职业赛场数据可信度分析平台

**TrueSight (真视)** 是一个面向硬核电竞观众、赛评/内容创作者和战队分析师的数据分析平台。除了提供数据表和图表，更致力于回答三个核心问题：
1. 这个数字能不能信？
2. 选手之间的差距是不是真的？
3. Fearless 赛制下，传统选阵统计的偏差有多大？

---

## 核心功能 (MVP阶段)
- **无偏见擂台**：支持选手横向对比，展示带误差棒（Error Bars）的条形图，并给出“差距是否显著”的统计学判定。
- **贝叶斯收缩估计**：替代传统算术平均，还原选手真实的平滑水平，解决小样本失真问题。
- **指标体检中心**：展示各项指标的分半可靠性，告诉用户“哪个数据真正值得看”。
- **Fearless 赛制分析**：基于可用池校正（Availability-adjusted），还原被 Ban 率掩盖的版本 OP 英雄。
- **数据合规**：基于 Riot Open Access powered by GRID 官方 API 数据，严格遵守数据使用条款。

## 技术栈
- **数据抓取与清洗**：Python (requests, sqlite3)
- **数据库**：SQLite (本地分析库) -> 导出为 JSON (前端静态数据)
- **网站构建与可视化**：Quarto (R / Python)
- **分析模型**：经验贝叶斯收缩、Bootstrap 置信区间、可用池校正指标。

---

## 项目结构
```text
truesight/
├── scripts/            # Python 数据抓取、清洗与分析脚本
├── assets/             # 静态资源与前端直接读取的 JSON 数据
├── .local-data/        # (Git 忽略) 本地原始比赛 JSON 与 SQLite 数据库
├── index.qmd           # 网站主页 (Quarto)
├── about.qmd           # 关于页面
├── _quarto.yml         # Quarto 网站配置
└── DATABASE_SCHEMA.md  # 数据库结构字典 (详解表关联与字段)
*(Official Riot Esports Data powered by GRID)*
```

## 整理后的数据与 RStudio 使用

清理规则与字段说明见 [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md)。新增文件位于 scripts、metadata、assets/data。

1. 在 RStudio 打开 `True Sight.Rproj`。
2. 首次使用执行 `install.packages("jsonlite")`。
3. 执行 `source("scripts/read_data.R")` 读取现有数据；本机另可执行 `source("scripts/update_data.R")` 重新清理并生成公开汇总。
4. 在 Environment 查看 `truesight`：`players` 为本机选手逐局表，`region_stage` 为赛区与赛段汇总，`coverage` 为赛事覆盖，`quality` 为质量记录。
5. 在 Git 面板核对修改后 Commit，再 Pull，同步成功后 Push。遇到冲突先处理冲突，再 Push。

本轮清理保留 965 个系列赛、2,356 局、23,560 条选手记录；完整 BP 2,318 局，部分 BP 38 局。位置为外部阵容补充，单局官方有效性未知。模型和分组比较需按指标筛选质量标记与样本量。

```r
source("scripts/read_data.R")
View(truesight$region_stage)
if (!is.null(truesight$players)) {
  analysis_sample <- subset(truesight$players,
    competition_region == "LCK" & share_metrics_valid == 1)
  View(analysis_sample)
}
```

GitHub 提交内容包括清理脚本、来源元数据和公开汇总。原始数据、干净逐局表、审计明细、密钥与 R 工作区受忽略规则保护。协作者可读取公开汇总；逐局分析需自行取得获授权的本地数据。GitHub 网页本身不运行 R 代码。

重新清理需要 Python 3。本机已配置路径；其他电脑可设置 `Sys.setenv(TRUE_SIGHT_PYTHON = "Python可执行文件的完整路径")`。
