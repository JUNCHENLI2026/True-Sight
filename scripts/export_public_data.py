"""Export aggregate research coverage for the TrueSight website."""
import datetime
import json
from pathlib import Path
import sqlite3
import zipfile

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / ".local-data" / "grid"
OUTPUT = PROJECT / "assets" / "data"
OUTPUT.mkdir(parents=True, exist_ok=True)
summary = json.loads((SOURCE / "summary.json").read_text(encoding="utf-8"))
quality = json.loads((SOURCE / "quality.json").read_text(encoding="utf-8"))

with sqlite3.connect(SOURCE / "analysis.sqlite") as db:
    db.row_factory = sqlite3.Row
    validity = dict(db.execute("SELECT series_valid,count(*) FROM series GROUP BY series_valid"))
    tournaments = [dict(row) for row in db.execute("""
        SELECT s.tournament AS tournament,
               count(distinct s.series_id) AS collected_series,
               count(distinct CASE WHEN s.series_valid=1 THEN s.series_id END) AS valid_series,
               count(g.game_id) AS collected_games,
               sum(CASE WHEN a.game_id IS NOT NULL THEN 1 ELSE 0 END) AS structurally_complete_games
        FROM series s
        LEFT JOIN games g ON g.series_id=s.series_id
        LEFT JOIN complete_lineup_games a ON a.series_id=g.series_id AND a.game_id=g.game_id
        GROUP BY s.tournament ORDER BY collected_series DESC,s.tournament
    """)]

overview = {
    "schema_version": "1.0",
    "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "collected_at_utc": summary["collected_at_utc"],
    "title": "TrueSight LoL research data coverage",
    "source": "Riot Open Access powered by GRID",
    "attribution": "Official Riot Esports Data powered by GRID",
    "endorsement_notice": "TrueSight and any product on it are not endorsed or sponsored by Riot Games or GRID.",
    "scope": {
        "game": "League of Legends",
        "selection": "Most recent 1,000 official series in the retrieved catalog, excluding GRID-TEST",
        "catalog_series": summary["catalog_series"],
        "requested_series": 1000,
        "saved_states": len(list((SOURCE / "raw").glob("*.json"))),
        "finished_series": summary["series"],
        "unavailable_states": summary["failed_series"],
        "excluded_unfinished_series": len(json.loads((SOURCE / "excluded-unfinished.json").read_text(encoding="utf-8"))),
        "scheduled_date_range_utc": quality["series_date_range"]
    },
    "sample_counts": {
        "tournament_groups": len(tournaments),
        "finished_series": summary["series"],
        "valid_series": validity.get(1,0),
        "invalid_series": validity.get(0,0),
        "games": summary["games"],
        "player_game_records": summary["player_games"],
        "distinct_players": summary["unique_players"],
        "draft_actions": summary["draft_actions"],
        "structurally_complete_games": quality["analysis_games"],
        "analysis_player_game_records": quality["analysis_player_rows"],
        "analysis_draft_actions": quality["analysis_draft_rows"]
    },
    "quality": {
        "sqlite_integrity": quality["sqlite_integrity"],
        "duplicate_player_keys": quality["duplicate_player_keys"],
        "player_records_without_role": quality["missing_roles_raw"],
        "player_records_without_champion": quality["missing_champions_raw"],
        "games_with_player_count_not_ten": quality["raw_games_with_player_count_not_ten"],
        "game_validity_not_requested": summary["unknown_game_validity"],
        "damage_target_scope_verified": False,
        "historical_15_minute_snapshots_verified": False,
        "patches": [p for p in quality["patches"] if p is not None],
        "notes_zh": [
            "目录记录数不等于已采集或已完成的比赛数。",
            "全部选手位置缺失，暂不能直接进行同位置比较。",
            "单局有效性字段未纳入兼容查询，不能由结构完整推断官方有效性。",
            "分析视图要求系列赛有效、每局两队各五名有英雄信息的不同选手。",
            "BP 分析视图还要求二十条顺序不同的 BP 操作。",
            "伤害对象口径和历史十五分钟快照尚未确认。",
            "本文件发布样本规模与质量统计，不提供显著性结论。"
        ]
    }
}
def write(name, data):
    (OUTPUT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

write("overview.json",overview)
write("tournament-coverage.json",{
    "schema_version":"1.0",
    "collected_at_utc":summary["collected_at_utc"],
    "unit":"tournament stage/group",
    "description_zh":"同一赛事的不同阶段或组别分别计数，样本量统计涵盖本轮已采集的已结束系列赛。",
    "tournaments":tournaments
})
readme = """# TrueSight 网站数据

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
"""
(OUTPUT/"README.md").write_text(readme,encoding="utf-8")
archive = PROJECT.parent/"tmp"/"TrueSight-upload-data.zip"
archive.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as bundle:
    for path in sorted(OUTPUT.iterdir()):
        bundle.write(path,path.relative_to(PROJECT).as_posix())
print(json.dumps({"archive":str(archive),"files":[p.name for p in OUTPUT.iterdir()],
                  "tournament_groups":len(tournaments)},ensure_ascii=False))
