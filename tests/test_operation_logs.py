
from datetime import date, timedelta

import pytest

from database.db import get_connection
from services.medicine_service import add_medicine
from services.staff_service import (
    add_staff,
    deactivate_staff
)
from services.inventory_service import (
    stock_in,
    stock_out,
    stock_out_fefo
)
import services.inventory_service as inventory_service


def create_test_medicine():
    return add_medicine(
        "审计测试药品",
        "测试分类",
        "测试规格",
        "盒",
        2
    )


def create_test_batch(medicine_id, batch_no, quantity, expiry_days=180):
    production_date = (
        date.today() - timedelta(days=10)
    ).isoformat()

    expiry_date = (
        date.today() + timedelta(days=expiry_days)
    ).isoformat()

    return stock_in(
        medicine_id,
        batch_no,
        production_date,
        expiry_date,
        quantity
    )


def get_operation_logs():
    conn = get_connection()

    try:
        rows = conn.execute(
            """
            SELECT *
            FROM operation_logs
            ORDER BY id ASC
            """
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def get_batch_quantity(batch_id):
    conn = get_connection()

    try:
        row = conn.execute(
            "SELECT quantity FROM batches WHERE id = ?",
            (batch_id,)
        ).fetchone()

        return row["quantity"]

    finally:
        conn.close()


def test_stock_in_records_staff(test_db):
    """入库操作应该记录工作人员"""

    medicine_id = create_test_medicine()
    staff_id = add_staff("张医生", "医生")

    production_date = (
        date.today() - timedelta(days=10)
    ).isoformat()

    expiry_date = (
        date.today() + timedelta(days=180)
    ).isoformat()

    stock_in(
        medicine_id,
        "AUDIT001",
        production_date,
        expiry_date,
        10,
        note="审计入库测试",
        staff_id=staff_id
    )

    logs = get_operation_logs()

    assert len(logs) == 1
    assert logs[0]["staff_id"] == staff_id
    assert logs[0]["staff_name_snapshot"] == "张医生"
    assert logs[0]["action"] == "IN"
    assert logs[0]["quantity"] == 10


def test_stock_out_records_staff(test_db):
    """普通出库应该记录工作人员"""

    medicine_id = create_test_medicine()
    staff_id = add_staff("李医生", "医生")

    batch_id = create_test_batch(
        medicine_id,
        "AUDIT002",
        10
    )

    stock_out(
        medicine_id,
        batch_id,
        3,
        note="普通出库测试",
        staff_id=staff_id
    )

    logs = get_operation_logs()

    out_logs = [
        log for log in logs
        if log["action"] == "OUT" 
        ]

    assert len(out_logs) == 1
    assert out_logs[0]["staff_id"] == staff_id
    assert out_logs[0]["staff_name_snapshot"] == "李医生"
    assert out_logs[0]["action"] == "OUT"
    assert out_logs[0]["quantity"] == 3 

    assert get_batch_quantity(batch_id) == 7



def test_fefo_records_each_batch(test_db):
    """FEFO跨批次出库应该分别记录审计日志"""

    medicine_id = create_test_medicine()
    staff_id = add_staff("王医生", "主管")

    batch1 = create_test_batch(
        medicine_id,
        "FEFO001",
        5,
        expiry_days=30
    )

    batch2 = create_test_batch(
        medicine_id,
        "FEFO002",
        8,
        expiry_days=90
    )

    results = stock_out_fefo(
        medicine_id,
        8,
        staff_id=staff_id
    )

    assert results["group_id"]
    results = results["batches"]

    logs = get_operation_logs()

    out_logs = [
        log for log in logs
        if log["action"] == "OUT"
    ]

    assert len(results) == 2
    assert len(out_logs) == 2

    assert results[0]["batch_id"] == batch1
    assert results[0]["quantity"] == 5

    assert results[1]["batch_id"] == batch2
    assert results[1]["quantity"] == 3

    assert all(
        log["staff_id"] == staff_id
        for log in out_logs
    )

    assert all(
        log["action"] == "OUT"
        for log in out_logs
    )


def test_inactive_staff_cannot_stock_out(test_db):
    """已停用工作人员不能执行出库"""

    medicine_id = create_test_medicine()
    staff_id = add_staff("停用员工", "医生")

    batch_id = create_test_batch(
        medicine_id,
        "AUDIT003",
        10
    )

    deactivate_staff(staff_id)

    with pytest.raises(ValueError):
        stock_out(
            medicine_id,
            batch_id,
            3,
            staff_id=staff_id
        )

    assert get_batch_quantity(batch_id) == 10

    logs = get_operation_logs()

    out_logs = [
        log for log in logs
        if log["action"] == "OUT"
    ]    

    assert out_logs == []


def test_audit_failure_rolls_back_stock(
    test_db,
    monkeypatch
):
    """审计日志写入失败时，库存必须回滚"""

    medicine_id = create_test_medicine()
    staff_id = add_staff("审计测试员工", "医生")

    batch_id = create_test_batch(
        medicine_id,
        "AUDIT004",
        10
    )

    def fake_audit_failure(*args, **kwargs):
        raise RuntimeError("模拟审计日志写入失败")

    monkeypatch.setattr(
        inventory_service,
        "write_operation_log",
        fake_audit_failure
    )

    with pytest.raises(RuntimeError):
        stock_out(
            medicine_id,
            batch_id,
            5,
            staff_id=staff_id
        )

    # 库存必须保持原样
    assert get_batch_quantity(batch_id) == 10

    # 原始出库日志也必须回滚
    conn = get_connection()

    try:
        count = conn.execute(
            """
            SELECT COUNT(*)
            FROM inventory_logs
            WHERE batch_id = ?
              AND action = 'OUT'
            """,
            (batch_id,)
        ).fetchone()[0]

        assert count == 0

    finally:
        conn.close()

    
    logs = get_operation_logs()

    out_logs = [
        log for log in logs
        if log["action"] == "OUT"
    ]

    assert out_logs == []
