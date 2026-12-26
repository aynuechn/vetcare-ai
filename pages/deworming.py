from datetime import date
from hashlib import sha256
import sqlite3
from uuid import uuid4

import streamlit as st

from services import deworming_service as svc
from services import deworming_excel as excel


def go(pid=None, mode="", message=""):
    st.session_state.update(dw_id=pid, dw_mode=mode, dw_message=message)
    st.rerun()


def download(user, title, **options):
    st.download_button(title, excel.export(user, **options), title + ".xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       on_click="ignore")


def editor(user, p=None):
    pid = p and p["id"]
    key = f"dw_edit_{pid}"
    if st.button("取消编辑" if p else "取消新增"):
        go(pid)
    with st.form(key):
        info = [st.text_input(label, p[k] if p else "", max_chars=100, key=f"dw_field_{pid}_{k}")
                for label, k in zip(excel.HEAD[:4], svc.FIELDS)]
        info.append(st.date_input("驱虫药效期", date.fromisoformat(p["expiry"]) if p else None,
                                  min_value=date(1900, 1, 1), max_value=date.max))
        if not p:
            count = st.number_input("初始次数", 0, 999999999, 1)
        if st.form_submit_button("保存登记"):
            if p:
                svc.change(user, pid, p["version"], "编辑", info=info)
                go(pid, message="编辑成功")
            svc.insert(user, [(1, (*info, None, count))], st.session_state.dw_token)
            go(message="新增成功")


def upload(user):
    st.caption(f"最多 {excel.MAX_MB} MB / {excel.MAX_ROWS} 行，电话请按文本填写。仅导入首表前七列。")
    file = st.file_uploader("Excel 批量导入", type=["xlsx"], max_upload_size=excel.MAX_MB,
                            key=f"dw_upload_{st.session_state.get('dw_batch', 0)}")
    if not file:
        return
    data = file.getvalue()
    token = sha256(data).hexdigest()
    values, errors = excel.preview(user, data)
    st.dataframe([{"行号": n, **dict(zip(excel.HEAD, map(str, row)))}
                  for n, row in values], hide_index=True)
    similar = []
    if not errors:
        errors, similar = svc.check_import(user, values)
    if errors:
        st.error("无法导入\n\n" + "\n\n".join(errors))
        return
    confirmed = False
    if similar:
        st.warning("同电话、宠物、品牌和效期的相似记录，请核对行号 " + "、".join(similar))
        confirmed = st.checkbox("确认相似记录各为独立套餐", key="dw_check_" + token)
    if st.button("确认导入", key="dw_import_" + token, disabled=bool(similar and not confirmed)):
        ids = svc.insert(user, values, token, importing=True, confirmed=confirmed)
        st.session_state.dw_batch = st.session_state.get("dw_batch", 0) + 1
        go(message=f"成功导入 {len(ids)} 条套餐")


def expiry(col, p):
    label = svc.display_status(p)
    warn = label == "临期" or label.startswith("已过期")
    col.markdown(f":red[{p['expiry']}]" if warn else p["expiry"])
    return label


def listing(user):
    state = st.session_state
    rows, _ = svc.records(user)
    labels = [svc.display_status(p) for p in rows]
    counts = [len(rows), sum(p["remaining"] for p in rows), labels.count("临期"),
              sum(label.startswith("已过期") for label in labels), labels.count("已用完")]
    for col, title, count in zip(st.columns(5), ["套餐记录", "剩余总次数", "临期", "已过期", "已用完"], counts):
        col.metric(title, count)
    if st.button("新增套餐", type="primary"):
        state.dw_token = uuid4().hex
        go(mode="新增")
    with st.expander("Excel 批量导入"):
        download(user, "下载 Excel 导入模板", template=True)
        try:
            upload(user)
        except ValueError as exc:
            st.error(str(exc))
    if st.button("清空搜索条件"):
        state.dw_phone = ""
        state.dw_input = ""
    state.dw_phone = st.text_input("手机号搜索", state.get("dw_phone", ""), key="dw_input").strip()
    left, right = st.columns(2)
    with left:
        download(user, "导出全部套餐")
    with right:
        download(user, "导出搜索结果", phone=state.dw_phone)
    matches = svc.records(user, phone=state.dw_phone)[0] if state.dw_phone else rows
    if not matches:
        st.info("没有符合条件的搜索结果")
    if len(matches) > 30:
        page = st.number_input("页码（每页 30 条）", 1, (len(matches)+29)//30, 1,
                               key="dw_page")
        matches = matches[(page-1)*30:page*30]
    for p in matches:
        with st.container(border=True):
            a, b, c, d = st.columns([3, 3, 3, 2])
            a.text(f"#{p['id']}  {p['owner']} · {p['pet']}\n{p['phone']}")
            b.text(p["brand"])
            label = expiry(b, p)
            c.text(f"剩余 {p['remaining']} 次 · {label}")
            c.caption("最近到店 " + (p["last_visit"] or "暂无"))
            if d.button("查看详情", key=f"dw_open_{p['id']}"):
                go(p["id"])


def detail(user, pid):
    rows, logs = svc.records(user, package=pid, history=True)
    if not rows:
        go(message=svc.MISSING)
    p = rows[0]
    if st.button("返回搜索列表"):
        go()
    st.subheader(f"套餐 #{pid}")
    st.text(f"宠主 {p['owner']} · 电话 {p['phone']} · 宠物 {p['pet']} · 品牌 {p['brand']}")
    st.caption("驱虫药效期")
    st.write(expiry(st, p))
    remaining = p["remaining"]
    used = sum(not l["undone_at"] for l in logs)
    st.progress(remaining / max(1, remaining + used),
                text=f"基准 {p['initial']} 次 · 已登记使用 {used} 次 · 剩余 {remaining} 次")
    st.caption("最近到店 " + (p["last_visit"] or "暂无") + "（北京时间）")
    if p["baseline_visit"]:
        st.caption("导入基准到店时间 " + p["baseline_visit"] + "，不计入系统流水")
    mode = st.session_state.dw_mode
    if mode:
        if mode == "使用" and svc.status(p)[0] < 0:
            go(pid)
        if st.session_state.dw_version != p["version"]:
            go(pid, message=svc.STALE)
        if mode == "删除":
            confirm_delete(user, p)
        elif mode == "编辑":
            editor(user, p)
        else:
            confirm(user, p, mode, logs)
        return
    download(user, "导出当前套餐", package=pid)
    blocked = not remaining or svc.status(p)[0] < 0
    if blocked:
        st.warning("剩余次数不足" if not remaining else "药品已过期")
    options = [("使用", "登记本次到店使用", bool(blocked)), ("编辑", "编辑登记信息", False),
               ("纠错", "纠正剩余次数", False), ("删除", "删除套餐", False)]
    for col, (action, title, disabled) in zip(st.columns(4), options):
        if col.button(title, disabled=disabled, key=f"dw_{pid}_{action}_{p['version']}"):
            st.session_state.dw_version = p["version"]
            go(pid, action)
    st.subheader("到店使用历史")
    if not logs:
        st.info("暂无系统使用流水")
    for l in logs:
        st.text(f"流水 #{l['id']} · {l['used_at']} · {l['used_by']}")
        if l["undone_at"]:
            st.text(f"已撤销 · {l['undone_at']} · {l['undone_by']} · {l['reason']}")
        elif st.button("撤销错误使用记录", key=f"dw_undo_{l['id']}"):
            st.session_state.update(dw_version=p["version"], dw_log=l["id"])
            go(pid, "撤销")


def confirm_delete(user, p):
    pid, version = p["id"], p["version"]
    with st.form(f"dw_delete_{pid}_{version}", enter_to_submit=False):
        st.error("请再次确认删除套餐。确认后将从列表和普通导出中移除，保留历史流水与审计记录。")
        st.text(f"套餐 #{pid} · 宠主 {p['owner']} · 宠物 {p['pet']}\n"
                f"品牌 {p['brand']} · 效期 {p['expiry']} · 剩余 {p['remaining']} 次")
        reason = st.text_input("删除原因（必填）", max_chars=300,
                               placeholder="请填写本次删除的原因").strip()
        cancel, confirm = st.columns(2)
        if cancel.form_submit_button("取消"):
            go(pid)
        if confirm.form_submit_button("确认删除", type="primary"):
            if not reason:
                st.error("请填写删除原因，套餐尚未删除。")
                return
            svc.change(user, pid, version, "删除", reason=reason)
            go(message="删除成功")


def confirm(user, p, mode, logs):
    pid, count = p["id"], p["remaining"]
    args = {}
    if mode == "使用":
        st.warning(f"本次扣减 1 次，剩余 {count} → {count-1} 次")
    if mode == "撤销":
        args["log"] = st.session_state.dw_log
        item = next(l for l in logs if l["id"] == args["log"])
        st.warning(f"撤销流水 #{item['id']} · {item['used_at']}，恢复 1 次")
    if st.button("取消"):
        go(pid)
    with st.form(f"dw_confirm_{pid}_{mode}_{p['version']}"):
        if mode == "纠错":
            args["target"] = st.number_input("纠正后的剩余次数", 0, 999999999, count)
        if mode != "使用":
            args["reason"] = st.text_input(mode + "原因", max_chars=300)
        if st.form_submit_button("确认" + mode):
            svc.change(user, pid, p["version"], mode, **args)
            go(pid, message=mode + "成功")


@st.fragment(run_every=60)
def refresh_on_new_day(rendered_day):
    # 定时只检查日期，避免每分钟查询全库、生成 Excel 或重置表单。
    if svc.now().date() != rendered_day:
        st.rerun()


def render_deworming_page():
    state = st.session_state
    user = state.get("user")
    if not user:
        st.error("请先登录")
        return
    st.subheader("驱虫套餐管理")
    if state.get("dw_mode", "") in ("", "使用"):
        refresh_on_new_day(svc.now().date())
    message = state.pop("dw_message", "")
    if message:
        (st.warning if message in (svc.MISSING, svc.STALE) else st.success)(message)
    try:
        with svc.session(user):
            pass
        if state.get("dw_id"):
            detail(user, state.dw_id)
        elif state.get("dw_mode") == "新增":
            editor(user)
        else:
            listing(user)
    except (PermissionError, ValueError) as exc:
        st.error(str(exc))
    except sqlite3.Error:
        st.error("数据库操作失败，请刷新后重试")
