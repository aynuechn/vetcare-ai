from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from io import BytesIO
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import pytest
from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

from database import db
from services import backup_service as backup
from services import deworming_excel as x
from services import deworming_service as s


@pytest.fixture
def user(db_connection):
    c = db_connection
    sid = c.execute("INSERT INTO staff(name) VALUES ('测试员')").lastrowid
    c.execute("INSERT INTO staff_accounts(staff_id,username,password_hash) VALUES (?, 'tester', ?)",
              (sid, uuid4().hex))
    c.commit()
    return dict(staff_id=sid, username="tester", name="测试员", role="测试")


def row(pet="团子", days=32, count=2, visit=None):
    return ("测试宠主", "00012345678", pet, "演示品牌",
            s.now().date()+timedelta(days=days), visit, count)


def add(user, *rows):
    return s.insert(user, enumerate(rows or [row()], 2), uuid4().hex)[0]


def get(user, pid):
    return s.records(user, package=pid)[0][0]


def test_search_edit(user):
    pid = add(user, row(), row("小白"), row())
    for query in ("1234", "00012345678"):
        assert len(s.records(user, query)[0]) == 3
    assert not s.records(user, "%")[0]
    s.change(user, pid, 0, "使用")
    s.change(user, pid, 1, "编辑", info=row("花花")[:5])
    rows, logs = s.records(user, package=pid, history=True)
    assert rows[0]["pet"] == "花花" and rows[0]["remaining"] == 1
    assert len(logs) == 1 and logs[0]["used_by"].startswith("测试员")
    assert logs[0]["used_at"] == rows[0]["last_visit"]


@pytest.mark.parametrize("days,count,expected", [
    (32, 1, "正常"), (31, 1, "临期"), (0, 1, "临期"),
    (-1, 1, "已过期 1 天"), (0, 0, "临期 · 已用完")])
def test_dates(user, days, count, expected):
    pid = add(user, row(days=days, count=count))
    assert s.status(get(user, pid)) == (days, expected)
    if days < 0 or not count:
        with pytest.raises(ValueError):
            s.change(user, pid, 0, "使用")
    else:
        s.change(user, pid, 0, "使用")
        assert get(user, pid)["remaining"] == 0
        with pytest.raises(ValueError, match="不足"):
            s.change(user, pid, 1, "使用")


@pytest.mark.parametrize("count", [1, 5])
def test_concurrency(user, count):
    pid = add(user, row(count=count))
    barrier = Barrier(6)

    def use(_):
        barrier.wait()
        try:
            s.change(user, pid, 0, "使用")
            return 1
        except ValueError:
            return 0

    with ThreadPoolExecutor(6) as pool:
        assert sum(pool.map(use, range(6))) == 1
    assert get(user, pid)["remaining"] == count-1
    assert len(s.records(user, history=True)[1]) == 1


def test_undo_delete(user, db_connection):
    visit = datetime(2020, 1, 1, 9, 30)
    pid = add(user, row(visit=visit))
    s.change(user, pid, 0, "使用")
    log = s.records(user, history=True)[1][0]["id"]
    s.change(user, pid, 1, "编辑", info=row(days=-1)[:5])
    for action in ("撤销", "删除", "纠错"):
        with pytest.raises(ValueError, match="原因"):
            s.change(user, pid, 2, action, reason=" ")
    s.change(user, pid, 2, "撤销", log=log, reason="选错")
    assert get(user, pid)["remaining"] == 2
    assert get(user, pid)["last_visit"] == str(visit)
    with pytest.raises(ValueError, match="已撤销"):
        s.change(user, pid, 3, "撤销", log=log, reason="重复")
    with pytest.raises(ValueError, match="过期"):
        s.change(user, pid, 3, "使用")
    s.change(user, pid, 3, "纠错", target=4, reason="核对")
    assert get(user, pid)["remaining"] == 4
    s.change(user, pid, 4, "删除", reason="误录")
    assert s.records(user, history=True) == ([], [])
    with pytest.raises(ValueError, match="删除"):
        s.change(user, pid, 5, "使用")
    assert db_connection.execute("SELECT reason FROM deworming_usage_logs").fetchone()[0] == "选错"
    trail = db_connection.execute(
        "SELECT action,delta,reason FROM deworming_audit WHERE package_id=? ORDER BY version",
        (pid,)).fetchall()
    assert [tuple(r) for r in trail] == [
        ("新增", 2, None), ("使用", -1, ""), ("编辑", 0, ""),
        ("撤销", 1, "选错"), ("纠错", 2, "核对"), ("删除", 0, "误录")]
    assert all(w.max_row == 1 for w in load_workbook(BytesIO(x.export(user))))


