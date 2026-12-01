import sqlite3

def create_database():
    conn = sqlite3.connect('lol_stats.db')
    cursor = conn.cursor()

    # 1. 比赛系列表 (Series) 
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS series (
        series_id TEXT PRIMARY KEY,
        tournament_name TEXT,
        patch_version TEXT, -- 版本号 Brief里提到不同版本不能混算
        start_time TEXT
    )
    ''')

    # 2. 单局比赛表 (Games) - 
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS games (
        game_id TEXT PRIMARY KEY,
        series_id TEXT,
        game_number INTEGER,
        winner_team_id TEXT,
        duration_seconds INTEGER,
        FOREIGN KEY (series_id) REFERENCES series(series_id)
    )
    ''')

    # 3. BP 记录表 (Draft Actions) - 核
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS draft_actions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        game_id TEXT,
        sequence_number INTEGER, -- 第几手选/ban
        action_type TEXT,        -- 'pick' 或 'ban'
        team_id TEXT,            -- 哪支队伍操作的
        champion_id TEXT,        -- 英雄ID
        FOREIGN KEY (game_id) REFERENCES games(game_id)
    )
    ''')

    # 4. 选手单局数据表 (Player_Game_Stats) -  GamePlayerStateLol
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS player_game_stats (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        game_id TEXT,
        player_id TEXT,
        player_name TEXT,
        team_id TEXT,
        role TEXT,               -- 位置 (Top, Jungle, Mid, ADC, Support)
        champion_name TEXT,      -- 使用的英雄
        
        -- 原始数据
        kills INTEGER,
        deaths INTEGER,
        assists INTEGER,
        damage_dealt INTEGER,
        damage_taken INTEGER,
        total_money_earned INTEGER,
        vision_score REAL,
        
        -- 衍生数据 (API直接提供，直接存！)
        damage_percentage REAL,  -- 伤害占比 (Brief重点)
        money_percentage REAL,   -- 经济占比 (Brief重点)
        kda_ratio REAL,
        kill_participation REAL, -- 参团率
        forward_percentage REAL, -- 前推率
        
        FOREIGN KEY (game_id) REFERENCES games(game_id)
    )
    ''')
    
    # 5. 英雄维度表 (Champions) - 
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS champions (
        champion_id TEXT PRIMARY KEY,
        champion_name TEXT,
        role_tag TEXT -- 
    )
    ''')

    conn.commit()
    conn.close()
    print("Database creates successfully")

if __name__ == "__main__":
    create_database()