"""套餐次数与药品库存独立。所有写入在获取写锁后校验版本。"""
from contextlib import closing, contextmanager
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
import re
import sqlite3

from database.db import get_connection

FIELDS = ("owner", "phone", "pet", "brand", "expiry", "last_visit", "remaining")
MISSING = "当前记录已被删除或不存在"
STALE = "记录已变更，请刷新详情后重新确认"


def now():
    return datetime.now(timezone(timedelta(hours=8))).replace(tzinfo=None, microsecond=0)


def status(row):
    """保留原始效期和余额的组合信息，供业务检查使用。"""
    days = (date.fromisoformat(row["expiry"]) - now().date()).days
    label = f"已过期 {-days} 天" if days < 0 else ("临期" if days <= 31 else "正常")
    if not row["remaining"]:
        label += " · 已用完"
    return days, label


def display_status(row):
    """页面提醒互斥。已用完的套餐不再触发任何效期提醒。"""
    if not row["remaining"]:
        return "已用完"
    return status(row)[1]


def parse_date(value, with_time=False):
    if isinstance(value, (date, datetime)):
        return datetime.fromisoformat(value.isoformat())
    if not isinstance(value, str):
        raise ValueError
    text = value.strip().replace("/", "-").replace("年", "-").replace("月", "-").replace("日", "")
    formats = ["%Y-%m-%d", "%Y%m%d"]
    if with_time:
        formats += ["%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"]
    for fmt in formats:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    raise ValueError


def basic(owner, phone, pet, brand, expiry):
    values = (owner, phone, pet, brand)
    if not all(isinstance(v, str) and v.strip() and len(v) <= 100 for v in values):
        raise ValueError("姓名、电话、宠物和品牌须为 1–100 字的文本")
    if not re.fullmatch(r"[0-9]{1,20}", phone.strip()):
        raise ValueError("电话请使用纯数字文本")
    if isinstance(expiry, datetime):
        expiry = expiry.date()
    try:
        day = parse_date(expiry).date()
        if day.year < 1900:
            raise ValueError
    except ValueError:
        raise ValueError("效期无效，请使用 YYYY-MM-DD") from None
    return (*(v.strip() for v in values), day.isoformat())


def normalize(row):
    *info, visit, count = row
    if type(count) is not int or not 0 <= count <= 999999999:
        raise ValueError("剩余次数须为 0–999999999 的整数")
    if visit not in (None, ""):
        try:
            visit = parse_date(visit, True)
            if visit.tzinfo or visit.year < 1900 or visit > now():
                raise ValueError
            visit = visit.isoformat(" ", timespec="seconds")
        except ValueError:
            raise ValueError("到店使用时间无效或晚于当前北京时间") from None
    return (*basic(*info), visit or None, count)


@contextmanager
def session(user, write=False):
    if not user:
        raise PermissionError("请先登录")
    with closing(get_connection()) as c, c:
        c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        staff = c.execute("""
            SELECT s.id,s.name FROM staff s JOIN staff_accounts a ON s.id=a.staff_id
            WHERE s.id=? AND a.username=? AND s.is_active=1 AND a.is_active=1
        """, (user.get("staff_id"), user.get("username"))).fetchone()
        if not staff:
            raise PermissionError("账号已失效，请重新登录")
        yield c, f"{staff['name']} (#{staff['id']})"


def records(user, phone="", package=None, history=False):
    with session(user) as (c, _):
        phone = phone.strip()
        # 完整号码优先，避免把包含该号码的另一个宠主一起导出。
        exact = bool(phone and c.execute(
            "SELECT 1 FROM deworming_packages WHERE deleted=0 AND phone=? LIMIT 1",
            (phone,)).fetchone())
        rows = [dict(r) for r in c.execute("""
            SELECT * FROM deworming_packages WHERE deleted=0 AND instr(phone,?)>0 AND (NOT ? OR phone=?)
            AND (? IS NULL OR id=?) ORDER BY id DESC
        """, (phone, exact, phone, package, package))]
        logs = []
        if history:
            logs = [dict(r) for r in c.execute("""
                SELECT l.* FROM deworming_usage_logs l
                JOIN deworming_packages p ON p.id=l.package_id
                WHERE p.deleted=0 AND instr(p.phone,?)>0 AND (NOT ? OR p.phone=?) AND (? IS NULL OR p.id=?)
                ORDER BY l.id DESC
            """, (phone, exact, phone, package, package))]
        return rows, logs


def audit(c, pid, version, action, actor, stamp, delta, reason=None, log=None):
    c.execute("""INSERT INTO deworming_audit
        (package_id,version,action,actor,at,reason,delta,log_id)
        VALUES (?,?,?,?,?,?,?,?)""",
        (pid, version, action, actor, stamp, reason, delta, log))


def fingerprint(row):
    return sha256(json.dumps(row).encode()).hexdigest()


