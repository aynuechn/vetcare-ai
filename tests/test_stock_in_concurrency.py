
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Barrier

from database.db import get_connection
from services.medicine_service import add_medicine
from services.inventory_service import stock_in


def test_concurrent_stock_in_same_batch(test_db):
    """两个工作人员同时给相同批次入库"""

    medicine_id = add_medicine(
        "并发入库测试药品",
        "测试分类",
        "测试规格",
        "盒",
        2
    )

    production_date = (
        date.today() - timedelta(days=30)
    ).isoformat()

    expiry_date = (
        date.today() + timedelta(days=180)
    ).isoformat()

    # 先创建初始批次
    batch_id = stock_in(
        medicine_id,
        "INBOUND001",
        production_date,
        expiry_date,
        5
    )

    barrier = Barrier(2)

    def worker(name, quantity):
        barrier.wait(timeout=10)

        return stock_in(
            medicine_id,
            "INBOUND001",
            production_date,
            expiry_date,
            quantity,
            note=f"{name}并发入库测试"
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(worker, "工作人员A", 10),
            executor.submit(worker, "工作人员B", 20)
        ]

        results = [
            future.result(timeout=40)
            for future in futures
        ]

    assert results == [batch_id, batch_id]

    conn = get_connection()

    try:
        batch = conn.execute(
            """
            SELECT quantity
            FROM batches
            WHERE id = ?
            """,
            (batch_id,)
        ).fetchone()

        log_count = conn.execute(
            """
            SELECT COUNT(*)
            FROM inventory_logs
            WHERE batch_id = ?
              AND action = 'IN'
            """,
            (batch_id,)
        ).fetchone()[0]

        total_in = conn.execute(
            """
            SELECT SUM(quantity)
            FROM inventory_logs
            WHERE batch_id = ?
              AND action = 'IN'
            """,
            (batch_id,)
        ).fetchone()[0]

        assert batch["quantity"] == 35
        assert log_count == 3
        assert total_in == 35

    finally:
        conn.close()
