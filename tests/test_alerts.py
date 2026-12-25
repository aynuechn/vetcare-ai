
from datetime import date, timedelta

from services.medicine_service import add_medicine
from services.inventory_service import stock_in

from services.alert_service import (
    get_expiry_alerts,
    get_low_stock_alerts,
    get_alert_summary
)


def future_date(days):
    return (
        date.today() + timedelta(days=days)
    ).isoformat()


def past_date(days):
    return (
        date.today() - timedelta(days=days)
    ).isoformat()


def create_medicine(name, min_stock=0):
    return add_medicine(
        name,
        "测试药品",
        "测试规格",
        "盒",
        min_stock
    )


def add_test_batch(
    medicine_id,
    batch_no,
    expiry_days,
    quantity
):
    stock_in(
        medicine_id,
        batch_no,
        past_date(60),
        (
            past_date(abs(expiry_days))
            if expiry_days < 0
            else future_date(expiry_days)
        ),
        quantity,
        "自动化测试"
    )


def test_expired_medicine_alert(test_db):
    """测试已过期药品识别"""

    medicine_id = create_medicine("过期测试药品")

    add_test_batch(
        medicine_id,
        "EXP001",
        -5,
        10
    )

    alerts = get_expiry_alerts()

    assert len(alerts) == 1
    assert alerts[0]["remaining_days"] == -5
    assert alerts[0]["status"]


def test_expiring_medicine_alert(test_db):
    """测试30天内临期药品识别"""

    medicine_id = create_medicine("临期测试药品")

    add_test_batch(
        medicine_id,
        "EXP002",
        15,
        10
    )

    alerts = get_expiry_alerts(days=30)

    assert len(alerts) == 1
    assert alerts[0]["remaining_days"] == 15
    assert alerts[0]["status"]


def test_normal_medicine_not_in_alert(test_db):
    """测试正常有效期药品不进入预警"""

    medicine_id = create_medicine("正常测试药品")

    add_test_batch(
        medicine_id,
        "EXP003",
        90,
        10
    )

    alerts = get_expiry_alerts(days=30)

    assert len(alerts) == 0


def test_expiry_alert_boundary(test_db):
    """测试刚好30天到期的药品"""

    medicine_id = create_medicine("边界测试药品")

    add_test_batch(
        medicine_id,
        "EXP004",
        30,
        10
    )

    alerts = get_expiry_alerts(days=30)

    assert len(alerts) == 1
    assert alerts[0]["remaining_days"] == 30


def test_zero_quantity_batch_not_alerted(test_db):
    """测试零库存批次不进入效期预警"""

    medicine_id = create_medicine("零库存测试药品")

    add_test_batch(
        medicine_id,
        "EXP005",
        5,
        10
    )

    # 将库存全部出库
    from services.inventory_service import (
        stock_out,
        get_inventory_batches
    )

    batches = get_inventory_batches("零库存测试药品")

    stock_out(
        medicine_id,
        batches[0]["batch_id"],
        10
    )

    alerts = get_expiry_alerts(days=30)

    assert len(alerts) == 0


def test_low_stock_alert(test_db):
    """测试低库存预警"""

    medicine_id = create_medicine(
        "低库存测试药品",
        min_stock=5
    )

    add_test_batch(
        medicine_id,
        "LOW001",
        180,
        3
    )

    alerts = get_low_stock_alerts()

    assert len(alerts) == 1
    assert alerts[0]["name"] == "低库存测试药品"
    assert alerts[0]["total_stock"] == 3
    assert alerts[0]["min_stock"] == 5


def test_stock_equal_to_minimum_alert(test_db):
    """测试库存刚好等于预警值"""

    medicine_id = create_medicine(
        "库存边界测试药品",
        min_stock=5
    )

    add_test_batch(
        medicine_id,
        "LOW002",
        180,
        5
    )

    alerts = get_low_stock_alerts()

    assert len(alerts) == 1
    assert alerts[0]["total_stock"] == 5


def test_no_batch_medicine_low_stock(test_db):
    """测试没有入库批次的药品"""

    create_medicine(
        "未入库测试药品",
        min_stock=5
    )

    alerts = get_low_stock_alerts()

    assert len(alerts) == 1
    assert alerts[0]["total_stock"] == 0


def test_alert_summary(test_db):
    """测试预警统计汇总"""

    expired_id = create_medicine(
        "汇总过期药品"
    )

    expiring_id = create_medicine(
        "汇总临期药品"
    )

    low_stock_id = create_medicine(
        "汇总低库存药品",
        min_stock=5
    )

    add_test_batch(
        expired_id,
        "SUM001",
        -5,
        10
    )

    add_test_batch(
        expiring_id,
        "SUM002",
        10,
        10
    )

    summary = get_alert_summary(days=30)

    assert summary["expired_count"] == 1
    assert summary["expiring_count"] == 1
    assert summary["low_stock_count"] == 1

    assert summary["total_alert_count"] == 3
