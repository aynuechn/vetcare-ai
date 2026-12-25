
from datetime import date, timedelta

from services.medicine_service import add_medicine
from services.inventory_service import stock_in, stock_out

from services.dashboard_service import (
    get_dashboard_metrics,
    get_category_stock,
    get_stock_trend
)


def future_date(days):
    return (
        date.today() + timedelta(days=days)
    ).isoformat()


def past_date(days):
    return (
        date.today() - timedelta(days=days)
    ).isoformat()


def create_medicine(name, category):
    return add_medicine(
        name,
        category,
        "测试规格",
        "盒",
        5
    )


def test_dashboard_metrics_empty(test_db):
    """测试空数据库的首页指标"""

    metrics = get_dashboard_metrics()

    assert metrics["medicine_count"] == 0
    assert metrics["total_stock"] == 0
    assert metrics["batch_count"] == 0


def test_dashboard_metrics(test_db):
    """测试首页核心指标"""

    medicine_id = create_medicine(
        "测试驱虫药",
        "驱虫药"
    )

    stock_in(
        medicine_id,
        "DASH001",
        past_date(30),
        future_date(180),
        20
    )

    metrics = get_dashboard_metrics()

    assert metrics["medicine_count"] == 1
    assert metrics["total_stock"] == 20
    assert metrics["batch_count"] == 1


def test_dashboard_multiple_batches(test_db):
    """测试多个批次的库存汇总"""

    medicine_id = create_medicine(
        "测试药品",
        "消炎药"
    )

    stock_in(
        medicine_id,
        "DASH002",
        past_date(30),
        future_date(180),
        20
    )

    stock_in(
        medicine_id,
        "DASH003",
        past_date(20),
        future_date(200),
        15
    )

    metrics = get_dashboard_metrics()

    assert metrics["total_stock"] == 35
    assert metrics["batch_count"] == 2


def test_category_stock(test_db):
    """测试药品分类库存统计"""

    medicine_a = create_medicine(
        "测试驱虫药",
        "驱虫药"
    )

    medicine_b = create_medicine(
        "测试消炎药",
        "消炎药"
    )

    stock_in(
        medicine_a,
        "CAT001",
        past_date(30),
        future_date(180),
        20
    )

    stock_in(
        medicine_b,
        "CAT002",
        past_date(30),
        future_date(180),
        10
    )

    results = get_category_stock()

    result_map = {
        item["category"]: item["total_stock"]
        for item in results
    }

    assert result_map["驱虫药"] == 20
    assert result_map["消炎药"] == 10


def test_category_stock_order(test_db):
    """测试分类库存按数量降序排列"""

    medicine_a = create_medicine(
        "药品A",
        "驱虫药"
    )

    medicine_b = create_medicine(
        "药品B",
        "消炎药"
    )

    stock_in(
        medicine_a,
        "ORDER001",
        past_date(30),
        future_date(180),
        5
    )

    stock_in(
        medicine_b,
        "ORDER002",
        past_date(30),
        future_date(180),
        20
    )

    results = get_category_stock()

    assert results[0]["category"] == "消炎药"
    assert results[0]["total_stock"] == 20


def test_stock_trend(test_db):
    """测试出入库趋势统计"""

    medicine_id = create_medicine(
        "趋势测试药品",
        "驱虫药"
    )

    batch_id = stock_in(
        medicine_id,
        "TREND001",
        past_date(30),
        future_date(180),
        20
    )

    stock_out(
        medicine_id,
        batch_id,
        5
    )

    results = get_stock_trend(days=7)

    assert len(results) == 1

    assert results[0]["stock_in"] == 20
    assert results[0]["stock_out"] == 5


def test_stock_trend_empty(test_db):
    """测试没有出入库记录时的趋势"""

    results = get_stock_trend(days=7)

    assert results == []
