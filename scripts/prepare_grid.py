"""Add analysis views and data-quality summaries to the local GRID database."""
import collections
import json
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1] / ".local-data" / "grid"
ROLES = {"2":"bottom","3":"none","4":"support","5":"mid","6":"jungle","7":"top"}
with sqlite3.connect(ROOT / "analysis.sqlite") as db:
    db.row_factory = sqlite3.Row
    existing = {row["name"] for row in db.execute("PRAGMA table_info(player_games)")}
    for name, kind in [("role","TEXT"),("cs_minions","INTEGER"),("cs_neutral","INTEGER"),
                       ("cs_total","INTEGER"),("wards_destroyed","INTEGER")]:
        if name not in existing:
            db.execute("ALTER TABLE player_games ADD COLUMN "+name+" "+kind)
    updates = []
    for row in db.execute("SELECT rowid,role_ids,unit_kills FROM player_games"):
        roles = json.loads(row["role_ids"])
        unit_kills = json.loads(row["unit_kills"])
        units = {unit["unitName"]:unit["count"] for unit in unit_kills}
        role = ROLES.get(roles[0]["id"]) if len(roles) == 1 else None
        cs = units.get("minion",0)+units.get("neutralMinion",0) if any(k in units for k in ("minion","neutralMinion")) else None
        updates.append((role, units.get("minion"), units.get("neutralMinion"), cs, units.get("ward"), row["rowid"]))
    db.executemany("UPDATE player_games SET role=?,cs_minions=?,cs_neutral=?,cs_total=?,wards_destroyed=? WHERE rowid=?",updates)
    db.executescript("""
    DROP VIEW IF EXISTS analysis_players;
    DROP VIEW IF EXISTS analysis_drafts;
    DROP VIEW IF EXISTS complete_lineup_games;
    CREATE VIEW complete_lineup_games AS
    SELECT series_id, game_id FROM (
      SELECT series_id, game_id, team_id,
             count(*) AS players, count(distinct player_id) AS unique_players
      FROM player_games
      WHERE series_valid=1 AND (game_valid IS NULL OR game_valid=1)
        AND champion IS NOT NULL AND champion<>''
      GROUP BY series_id,game_id,team_id
    ) GROUP BY series_id,game_id
      HAVING count(*)=2 AND min(players)=5 AND max(players)=5
        AND min(unique_players)=5 AND max(unique_players)=5;
    CREATE VIEW analysis_players AS
      SELECT p.* FROM player_games p JOIN complete_lineup_games g
        ON p.series_id=g.series_id AND p.game_id=g.game_id
      WHERE p.champion IS NOT NULL AND p.champion<>'';
    CREATE VIEW analysis_drafts AS
      SELECT d.* FROM draft_actions d
      JOIN complete_lineup_games g ON d.series_id=g.series_id AND d.game_id=g.game_id
      WHERE (d.series_id,d.game_id) IN
        (SELECT series_id,game_id FROM draft_actions GROUP BY series_id,game_id
         HAVING count(*)=20 AND count(distinct sequence)=20);
    """)
    scalar = lambda sql: db.execute(sql).fetchone()[0]
    report = {
        "sqlite_integrity": scalar("PRAGMA integrity_check"),
        "analysis_player_rows": scalar("SELECT count(*) FROM analysis_players"),
        "analysis_games": scalar("SELECT count(*) FROM complete_lineup_games"),
        "analysis_draft_rows": scalar("SELECT count(*) FROM analysis_drafts"),
        "missing_roles_raw": scalar("SELECT count(*) FROM player_games WHERE role IS NULL OR role='none'"),
        "missing_champions_raw": scalar("SELECT count(*) FROM player_games WHERE champion IS NULL OR champion=''"),
        "duplicate_player_keys": scalar("SELECT count(*) FROM (SELECT series_id,game_id,team_id,player_id FROM player_games GROUP BY 1,2,3,4 HAVING count(*)>1)"),
        "raw_games_with_player_count_not_ten": scalar("SELECT count(*) FROM (SELECT series_id,game_id FROM player_games GROUP BY 1,2 HAVING count(*)<>10)"),
        "series_date_range": dict(db.execute("SELECT min(scheduled_at) AS earliest,max(scheduled_at) AS latest FROM series").fetchone()),
        "patches": [row[0] for row in db.execute("SELECT distinct patch FROM games ORDER BY patch")],
        "tournaments": [dict(row) for row in db.execute("SELECT tournament,count(*) AS series_count FROM series GROUP BY tournament ORDER BY series_count DESC")],
        "notes": [
            "Analysis views require two teams with five distinct champion-assigned players each.",
            "Raw player entries without a champion are preserved but excluded from analysis views.",
            "Unknown game_valid values remain unknown. Structural checks do not certify data validity.",
            "Draft analysis view also requires twenty distinct draft sequence values.",
            "Damage target scope and historical 15-minute snapshots remain unverified.",
            "Position-based comparisons require explicit non-missing roles."
        ]
    }
(ROOT / "quality.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:v for k,v in report.items() if k!="tournaments"},ensure_ascii=False))
