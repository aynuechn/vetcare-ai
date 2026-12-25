
import sqlite3

import pytest

from services import backup_service
from services.medicine_service import add_medicine
from services.medicine_service import get_all_medicines


def test_restore_backup(test_db, monkeypatch, tmp_path):
    """测试数据库恢复"""

    backup_dir = tmp_path / "backups"

    monkeypatch.setattr(
        backup_service,
        "BACKUP_DIR",
        backup_dir
    )

    # 创建原始数据
    add_medicine(
        "原始测试药品",
        "驱虫药",
        "规格A",
        "盒",
        5
    )

    # 创建备份
    backup_path = backup_service.create_backup()

    # 新增一条不应该存在于备份中的数据
    add_medicine(
        "后续新增药品",
        "消炎药",
        "规格B",
        "盒",
        5
    )

    # 执行恢复
    result = backup_service.restore_backup(backup_path)

    medicines = get_all_medicines()

    names = [item["name"] for item in medicines]

    assert result is True
    assert "原始测试药品" in names
    assert "后续新增药品" not in names


def test_restore_creates_pre_restore_backup(
    test_db,
    monkeypatch,
    tmp_path
):
    """测试恢复前自动创建保护备份"""

    backup_dir = tmp_path / "backups"

    monkeypatch.setattr(
        backup_service,
        "BACKUP_DIR",
        backup_dir
    )

    add_medicine(
        "恢复保护测试药品",
        "驱虫药",
        "规格A",
        "盒",
        5
    )

    backup_path = backup_service.create_backup()

    add_medicine(
        "新数据",
        "消炎药",
        "规格B",
        "盒",
        5
    )

    before_count = len(backup_service.list_backups())

    backup_service.restore_backup(backup_path)

    after_count = len(backup_service.list_backups())

    assert after_count == before_count + 1


def test_restore_missing_backup(test_db):
    """测试不存在的备份文件"""

    with pytest.raises(FileNotFoundError):
        backup_service.restore_backup(
            "missing_backup.db"
        )


def test_restore_corrupted_backup(
    test_db,
    monkeypatch,
    tmp_path
):
    """测试损坏的备份不能恢复"""

    backup_dir = tmp_path / "backups"

    monkeypatch.setattr(
        backup_service,
        "BACKUP_DIR",
        backup_dir
    )

    backup_dir.mkdir(parents=True)

    corrupted_file = backup_dir / "corrupted.db"

    corrupted_file.write_bytes(b"this is not a sqlite database")

    with pytest.raises(ValueError):
        backup_service.restore_backup(corrupted_file)
