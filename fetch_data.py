import os
import requests
import json
import sqlite3
from dotenv import load_dotenv

# load API KEY
load_dotenv()
api_key = os.environ.get("GRID_API_KEY")

if not api_key:
    print("fail to access your API KEY")
    exit()

# 拉取单局选手数据的 GraphQL 
GRAPHQL_QUERY = """
query GetSeriesState($seriesId: ID!) {
  seriesState(id: $seriesId) {
    id
    games {
      id
      sequenceNumber
      duration
      teams {
        id
        name
        players {
          id
          name
          character { name }
          roles { name }
          kills
          deaths
          killAssistsGiven
          damageDealt
          damagePercentage
          moneyPercentage
          totalMoneyEarned
          visionScore
          killParticipation
        }
      }
    }
  }
}
"""

def fetch_and_store(series_id):
    url = "https://api-op.grid.gg/live-data-feed/series-state/graphql"
    headers = {
        "Content-Type": "application/json",
        "x-api-key": api_key
    }
    payload = {
        "query": GRAPHQL_QUERY,
        "variables": {"seriesId": series_id}
    }

    print(f"loading Series ID: {series_id} data...")
    response = requests.post(url, json=payload, headers=headers)
    
    if response.status_code != 200:
        print(f"pull failed: {response.status_code}")
        print(response.text)
        return

    data = response.json()
    if "errors" in data:
        print("GraphQL error occurred:")
        print(json.dumps(data["errors"], indent=2))
        return

    series_data = data["data"]["seriesState"]
    if not series_data:
        print("Series data not found")
        return

    # connect database
    conn = sqlite3.connect('lol_stats.db')
    cursor = conn.cursor()

    # Process and store in the database
    for game in series_data["games"]:
        game_id = game["id"]
        game_num = int(game["sequenceNumber"])
        
        # Simply insert the Game table
        cursor.execute("INSERT OR IGNORE INTO games (game_id, series_id, game_number) VALUES (?, ?, ?)", 
                       (game_id, series_id, game_num))

        for team in game["teams"]:
            team_id = team["id"]
            for player in team["players"]:
                # load data
                player_name = player["name"]
                champion = player.get("character", {}).get("name", "Unknown")
                role = player.get("roles", [{}])[0].get("name", "Unknown") if player.get("roles") else "Unknown"
                
                k = player.get("kills", 0)
                d = player.get("deaths", 0)
                a = player.get("killAssistsGiven", 0)
                dmg = player.get("damageDealt", 0)
                dmg_pct = player.get("damagePercentage", 0.0)
                money_pct = player.get("moneyPercentage", 0.0)
                total_money = player.get("totalMoneyEarned", 0)
                vision = player.get("visionScore", 0.0)
                kp = player.get("killParticipation", 0.0)
                
                # KDA
                kda = (k + a) / max(1, d)

                # insert database
                cursor.execute('''
                INSERT INTO player_game_stats 
                (game_id, player_name, team_id, role, champion_name, kills, deaths, assists, 
                 damage_dealt, damage_percentage, money_percentage, total_money_earned, 
                 vision_score, kda_ratio, kill_participation)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (game_id, player_name, team_id, role, champion, k, d, a, 
                      dmg, dmg_pct, money_pct, total_money, vision, kda, kp))

    conn.commit()
    conn.close()
    print(f" Game ID {series_id} data has been successfully stored. ")

if __name__ == "__main__":
    TEST_SERIES_ID = "3012952"  
    fetch_and_store(TEST_SERIES_ID)