
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Barrier

import pytest

from database.db import get_connection
from services.medicine_service import add_medicine
from services.inventory_service import stock_in, stock_out_fefo


def test_concurrent_fefo_stock_out(test_db):
    """两个工作人员同时出库，不能造成超卖"""

    medicine_id = add_medicine(
        "并发测试药品",
        "测试分类",
        "测试规格",
        "盒",
        2
    )

    expiry_date = (
        date.today() + timedelta(days=180)
    ).isoformat()

    production_date = (
        date.today() - timedelta(days=30)
    ).isoformat()

    stock_in(
        medicine_id,
        "CONCURRENT001",
        production_date,
        expiry_date,
        10
    )

    barrier = Barrier(2)

    def worker(worker_name):
        barrier.wait(timeout=10)

        try:
            result = stock_out_fefo(
                medicine_id,
                8,
                note=f"{worker_name}并发测试出库"
            )
            return ("success", result)

        except ValueError:
            return ("insufficient", None)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(worker, "工作人员A"),
            executor.submit(worker, "工作人员B")
        ]

        results = [
            future.result(timeout=40)
            for future in futures
        ]

    success_count = sum(
        1 for status, _ in results
        if status == "success"
    )

    insufficient_count = sum(
        1 for status, _ in results
        if status == "insufficient"
    )

    conn = get_connection()

    try:
        remaining_stock = conn.execute(
            """
            SELECT SUM(quantity)
            FROM batches
            WHERE medicine_id = ?
            """,
            (medicine_id,)
        ).fetchone()[0]

        out_count = conn.execute(
            """
            SELECT COUNT(*)
            FROM inventory_logs
            WHERE medicine_id = ?
              AND action = 'OUT'
            """,
            (medicine_id,)
        ).fetchone()[0]

    finally:
        conn.close()

    assert success_count == 1
    assert insufficient_count == 1
    assert remaining_stock == 2
    assert out_count == 1
