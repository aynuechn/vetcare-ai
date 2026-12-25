
import pytest

from database import db


@pytest.fixture
def test_db(tmp_path, monkeypatch):
    """
    创建独立的临时测试数据库。

    不使用正式的 petmed.db。
    每次测试使用独立数据库文件。
    """

    test_database_path = tmp_path / "test_petmed.db"

    # 临时替换正式数据库路径
    monkeypatch.setattr(
        db,
        "DB_PATH",
        test_database_path
    )

    # 初始化测试数据库
    db.init_database()

    yield test_database_path


@pytest.fixture
def db_connection(test_db):
    """
    提供测试数据库连接。
    """

    conn = db.get_connection()

    try:
        yield conn
    finally:
        conn.close()
