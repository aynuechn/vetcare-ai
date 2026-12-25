
from database.db import get_connection


def get_operation_logs(
    staff_id=None,
    action=None,
    keyword="",
    start_date=None,
    end_date=None,
    limit=500
):
    """
    查询库存操作审计记录。

    支持：
    1. 按工作人员筛选
    2. 按操作类型筛选
    3. 按药品名称或批次号搜索
    4. 按日期范围筛选
    5. 限制返回记录数量
    """

    if limit <= 0:
        raise ValueError("查询数量必须大于0")

    if action not in (None, "", "IN", "OUT"):
        raise ValueError("操作类型不正确")

    if start_date and end_date and start_date > end_date:
        raise ValueError("开始日期不能晚于结束日期")

    sql = """
        SELECT
            id,
            staff_id,
            staff_name_snapshot,
            action,
            medicine_id,
            medicine_name_snapshot,
            batch_id,
            batch_no_snapshot,
            quantity,
            note,
            created_at
        FROM operation_logs
        WHERE 1 = 1
    """

    params = []

    if staff_id is not None:
        sql += " AND staff_id = ?"
        params.append(staff_id)

    if action:
        sql += " AND action = ?"
        params.append(action)

    if keyword and keyword.strip():
        sql += """
            AND (
                medicine_name_snapshot LIKE ?
                OR batch_no_snapshot LIKE ?
                OR staff_name_snapshot LIKE ?
            )
        """
        search = f"%{keyword.strip()}%"
        params.extend([search, search, search])

    if start_date:
        sql += " AND DATE(created_at) >= DATE(?)"
        params.append(start_date)

    if end_date:
        sql += " AND DATE(created_at) <= DATE(?)"
        params.append(end_date)

    sql += " ORDER BY id DESC LIMIT ?"
    params.append(limit)

    conn = get_connection()

    try:
        rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]

    finally:
        conn.close()


def get_operation_log_summary():
    """统计操作审计数据"""

    conn = get_connection()

    try:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_count,
                SUM(CASE WHEN action = 'IN'
                    THEN 1 ELSE 0 END) AS stock_in_count,
                SUM(CASE WHEN action = 'OUT'
                    THEN 1 ELSE 0 END) AS stock_out_count,
                COUNT(DISTINCT staff_id) AS staff_count
            FROM operation_logs
            """
        ).fetchone()

        return {
            "total_count": row["total_count"] or 0,
            "stock_in_count": row["stock_in_count"] or 0,
            "stock_out_count": row["stock_out_count"] or 0,
            "staff_count": row["staff_count"] or 0
        }

    finally:
        conn.close()