def file(user, *values):
    wb = load_workbook(BytesIO(x.export(user, template=True)))
    assert tuple(c.value for c in wb.active[1]) == x.HEAD
    assert wb.active.column_dimensions["B"].number_format == "@"
    for r in values:
        wb.active.append(r)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_import(user):
    rows, errors = x.preview(user, file(user, row(), row("豆豆")))
    assert not errors
    pid, other = s.insert(user, rows, "upload", True)
    assert get(user, pid)["remaining"] == 2 and not s.records(user, history=True)[1]
    s.change(user, pid, 0, "使用")
    with pytest.raises(ValueError, match="重复导入"):
        s.insert(user, rows, "another", True, True)
    similar = [(2, row(count=8))]
    with pytest.raises(ValueError, match="核对"):
        s.insert(user, similar, "new", True)
    s.insert(user, similar, "new", True, True)
    assert len(s.records(user)[0]) == 3


def test_rollback(user):
    values, errors = x.preview(user, file(user, row(), row("小白", count=-1)))
    assert "第 3 行" in errors[0]
    with pytest.raises(ValueError, match="第 3 行"):
        s.insert(user, values, "bad", True)
    assert not s.records(user)[0]
    with pytest.raises(ValueError, match="第 3 行"):
        s.insert(user, [(2, row()), (3, row())], "dup", True, True)
    assert not s.records(user)[0]
    s.insert(user, [(1, row())], "once")
    with pytest.raises(ValueError, match="重复提交"):
        s.insert(user, [(1, row())], "once")


def test_export(user):
    pid = add(user, row("=1+2"), ("主人", "999", *row()[2:]))
    s.change(user, pid, 0, "使用")
    log = s.records(user, history=True)[1][0]["id"]
    s.change(user, pid, 1, "撤销", log=log, reason="=3+4")
    s.change(user, pid, 2, "使用")
    for options, size in [({}, 3), (dict(phone="123"), 2), (dict(package=pid), 2)]:
        wb = load_workbook(BytesIO(x.export(user, **options)))
        sheet, history = wb.worksheets
        assert sheet.max_row == size and history.max_row == 3
        assert tuple(c.value for c in sheet[1])[:7] == x.HEAD
        cells = sheet[size]
        assert cells[1].value == "00012345678" and cells[1].number_format == "@"
        assert cells[2].data_type == history["G3"].data_type == "s"
        assert cells[4].is_date and cells[5].is_date and cells[6].value == 1
        assert cells[4].number_format == x.DATE and cells[5].number_format == x.TIME
        rule = sheet.conditional_formatting["E2:E1048576"][0]
        assert rule.formula == ["AND(ISNUMBER(E2),E2<=TODAY()+31)"]
        assert rule.dxf.font.color.rgb == "FFFF0000"


def test_restore(user, tmp_path, monkeypatch, db_connection):
    db_connection.close()  # Windows requires closed handles before replacing a file
    monkeypatch.setattr(backup, "BACKUP_DIR", tmp_path / "backups")
    pid = add(user)
    s.change(user, pid, 0, "使用")
    path = backup.create_backup()
    s.change(user, pid, 1, "删除", reason="测试")
    assert backup.restore_backup(path)
    db.init_database()
    assert get(user, pid)["remaining"] == 1
    assert len(s.records(user, history=True)[1]) == 1


