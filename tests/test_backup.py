
import sqlite3

from pathlib import Path

from services import backup_service
from services.medicine_service import add_medicine


def test_create_backup(test_db, monkeypatch, tmp_path):
    """测试数据库备份创建"""

    backup_dir = tmp_path / "backups"

    monkeypatch.setattr(
        backup_service,
        "BACKUP_DIR",
        backup_dir
    )

    backup_path = backup_service.create_backup()

    assert backup_path.exists()
    assert backup_path.suffix == ".db"
    assert backup_path.stat().st_size > 0


def test_backup_integrity(test_db, monkeypatch, tmp_path):
    """测试备份文件完整性"""

    backup_dir = tmp_path / "backups"

    monkeypatch.setattr(
        backup_service,
        "BACKUP_DIR",
        backup_dir
    )

    backup_path = backup_service.create_backup()

    assert backup_service.check_backup(backup_path) is True


def test_backup_preserves_medicine_data(
    test_db,
    monkeypatch,
    tmp_path
):
    """测试备份包含正确的药品数据"""

    backup_dir = tmp_path / "backups"

    monkeypatch.setattr(
        backup_service,
        "BACKUP_DIR",
        backup_dir
    )

    add_medicine(
        "备份测试药品",
        "驱虫药",
        "测试规格",
        "盒",
        5
    )

    backup_path = backup_service.create_backup()

    conn = sqlite3.connect(backup_path)

    try:
        row = conn.execute(
            "SELECT name FROM medicines"
        ).fetchone()

        assert row[0] == "备份测试药品"

    finally:
        conn.close()


def test_list_backups(test_db, monkeypatch, tmp_path):
    """测试备份文件列表"""

    backup_dir = tmp_path / "backups"

    monkeypatch.setattr(
        backup_service,
        "BACKUP_DIR",
        backup_dir
    )

    first = backup_service.create_backup()
    second = backup_service.create_backup()

    backups = backup_service.list_backups()

    assert len(backups) == 2
    assert first.exists()
    assert second.exists()


def test_check_missing_backup():
    """测试不存在的备份文件"""

    result = backup_service.check_backup(
        Path("missing_backup.db")
    )

    assert result is False
