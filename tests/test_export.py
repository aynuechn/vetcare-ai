
from datetime import date, timedelta
from io import BytesIO

from openpyxl import load_workbook

from services.medicine_service import add_medicine
from services.inventory_service import stock_in, stock_out
from services.export_service import export_petmed_report


def future_date(days):
    return (
        date.today() + timedelta(days=days)
    ).isoformat()


def past_date(days):
    return (
        date.today() - timedelta(days=days)
    ).isoformat()


def test_export_excel_file(test_db):
    """测试 Excel 文件能否正常生成"""

    excel_data = export_petmed_report()

    assert isinstance(excel_data, bytes)
    assert len(excel_data) > 0


def test_export_has_five_sheets(test_db):
    """测试 Excel 是否包含五张工作表"""

    excel_data = export_petmed_report()

    workbook = load_workbook(
        BytesIO(excel_data),
        read_only=True
    )

    expected_sheets = [
        "药品基础信息",
        "批次库存明细",
        "药品效期预警",
        "出入库流水",
        "库存不足清单"
    ]

    assert workbook.sheetnames == expected_sheets

    workbook.close()


def test_export_medicine_data(test_db):
    """测试药品基础信息导出"""

    medicine_id = add_medicine(
        "Excel测试药品",
        "驱虫药",
        "0.4ml",
        "盒",
        5
    )

    excel_data = export_petmed_report()

    workbook = load_workbook(
        BytesIO(excel_data),
        read_only=True,
        data_only=True
    )

    ws = workbook["药品基础信息"]

    rows = list(ws.values)

    assert len(rows) == 2
    assert rows[1][0] == medicine_id
    assert rows[1][1] == "Excel测试药品"

    workbook.close()


def test_export_batch_data(test_db):
    """测试批次库存导出"""

    medicine_id = add_medicine(
        "批次测试药品",
        "消炎药",
        "规格A",
        "盒",
        5
    )

    stock_in(
        medicine_id,
        "EXCEL001",
        past_date(30),
        future_date(180),
        20
    )

    excel_data = export_petmed_report()

    workbook = load_workbook(
        BytesIO(excel_data),
        read_only=True
    )

    ws = workbook["批次库存明细"]

    rows = list(ws.values)

    assert len(rows) == 2
    assert rows[1][0] == "批次测试药品"
    assert rows[1][1] == "EXCEL001"
    assert rows[1][4] == 20

    workbook.close()


def test_export_expiry_alerts(test_db):
    """测试临期药品导出"""

    medicine_id = add_medicine(
        "临期Excel测试药品",
        "驱虫药",
        "规格A",
        "盒",
        5
    )

    stock_in(
        medicine_id,
        "EXCEL002",
        past_date(30),
        future_date(10),
        10
    )

    excel_data = export_petmed_report()

    workbook = load_workbook(
        BytesIO(excel_data),
        read_only=True
    )

    ws = workbook["药品效期预警"]

    rows = list(ws.values)

    assert len(rows) == 2
    assert rows[1][0] == "临期Excel测试药品"
    assert rows[1][5] == "即将过期"
    assert rows[1][6] == 10

    workbook.close()


def test_export_inventory_logs(test_db):
    """测试出入库流水导出"""

    medicine_id = add_medicine(
        "流水测试药品",
        "消炎药",
        "规格A",
        "盒",
        5
    )

    batch_id = stock_in(
        medicine_id,
        "EXCEL003",
        past_date(30),
        future_date(180),
        20
    )

    stock_out(
        medicine_id,
        batch_id,
        5,
        "Excel流水测试"
    )

    excel_data = export_petmed_report()

    workbook = load_workbook(
        BytesIO(excel_data),
        read_only=True
    )

    ws = workbook["出入库流水"]

    rows = list(ws.values)

    assert len(rows) == 3
    assert rows[1][0] == "流水测试药品"
    assert rows[1][2] == "出库"
    assert rows[1][3] == 5
    assert rows[2][2] == "入库"
    assert rows[2][3] == 20

    workbook.close()


def test_export_low_stock(test_db):
    """测试库存不足清单导出"""

    add_medicine(
        "库存不足测试药品",
        "驱虫药",
        "规格A",
        "盒",
        10
    )

    excel_data = export_petmed_report()

    workbook = load_workbook(
        BytesIO(excel_data),
        read_only=True
    )

    ws = workbook["库存不足清单"]

    rows = list(ws.values)

    assert len(rows) == 2
    assert rows[1][0] == "库存不足测试药品"
    assert rows[1][3] == 10
    assert rows[1][4] == 0

    workbook.close()
