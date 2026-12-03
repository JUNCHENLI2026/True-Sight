"""Build local cleaned data and publish only aggregate coverage and research summaries."""
from pathlib import Path
import collections
import datetime
import hashlib
import json
import math
import re
import sqlite3
import zipfile

PROJECT = Path(__file__).resolve().parents[1]
LOCAL = PROJECT / ".local-data" / "grid"
PUBLIC = PROJECT / "assets" / "data"
RULE_VERSION = "2.0"

def write_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)

def parse_minutes(value):
    match = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:([\d.]+)S)?", value or "")
    if not match:
        return None
    hours, minutes, seconds = match.groups()
    return 60 * float(hours or 0) + float(minutes or 0) + float(seconds or 0) / 60

def load_metadata():
    mapping = {}
    path = PROJECT / "metadata" / "league-mapping.json"
    
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                for row in data:
                    mapping[row["competition_region"]] = {
                        "tier": row.get("tier", "Unknown"),
                        "region": row.get("region", "Unclassified"),
                        "is_international": int(row.get("is_international", 0)),
                        "event_type": row.get("event_type", "Unknown")
                    }
        except Exception as e:
            print(f"Warning: Failed to read {path}. Error: {e}")
    else:
        print(f"Warning: {path} not found. Metadata will be Unknown/Unclassified.")
        
    return mapping

def apply_metadata(clean_games, metadata_map):
    for game in clean_games:
        comp_region = game.get("competition_region")
        meta = metadata_map.get(comp_region, {})
        
        game["tier"] = meta.get("tier", "Unknown")
        game["region"] = meta.get("region", "Unclassified")
        game["is_international"] = meta.get("is_international", 0)
        game["event_type"] = meta.get("event_type", "Unknown")

def create_tournament_metadata(clean_games, metadata_map):
    unique_tournaments = {}
    for game in clean_games:
        t_name = game["tournament"]
        if t_name not in unique_tournaments:
            label = re.fullmatch(r"(.+?) - (.+?) \(([^:]+): (.+)\)", t_name)
            if label:
                comp, edition_raw, stage, stage_group_raw = label.groups()
                
                # Split year and split_season
                year_match = re.search(r"(\d{4})", edition_raw)
                year = year_match.group(1) if year_match else None
                split_season = edition_raw.replace(year, "").strip() if year else edition_raw
                if not split_season:
                    split_season = None
                
                # Handle redundant stage_group (null if same as stage)
                if stage_group_raw.strip() in ["Regular Season", "Playoffs", "Swiss", "Play-Ins", "Knockouts", "Regional Qualifier", "Regional Championship", "Groups"]:
                    stage_group = None
                else:
                    stage_group = stage_group_raw.strip()
            else:
                # Fallback if regex fails
                comp, edition_raw, stage, stage_group = t_name, "Unknown", "Unknown", None
                year = None
                split_season = None

            meta = metadata_map.get(comp, {})
            
            unique_tournaments[t_name] = (
                t_name, comp, split_season, year, stage, stage_group,
                meta.get("tier", "Unknown"),
                meta.get("region", "Unclassified"),
                int(meta.get("is_international", 0)),
                meta.get("event_type", "Unknown")
            )
    return list(unique_tournaments.values())