def test_auth(user):
    for invalid in (None, dict(user, username="unknown")):
        for fn, args in [(s.records, ()), (s.change, (1, 0, "使用")),
                         (x.export, ()), (add, ())]:
            with pytest.raises(PermissionError):
                fn(invalid, *args)
    at = page()
    at.run()
    assert at.error and not at.button and not at.get("download_button")


def page():
    return AppTest.from_string(
        "from pages.deworming import render_deworming_page\nrender_deworming_page()",
        default_timeout=15)


def click(at, label):
    next(b for b in at.button if b.label == label).click().run()
    assert not at.exception


def test_page(user):
    pid = add(user, row(), row("小白"))
    at = page()
    at.session_state["user"] = user
    at.run()
    assert not at.exception
    at.text_input(key="dw_input").set_value("123").run()
    at.button(key=f"dw_open_{pid}").click().run()
    assert at.session_state["dw_id"] == pid and "团子" in at.text[0].value
    assert not at.text_input
    click(at, "登记本次到店使用")
    click(at, "取消")
    assert get(user, pid)["remaining"] == 2
    click(at, "登记本次到店使用")
    click(at, "确认使用")
    at.run()
    assert get(user, pid)["remaining"] == 1
    click(at, "返回搜索列表")
    assert at.text_input(key="dw_input").value == "123"
    at.button(key=f"dw_open_{pid}").click().run()
    s.change(user, pid, 1, "删除", reason="其他操作员")
    at.run()
    assert at.warning and at.text_input(key="dw_input").value == "123"


def test_app(user, monkeypatch):
    monkeypatch.setattr("streamlit.secrets", {})
    monkeypatch.setenv("VETCARE_DEMO_MODE", "0")
    at = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=20)
    at.run()
    assert not at.exception and not at.sidebar.radio
    at.session_state["user"] = user
    at.run()
    assert not at.exception
    at.sidebar.radio[0].set_value("驱虫套餐管理").run()
    assert len(at.metric) == 5
    click(at, "退出登录")
    assert "dw_phone" not in at.session_state and "user" not in at.session_state


def test_limits_and_formats(user, monkeypatch):
    with pytest.raises(ValueError, match="MB"):
        x.preview(user, bytes(3*1024**2 + 1))
    with pytest.raises(ValueError, match="无法读取"):
        x.preview(user, b"invalid")
    monkeypatch.setattr(x, "MAX_ROWS", 1)
    with pytest.raises(ValueError, match="第 3 行"):
        x.preview(user, file(user, row(), row()))
    for bad in ("=1+1", "1.23E+10", "", "abc"):
        _, errors = x.preview(user, file(user, (row()[0], bad, *row()[2:])))
        assert "第 2 行" in errors[0]
    for value in ("2030/1/1", "2030年1月1日", "2030-01-01"):
        assert s.normalize((*row()[:4], value, "2020/1/2 10:30", 2))[4:6] == (
            "2030-01-01", "2020-01-02 10:30:00")
    for bad in ("2025-02-29", None, "not a date"):
        with pytest.raises(ValueError, match="效期"):
            s.normalize((*row()[:4], bad, None, 2))
    add(user)
    errors, similar = s.check_import(user, [(2, row()), (3, row(count=9))])
    assert "第 2 行" in errors[0] and similar == ["3"]


def test_isolation(user, tmp_path, monkeypatch, db_connection):
    from services.export_service import export_petmed_report
    pid = add(user)
    s.change(user, pid, 0, "使用")
    db.init_database()
    assert get(user, pid)["remaining"] == 1
    assert db_connection.execute("SELECT count(*) FROM inventory_logs").fetchone()[0] == 0
    assert load_workbook(BytesIO(export_petmed_report())).sheetnames == [
        "药品基础信息", "批次库存明细", "药品效期预警", "出入库流水", "库存不足清单"]
    private = db.DB_PATH
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "vetcare_demo.db")
    db.init_database()
    for fn, args in [(backup.restore_backup, (private,)), (backup.check_backup, (private,)),
                     (backup.list_backups, ()), (backup.create_backup, ())]:
        with pytest.raises(PermissionError):
            fn(*args)
    with pytest.raises(PermissionError):
        s.insert(user, [(2, row())], "demo", True)
    with db.get_connection() as conn:
        assert conn.execute("SELECT count(*) FROM deworming_packages").fetchone()[0] == 0
    conn.close()


