
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Barrier

from database.db import get_connection
from services.medicine_service import add_medicine
from services.inventory_service import stock_in, stock_out


def test_concurrent_manual_stock_out(test_db):
    """两个工作人员同时对同一批次出库，不能超卖"""

    medicine_id = add_medicine(
        "普通出库并发测试药品",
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

    batch_id = stock_in(
        medicine_id,
        "MANUAL001",
        production_date,
        expiry_date,
        10
    )

    barrier = Barrier(2)

    def worker(name):
        barrier.wait(timeout=10)

        try:
            stock_out(
                medicine_id,
                batch_id,
                8,
                note=f"{name}并发出库测试"
            )
            return "success"

        except ValueError:
            return "insufficient"

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(worker, "工作人员A"),
            executor.submit(worker, "工作人员B")
        ]

        results = [
            future.result(timeout=40)
            for future in futures
        ]

    assert results.count("success") == 1
    assert results.count("insufficient") == 1

    conn = get_connection()

    try:
        stock = conn.execute(
            "SELECT quantity FROM batches WHERE id = ?",
            (batch_id,)
        ).fetchone()[0]

        logs = conn.execute(
            """
            SELECT COUNT(*)
            FROM inventory_logs
            WHERE batch_id = ? AND action = 'OUT'
            """,
            (batch_id,)
        ).fetchone()[0]

        assert stock == 2
        assert logs == 1

    finally:
        conn.close()

