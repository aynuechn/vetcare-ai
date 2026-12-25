
from datetime import date, timedelta

import pytest

from services.medicine_service import add_medicine
from services.inventory_service import (
    stock_in,
    stock_out,
    stock_out_fefo,
    get_inventory_batches,
)


def future_date(days):
    return (
        date.today() + timedelta(days=days)
    ).isoformat()


def past_date(days):
    return (
        date.today() - timedelta(days=days)
    ).isoformat()


def create_medicine(name):
    return add_medicine(
        name,
        "测试药品",
        "测试规格",
        "盒",
        5
    )


def test_fefo_rejects_negative_quantity(test_db):
    """FEFO 不允许负数出库"""

    medicine_id = create_medicine("安全测试药品A")

    stock_in(
        medicine_id,
        "SAFE001",
        past_date(30),
        future_date(180),
        20
    )

    with pytest.raises(ValueError):
        stock_out_fefo(medicine_id, -5)

    batches = get_inventory_batches("安全测试药品A")

    assert batches[0]["quantity"] == 20


def test_fefo_insufficient_stock_rollback(test_db):
    """FEFO 库存不足时必须回滚"""

    medicine_id = create_medicine("安全测试药品B")

    stock_in(
        medicine_id,
        "SAFE002",
        past_date(30),
        future_date(180),
        5
    )

    with pytest.raises(ValueError):
        stock_out_fefo(medicine_id, 10)

    batches = get_inventory_batches("安全测试药品B")

    assert batches[0]["quantity"] == 5


def test_wrong_medicine_batch_rejected(test_db):
    """不能使用其他药品的批次出库"""

    medicine_a = create_medicine("安全测试药品C")
    medicine_b = create_medicine("安全测试药品D")

    batch_id = stock_in(
        medicine_a,
        "SAFE003",
        past_date(30),
        future_date(180),
        20
    )

    with pytest.raises(ValueError):
        stock_out(
            medicine_b,
            batch_id,
            5
        )

    batches = get_inventory_batches("安全测试药品C")

    assert batches[0]["quantity"] == 20


def test_same_batch_different_expiry_rejected(test_db):
    """同一批次不能出现不同有效期"""

    medicine_id = create_medicine("安全测试药品E")

    stock_in(
        medicine_id,
        "SAFE004",
        past_date(30),
        future_date(180),
        20
    )

    with pytest.raises(ValueError):
        stock_in(
            medicine_id,
            "SAFE004",
            past_date(30),
            future_date(90),
            10
        )

    batches = get_inventory_batches("安全测试药品E")

    assert len(batches) == 1
    assert batches[0]["quantity"] == 20


def test_production_date_after_expiry_rejected(test_db):
    """生产日期不能晚于有效期"""

    medicine_id = create_medicine("安全测试药品F")

    with pytest.raises(ValueError):
        stock_in(
            medicine_id,
            "SAFE005",
            future_date(30),
            future_date(10),
            10
        )

    batches = get_inventory_batches("安全测试药品F")

    assert len(batches) == 0