def test_form_workflow(user):
    at = page()
    at.session_state["user"] = user
    at.run()
    click(at, "新增套餐")
    for field, value in zip(at.text_input, row()[:4]):
        field.set_value(value)
    at.date_input[0].set_value(row()[4])
    click(at, "保存登记")
    at.run()
    assert len(s.records(user)[0]) == 1
    click(at, "查看详情")
    click(at, "编辑登记信息")
    assert at.text_input[2].value == "团子"
    at.text_input[2].set_value("另一个")
    click(at, "取消编辑")
    assert "团子" in at.text[0].value
    click(at, "登记本次到店使用")
    click(at, "确认使用")
    assert next(b for b in at.button if b.label == "登记本次到店使用").disabled
    click(at, "撤销错误使用记录")
    at.text_input[0].set_value("误触")
    click(at, "确认撤销")
    assert s.records(user)[0][0]["remaining"] == 1
    click(at, "删除套餐")
    at.text_input[0].set_value("误录")
    click(at, "确认删除")
    assert at.info and not s.records(user)[0]


def test_demo_login(tmp_path, monkeypatch):
    monkeypatch.setattr("streamlit.secrets", {})
    monkeypatch.setattr(db, "BASE_DIR", tmp_path)
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "private.db")
    monkeypatch.setenv("VETCARE_DEMO_MODE", "1")
    password = uuid4().hex
    monkeypatch.setenv("VETCARE_DEMO_PASSWORD", password)
    at = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=20)
    at.run()
    assert db.DB_PATH == tmp_path / "vetcare_demo.db"
    assert not at.exception and not at.sidebar.radio
    at.text_input[0].set_value("demo")
    at.text_input[1].set_value(password)
    click(at, "登录 VetCare AI")
    at.run()
    at.sidebar.radio[0].set_value("驱虫套餐管理").run()
    assert len(at.metric) == 5
    actor = at.session_state["user"]
    assert [m.value for m in at.metric] == ["5", "8", "2", "1", "1"]
    from database.demo_data import init_demo_data
    before = s.records(actor, history=True)
    init_demo_data(password)
    assert s.records(actor, history=True) == before
    assert not before[1]
    rows, errors = x.preview(actor, file(actor, row()))
    assert not errors
    imported = s.insert(actor, rows, "demo", True)
    at.run()
    at.button(key=f"dw_open_{imported[0]}").click().run()
    assert "团子" in at.text[0].value
    assert not (tmp_path / "private.db").exists()


def test_exhausted_display_and_excel(user):
    add(user, *(row(str(d), d, 0) for d in (-1, 0, 31, 32)))
    rows, _ = s.records(user)
    assert [s.display_status(p) for p in rows] == ["已用完"] * 4
    sheet = load_workbook(BytesIO(x.export(user))).active
    rules = sorted(sheet.conditional_formatting["E2:E1048576"], key=lambda r: r.priority)
    assert rules[0].priority < rules[1].priority
    assert rules[0].stopIfTrue and rules[0].formula == ["AND(ISNUMBER($G2),$G2=0)"]
    assert all(sheet.cell(i, 7).value == 0 for i in range(2, 6))
    at = page()
    at.session_state["user"] = user
    at.run()
    assert [m.value for m in at.metric] == ["4", "0", "0", "0", "4"]
    assert all(":red[" not in m.value for m in at.markdown)
    assert sum("已用完" in t.value for t in at.text) == 4
    at.button(key=f"dw_open_{rows[-1]['id']}").click().run()
    assert any(m.value == "已用完" for m in at.markdown)
    assert not any("过期" in w.value for w in at.warning)


