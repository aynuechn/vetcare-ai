
def test_database_tables_exist(db_connection):

    cursor = db_connection.execute(
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
        """
    )

    tables = {
        row["name"]
        for row in cursor.fetchall()
    }

    assert "medicines" in tables
    assert "batches" in tables
    assert "inventory_logs" in tables


def test_database_foreign_keys_enabled(db_connection):

    result = db_connection.execute(
        "PRAGMA foreign_keys"
    ).fetchone()

    assert result[0] == 1


def test_database_connection(db_connection):

    result = db_connection.execute(
        "SELECT 1"
    ).fetchone()

    assert result[0] == 1

def test_database_busy_timeout(test_db):
    """检查数据库锁等待时间"""

    from database.db import get_connection

    conn = get_connection()

    try:
        result = conn.execute(
            "PRAGMA busy_timeout"
        ).fetchone()

        assert result[0] == 30000

    finally:
        conn.close()


def test_database_foreign_keys_enabled_again(test_db):
    """再次确认每个新连接都启用了外键约束"""

    from database.db import get_connection

    conn = get_connection()

    try:
        result = conn.execute(
            "PRAGMA foreign_keys"
        ).fetchone()

        assert result[0] == 1

    finally:
        conn.close()
