
from datetime import date
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from database.db import get_connection


def fetch_data(conn, sql, params=()):
    """执行查询并转换为字典列表"""

    cursor = conn.execute(sql, params)
    columns = [item[0] for item in cursor.description]

    return [
        dict(zip(columns, tuple(row)))
        for row in cursor.fetchall()
    ]


def style_sheet(ws):
    """设置 Excel 工作表样式"""

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    for cell in ws[1]:
        cell.font = Font(
            bold=True,
            color="FFFFFF"
        )

        cell.fill = PatternFill(
            fill_type="solid",
            fgColor="2878B5"
        )

        cell.alignment = Alignment(
            horizontal="center",
            vertical="center"
        )

    for column_cells in ws.columns:
        max_length = 0
        column_letter = get_column_letter(
            column_cells[0].column
        )

        for cell in column_cells:
            value = str(cell.value or "")
            max_length = max(max_length, len(value))

        ws.column_dimensions[column_letter].width = min(
            max(max_length + 4, 12),
            35
        )


def write_sheet(ws, headers, rows):
    """写入表头和数据"""

    ws.append(headers)

    for row in rows:
        ws.append([
            row.get(header, "")
            for header in headers
        ])

    style_sheet(ws)


def export_petmed_report():
    """生成包含五张工作表的 Excel 报表"""

    conn = get_connection()

    try:
        workbook = Workbook()

        # 删除默认工作表
        default_sheet = workbook.active
        workbook.remove(default_sheet)

        today = date.today().isoformat()

        # 1. 药品基础信息
        ws = workbook.create_sheet("药品基础信息")

        medicines = fetch_data(
            conn,
            """
            SELECT
                id AS 药品ID,
                name AS 药品名称,
                category AS 药品分类,
                specification AS 规格,
                unit AS 单位,
                min_stock AS 库存预警值,
                created_at AS 创建时间
            FROM medicines
            ORDER BY id
            """
        )

        write_sheet(
            ws,
            [
                "药品ID", "药品名称", "药品分类",
                "规格", "单位", "库存预警值", "创建时间"
            ],
            medicines
        )

        # 2. 批次库存明细
        ws = workbook.create_sheet("批次库存明细")

        batches = fetch_data(
            conn,
            """
            SELECT
                m.name AS 药品名称,
                b.batch_no AS 批次号,
                b.production_date AS 生产日期,
                b.expiry_date AS 有效期,
                b.quantity AS 当前库存,
                m.unit AS 单位
            FROM batches b
            JOIN medicines m
                ON b.medicine_id = m.id
            ORDER BY b.expiry_date ASC
            """
        )

        write_sheet(
            ws,
            [
                "药品名称", "批次号", "生产日期",
                "有效期", "当前库存", "单位"
            ],
            batches
        )

        # 3. 药品效期预警
        ws = workbook.create_sheet("药品效期预警")

        expiry_batches = fetch_data(
            conn,
            """
            SELECT
                m.name AS 药品名称,
                b.batch_no AS 批次号,
                b.expiry_date AS 有效期,
                b.quantity AS 当前库存,
                m.unit AS 单位
            FROM batches b
            JOIN medicines m
                ON b.medicine_id = m.id
            WHERE b.quantity > 0
            ORDER BY b.expiry_date ASC
            """
        )

        expiry_rows = []

        for item in expiry_batches:
            expiry = date.fromisoformat(item["有效期"])
            remaining = (expiry - date.today()).days

            if remaining < 0:
                status = "已过期"
            elif remaining <= 30:
                status = "即将过期"
            else:
                status = "正常"

            expiry_rows.append({
                **item,
                "预警状态": status,
                "剩余天数": remaining
            })

        write_sheet(
            ws,
            [
                "药品名称", "批次号", "有效期",
                "当前库存", "单位", "预警状态", "剩余天数"
            ],
            expiry_rows
        )

        # 4. 出入库流水记录
        ws = workbook.create_sheet("出入库流水")

        logs = fetch_data(
            conn,
            """
            SELECT
                m.name AS 药品名称,
                b.batch_no AS 批次号,
                l.action AS 操作类型,
                l.quantity AS 操作数量,
                l.note AS 备注,
                l.created_at AS 操作时间
            FROM inventory_logs l
            JOIN medicines m
                ON l.medicine_id = m.id
            LEFT JOIN batches b
                ON l.batch_id = b.id
            ORDER BY l.created_at DESC, l.id DESC
            """
        )

        for item in logs:
            if item["操作类型"] == "IN":
                item["操作类型"] = "入库"
            elif item["操作类型"] == "OUT":
                item["操作类型"] = "出库"

        write_sheet(
            ws,
            [
                "药品名称", "批次号", "操作类型",
                "操作数量", "备注", "操作时间"
            ],
            logs
        )

        # 5. 库存不足清单
        ws = workbook.create_sheet("库存不足清单")

        low_stock = fetch_data(
            conn,
            """
            SELECT
                m.name AS 药品名称,
                m.category AS 药品分类,
                m.unit AS 单位,
                m.min_stock AS 库存预警值,
                COALESCE(SUM(b.quantity), 0) AS 当前库存
            FROM medicines m
            LEFT JOIN batches b
                ON m.id = b.medicine_id
            GROUP BY m.id
            HAVING COALESCE(SUM(b.quantity), 0) <= m.min_stock
            ORDER BY 当前库存 ASC
            """
        )

        write_sheet(
            ws,
            [
                "药品名称", "药品分类", "单位",
                "库存预警值", "当前库存"
            ],
            low_stock
        )

        # 输出 Excel 二进制数据
        output = BytesIO()
        workbook.save(output)
        output.seek(0)

        return output.getvalue()

    finally:
        conn.close()
