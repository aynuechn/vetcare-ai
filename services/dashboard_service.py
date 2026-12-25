
from database.db import get_connection


def get_dashboard_metrics():
    """获取首页核心指标"""

    conn = get_connection()

    try:
        medicine_count = conn.execute(
            "SELECT COUNT(*) FROM medicines"
        ).fetchone()[0]

        total_stock = conn.execute(
            """
            SELECT COALESCE(SUM(quantity), 0)
            FROM batches
            """
        ).fetchone()[0]

        batch_count = conn.execute(
            "SELECT COUNT(*) FROM batches WHERE quantity > 0"
        ).fetchone()[0]

        return {
            "medicine_count": medicine_count,
            "total_stock": total_stock,
            "batch_count": batch_count
        }

    finally:
        conn.close()


def get_category_stock():
    """获取药品分类库存统计"""

    conn = get_connection()

    try:
        rows = conn.execute(
            """
            SELECT
                m.category,
                COALESCE(SUM(b.quantity), 0) AS total_stock
            FROM medicines m
            LEFT JOIN batches b
                ON m.id = b.medicine_id
            GROUP BY m.category
            ORDER BY total_stock DESC
            """
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def get_stock_trend(days=7):
    """获取最近几天的出入库趋势"""

    conn = get_connection()

    try:
        rows = conn.execute(
            """
            SELECT
                DATE(created_at) AS record_date,
                SUM(
                    CASE WHEN action = 'IN'
                    THEN quantity ELSE 0 END
                ) AS stock_in,
                SUM(
                    CASE WHEN action = 'OUT'
                    THEN quantity ELSE 0 END
                ) AS stock_out
            FROM inventory_logs
            WHERE DATE(created_at) >= DATE('now', ?)
            GROUP BY DATE(created_at)
            ORDER BY record_date ASC
            """,
            (f"-{days - 1} days",)
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()
