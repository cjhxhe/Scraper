import json

import pymysql

from config import DB_CONFIG, CONTENT_CONFIG, ContentType

# ============ 数据库连接 ============
conn = pymysql.connect(**DB_CONFIG)
cursor = conn.cursor()


def get_content_config(content_type):
    """获取内容类型配置"""
    return CONTENT_CONFIG[content_type]


def get_type_name(content_type):
    """获取内容类型名称"""
    return get_content_config(content_type)["name"]


def init_tables():
    """初始化数据库表"""
    for content_type, config in CONTENT_CONFIG.items():
        if content_type == ContentType.MOVIE:
            # 电影表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS movies (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    imdb_id VARCHAR(20),
                    title VARCHAR(255),
                    poster VARCHAR(512),
                    category VARCHAR(64),
                    pan_info JSON,
                    detail_url VARCHAR(512),
                    created_at DATETIME,
                    updated_at DATETIME,
                    UNIQUE KEY unique_imdb (imdb_id)
                )
            """)
        elif content_type == ContentType.DRAMA:
            # 电视剧表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS dramas (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    title VARCHAR(255),
                    poster VARCHAR(512),
                    category VARCHAR(64),
                    pan_info JSON,
                    detail_url VARCHAR(512),
                    created_at DATETIME,
                    updated_at DATETIME,
                    UNIQUE KEY unique_title_url (title, detail_url(200))
                )
            """)
    conn.commit()


def save_to_db(content_type, movie_data, imdb_id, detail_url):
    """保存到数据库"""
    config = get_content_config(content_type)
    table_name = config["table_name"]

    # 根据内容类型选择重复检查策略
    if content_type == ContentType.MOVIE:
        # 电影：使用IMDb ID检查重复
        check_sql = f"SELECT id FROM {table_name} WHERE imdb_id = %s"
        cursor.execute(check_sql, (imdb_id,))
    else:
        # 电视剧和其他类型：使用标题和详情页URL检查重复
        check_sql = f"SELECT id FROM {table_name} WHERE title = %s AND detail_url = %s"
        cursor.execute(check_sql, (movie_data["title"], detail_url))

    existing = cursor.fetchone()

    if existing:
        type_name = get_type_name(content_type)
        imdb_info = f" (IMDb: {imdb_id})" if imdb_id else ""
        print(f"⏭️ 跳过重复{type_name}数据：{movie_data['title']}{imdb_info}")
        return False

    # 根据内容类型构建插入SQL
    if content_type == ContentType.MOVIE:
        sql = f"""
            INSERT INTO {table_name} (imdb_id, title, poster, category, pan_info, detail_url, created_at, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """
        params = (
            imdb_id,
            movie_data["title"],
            movie_data["poster"],
            movie_data["category"],
            json.dumps(movie_data["pan_info"], ensure_ascii=False),
            detail_url,
            movie_data["created_at"],
            movie_data["updated_at"]
        )
    else:
        sql = f"""
            INSERT INTO {table_name} (title, poster, category, pan_info, detail_url, created_at, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        params = (
            movie_data["title"],
            movie_data["poster"],
            movie_data["category"],
            json.dumps(movie_data["pan_info"], ensure_ascii=False),
            detail_url,
            movie_data["created_at"],
            movie_data["updated_at"]
        )

    cursor.execute(sql, params)
    conn.commit()
    return True


def close_connection():
    """关闭数据库连接"""
    conn.close()
