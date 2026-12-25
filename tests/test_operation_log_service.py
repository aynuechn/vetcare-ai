
import pytest

from database.db import get_connection
from services.staff_service import add_staff
from services.operation_log_service import (
    get_operation_logs,
    get_operation_log_summary
)


def insert_test_log(
    staff_id,
    staff_name,
    action,
    medicine_name,
    batch_no,
    quantity,
    created_at
):
    """直接写入测试审计数据"""

    conn = get_connection()

    try:
        conn.execute(
            """
            INSERT INTO operation_logs (
                staff_id,
                staff_name_snapshot,
                action,
                medicine_name_snapshot,
                batch_no_snapshot,
                quantity,
                note,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                staff_id,
                staff_name,
                action,
                medicine_name,
                batch_no,
                quantity,
                "自动化测试",
                created_at
            )
        )

        conn.commit()

    finally:
        conn.close()


@pytest.fixture
def audit_data(test_db):
    """准备独立审计测试数据"""

    staff_a = add_staff("测试员工A", "医生")
    staff_b = add_staff("测试员工B", "仓管")

    insert_test_log(
        staff_a,
        "测试员工A",
        "IN",
        "大宠爱",
        "BATCH001",
        10,
        "2026-12-24 09:00:00"
    )

    insert_test_log(
        staff_a,
        "测试员工A",
        "OUT",
        "大宠爱",
        "BATCH001",
        3,
        "2026-12-24 10:00:00"
    )

    insert_test_log(
        staff_b,
        "测试员工B",
        "OUT",
        "驱虫药",
        "BATCH002",
        5,
        "2026-12-23 15:00:00"
    )

    return {
        "staff_a": staff_a,
        "staff_b": staff_b
    }


def test_get_all_operation_logs(audit_data):
    """测试查询全部记录"""

    logs = get_operation_logs()

    assert len(logs) == 3


def test_filter_by_staff(audit_data):
    """测试按工作人员筛选"""

    logs = get_operation_logs(
        staff_id=audit_data["staff_a"]
    )

    assert len(logs) == 2

    assert all(
        log["staff_id"] == audit_data["staff_a"]
        for log in logs
    )


def test_filter_by_action(audit_data):
    """测试按入库和出库类型筛选"""

    logs = get_operation_logs(action="OUT")

    assert len(logs) == 2

    assert all(
        log["action"] == "OUT"
        for log in logs
    )


def test_search_by_keyword(audit_data):
    """测试按药品名称搜索"""

    logs = get_operation_logs(
        keyword="大宠爱"
    )

    assert len(logs) == 2

    assert all(
        log["medicine_name_snapshot"] == "大宠爱"
        for log in logs
    )


def test_filter_by_date(audit_data):
    """测试按日期筛选"""

    logs = get_operation_logs(
        start_date="2026-12-24",
        end_date="2026-12-24"
    )

    assert len(logs) == 2


def test_operation_log_summary(audit_data):
    """测试审计数据统计"""

    summary = get_operation_log_summary()

    assert summary["total_count"] == 3
    assert summary["stock_in_count"] == 1
    assert summary["stock_out_count"] == 2
    assert summary["staff_count"] == 2


def test_invalid_date_range(audit_data):
    """测试错误日期范围"""

    with pytest.raises(ValueError):
        get_operation_logs(
            start_date="2026-12-25",
            end_date="2026-12-24"
        )


def test_invalid_action(audit_data):
    """测试错误操作类型"""

    with pytest.raises(ValueError):
        get_operation_logs(action="DELETE")


def test_invalid_limit(audit_data):
    """测试无效查询数量"""

    with pytest.raises(ValueError):
        get_operation_logs(limit=0)