def main():
    original = LOCAL / "analysis.sqlite"
    if not original.exists():
        raise FileNotFoundError("Missing local .local-data/grid/analysis.sqlite")
    PUBLIC.mkdir(parents=True, exist_ok=True)
    temporary = LOCAL / "clean.tmp.sqlite"
    with sqlite3.connect(original.as_uri() + "?mode=ro", uri=True) as source:
        target = sqlite3.connect(temporary)
        source.backup(target)
        target.close()
    db = sqlite3.connect(temporary)
    db.row_factory = sqlite3.Row
    players = collections.defaultdict(list)
    drafts = collections.defaultdict(list)
    for row in db.execute("SELECT * FROM player_games"):
        players[(row["series_id"], row["game_id"])].append(dict(row))
    for row in db.execute("SELECT * FROM draft_actions"):
        drafts[(row["series_id"], row["game_id"])].append(dict(row))
    game_rows = [dict(row) for row in db.execute("SELECT * FROM games")]
    assert len({(row["series_id"], row["game_id"]) for row in game_rows}) == len(game_rows), "Duplicate game keys"
    flags = []
    for game in game_rows:
        key = (game["series_id"], game["game_id"])
        rows = players[key]
        assigned = [p for p in rows if p.get("champion")]
        teams = collections.defaultdict(list)
        for player in assigned:
            teams[player["team_id"]].append(player)
        reasons = []
        if game["series_valid"] != 1:
            reasons.append("series_not_valid")
        if game["game_valid"] == 0:
            reasons.append("game_invalid")
        if len(teams) != 2 or any(len(t) != 5 for t in teams.values()) or len({p["player_id"] for p in assigned}) != 10:
            reasons.append("incomplete_or_duplicate_lineup")
        keys = [(p["team_id"], p["player_id"]) for p in rows]
        if len(keys) != len(set(keys)):
            reasons.append("duplicate_player_key")
        minutes = parse_minutes(game["duration"])
        if minutes is None or minutes <= 0:
            reasons.append("invalid_duration")
        core = ["kills", "deaths", "killAssistsGiven", "totalMoneyEarned", "moneyPerMinute"]
        if any(not isinstance(p.get(field), (int, float)) or not math.isfinite(p[field]) or p[field] < 0
               for p in assigned for field in core):
            reasons.append("missing_or_negative_core_metric")
        shares_valid = bool(len(teams) == 2 and all(
            abs(sum(p.get(field) or 0 for p in team) - 100) <= .01
            for team in teams.values() for field in ["moneyPercentage", "damagePercentage"]))
        metric_identity_valid = bool(minutes and minutes > 0 and all(
            isinstance(p.get("moneyPerMinute"), (int, float))
            and isinstance(p.get("totalMoneyEarned"), (int, float))
            and abs(p["moneyPerMinute"] - p["totalMoneyEarned"] / minutes) < .01 for p in assigned))
        if not metric_identity_valid:
            reasons.append("gold_rate_identity_failed")
        actions = drafts[key]
        sequence = [str(a["sequence"]) for a in actions]
        bp_complete = (len(actions) == 20 and set(sequence) == {str(n) for n in range(1,21)}
            and sum(a["action"] == "pick" for a in actions) == 10
            and sum(a["action"] == "ban" for a in actions) == 10
            and len({a["champion"] for a in actions if a["champion"]}) == 20)
        flags.append({"series_id":key[0], "game_id":key[1], "core_eligible":int(not reasons),
            "share_metrics_valid":int(shares_valid), "bp_complete":int(bp_complete),
            "bp_actions":len(actions), "game_validity_unknown":int(game["game_valid"] is None),
            "duration_minutes":minutes, "excluded_reasons":json.dumps(reasons)})
    db.execute("DROP TABLE IF EXISTS cleaning_flags")
    db.execute("""CREATE TABLE cleaning_flags(series_id TEXT,game_id TEXT,core_eligible INTEGER,
        share_metrics_valid INTEGER,bp_complete INTEGER,bp_actions INTEGER,game_validity_unknown INTEGER,
        duration_minutes REAL,excluded_reasons TEXT,PRIMARY KEY(series_id,game_id))""")
    columns = list(flags[0])
    db.executemany("INSERT INTO cleaning_flags VALUES (?,?,?,?,?,?,?,?,?)", [[row[c] for c in columns] for row in flags])
    role_rows = json.loads((PROJECT / "metadata/worlds-2026-roles.json").read_text(encoding="utf-8"))
    db.execute("DROP TABLE IF EXISTS external_role_mapping")
    db.execute("CREATE TABLE external_role_mapping(player_id TEXT,team TEXT,roster_role TEXT,source_id TEXT,PRIMARY KEY(player_id,team))")
    db.executemany("INSERT INTO external_role_mapping VALUES (?,?,?,?)",
        [(row["player_id"],row["team"],row["roster_role"],row["source_id"]) for row in role_rows])
    db.executescript("""
    DROP VIEW IF EXISTS clean_players;
    DROP VIEW IF EXISTS clean_drafts;
    DROP VIEW IF EXISTS clean_games;
    CREATE VIEW clean_games AS SELECT g.*,f.core_eligible,f.share_metrics_valid,f.bp_complete,
      f.bp_actions,f.game_validity_unknown,f.duration_minutes,f.excluded_reasons
      FROM games g JOIN cleaning_flags f USING(series_id,game_id) WHERE f.core_eligible=1;
    CREATE VIEW clean_players AS
      SELECT p.*,f.share_metrics_valid,f.bp_complete,f.game_validity_unknown,f.duration_minutes,
      CASE WHEN p.tournament LIKE 'Worlds - 2026 %' THEN m.roster_role END AS external_roster_role,
      CASE WHEN p.tournament LIKE 'Worlds - 2026 %' THEN m.source_id END AS role_source_id
      FROM player_games p JOIN cleaning_flags f USING(series_id,game_id)
      LEFT JOIN external_role_mapping m ON p.player_id=m.player_id AND p.team=m.team
      WHERE f.core_eligible=1 AND p.champion IS NOT NULL AND p.champion<>'';
    CREATE VIEW clean_drafts AS SELECT d.*,f.bp_complete
      FROM draft_actions d JOIN cleaning_flags f USING(series_id,game_id) WHERE f.core_eligible=1;
    """)
    cleaned = [dict(row) for row in db.execute("SELECT * FROM clean_players ORDER BY scheduled_at,series_id,game_number,team_id,player_id")]
    
    metadata_map = load_metadata()
    for player in cleaned:
        label = re.fullmatch(r"(.+?) - (.+?) \(([^:]+): (.+)\)", player["tournament"])
        if not label:
            raise ValueError("Unrecognized tournament label")
        player.update(zip(["competition_region", "edition_raw", "stage", "stage_group"], label.groups()))
        meta = metadata_map.get(player["competition_region"], {})
        player["tier"] = meta.get("tier", "Unknown")
        player["region"] = meta.get("region", "Unclassified")
        player["is_international"] = meta.get("is_international", 0)
        player["event_type"] = meta.get("event_type", "Unknown")
    
    clean_games = [dict(row) for row in db.execute("SELECT * FROM clean_games")]
    for game in clean_games:
        label = re.fullmatch(r"(.+?) - (.+?) \(([^:]+): (.+)\)", game["tournament"])
        if label:
            game["competition_region"] = label.group(1)
    apply_metadata(clean_games, metadata_map)

    assert len(cleaned) == 10 * len(clean_games)
    assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    reasons = collections.Counter(reason for flag in flags for reason in json.loads(flag["excluded_reasons"]))
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    clean_keys = {(g["series_id"],g["game_id"]) for g in clean_games}
    quality = {"schema_version":"2.0","cleaning_rule_version":RULE_VERSION,"generated_at_utc":now,
      "raw_games":len(game_rows),"clean_games":len(clean_games),"clean_series":len({g["series_id"] for g in clean_games}),
      "clean_player_records":len(cleaned),"excluded_games":sum(not f["core_eligible"] for f in flags),
      "exclusion_reason_counts":dict(reasons),
      "share_anomaly_games":sum(not g["share_metrics_valid"] for g in clean_games),
      "complete_bp_games":sum(g["bp_complete"] for g in clean_games),
      "partial_bp_games":sum(not g["bp_complete"] for g in clean_games),
      "retained_bp_actions":sum(len(drafts[key]) for key in clean_keys),
      "zero_damage_records_retained":sum(p["damageDealt"] == 0 for p in cleaned),
      "external_role_records":sum(p["external_roster_role"] is not None for p in cleaned),
      "unknown_game_validity":sum(g["game_validity_unknown"] for g in clean_games),
      "notes_zh":["单局有效性未知保留为空并显式标记。","位置补充只适用于 Worlds 2026 常规阵容。",
        "share_metrics_valid 为零的记录应从占比分析中排除。","不完整 BP 继续保留，完整 BP 分母按 bp_complete 筛选。",
        "零伤害本身不作为未出场证据。","伤害对象口径尚未确认。"]}
    
    # Create tournament metadata table in database
    tournament_meta_rows = create_tournament_metadata(clean_games, metadata_map)
    db.execute("DROP TABLE IF EXISTS tournament_metadata")
    db.execute("""CREATE TABLE tournament_metadata (
        tournament TEXT PRIMARY KEY,
        competition_region TEXT,
        split_season TEXT,
        year TEXT,
        stage TEXT,
        stage_group TEXT,
        tier TEXT,
        region TEXT,
        is_international INTEGER,
        event_type TEXT
    )""")
    db.executemany("INSERT INTO tournament_metadata VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", tournament_meta_rows)
    db.commit()
    db.close()
    temporary.replace(LOCAL / "clean.sqlite")
    
    write_json(LOCAL / "clean-player-games.json",cleaned)
    write_json(LOCAL / "cleaning-audit.json",{"summary":quality,"game_flags":flags})
    
    # Export tournament metadata to JSON for R
    write_json(LOCAL / "tournament-metadata.json", [dict(zip(
        ["tournament", "competition_region", "split_season", "year", "stage", "stage_group", "tier", "region", "is_international", "event_type"],
        row
    )) for row in tournament_meta_rows])

    with sqlite3.connect(LOCAL / "clean.sqlite") as connection:
        connection.row_factory = sqlite3.Row
        coverage = [dict(row) for row in connection.execute("""
        SELECT s.tournament,count(distinct s.series_id) AS collected_series,
          count(distinct CASE WHEN s.series_valid=1 THEN s.series_id END) AS valid_series,
          count(g.game_id) AS collected_games,
          sum(CASE WHEN f.core_eligible=1 THEN 1 ELSE 0 END) AS structurally_complete_games
        FROM series s LEFT JOIN games g USING(series_id)
        LEFT JOIN cleaning_flags f ON g.series_id=f.series_id AND g.game_id=f.game_id
        GROUP BY s.tournament ORDER BY collected_series DESC,s.tournament""")]
        validity = dict(connection.execute("SELECT series_valid,count(*) FROM series GROUP BY series_valid"))
    summary = json.loads((LOCAL / "summary.json").read_text(encoding="utf-8"))
    overview = {"schema_version":"2.0","generated_at_utc":now,"collected_at_utc":summary["collected_at_utc"],
      "title":"TrueSight LoL research data coverage","source":"Riot Open Access powered by GRID",
      "attribution":"Official Riot Esports Data powered by GRID",
      "endorsement_notice":"TrueSight and any product on it are not endorsed or sponsored by Riot Games or GRID.",
      "scope":{"game":"League of Legends","selection":"Most recent 1,000 official candidate series; GRID-TEST excluded",
        "catalog_series":summary["catalog_series"],"requested_series":1000,
        "saved_states":len(list((LOCAL/"raw").glob("*.json"))),"finished_series":summary["series"],
        "unavailable_states":summary["failed_series"],
        "excluded_unfinished_series":len(json.loads((LOCAL/"excluded-unfinished.json").read_text(encoding="utf-8"))),
        "scheduled_date_range_utc":{"earliest":min(g["scheduled_at"] for g in game_rows),"latest":max(g["scheduled_at"] for g in game_rows)}},
      "sample_counts":{"tournament_groups":len(coverage),"finished_series":summary["series"],
        "valid_series":validity.get(1,0),"invalid_series":validity.get(0,0),"games":len(game_rows),
        "player_game_records":summary["player_games"],"distinct_players":summary["unique_players"],
        "draft_actions":summary["draft_actions"],"structurally_complete_games":quality["clean_games"],
        "analysis_player_game_records":quality["clean_player_records"],"analysis_draft_actions":quality["retained_bp_actions"]},
      "quality":quality}
    
    groups = collections.defaultdict(list)
    for game in clean_games:
        match = re.fullmatch(r"(.+?) - (.+?) \(([^:]+): (.+)\)",game["tournament"])
        if not match:
            raise ValueError("Unrecognized tournament label")
        competition,edition,stage,stage_group = match.groups()
        groups[(competition, edition, stage, stage_group, game["tier"], game["region"], game["is_international"], game["event_type"])].append(game)
        
    regional = []
    for key, items in sorted(groups.items()):
        comp, edition, stage, stage_group, tier, region, is_intl, event_type = key
        regional.append({
            "competition_region": comp, 
            "edition": edition, 
            "stage": stage,
            "stage_group": stage_group,
            "tier": tier,
            "region": region,
            "is_international": is_intl,
            "event_type": event_type,
            "series": len({g["series_id"] for g in items}),
            "games": len(items),
            "mean_duration_minutes": sum(g["duration_minutes"] for g in items)/len(items),
            "patches": sorted({g["patch"] for g in items if g["patch"]})
        })

    for name,value in [("overview.json",overview),("data-quality.json",quality),
       ("tournament-coverage.json",{"schema_version":"2.0","collected_at_utc":summary["collected_at_utc"],
          "unit":"tournament stage/group","tournaments":coverage}),
       ("region-stage-summary.json",{"schema_version":"2.0",
          "region_definition":"GRID competition label, not nationality",
          "sample_scope":"Cleaned local snapshot; incomplete season coverage","groups":regional})]:
        write_json(PUBLIC/name,value)
    manifest = {"schema_version":"1.0","cleaning_rule_version":RULE_VERSION,"files":{}}
    for path in sorted(PUBLIC.glob("*.json")):
        if path.name != "manifest.json":
            manifest["files"][path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    write_json(PUBLIC/"manifest.json",manifest)
    archive = PROJECT.parent / "tmp" / "TrueSight-upload-data.zip"
    archive.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(PUBLIC.iterdir()):
            if path.is_file():
                bundle.write(path,path.relative_to(PROJECT).as_posix())
    print(json.dumps(quality,ensure_ascii=False))

if __name__ == "__main__":
    main()