def check_import(user, numbered):
    """预览阶段提示冲突，提交时仍在写锁内重新核对。"""
    rows, _ = records(user)
    originals = {p["fingerprint"] for p in rows}
    current = {tuple(p[k] for k in FIELDS) for p in rows}
    keys = {r[1:5] for r in current}
    errors, similar = [], []
    for n, raw in numbered:
        row = normalize(raw)
        if row in current or fingerprint(row) in originals:
            errors.append(f"第 {n} 行：重复导入，七项数据相同")
        elif row[1:5] in keys:
            similar.append(str(n))
        current.add(row)
        keys.add(row[1:5])
    return errors, similar


def create_package(c, actor, row, request_id, action):
    """在调用方的事务内写入已校验的套餐及首条审计。"""
    visit, count = row[-2:]
    stamp = now().isoformat(" ")
    pid = c.execute("""
        INSERT INTO deworming_packages
        (owner,phone,pet,brand,expiry,last_visit,remaining,baseline_visit,
         initial,created_at,updated_at,created_by,updated_by,request_id,fingerprint)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, (*row, visit, count, stamp, stamp, actor, actor, request_id, fingerprint(row))).lastrowid
    audit(c, pid, 0, action, actor, stamp, count)
    return pid


def insert(user, numbered, token, importing=False, confirmed=False):
    ids = []
    with session(user, True) as (c, actor):
        for n, raw in numbered:
            try:
                row = normalize(raw)
                _, phone, pet, brand, expiry, _, _ = row
                if importing:
                    digest = fingerprint(row)
                    matches = c.execute("""
                        SELECT * FROM deworming_packages WHERE deleted=0 AND
                        (fingerprint=? OR (phone=? AND pet=? AND brand=? AND expiry=?))
                    """, (digest, phone, pet, brand, expiry)).fetchall()
                    if any(m["fingerprint"] == digest or tuple(m[k] for k in FIELDS) == row
                           for m in matches):
                        raise ValueError("重复导入，七项数据相同")
                    if matches and not confirmed:
                        raise ValueError("同宠物同品牌同效期，请核对并确认独立套餐")
                ids.append(create_package(c, actor, row, f"{token}:{n}",
                                          "导入" if importing else "新增"))
            except sqlite3.IntegrityError:
                raise ValueError(f"第 {n} 行重复提交或数据约束错误") from None
            except ValueError as exc:
                raise ValueError(f"第 {n} 行：{exc}") from None
    return ids


def change(user, pid, version, action, *, info=None, reason="", log=None, target=None):
    with session(user, True) as (c, actor):
        p = c.execute("SELECT * FROM deworming_packages WHERE id=? AND deleted=0",
                      (pid,)).fetchone()
        if not p:
            raise ValueError(MISSING)
        if p["version"] != version:
            raise ValueError(STALE)
        reason = reason.strip()
        if action in ("撤销", "删除", "纠错") and not reason:
            raise ValueError("请填写原因")
        stamp = now().isoformat(" ")
        delta = 0
        latest = p["last_visit"]
        if action == "使用":
            if not p["remaining"]:
                raise ValueError("剩余次数不足")
            if p["expiry"] < stamp[:10]:
                raise ValueError("药品已过期")
            delta, latest = -1, stamp
            log = c.execute("""
                INSERT INTO deworming_usage_logs(package_id,used_at,used_by)
                VALUES (?,?,?)
            """, (pid, stamp, actor)).lastrowid
        elif action == "撤销":
            if not c.execute("""
                UPDATE deworming_usage_logs SET undone_at=?,undone_by=?,reason=?
                WHERE id=? AND package_id=? AND undone_at IS NULL
            """, (stamp, actor, reason, log, pid)).rowcount:
                raise ValueError("流水已撤销或不存在")
            delta = 1
            latest = c.execute("""
                SELECT max(used_at) FROM deworming_usage_logs
                WHERE package_id=? AND undone_at IS NULL
            """, (pid,)).fetchone()[0] or p["baseline_visit"]
        elif action == "编辑":
            c.execute("""UPDATE deworming_packages
                SET owner=?,phone=?,pet=?,brand=?,expiry=? WHERE id=?""",
                (*basic(*info), pid))
        elif action == "纠错":
            if type(target) is not int or not 0 <= target <= 999999999:
                raise ValueError("请填写有效次数")
            delta = target - p["remaining"]
        elif action != "删除":
            raise ValueError("无效操作")
        if not c.execute("""
            UPDATE deworming_packages SET remaining=remaining+?,last_visit=?,
                updated_at=?,updated_by=?,version=version+1,deleted=?
            WHERE id=? AND deleted=0 AND version=? AND remaining+?>=0
                AND (?!='使用' OR (expiry>=? AND remaining>0))
        """, (delta, latest, stamp, actor, action == "删除", pid, version,
              delta, action, stamp[:10])).rowcount:
            raise ValueError(STALE)
        audit(c, pid, version+1, action, actor, stamp, delta, reason, log)
