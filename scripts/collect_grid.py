"""Collect authorized LoL final states. Set GRID_API_KEY in the process environment."""
import concurrent.futures
import datetime
import json
import os
from pathlib import Path
import sqlite3
import time
import threading
import re
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1] / ".local-data" / "grid"
ROOT.mkdir(parents=True, exist_ok=True)
KEY = os.environ["GRID_API_KEY"]
CENTRAL = "https://api-op.grid.gg/central-data/graphql"
STATE = "https://api-op.grid.gg/live-data-feed/series-state/graphql"

REQUEST_LOCK = threading.Lock()
LAST_REQUEST = {}

def request(url, query, variables=None):
    for attempt in range(6):
        with REQUEST_LOCK:
            delay = (3.1 if url == CENTRAL else 0.6) - (time.monotonic() - LAST_REQUEST.get(url, 0))
            if delay > 0:
                time.sleep(delay)
            LAST_REQUEST[url] = time.monotonic()
        req = urllib.request.Request(url, data=json.dumps({"query": query, "variables": variables or {}}).encode(),
            headers={"Content-Type": "application/json", "x-api-key": KEY})
        try:
            with urllib.request.urlopen(req, timeout=40) as response:
                result = json.load(response)
            rate_errors = [error for error in result.get("errors", []) if "rate limit" in error.get("message", "").lower()]
            if rate_errors:
                reset = rate_errors[0].get("extensions", {}).get("rateLimitResetsIn", "PT60S")
                seconds = re.search(r"([0-9.]+)S", reset)
                time.sleep(float(seconds.group(1)) + 2 if seconds else 62)
                continue
            return result
        except urllib.error.HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504):
                return {"errors": [{"message": "HTTP " + str(error.code)}]}
            time.sleep(min(60, int(error.headers.get("Retry-After", 2 ** (attempt + 1)))))
        except (OSError, TimeoutError):
            if attempt == 5:
                return {"errors": [{"message": "Network request failed after retries"}]}
            time.sleep(2 ** (attempt + 1))
    return {"errors": [{"message": "Retry limit reached"}]}

def atomic_json(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)

CATALOG_QUERY = """
query Catalog($after:String) {
 allSeries(first:50, after:$after, filter:{titleId:"3"},
 orderBy:StartTimeScheduled, orderDirection:DESC) {
 totalCount pageInfo{endCursor hasNextPage}
 edges{node{id startTimeScheduled tournament{id name} teams{baseInfo{id name}}}}
 }
}"""
STATE_QUERY = """
query State($id:ID!) {
 seriesState(id:$id) {
 id version valid started finished startedAt duration format
 teams{id name won score}
 games{
 id sequenceNumber started finished duration titleVersion{name}
 draftActions{id type sequenceNumber drafter{id type} draftable{id name type}}
 teams{id name side won kills deaths netWorth
 players{id name character{name} roles{id} unitKills{id unitName count} kills deaths killAssistsGiven netWorth
 ... on GamePlayerStateLol {
 damageDealt damagePerMinute damagePercentage damagePerMoney damageTaken
 totalMoneyEarned moneyPerMinute moneyPercentage killParticipation
 visionScore visionScorePerMinute experiencePoints
 }}}
 }}}
"""
def collect_one(series):
    path = ROOT / "raw" / (series["id"] + ".json")
    if path.exists():
        cached = json.loads(path.read_text(encoding="utf-8"))
        cached_games = cached["data"]["seriesState"]["games"]
        if all("roles" in player for game in cached_games for team in game["teams"] for player in team["players"]):
            return series["id"], cached
    result = request(STATE, STATE_QUERY, {"id": series["id"]})
    if (result.get("data") or {}).get("seriesState"):
        atomic_json(path, result)
    return series["id"], result