def test_beijing_rollover_and_confirmation(user, monkeypatch):
    clock = datetime(2026, 12, 26, 23, 59, 59)
    monkeypatch.setattr(s, "now", lambda: clock)
    pid = add(user, row(days=0), row("小白", 32), row("用完", 31, 0))
    at = page()
    at.session_state["user"] = user
    at.run()
    assert [m.value for m in at.metric] == ["3", "4", "1", "0", "1"]
    assert sum(":red[" in m.value for m in at.markdown) == 1
    at.button(key=f"dw_open_{pid}").click().run()
    click(at, "登记本次到店使用")
    clock += timedelta(seconds=1)
    at.run()
    assert next(b for b in at.button if b.label == "登记本次到店使用").disabled
    assert not any(b.label == "确认使用" for b in at.button)
    assert get(user, pid)["remaining"] == 2 and not s.records(user, history=True)[1]
    click(at, "返回搜索列表")
    assert [m.value for m in at.metric] == ["3", "4", "1", "1", "1"]
    assert sum(":red[" in m.value for m in at.markdown) == 2


def test_exact_search_export_and_clear(user):
    phone = row()[1]
    other = ("另一宠主", "9"+phone, *row("其他宠物")[2:])
    first = add(user, row(), row("小白"), row(), other)
    rows, _ = s.records(user, phone)
    assert len(rows) == 3 and {p["phone"] for p in rows} == {phone}
    outside = s.records(user)[0][0]["id"]
    s.change(user, outside, 0, "使用")
    s.change(user, first, 0, "使用")
    wb = load_workbook(BytesIO(x.export(user, phone=phone)))
    assert wb.active.max_row == 4 and wb["使用历史"].max_row == 2
    assert wb["使用历史"]["B2"].value == first
    for cells in wb.active.iter_rows(min_row=2, values_only=True):
        assert cells[:2] == ("测试宠主", phone)
        assert cells[6] == get(user, cells[7])["remaining"]
    at = page()
    at.session_state["user"] = user
    at.run()
    at.text_input(key="dw_input").set_value(phone).run()
    assert sum(b.label == "查看详情" for b in at.button) == 3
    at.button(key=f"dw_open_{first}").click().run()
    at.run()
    assert at.session_state["dw_id"] == first and "团子" in at.text[0].value
    click(at, "返回搜索列表")
    assert at.text_input(key="dw_input").value == phone
    click(at, "清空搜索条件")
    assert at.text_input(key="dw_input").value == ""
    assert sum(b.label == "查看详情" for b in at.button) == 4
    at.button(key=f"dw_open_{outside}").click().run()
    assert "其他宠物" in at.text[0].value


def test_delete_isolated_and_undo_audit(user, db_connection):
    pid = add(user, row(), row("同户"))
    other = s.records(user)[0][0]
    s.change(user, pid, 0, "使用")
    log = s.records(user, history=True)[1][0]["id"]
    with pytest.raises(ValueError, match="不存在"):
        s.change(user, other["id"], 0, "撤销", log=log, reason="错选套餐")
    s.change(user, pid, 1, "撤销", log=log, reason="误扣")
    s.change(user, pid, 2, "删除", reason="录入有误")
    assert s.records(user, history=True) == ([other], [])
    assert get(user, other["id"]) == other
    assert load_workbook(BytesIO(x.export(user))).active["C2"].value == "同户"
    trail = db_connection.execute(
        "SELECT action,log_id FROM deworming_audit WHERE package_id=? ORDER BY version",
        (pid,)).fetchall()
    assert [tuple(r) for r in trail][1:3] == [("使用", log), ("撤销", log)]
    record = db_connection.execute("SELECT * FROM deworming_usage_logs WHERE id=?", (log,)).fetchone()
    assert record["used_at"] and record["undone_at"] and record["reason"] == "误扣"


