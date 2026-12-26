
import sqlite3
import os
from pathlib import Path
from datetime import datetime

# 动态引用数据库模块，避免测试环境数据库路径失效
from database import db as database_db


BASE_DIR = Path(__file__).resolve().parent.parent

BACKUP_DIR = BASE_DIR / "backups"


def require_private_database():
    if Path(database_db.DB_PATH).name == "vetcare_demo.db":
        raise PermissionError("公开演示环境禁用备份及恢复")


def create_backup():
    """创建 SQLite 数据库备份"""
    require_private_database()

    BACKUP_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # 精确到微秒，防止连续备份覆盖
    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    backup_path = (
        BACKUP_DIR /
        f"petmed_backup_{timestamp}.db"
    )

    # 每次调用时动态获取当前数据库路径
    db_path = Path(database_db.DB_PATH)

    if not db_path.exists():
        raise FileNotFoundError(
            f"数据库文件不存在：{db_path}"
        )

    source = sqlite3.connect(db_path)
    target = sqlite3.connect(backup_path)

    try:
        source.backup(target)

        result = target.execute(
            "PRAGMA integrity_check"
        ).fetchone()

        if not result or result[0] != "ok":
            raise RuntimeError(
                f"备份完整性检查失败：{result}"
            )

        return backup_path

    except Exception:
        target.close()
        source.close()

        if backup_path.exists():
            backup_path.unlink()

        raise

    else:
        target.close()
        source.close()

    finally:
        if source:
            try:
                source.close()
            except Exception:
                pass

        if target:
            try:
                target.close()
            except Exception:
                pass



def check_backup(backup_path):
    """检查备份文件是否存在且数据库完整"""
    require_private_database()

    backup_path = Path(backup_path)

    if not backup_path.exists():
        return False

    conn = None

    try:
        conn = sqlite3.connect(backup_path)

        result = conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()

        return bool(result and result[0] == "ok")

    except sqlite3.DatabaseError:
        # 文件不是有效 SQLite 数据库，或者数据库已损坏
        return False

    except sqlite3.Error:
        return False

    finally:
        if conn is not None:
            conn.close()



def list_backups():
    """获取所有备份文件"""
    require_private_database()

    if not BACKUP_DIR.exists():
        return []

    files = list(
        BACKUP_DIR.glob("petmed_backup_*.db")
    )

    return sorted(
        files,
        key=lambda item: item.stat().st_mtime,
        reverse=True
    )


def restore_backup(backup_path):
    """安全恢复数据库，失败时尝试回滚"""
    require_private_database()

    backup_path = Path(backup_path).resolve()
    current_db = Path(database_db.DB_PATH).resolve()

    staged_db = current_db.with_name(
        current_db.stem + "_restore_temp.db"
    )

    rollback_path = None

    # 1. 检查备份文件
    if not backup_path.exists():
        raise FileNotFoundError("备份文件不存在")

    if backup_path == current_db:
        raise ValueError("不能将正式数据库作为备份文件")

    if staged_db.exists():
        raise RuntimeError("临时恢复文件已存在，请先检查文件")

    # 2. 检查备份完整性
    if not check_backup(backup_path):
        raise ValueError("备份文件损坏，无法恢复")

    # 3. 验证备份数据库结构
    source = sqlite3.connect(backup_path)

    try:
        tables = {
            row[0]
            for row in source.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                """
            ).fetchall()
        }

        required_tables = {
            "medicines",
            "batches",
            "inventory_logs"
        }

        if not required_tables.issubset(tables):
            raise ValueError("备份数据库缺少必要的数据表")

        # 4. 先恢复到临时数据库
        target = sqlite3.connect(staged_db)

        try:
            source.backup(target)

            result = target.execute(
                "PRAGMA integrity_check"
            ).fetchone()

            if not result or result[0] != "ok":
                raise RuntimeError("临时数据库完整性检查失败")

            foreign_errors = target.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            if foreign_errors:
                raise RuntimeError("备份数据库存在外键错误")

        finally:
            target.close()

    except Exception:
        if staged_db.exists():
            staged_db.unlink()
        raise

    finally:
        source.close()

    try:
        # 5. 恢复前备份当前正式数据库
        rollback_path = create_backup()

        # 6. 原子替换正式数据库
        os.replace(staged_db, current_db)

        # 7. 检查恢复后的正式数据库
        if not check_backup(current_db):
            raise RuntimeError("恢复后数据库完整性检查失败")

        check_conn = sqlite3.connect(current_db)

        try:
            foreign_errors = check_conn.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            if foreign_errors:
                raise RuntimeError("恢复后数据库存在外键错误")

        finally:
            check_conn.close()

        return True

    except Exception as original_error:
        # 8. 恢复失败，尝试使用恢复前的备份回滚
        if rollback_path and Path(rollback_path).exists():

            rollback_temp = current_db.with_name(
                current_db.stem + "_rollback_temp.db"
            )

            try:
                source = sqlite3.connect(rollback_path)
                target = sqlite3.connect(rollback_temp)

                try:
                    source.backup(target)
                finally:
                    target.close()
                    source.close()

                if not check_backup(rollback_temp):
                    raise RuntimeError("回滚文件完整性检查失败")

                os.replace(rollback_temp, current_db)

            except Exception as rollback_error:
                raise RuntimeError(
                    f"数据库恢复失败：{original_error}；"
                    f"自动回滚也失败：{rollback_error}。"
                    f"请保留原始备份文件：{rollback_path}"
                ) from rollback_error

            finally:
                if rollback_temp.exists():
                    rollback_temp.unlink()

        raise RuntimeError(
            f"数据库恢复失败，已尝试回滚：{original_error}"
        ) from original_error

    finally:
        if staged_db.exists():
            staged_db.unlink()

