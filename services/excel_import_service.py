from openpyxl import Workbook
from io import BytesIO
import math

import pandas as pd

from database.db import get_connection
from services.inventory_service import (
    validate_date,
    write_operation_log,
)


MEDICINE_SHEET = "药品信息"
BATCH_SHEET = "批次库存"

MEDICINE_COLUMNS = [
    "药品名称",
    "分类",
    "规格",
    "单位",
    "最低库存",
]

BATCH_COLUMNS = [
    "药品名称",
    "批次号",
    "生产日期",
    "有效期",
    "数量",
]


def _is_empty(value):
    """判断 Excel 单元格是否为空。"""
    if value is None:
        return True

    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def _text(value, field, row_number, required=True):
    """读取并检查文本字段。"""
    if _is_empty(value):
        if required:
            raise ValueError(
                f"第 {row_number} 行：{field}不能为空"
            )
        return ""

    result = str(value).strip()

    if required and not result:
        raise ValueError(
            f"第 {row_number} 行：{field}不能为空"
        )

    return result


def _integer(value, field, row_number, minimum):
    """检查整数类型，拒绝小数和非法数量。"""
    if _is_empty(value) or isinstance(value, bool):
        raise ValueError(
            f"第 {row_number} 行：{field}不能为空"
        )

    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(
            f"第 {row_number} 行：{field}必须是整数"
        )

    if not math.isfinite(number) or not number.is_integer():
        raise ValueError(
            f"第 {row_number} 行：{field}必须是整数"
        )

    number = int(number)

    if number < minimum:
        raise ValueError(
            f"第 {row_number} 行：{field}不能小于{minimum}"
        )

    return number


def _date(value, field, row_number, required=True):
    """统一处理 Excel 日期和文本日期。"""
    if _is_empty(value):
        if required:
            raise ValueError(
                f"第 {row_number} 行：{field}不能为空"
            )
        return None

    try:
        result = pd.to_datetime(
            value,
            errors="raise"
        ).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OverflowError):
        raise ValueError(
            f"第 {row_number} 行：{field}格式错误"
        )

    return result


def _read_excel(file_bytes):
    """读取并检查两个工作表。"""
    try:
        sheets = pd.read_excel(
            BytesIO(file_bytes),
            sheet_name=None,
            dtype=object
        )
    except Exception as exc:
        raise ValueError(
            f"Excel 文件读取失败：{exc}"
        )

    if MEDICINE_SHEET not in sheets:
        raise ValueError(
            f"缺少工作表：{MEDICINE_SHEET}"
        )

    if BATCH_SHEET not in sheets:
        raise ValueError(
            f"缺少工作表：{BATCH_SHEET}"
        )

    medicine_df = sheets[MEDICINE_SHEET]
    batch_df = sheets[BATCH_SHEET]

    for sheet_name, dataframe, required_columns in [
        (MEDICINE_SHEET, medicine_df, MEDICINE_COLUMNS),
        (BATCH_SHEET, batch_df, BATCH_COLUMNS),
    ]:
        missing = [
            column
            for column in required_columns
            if column not in dataframe.columns
        ]

        if missing:
            raise ValueError(
                f"{sheet_name} 缺少列：{', '.join(missing)}"
            )

    medicine_df = medicine_df.dropna(how="all")
    batch_df = batch_df.dropna(how="all")

    if medicine_df.empty:
        raise ValueError("药品信息工作表没有数据")

    if batch_df.empty:
        raise ValueError("批次库存工作表没有数据")

    return medicine_df, batch_df


