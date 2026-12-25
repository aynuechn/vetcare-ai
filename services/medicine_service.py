
from database.db import get_connection


def add_medicine(name, category, specification, unit, min_stock):
    """新增药品"""

    name = name.strip()

    if not name:
        raise ValueError("药品名称不能为空")

    if min_stock < 0:
        raise ValueError("库存预警值不能小于0")

    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            INSERT INTO medicines
            (name, category, specification, unit, min_stock)
            VALUES (?, ?, ?, ?, ?)
            """,
            (name, category, specification, unit, min_stock)
        )

        conn.commit()
        return cursor.lastrowid

    finally:
        conn.close()


def get_all_medicines(keyword=""):
    """查询药品，支持名称和分类搜索"""

    conn = get_connection()

    try:
        if keyword.strip():
            search = f"%{keyword.strip()}%"

            rows = conn.execute(
                """
                SELECT * FROM medicines
                WHERE name LIKE ? OR category LIKE ?
                ORDER BY id DESC
                """,
                (search, search)
            ).fetchall()

        else:
            rows = conn.execute(
                """
                SELECT * FROM medicines
                ORDER BY id DESC
                """
            ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def get_medicine_by_id(medicine_id):
    """根据ID查询单个药品"""

    conn = get_connection()

    try:
        row = conn.execute(
            "SELECT * FROM medicines WHERE id = ?",
            (medicine_id,)
        ).fetchone()

        return dict(row) if row else None

    finally:
        conn.close()


def update_medicine(
    medicine_id,
    name,
    category,
    specification,
    unit,
    min_stock
):
    """修改药品信息"""

    name = name.strip()

    if not name:
        raise ValueError("药品名称不能为空")

    if min_stock < 0:
        raise ValueError("库存预警值不能小于0")

    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            UPDATE medicines
            SET name = ?,
                category = ?,
                specification = ?,
                unit = ?,
                min_stock = ?
            WHERE id = ?
            """,
            (
                name,
                category,
                specification,
                unit,
                min_stock,
                medicine_id
            )
        )

        if cursor.rowcount == 0:
            raise ValueError("药品不存在")

        conn.commit()

    finally:
        conn.close()



def delete_medicine(medicine_id):
    """安全删除没有库存和历史记录的药品"""

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        medicine = conn.execute(
            """
            SELECT id, name
            FROM medicines
            WHERE id = ?
            """,
            (medicine_id,)
        ).fetchone()

        if not medicine:
            raise ValueError("药品不存在")

        # 检查是否存在库存批次
        batch_count = conn.execute(
            """
            SELECT COUNT(*)
            FROM batches
            WHERE medicine_id = ?
            """,
            (medicine_id,)
        ).fetchone()[0]

        if batch_count > 0:
            raise ValueError(
                "该药品存在库存批次或批次历史，不能直接删除"
            )

        # 检查是否存在库存流水
        inventory_count = conn.execute(
            """
            SELECT COUNT(*)
            FROM inventory_logs
            WHERE medicine_id = ?
            """,
            (medicine_id,)
        ).fetchone()[0]

        if inventory_count > 0:
            raise ValueError(
                "该药品存在出入库历史，不能直接删除"
            )

        # 检查是否存在操作审计记录
        audit_count = conn.execute(
            """
            SELECT COUNT(*)
            FROM operation_logs
            WHERE medicine_id = ?
            """,
            (medicine_id,)
        ).fetchone()[0]

        if audit_count > 0:
            raise ValueError(
                "该药品存在操作审计记录，不能直接删除"
            )

        conn.execute(
            """
            DELETE FROM medicines
            WHERE id = ?
            """,
            (medicine_id,)
        )

        conn.commit()

        return True

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()
