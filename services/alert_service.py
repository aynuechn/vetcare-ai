
from datetime import date, timedelta
from database.db import get_connection


def get_expiry_alerts(days=30):
    """获取过期和临期药品批次"""

    today = date.today()
    future_date = today + timedelta(days=days)

    conn = get_connection()

    try:
        rows = conn.execute(
            """
            SELECT
                b.id AS batch_id,
                m.id AS medicine_id,
                m.name,
                m.category,
                m.specification,
                m.unit,
                b.batch_no,
                b.production_date,
                b.expiry_date,
                b.quantity
            FROM batches b
            JOIN medicines m
                ON b.medicine_id = m.id
            WHERE b.quantity > 0
              AND b.expiry_date <= ?
            ORDER BY b.expiry_date ASC
            """,
            (future_date.isoformat(),)
        ).fetchall()

        results = []

        for row in rows:
            item = dict(row)

            expiry = date.fromisoformat(
                item["expiry_date"]
            )

            remaining_days = (expiry - today).days

            if remaining_days < 0:
                item["status"] = "已过期"

            elif remaining_days <= days:
                item["status"] = "即将过期"

            item["remaining_days"] = remaining_days

            results.append(item)

        return results

    finally:
        conn.close()


def get_low_stock_alerts():
    """获取库存不足的药品"""

    conn = get_connection()

    try:
        rows = conn.execute(
            """
            SELECT
                m.id,
                m.name,
                m.category,
                m.unit,
                m.min_stock,
                COALESCE(SUM(b.quantity), 0) AS total_stock
            FROM medicines m
            LEFT JOIN batches b
                ON m.id = b.medicine_id
            GROUP BY m.id
            HAVING COALESCE(SUM(b.quantity), 0) <= m.min_stock
            ORDER BY total_stock ASC
            """
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def get_alert_summary(days=30):
    """获取预警数据统计"""

    expiry_alerts = get_expiry_alerts(days)
    low_stock_alerts = get_low_stock_alerts()

    expired_count = sum(
        1 for item in expiry_alerts
        if item["status"] == "已过期"
    )

    expiring_count = sum(
        1 for item in expiry_alerts
        if item["status"] == "即将过期"
    )

    return {
        "expired_count": expired_count,
        "expiring_count": expiring_count,
        "low_stock_count": len(low_stock_alerts),
        "total_alert_count": (
            expired_count
            + expiring_count
            + len(low_stock_alerts)
        )
    }
