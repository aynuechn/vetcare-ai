import bcrypt
from datetime import date, timedelta

from database.db import get_connection
from services.inventory_service import write_operation_log


def init_demo_data(password):
    """首次启动时初始化演示账号和模拟库存。"""

    if not password or len(password) < 12:
        raise ValueError("请配置至少12位的演示账号密码")

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        existing = conn.execute(
            """
            SELECT id, staff_id, password_hash
            FROM staff_accounts
            WHERE username = ?
            """,
            ("demo",)
        ).fetchone()

        if existing:

            if not bcrypt.checkpw(
                password.encode("utf-8"),
                existing["password_hash"].encode("utf-8")
            ):
                password_hash = bcrypt.hashpw(
                    password.encode("utf-8"),
                    bcrypt.gensalt()
                ).decode("utf-8")

                conn.execute(
                    """
                    UPDATE staff_accounts
                    SET password_hash = ?
                    WHERE id = ?
                    """,
                    (password_hash, existing["id"])
                )

                conn.execute(
                    """
                    DELETE FROM remember_tokens
                    WHERE staff_id = ?
                    """,
                    (existing["staff_id"],)
                )

            conn.commit()
            return

        if conn.execute(
            "SELECT COUNT(*) FROM staff_accounts"
        ).fetchone()[0] > 0:
            conn.rollback()
            return

        # 创建演示工作人员
        cursor = conn.execute(
            "INSERT INTO staff (name, role) VALUES (?, ?)",
            ("演示工作人员", "库存管理员")
        )

        staff_id = cursor.lastrowid

        # 创建演示登录账号
        password_hash = bcrypt.hashpw(
            password.encode("utf-8"),
            bcrypt.gensalt()
        ).decode("utf-8")

        conn.execute(
            """
            INSERT INTO staff_accounts (
                staff_id, username, password_hash
            )
            VALUES (?, ?, ?)
            """,
            (staff_id, "demo", password_hash)
        )

        # 模拟药品数据
        medicines = [
            ("阿莫西林", "抗菌药", "50mg", "盒", 10, 60, 180),
            ("体内驱虫药", "驱虫药", "4片/盒", "盒", 10, 8, 120),
            ("体外驱虫药", "驱虫药", "3支/盒", "盒", 10, 35, 20),
            ("宠物益生菌", "保健品", "10袋/盒", "盒", 15, 45, 240),
            ("宠物眼药水", "外用药", "10ml", "瓶", 5, 12, -5),
        ]

        today = date.today()

        for index, item in enumerate(medicines, start=1):

            name, category, specification, unit, minimum, quantity, days = item

            cursor = conn.execute(
                """
                INSERT INTO medicines (
                    name, category, specification,
                    unit, min_stock
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (name, category, specification, unit, minimum)
            )

            medicine_id = cursor.lastrowid

            cursor = conn.execute(
                """
                INSERT INTO batches (
                    medicine_id, batch_no,
                    production_date, expiry_date, quantity
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    medicine_id,
                    f"DEMO-{index:03d}",
                    (today - timedelta(days=90)).isoformat(),
                    (today + timedelta(days=days)).isoformat(),
                    quantity
                )
            )

            batch_id = cursor.lastrowid

            conn.execute(
                """
                INSERT INTO inventory_logs (
                    medicine_id, batch_id,
                    action, quantity, note
                )
                VALUES (?, ?, 'IN', ?, ?)
                """,
                (
                    medicine_id,
                    batch_id,
                    quantity,
                    "演示数据初始化"
                )
            )

            write_operation_log(
                conn,
                staff_id,
                "IN",
                medicine_id,
                batch_id,
                quantity,
                "演示数据初始化"
            )

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()