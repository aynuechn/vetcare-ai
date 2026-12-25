
from datetime import date, timedelta

from services.assistant_service import answer_question
from services.medicine_service import add_medicine
from services.inventory_service import stock_in, stock_out


def future_date(days):
    return (
        date.today() + timedelta(days=days)
    ).isoformat()


def past_date(days):
    return (
        date.today() - timedelta(days=days)
    ).isoformat()


def create_medicine(name, min_stock=5):
    return add_medicine(
        name,
        "测试药品",
        "测试规格",
        "盒",
        min_stock
    )


def test_empty_question(test_db):
    """测试空白问题"""

    result = answer_question("")

    assert isinstance(result, str)
    assert len(result) > 0


def test_expiry_question(test_db):
    """测试临期药品查询"""

    medicine_id = create_medicine("AI临期测试药品")

    stock_in(
        medicine_id,
        "AI001",
        past_date(30),
        future_date(10),
        10
    )

    result = answer_question("哪些药品即将过期？")

    assert "AI临期测试药品" in result
    assert "AI001" in result


def test_expired_question(test_db):
    """测试已经过期药品查询"""

    medicine_id = create_medicine("AI过期测试药品")

    stock_in(
        medicine_id,
        "AI002",
        past_date(60),
        past_date(5),
        10
    )

    result = answer_question("哪些药品已经过期？")

    assert "AI过期测试药品" in result
    assert "AI002" in result


def test_low_stock_question(test_db):
    """测试库存不足查询"""

    medicine_id = create_medicine(
        "AI低库存测试药品",
        min_stock=10
    )

    stock_in(
        medicine_id,
        "AI003",
        past_date(30),
        future_date(180),
        3
    )

    result = answer_question("哪些药品库存不足？")

    assert "AI低库存测试药品" in result
    assert "3" in result


def test_inventory_logs_question(test_db):
    """测试出入库记录查询"""

    medicine_id = create_medicine("AI流水测试药品")

    batch_id = stock_in(
        medicine_id,
        "AI004",
        past_date(30),
        future_date(180),
        20
    )

    stock_out(
        medicine_id,
        batch_id,
        5,
        "AI测试出库"
    )

    result = answer_question("最近有哪些出库记录？")

    assert "AI流水测试药品" in result
    assert "AI004" in result


def test_stock_question(test_db):
    """测试药品库存查询"""

    medicine_id = create_medicine("AI库存测试药品")

    stock_in(
        medicine_id,
        "AI005",
        past_date(30),
        future_date(180),
        25
    )

    result = answer_question("AI库存测试药品还剩多少库存？")

    assert "AI库存测试药品" in result
    assert "25" in result


def test_unknown_question(test_db):
    """测试无法识别的问题"""

    result = answer_question("今天的天气怎么样？")

    assert isinstance(result, str)
    assert len(result) > 0
