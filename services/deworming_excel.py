from datetime import date, datetime
from io import BytesIO
from zipfile import ZipFile
from contextlib import closing

from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from services import deworming_service as svc

HEAD = ("宠主姓名", "宠主电话", "宠物姓名", "驱虫药品牌", "驱虫药效期", "到店使用时间", "剩余次数")
LOG = ("流水ID", "套餐ID", "使用时间", "使用人员", "撤销时间", "撤销人员", "撤销原因")
DATE = "yyyy-mm-dd"
TIME = DATE + " hh:mm:ss"


MAX_MB = 3
MAX_ROWS = 2000


class InvalidUpload(ValueError):
    pass


def preview(user, data):
    with svc.session(user):
        pass
    if not isinstance(data, bytes) or len(data) > MAX_MB * 1024**2:
        raise InvalidUpload(f"请上传不超过 {MAX_MB} MB 的 Excel 文件")
    try:
        with ZipFile(BytesIO(data)) as archive:
            parts = archive.infolist()
            if len(parts) > 200 or sum(p.file_size for p in parts) > 16 * 1024**2:
                raise InvalidUpload("工作簿解压后过大或内容过多，请拆分")
        with closing(load_workbook(BytesIO(data), read_only=True, keep_links=False)) as book:
            return read_rows(book.worksheets[0])
    except InvalidUpload:
        raise
    except Exception:
        raise InvalidUpload("无法读取 Excel，请检查文件及标准模板标题") from None


def read_rows(sheet):
    # 不信任工作簿声明的范围，限制迭代宽度并读取实际行。
    sheet.reset_dimensions()
    rows = sheet.iter_rows(max_col=7)
    if tuple(c.value for c in next(rows)) != HEAD:
        raise InvalidUpload("请使用标准模板的七列标题")
    values, errors = [], []
    for n, cells in enumerate(rows, 2):
        if n > MAX_ROWS + 1:
            raise InvalidUpload(f"第 {n} 行超出限制，每次最多 {MAX_ROWS} 行")
        raw = [c.value for c in cells]
        if all(v is None for v in raw):
            continue
        if type(raw[1]) is int and 0 <= raw[1] < 10**15:
            raw[1] = str(raw[1])
        values.append((n, raw))
        try:
            if any(c.data_type in ("f", "e") for c in cells):
                raise ValueError("不接受公式或错误单元格")
            svc.normalize(raw)
        except ValueError as exc:
            errors.append(f"第 {n} 行：{exc}")
    if not values:
        errors.append("没有待导入数据")
    return values, errors


def append(sheet, n, values):
    for col, value in enumerate(values, 1):
        cell = sheet.cell(n, col, value)
        if isinstance(cell.value, str):
            cell.data_type = "s"
        elif isinstance(cell.value, datetime):
            cell.number_format = TIME
        elif isinstance(cell.value, date):
            cell.number_format = DATE


def export(user, phone="", package=None, template=False):
    if template:
        with svc.session(user):
            rows, logs = [], []
    else:
        rows, logs = svc.records(user, phone, package, True)
    book = Workbook()
    sheet = book.active
    sheet.title = "套餐明细"
    sheet.append(HEAD if template else (*HEAD, "套餐ID"))
    for col, fmt in (("B", "@"), ("E", DATE), ("F", TIME), ("G", "0")):
        sheet.column_dimensions[col].number_format = fmt
    for n, p in enumerate(rows, 2):
        append(sheet, n, [p["owner"], p["phone"], p["pet"], p["brand"],
                       date.fromisoformat(p["expiry"]), parse_time(p["last_visit"]),
                       p["remaining"], p["id"]])
        sheet[f"B{n}"].number_format = "@"
        sheet[f"G{n}"].number_format = "0"
    # Excel 按 priority 升序执行，余额为零时先停止后续效期标红。
    warning = FormulaRule(formula=["AND(ISNUMBER(E2),E2<=TODAY()+31)"],
                          font=Font(color="FFFF0000"))
    warning.priority = 2
    exhausted = FormulaRule(formula=["AND(ISNUMBER($G2),$G2=0)"], stopIfTrue=True)
    exhausted.priority = 1
    sheet.conditional_formatting.add("E2:E1048576", warning)
    sheet.conditional_formatting.add("E2:E1048576", exhausted)
    if not template:
        history = book.create_sheet("使用历史")
        history.append(LOG)
        for n, l in enumerate(logs, 2):
            append(history, n, [l["id"], l["package_id"], parse_time(l["used_at"]),
                             l["used_by"], parse_time(l["undone_at"]), l["undone_by"], l["reason"]])
    for ws in book:
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for cell in ws[1]:
            cell.font = Font(color="FFFFFFFF", bold=True)
            cell.fill = PatternFill("solid", fgColor="FF16776D")
            ws.column_dimensions[get_column_letter(cell.column)].width = 24
    buf = BytesIO()
    book.save(buf)
    return buf.getvalue()


def parse_time(value):
    return datetime.fromisoformat(value) if value else None
