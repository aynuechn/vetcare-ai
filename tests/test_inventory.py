
from datetime import date, timedelta

import pytest

from services.medicine_service import add_medicine
from services.inventory_service import (
    validate_date,
    stock_in,
    stock_out,
    stock_out_fefo,
    get_inventory_batches,
    get_inventory_logs,
    get_stock_summary
)


def create_test_medicine():
    """创建测试药品"""

    return add_medicine(
        "测试大宠爱",
        "驱虫药",
        "0.4ml",
        "盒",
        5
    )


def future_date(days):
    """生成未来日期"""

    return (
        date.today() + timedelta(days=days)
    ).isoformat()


def past_date(days):
    """生成过去日期"""

    return (
        date.today() - timedelta(days=days)
    ).isoformat()


def test_stock_in(test_db):
    """测试正常入库"""

    medicine_id = create_test_medicine()

    batch_id = stock_in(
        medicine_id,
        "TEST001",
        past_date(30),
        future_date(180),
        20,
        "测试入库"
    )

    assert batch_id is not None

    batches = get_inventory_batches("测试大宠爱")

    assert len(batches) == 1
    assert batches[0]["quantity"] == 20
    assert batches[0]["batch_no"] == "TEST001"


def test_stock_in_same_batch(test_db):
    """测试相同批次重复入库"""

    medicine_id = create_test_medicine()

    stock_in(
        medicine_id,
        "TEST002",
        past_date(30),
        future_date(180),
        20
    )

    stock_in(
        medicine_id,
        "TEST002",
        past_date(30),
        future_date(180),
        10
    )

    batches = get_inventory_batches("测试大宠爱")

    assert len(batches) == 1
    assert batches[0]["quantity"] == 30


def test_stock_in_invalid_quantity(test_db):
    """测试非法入库数量"""

    medicine_id = create_test_medicine()

    with pytest.raises(ValueError):
        stock_in(
            medicine_id,
            "TEST003",
            past_date(30),
            future_date(180),
            0
        )


def test_stock_in_nonexistent_medicine(test_db):
    """测试不存在的药品入库"""

    with pytest.raises(ValueError):
        stock_in(
            99999,
            "TEST004",
            past_date(30),
            future_date(180),
            10
        )


def test_stock_in_invalid_date(test_db):
    """测试非法有效期"""

    medicine_id = create_test_medicine()

    with pytest.raises(ValueError):
        stock_in(
            medicine_id,
            "TEST005",
            past_date(30),
            "2026-99-99",
            10
        )


def test_stock_out(test_db):
    """测试指定批次正常出库"""

    medicine_id = create_test_medicine()

    batch_id = stock_in(
        medicine_id,
        "TEST006",
        past_date(30),
        future_date(180),
        20
    )

    stock_out(
        medicine_id,
        batch_id,
        5,
        "测试出库"
    )

    batches = get_inventory_batches("测试大宠爱")

    assert batches[0]["quantity"] == 15


def test_stock_out_insufficient(test_db):
    """测试库存不足时阻止出库"""

    medicine_id = create_test_medicine()

    batch_id = stock_in(
        medicine_id,
        "TEST007",
        past_date(30),
        future_date(180),
        5
    )

    with pytest.raises(ValueError):
        stock_out(
            medicine_id,
            batch_id,
            10
        )

    batches = get_inventory_batches("测试大宠爱")

    # 验证出库失败后库存没有变化
    assert batches[0]["quantity"] == 5


def test_stock_summary(test_db):
    """测试库存汇总"""

    medicine_id = create_test_medicine()

    stock_in(
        medicine_id,
        "TEST008",
        past_date(30),
        future_date(180),
        20
    )

    summary = get_stock_summary()

    assert len(summary) == 1
    assert summary[0]["total_stock"] == 20
    assert summary[0]["name"] == "测试大宠爱"


def test_inventory_logs(test_db):
    """测试出入库流水记录"""

    medicine_id = create_test_medicine()

    batch_id = stock_in(
        medicine_id,
        "TEST009",
        past_date(30),
        future_date(180),
        20
    )

    stock_out(
        medicine_id,
        batch_id,
        5,
        "测试流水"
    )

    logs = get_inventory_logs()

    assert len(logs) == 2
    assert logs[0]["action"] == "OUT"
    assert logs[0]["quantity"] == 5
    assert logs[1]["action"] == "IN"
    assert logs[1]["quantity"] == 20


def test_fefo_stock_out(test_db):
    """测试 FEFO 最早到期批次优先出库"""

    medicine_id = create_test_medicine()

    old_batch = stock_in(
        medicine_id,
        "OLD001",
        past_date(30),
        future_date(30),
        10
    )

    new_batch = stock_in(
        medicine_id,
        "NEW001",
        past_date(20),
        future_date(180),
        20
    )

    results = stock_out_fefo(
        medicine_id,
        15
    )

    assert results["group_id"]

    assert results["batches"] == [
        {"batch_id": old_batch, "quantity": 10},
        {"batch_id": new_batch, "quantity": 5}
    ]

    batches = get_inventory_batches("测试大宠爱")

    quantities = {
        item["batch_no"]: item["quantity"]
        for item in batches
    }

    assert quantities["OLD001"] == 0
    assert quantities["NEW001"] == 15


def test_fefo_excludes_expired_batches(test_db):
    """测试 FEFO 不使用已经过期的批次"""

    medicine_id = create_test_medicine()

    stock_in(
        medicine_id,
        "EXPIRED001",
        past_date(90),
        past_date(1),
        10
    )

    valid_batch = stock_in(
        medicine_id,
        "VALID001",
        past_date(30),
        future_date(90),
        20
    )

    results = stock_out_fefo(
        medicine_id,
        5
    )

    assert results["group_id"]

    assert results["batches"] == [
        {"batch_id": valid_batch, "quantity": 5}
    ]


def test_validate_date(test_db):
    """测试日期格式验证"""

    validate_date("2027-06-30", "有效期")

    with pytest.raises(ValueError):
        validate_date("2027-99-30", "有效期")

    with pytest.raises(ValueError):
        validate_date(None, "有效期")