def main():
    catalog_path = ROOT / "catalog.json"
    if catalog_path.exists():
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    else:
        checkpoint = ROOT / "catalog-checkpoint.json"
        saved = json.loads(checkpoint.read_text(encoding="utf-8")) if checkpoint.exists() else {}
        catalog, after = saved.get("rows", []), saved.get("after")
        while True:
            result = request(CENTRAL, CATALOG_QUERY, {"after": after})
            if result.get("errors"):
                raise RuntimeError(str(result["errors"]))
            page = result["data"]["allSeries"]
            catalog.extend(edge["node"] for edge in page["edges"])
            print("Catalog", len(catalog), "/", page["totalCount"], flush=True)
            if not page["pageInfo"]["hasNextPage"]:
                break
            after = page["pageInfo"]["endCursor"]
            atomic_json(checkpoint, {"rows": catalog, "after": after})
        catalog = list({row["id"]: row for row in catalog}.values())
        atomic_json(catalog_path, catalog)
    official = [s for s in catalog if s["tournament"]["name"] != "GRID-TEST"
                and s["startTimeScheduled"] <= datetime.datetime.now(datetime.timezone.utc).isoformat()]
    official = official[:1000]
    # Probe each tournament represented in this batch before collecting details.
    tournaments = {}
    for series in official:
        tournaments.setdefault(series["tournament"]["id"], []).append(series)
    allowed, probes = [], {}
    for index, (tournament, series) in enumerate(tournaments.items(), 1):
        _, result = collect_one(series[0])
        state = (result.get("data") or {}).get("seriesState")
        probes[tournament] = {"name": series[0]["tournament"]["name"],
            "catalog_count": len(series), "accessible": bool(state), "errors": result.get("errors", [])}
        if state:
            allowed.extend(series)
        if index % 10 == 0:
            atomic_json(ROOT / "coverage.json", probes)
            print("Coverage", index, "/", len(tournaments), "eligible series", len(allowed), flush=True)
    atomic_json(ROOT / "coverage.json", probes)
    allowed.sort(key=lambda row: row["startTimeScheduled"], reverse=True)
    allowed = allowed[:1000]
    errors = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for index, (series_id, result) in enumerate(pool.map(collect_one, allowed), 1):
            if not (result.get("data") or {}).get("seriesState"):
                errors[series_id] = result.get("errors") or [{"message": "No series state returned"}]
            if index % 50 == 0:
                print("States", index, "/", len(allowed), "errors", len(errors), flush=True)
                atomic_json(ROOT / "errors.json", errors)
    atomic_json(ROOT / "errors.json", errors)
    build_database(catalog, probes, errors)

def build_database(catalog, probes, errors):
    metadata = {row["id"]: row for row in catalog}
    players, teams, drafts, games, series_rows = [], [], [], [], []
    for path in (ROOT / "raw").glob("*.json"):
        state = json.loads(path.read_text(encoding="utf-8"))["data"]["seriesState"]
        meta = metadata.get(state["id"])
        if not meta or meta["tournament"]["name"] == "GRID-TEST" or not state["finished"]:
            continue
        base = {"series_id": state["id"], "tournament": meta["tournament"]["name"],
                "scheduled_at": meta["startTimeScheduled"], "version": state["version"],
                "series_valid": state["valid"]}
        series_rows.append({**base, "format": state["format"], "duration": state["duration"]})
        for game in state["games"]:
            if not game["finished"]:
                continue
            game_base = {**base, "game_id": game["id"], "game_number": game["sequenceNumber"],
                         "game_valid": game.get("valid"), "patch": (game.get("titleVersion") or {}).get("name"), "duration": game["duration"]}
            games.append(game_base)
            for draft in game["draftActions"]:
                drafts.append({**game_base, "action_id": draft["id"], "action": draft["type"],
                    "sequence": draft["sequenceNumber"], "team_id": draft["drafter"]["id"],
                    "champion_id": draft["draftable"]["id"], "champion": draft["draftable"]["name"]})
            for team in game["teams"]:
                team_base = {**game_base, "team_id": team["id"], "team": team["name"],
                             "side": team["side"], "won": team["won"]}
                teams.append({**team_base, **{k:v for k,v in team.items() if k not in ("players","id","name")}})
                for player in team["players"]:
                    players.append({**team_base, "player_id": player["id"], "player": player["name"],
                        "champion": (player.get("character") or {}).get("name"),
                        "role_ids": json.dumps(player.get("roles", [])),
                        "unit_kills": json.dumps(player.get("unitKills", [])),
                        **{k:v for k,v in player.items() if k not in ("id","name","character","roles","unitKills")}})
    db_tmp = ROOT / "analysis.tmp.sqlite"
    with sqlite3.connect(db_tmp) as db:
        for name, rows in [("series",series_rows),("games",games),("team_games",teams),("player_games",players),("draft_actions",drafts)]:
            db.execute('DROP TABLE IF EXISTS "'+name+'"')
            if not rows:
                continue
            columns = list(dict.fromkeys(key for row in rows for key in row))
            db.execute('CREATE TABLE "'+name+'" ('+",".join('"'+column+'"' for column in columns)+')')
            db.executemany('INSERT INTO "'+name+'" VALUES ('+",".join("?" for _ in columns)+')',
                [[row.get(column) for column in columns] for row in rows])
            db.execute('CREATE INDEX "'+name+'_series_idx" ON "'+name+'" (series_id)')
    db.close()
    db_tmp.replace(ROOT / "analysis.sqlite")
    summary = {"collected_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
       "catalog_series":len(catalog), "probed_tournaments":len(probes),
       "accessible_tournaments":sum(p["accessible"] for p in probes.values()),
       "series":len(series_rows), "games":len(games), "player_games":len(players),
       "team_games":len(teams), "draft_actions":len(drafts), "failed_series":len(errors),
       "unique_players":len(set(r["player_id"] for r in players)),
       "invalid_games":sum(r["game_valid"] is False for r in games),
       "unknown_game_validity":sum(r["game_valid"] is None for r in games)}
    atomic_json(ROOT / "summary.json", summary)
    print("DONE",json.dumps(summary),flush=True)

if __name__ == "__main__":
    main()

