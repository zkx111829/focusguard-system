import sqlite3
import os


def init_database(db_path=None):
    if db_path is None:
        db_path = os.environ.get('DATABASE_PATH', os.path.join(
            os.path.dirname(os.path.abspath(__file__)), '..', 'instance', 'focusguard.db'))

    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    tables_sql = """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        child_name TEXT DEFAULT '宝贝',
        child_age INTEGER DEFAULT 7,
        role TEXT DEFAULT 'parent',
        avatar TEXT,
        child_id INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS children (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        age INTEGER DEFAULT 7,
        gender TEXT DEFAULT '男',
        grade TEXT,
        hobbies TEXT,
        notes TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS training_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        scene_type TEXT NOT NULL,
        score INTEGER DEFAULT 0,
        duration INTEGER DEFAULT 0,
        details TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        content TEXT NOT NULL,
        reply TEXT,
        status TEXT DEFAULT 'pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        replied_at TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS knowledge_base (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        category TEXT NOT NULL,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        source TEXT,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS sound_levels (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        level INTEGER NOT NULL,
        description TEXT,
        db_level INTEGER,
        background_sound TEXT
    );

    CREATE TABLE IF NOT EXISTS achievements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        title TEXT NOT NULL,
        description TEXT,
        icon TEXT,
        condition_type TEXT NOT NULL,
        condition_value INTEGER DEFAULT 0,
        points INTEGER DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS user_achievements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        achievement_code TEXT NOT NULL,
        unlocked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id),
        UNIQUE(user_id, achievement_code)
    );

    CREATE TABLE IF NOT EXISTS checkins (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        checkin_date TEXT NOT NULL,
        scene_type TEXT,
        score INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id),
        UNIQUE(user_id, checkin_date)
    );

    CREATE TABLE IF NOT EXISTS daily_tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        task_date TEXT NOT NULL,
        scene_type TEXT NOT NULL,
        target_count INTEGER DEFAULT 1,
        completed_count INTEGER DEFAULT 0,
        target_score INTEGER DEFAULT 60,
        status TEXT DEFAULT 'pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS parent_observations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        child_id INTEGER,
        observation_date TEXT NOT NULL,
        behavior_type TEXT NOT NULL,
        severity INTEGER DEFAULT 3,
        duration_minutes INTEGER DEFAULT 0,
        trigger_context TEXT,
        parent_response TEXT,
        outcome TEXT DEFAULT 'same',
        note TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (child_id) REFERENCES children(id)
    );

    CREATE TABLE IF NOT EXISTS family_goals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        child_id INTEGER,
        title TEXT NOT NULL,
        target_sessions INTEGER DEFAULT 5,
        target_average INTEGER DEFAULT 70,
        start_date TEXT NOT NULL,
        end_date TEXT NOT NULL,
        reward TEXT,
        notes TEXT,
        status TEXT DEFAULT 'active',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (child_id) REFERENCES children(id)
    );

    CREATE TABLE IF NOT EXISTS family_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        child_id INTEGER,
        message_type TEXT DEFAULT 'encouragement',
        content TEXT NOT NULL,
        deliver_date TEXT NOT NULL,
        status TEXT DEFAULT 'unread',
        read_at TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (child_id) REFERENCES children(id)
    );
    """
    cursor.executescript(tables_sql)

    achievements_data = [
        ('first_step', '初来乍到', '完成第一次训练', '🌱', 'session_count', 1, 10),
        ('five_sessions', '持之以恒', '完成 5 次训练', '💪', 'session_count', 5, 30),
        ('ten_sessions', '坚持不懈', '完成 10 次训练', '🔥', 'session_count', 10, 50),
        ('thirty_sessions', '训练达人', '完成 30 次训练', '🏆', 'session_count', 30, 100),
        ('score_80', '表现优秀', '单次训练得分 80+', '⭐', 'high_score', 80, 20),
        ('score_90', '专注高手', '单次训练得分 90+', '🌟', 'high_score', 90, 50),
        ('score_95', '专注力大师', '单次训练得分 95+', '👑', 'high_score', 95, 100),
        ('streak_3', '连续 3 天打卡', '连续 3 天完成训练', '📅', 'streak', 3, 30),
        ('streak_7', '一周无间断', '连续 7 天打卡', '📆', 'streak', 7, 80),
        ('streak_30', '月度冠军', '连续 30 天打卡', '🎖️', 'streak', 30, 200),
        ('duration_100', '专注 100 分钟', '累计训练时长 100 分钟', '⏱️', 'duration', 100, 30),
        ('duration_500', '专注 500 分钟', '累计训练时长 500 分钟', '⏳', 'duration', 500, 100),
    ]
    for code, title, desc, icon, cond_type, cond_val, points in achievements_data:
        cursor.execute(
            "INSERT OR IGNORE INTO achievements (code, title, description, icon, condition_type, condition_value, points) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (code, title, desc, icon, cond_type, cond_val, points)
        )

    knowledge_data = [
        ('basic', 'ADHD认知普及', '注意缺陷多动障碍(ADHD)是常见的神经发育障碍，主要表现为注意力不集中、多动冲动。早期干预和综合治疗效果好。', '国家卫健委'),
        ('basic', 'DSM-5诊断标准', 'ADHD诊断需满足：6个月以上持续注意缺陷/多动冲动症状，12岁前出现，在两个以上场合表现明显。', '美国精神医学学会'),
        ('basic', 'ADHD的三种亚型', '注意力不集中型、多动冲动型、混合型。不同亚型干预策略各有侧重。', '《中国心理卫生杂志》'),
        ('behavior', '正向行为支持(PBS)', '通过积极强化替代惩罚，建立明确规则和奖励机制。', '杨莉等'),
        ('behavior', '代币奖励系统', '用可兑换的代币奖励良好行为，逐步增加目标行为的频率。', 'Barkley R.A.'),
        ('behavior', '任务拆解法', '将复杂任务拆解为小步骤，使用可视化日程和定时器。', 'Loeber R.'),
        ('training', '舒尔特方格训练', '经典注意力训练工具，通过快速定位数字提升视觉注意力和扫视能力。每天 3-5 组效果最佳。', '德国心理医生舒尔特'),
        ('training', '抗干扰声景训练', '在不同噪音环境下完成任务，提升孩子在真实环境中的专注能力。循序渐进很重要。', 'FocusGuard 研究团队'),
        ('parenting', '和 ADHD 孩子沟通', '用简短明确的指令，一次只给一个任务，眼神交流，多用正向表达。', '美国儿童和青少年精神病学会'),
        ('parenting', '家庭环境调整', '减少分心刺激，建立固定作息，创造安静的学习角落。', '中国残联'),
        ('policy', '残联补贴政策', '各地残联对 ADHD 儿童提供康复补贴。', '中国残联'),
        ('policy', '教育资源支持', '教育部要求学校为特需学生提供随班就读支持。', '教育部'),
    ]
    for cat, title, content, src in knowledge_data:
        cursor.execute(
            "INSERT OR IGNORE INTO knowledge_base (category, title, content, source) VALUES (?, ?, ?, ?)",
            (cat, title, content, src)
        )

    cursor.executescript("""
    INSERT OR IGNORE INTO sound_levels (level, description, db_level, background_sound) VALUES
    (1, '安静书房', 30, 'silent'),
    (2, '白噪音+翻书声', 45, 'white_noise'),
    (3, '模糊人声+桌椅移动', 55, 'murmur'),
    (4, '清晰对话+突发声响', 70, 'classroom'),
    (5, '嘈杂餐厅', 80, 'cafe');
    """)

    conn.commit()
    conn.close()
    print(f"数据库初始化完成: {db_path}")


def migrate_database(db_path=None):
    if db_path is None:
        db_path = os.environ.get('DATABASE_PATH', os.path.join(
            os.path.dirname(os.path.abspath(__file__)), '..', 'instance', 'focusguard.db'))
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    user_columns = {row[1] for row in cursor.execute("PRAGMA table_info(users)").fetchall()}
    if 'child_id' not in user_columns:
        cursor.execute("ALTER TABLE users ADD COLUMN child_id INTEGER")
    cursor.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_child_id_unique "
        "ON users(child_id) WHERE child_id IS NOT NULL"
    )
    conn.commit()
    conn.close()


def ensure_database(db_path):
    conn = sqlite3.connect(db_path)
    has_users = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='users'"
    ).fetchone()
    conn.close()
    if not has_users:
        init_database(db_path)
    migrate_database(db_path)


if __name__ == '__main__':
    init_database()
    migrate_database()
