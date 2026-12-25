
from database.db import get_connection


def add_staff(name, role=""):
    """新增工作人员"""

    name = name.strip()

    if not name:
        raise ValueError("工作人员姓名不能为空")

    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            INSERT INTO staff (name, role)
            VALUES (?, ?)
            """,
            (name, role.strip())
        )

        conn.commit()
        return cursor.lastrowid

    finally:
        conn.close()


def get_all_staff(include_inactive=False):
    """查询工作人员"""

    conn = get_connection()

    try:
        if include_inactive:
            rows = conn.execute(
                "SELECT * FROM staff ORDER BY id DESC"
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM staff
                WHERE is_active = 1
                ORDER BY id DESC
                """
            ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()



def update_staff(staff_id, name, role=""):
    """修改工作人员信息"""

    name = name.strip()

    if not name:
        raise ValueError("工作人员姓名不能为空")

    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            UPDATE staff
            SET name = ?, role = ?
            WHERE id = ?
            """,
            (name, role.strip(), staff_id)
        )

        if cursor.rowcount == 0:
            raise ValueError("工作人员不存在")

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()



def deactivate_staff(staff_id):
    """停用工作人员，不删除历史记录"""

    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            UPDATE staff
            SET is_active = 0
            WHERE id = ?
            """,
            (staff_id,)
        )

        if cursor.rowcount == 0:
            raise ValueError("工作人员不存在")

        conn.commit()

    finally:
        conn.close()
