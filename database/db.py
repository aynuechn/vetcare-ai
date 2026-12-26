
import sqlite3
from pathlib import Path

# 获取当前文件所在目录
BASE_DIR = Path(__file__).resolve().parent

# 数据库文件路径
DB_PATH = BASE_DIR / "petmed.db"



def get_connection():
    """创建支持超时和外键约束的数据库连接"""

    conn = sqlite3.connect(
        DB_PATH,
        timeout=30
    )

    conn.row_factory = sqlite3.Row

    # 开启外键约束
    conn.execute("PRAGMA foreign_keys = ON")

    # 设置 SQLite 锁等待时间
    conn.execute("PRAGMA busy_timeout = 30000")

    return conn



def init_database():
    """初始化数据库和数据表"""

    conn = get_connection()

    try:
        # 药品基本信息表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS medicines (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT,
                specification TEXT,
                unit TEXT DEFAULT '盒',
                min_stock INTEGER DEFAULT 5,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 药品批次表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS batches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                medicine_id INTEGER NOT NULL,
                batch_no TEXT NOT NULL,
                production_date TEXT,
                expiry_date TEXT NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (medicine_id)
                    REFERENCES medicines(id)
            )
        """)

        # 药品出入库记录表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS inventory_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                medicine_id INTEGER NOT NULL,
                batch_id INTEGER,
                action TEXT NOT NULL
                    CHECK(action IN ('IN', 'OUT')),
                quantity INTEGER NOT NULL
                    CHECK(quantity > 0),
                note TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (medicine_id)
                    REFERENCES medicines(id),
                FOREIGN KEY (batch_id)
                    REFERENCES batches(id)
            )
        """)
                # 库存流水撤销功能：数据库结构升级
        columns = [
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(inventory_logs)"
            ).fetchall()
        ]

        if "reversal_of_id" not in columns:
            conn.execute("""
                ALTER TABLE inventory_logs
                ADD COLUMN reversal_of_id INTEGER
                REFERENCES inventory_logs(id)
            """)

        # 一条原始流水只能被撤销一次
        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_inventory_logs_reversal
            ON inventory_logs(reversal_of_id)
            WHERE reversal_of_id IS NOT NULL
        """)
        if "operation_group_id" not in columns:
            conn.execute("""
                ALTER TABLE inventory_logs
                ADD COLUMN operation_group_id TEXT
            """)
        # 工作人员信息表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS staff (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                role TEXT,
                is_active INTEGER NOT NULL DEFAULT 1
                    CHECK(is_active IN (0, 1)),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 操作审计日志表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS operation_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                staff_id INTEGER,
                staff_name_snapshot TEXT NOT NULL,
                action TEXT NOT NULL,
                medicine_id INTEGER,
                medicine_name_snapshot TEXT,
                batch_id INTEGER,
                batch_no_snapshot TEXT,
                quantity INTEGER,
                note TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (staff_id)
                    REFERENCES staff(id)
                    ON DELETE SET NULL,
                FOREIGN KEY (medicine_id)
                    REFERENCES medicines(id)
                    ON DELETE SET NULL,
                FOREIGN KEY (batch_id)
                    REFERENCES batches(id)
                    ON DELETE SET NULL
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_operation_logs_created_at
            ON operation_logs(created_at)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_operation_logs_staff_id
            ON operation_logs(staff_id)
        """)
        # 工作人员登录账号表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS staff_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                staff_id INTEGER NOT NULL UNIQUE,

                username TEXT NOT NULL UNIQUE,

                password_hash TEXT NOT NULL,

                is_active INTEGER NOT NULL DEFAULT 1
                    CHECK(is_active IN (0, 1)),

                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                last_login_at TIMESTAMP,

                FOREIGN KEY (staff_id)
                    REFERENCES staff(id)
                    ON DELETE CASCADE
            )
        """)

        # 登录记录表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS login_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                staff_id INTEGER,

                username TEXT NOT NULL,

                action TEXT NOT NULL
                    CHECK(action IN ('LOGIN_SUCCESS', 'LOGIN_FAILED', 'LOGOUT')),

                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (staff_id)
                    REFERENCES staff(id)
                    ON DELETE SET NULL
            )
        """)
            # 记住登录状态表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS remember_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                staff_id INTEGER NOT NULL,

                token_hash TEXT NOT NULL UNIQUE,

                expires_at TEXT NOT NULL,

                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (staff_id)
                    REFERENCES staff(id)
                    ON DELETE CASCADE
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS deworming_packages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner TEXT NOT NULL, phone TEXT NOT NULL, pet TEXT NOT NULL,
                brand TEXT NOT NULL, expiry TEXT NOT NULL,
                baseline_visit TEXT, last_visit TEXT,
                initial INTEGER NOT NULL CHECK(initial >= 0),
                remaining INTEGER NOT NULL CHECK(remaining >= 0),
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                created_by TEXT NOT NULL, updated_by TEXT NOT NULL,
                deleted INTEGER NOT NULL DEFAULT 0 CHECK(deleted IN (0,1)),
                version INTEGER NOT NULL DEFAULT 0,
                request_id TEXT NOT NULL UNIQUE, fingerprint TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_deworm_match
            ON deworming_packages(deleted, phone, pet, brand, expiry)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_deworm_fingerprint
            ON deworming_packages(fingerprint)
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS deworming_usage_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                package_id INTEGER NOT NULL REFERENCES deworming_packages(id),
                used_at TEXT NOT NULL, used_by TEXT NOT NULL,
                undone_at TEXT, undone_by TEXT, reason TEXT
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_deworm_history
            ON deworming_usage_logs(package_id, id)
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS deworming_audit (
                package_id INTEGER NOT NULL REFERENCES deworming_packages(id),
                version INTEGER NOT NULL, action TEXT NOT NULL,
                actor TEXT NOT NULL, at TEXT NOT NULL, reason TEXT,
                delta INTEGER NOT NULL, log_id INTEGER REFERENCES deworming_usage_logs(id),
                PRIMARY KEY(package_id, version)
            )
        """)
        conn.commit()
        print("数据库初始化成功！")
        print(f"数据库位置：{DB_PATH}")

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    init_database()