def test_invalid_batch_preserves_existing(user):
    add(user, row("已有宠物"))
    before = s.records(user, history=True)
    with pytest.raises(ValueError, match="无法读取"):
        x.preview(user, b"")
    assert x.preview(user, file(user)) == ([], ["没有待导入数据"])
    for col, invalid in enumerate((None, "1e8", " ", "", "2026/2/30", "明天", -1)):
        bad = list(row("错误"))
        bad[col] = invalid
        values, errors = x.preview(user, file(user, row(), bad, row("末行")))
        assert len(values) == 3 and "第 3 行" in errors[0]
        with pytest.raises(ValueError, match="第 3 行"):
            s.insert(user, values, uuid4().hex, importing=True)
        assert s.records(user, history=True) == before


def test_upload_preview_and_duplicate_ui(user):
    at = page()
    at.session_state["user"] = user
    at.run()
    mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    invalid = file(user, row(), row("错误", count=-1))
    at.file_uploader[0].set_value(("bad.xlsx", invalid, mime)).run()
    assert len(at.dataframe[0].value) == 2 and "第 3 行" in at.error[0].value
    assert not any(b.label == "确认导入" for b in at.button)
    data = file(user, row(), row("小白"))
    at.file_uploader[0].set_value(("valid.xlsx", data, mime)).run()
    assert len(at.dataframe[0].value) == 2 and not s.records(user)[0]
    click(at, "确认导入")
    assert len(s.records(user)[0]) == 2
    at.file_uploader[0].set_value(("again.xlsx", data, mime)).run()
    assert "重复导入" in at.error[0].value
    assert not any(b.label == "确认导入" for b in at.button)
    assert len(s.records(user)[0]) == 2


def test_delete_confirmation_guard(user, db_connection):
    pid = add(user, row(), row("另一只"))
    s.change(user, pid, 0, "使用")
    other = s.records(user)[0][0]
    before = list(db_connection.iterdump())
    at = page()
    at.session_state["user"] = user
    at.run()
    at.text_input(key="dw_input").set_value("123").run()
    at.button(key=f"dw_open_{pid}").click().run()
    click(at, "删除套餐")
    assert any("再次确认" in e.value for e in at.error)
    assert any(all(v in t.value for v in [f"#{pid}", "测试宠主", "团子", "演示品牌"])
               for t in at.text)
    assert list(db_connection.iterdump()) == before
    at.text_input[0].set_value("输入后取消")
    click(at, "取消")
    assert list(db_connection.iterdump()) == before
    click(at, "删除套餐")
    at.text_input[0].set_value("   ")
    click(at, "确认删除")
    assert any("请填写删除原因" in e.value for e in at.error)
    assert list(db_connection.iterdump()) == before
    at.text_input[0].set_value("重复建档")
    click(at, "确认删除")
    at.run()
    assert at.text_input(key="dw_input").value == "123"
    assert s.records(user, history=True) == ([other], [])
    wb = load_workbook(BytesIO(x.export(user)))
    assert wb.active.max_row == 2 and wb.active["H2"].value == other["id"]
    assert wb["使用历史"].max_row == 1
    with pytest.raises(ValueError, match="已被删除"):
        s.change(user, pid, 1, "删除", reason="重复请求")
    c = db_connection
    assert c.execute("SELECT deleted FROM deworming_packages WHERE id=?", (pid,)).fetchone()[0] == 1
    assert c.execute("SELECT count(*) FROM deworming_usage_logs WHERE package_id=?", (pid,)).fetchone()[0] == 1
    audit = c.execute("SELECT * FROM deworming_audit WHERE package_id=? ORDER BY version",
                      (pid,)).fetchall()
    assert [a["action"] for a in audit] == ["新增", "使用", "删除"]
    assert audit[-1]["reason"] == "重复建档" and "测试员" in audit[-1]["actor"]
    assert datetime.fromisoformat(audit[-1]["at"]) <= s.now()
    assert c.execute("SELECT count(*) FROM inventory_logs").fetchone()[0] == 0