def import_inventory_excel(file_bytes, staff_id=None):
    """
    批量导入药品和批次库存。

    所有数据库写入使用同一个事务：
    任意一行失败，全部回滚。

    已存在的药品复用原 ID。
    已存在的批次直接拒绝，避免重复增加库存。
    """

    if not isinstance(file_bytes, bytes) or not file_bytes:
        raise ValueError("请上传有效的 Excel 文件")

    medicine_df, batch_df = _read_excel(file_bytes)

    medicines = []
    batches = []

    medicine_names = set()
    batch_keys = set()

    # -----------------------------
    # 第一部分：预先校验药品信息
    # -----------------------------

    for index, row in medicine_df.iterrows():
        row_number = index + 2

        name = _text(
            row["药品名称"], "药品名称", row_number
        )

        if name in medicine_names:
            raise ValueError(
                f"药品信息中存在重复药品：{name}"
            )

        medicine_names.add(name)

        min_stock = _integer(
            row["最低库存"],
            "最低库存",
            row_number,
            0
        )

        medicines.append({
            "name": name,
            "category": _text(
                row["分类"], "分类", row_number, False
            ),
            "specification": _text(
                row["规格"], "规格", row_number, False
            ),
            "unit": _text(
                row["单位"], "单位", row_number
            ),
            "min_stock": min_stock,
        })

    # -----------------------------
    # 第二部分：预先校验批次信息
    # -----------------------------

    for index, row in batch_df.iterrows():
        row_number = index + 2

        name = _text(
            row["药品名称"], "药品名称", row_number
        )

        batch_no = _text(
            row["批次号"], "批次号", row_number
        )

        production_date = _date(
            row["生产日期"],
            "生产日期",
            row_number,
            False
        )

        expiry_date = _date(
            row["有效期"],
            "有效期",
            row_number
        )

        quantity = _integer(
            row["数量"],
            "数量",
            row_number,
            1
        )

        if production_date and production_date > expiry_date:
            raise ValueError(
                f"第 {row_number} 行：生产日期不能晚于有效期"
            )

        if expiry_date < pd.Timestamp.today().strftime("%Y-%m-%d"):
            raise ValueError(
                f"第 {row_number} 行：不能导入已经过期的批次"
            )

        key = (name, batch_no)

        if key in batch_keys:
            raise ValueError(
                f"Excel 中存在重复批次：{name} / {batch_no}"
            )

        batch_keys.add(key)

        batches.append({
            "name": name,
            "batch_no": batch_no,
            "production_date": production_date,
            "expiry_date": expiry_date,
            "quantity": quantity,
        })

    # 批次对应的药品必须存在于药品工作表中。
    for batch in batches:
        if batch["name"] not in medicine_names:
            raise ValueError(
                f"批次药品未出现在药品信息表中：{batch['name']}"
            )

    # -----------------------------
    # 第三部分：数据库单事务写入
    # -----------------------------

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        # 检查操作人员
        if staff_id is not None:
            staff = conn.execute(
                """
                SELECT id
                FROM staff
                WHERE id = ? AND is_active = 1
                """,
                (staff_id,)
            ).fetchone()

            if not staff:
                raise ValueError("操作人员不存在或已停用")

        medicine_id_map = {}
        new_medicine_count = 0

        # 创建新药品或匹配已有药品
        for medicine in medicines:
            existing = conn.execute(
                """
                SELECT id
                FROM medicines
                WHERE name = ?
                """,
                (medicine["name"],)
            ).fetchall()

            if len(existing) > 1:
                raise ValueError(
                    f"数据库中存在多个同名药品：{medicine['name']}"
                )

            if existing:
                medicine_id = existing[0]["id"]

            else:
                cursor = conn.execute(
                    """
                    INSERT INTO medicines (
                        name,
                        category,
                        specification,
                        unit,
                        min_stock
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        medicine["name"],
                        medicine["category"],
                        medicine["specification"],
                        medicine["unit"],
                        medicine["min_stock"],
                    )
                )

                medicine_id = cursor.lastrowid
                new_medicine_count += 1

            medicine_id_map[medicine["name"]] = medicine_id

        total_quantity = 0

        # 创建批次、库存流水和审计记录
        for batch in batches:
            medicine_id = medicine_id_map[batch["name"]]

            existing_batch = conn.execute(
                """
                SELECT id
                FROM batches
                WHERE medicine_id = ? AND batch_no = ?
                """,
                (medicine_id, batch["batch_no"])
            ).fetchone()

            if existing_batch:
                raise ValueError(
                    f"批次已经存在，已阻止重复导入："
                    f"{batch['name']} / {batch['batch_no']}"
                )

            cursor = conn.execute(
                """
                INSERT INTO batches (
                    medicine_id,
                    batch_no,
                    production_date,
                    expiry_date,
                    quantity
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    medicine_id,
                    batch["batch_no"],
                    batch["production_date"],
                    batch["expiry_date"],
                    batch["quantity"],
                )
            )

            batch_id = cursor.lastrowid
            quantity = batch["quantity"]

            note = "Excel批量导入"

            conn.execute(
                """
                INSERT INTO inventory_logs (
                    medicine_id,
                    batch_id,
                    action,
                    quantity,
                    note
                )
                VALUES (?, ?, 'IN', ?, ?)
                """,
                (
                    medicine_id,
                    batch_id,
                    quantity,
                    note
                )
            )

            write_operation_log(
                conn,
                staff_id,
                "IN",
                medicine_id,
                batch_id,
                quantity,
                note
            )

            total_quantity += quantity

        conn.commit()

        return {
            "success": True,
            "new_medicines": new_medicine_count,
            "total_medicines": len(medicines),
            "new_batches": len(batches),
            "total_quantity": total_quantity,
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

def create_inventory_import_template():
    """生成药品和批次库存 Excel 导入模板。"""

    workbook = Workbook()

    # 工作表一：药品信息
    medicine_sheet = workbook.active
    medicine_sheet.title = MEDICINE_SHEET

    medicine_sheet.append(MEDICINE_COLUMNS)

    medicine_sheet.freeze_panes = "A2"
    medicine_sheet.auto_filter.ref = "A1:E1"

    medicine_widths = [22, 18, 20, 12, 14]

    for index, width in enumerate(medicine_widths, 1):
        medicine_sheet.column_dimensions[
            chr(64 + index)
        ].width = width

    # 工作表二：批次库存
    batch_sheet = workbook.create_sheet(BATCH_SHEET)

    batch_sheet.append(BATCH_COLUMNS)

    batch_sheet.freeze_panes = "A2"
    batch_sheet.auto_filter.ref = "A1:E1"

    batch_widths = [22, 20, 18, 18, 14]

    for index, width in enumerate(batch_widths, 1):
        batch_sheet.column_dimensions[
            chr(64 + index)
        ].width = width

    # 表头样式
    from openpyxl.styles import Font, PatternFill, Alignment

    for sheet in [medicine_sheet, batch_sheet]:
        for cell in sheet[1]:
            cell.font = Font(
                bold=True,
                color="FFFFFF"
            )
            cell.fill = PatternFill(
                fill_type="solid",
                fgColor="168C83"
            )
            cell.alignment = Alignment(
                horizontal="center"
            )

    # 返回 Excel 文件字节
    output = BytesIO()
    workbook.save(output)
    workbook.close()

    return output.getvalue()
