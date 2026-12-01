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