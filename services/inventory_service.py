import secrets
from datetime import date
from database.db import get_connection

def write_operation_log(
    conn,
    staff_id,
    action,
    medicine_id,
    batch_id,
    quantity,
    note=""
):
    """在当前数据库事务中写入操作审计日志"""

    medicine = conn.execute(
        "SELECT name FROM medicines WHERE id = ?",
        (medicine_id,)
    ).fetchone()

    if not medicine:
        raise ValueError("药品不存在，无法记录审计日志")

    if staff_id is not None:
        staff = conn.execute(
            """
            SELECT id, name
            FROM staff
            WHERE id = ? AND is_active = 1
            """,
            (staff_id,)
        ).fetchone()

        if not staff:
            raise ValueError("工作人员不存在或已停用")

        staff_name = staff["name"]

    else:
        staff_name = "未指定操作人"

    batch = conn.execute(
        "SELECT batch_no FROM batches WHERE id = ?",
        (batch_id,)
    ).fetchone()

    batch_no = batch["batch_no"] if batch else None

    conn.execute(
        """
        INSERT INTO operation_logs (
            staff_id,
            staff_name_snapshot,
            action,
            medicine_id,
            medicine_name_snapshot,
            batch_id,
            batch_no_snapshot,
            quantity,
            note
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            staff_id,
            staff_name,
            action,
            medicine_id,
            medicine["name"],
            batch_id,
            batch_no,
            quantity,
            note
        )
    )



def validate_date(value, field_name):
    """检查日期格式"""

    try:
        date.fromisoformat(value)
    except (ValueError, TypeError):
        raise ValueError(f"{field_name}格式不正确，应为YYYY-MM-DD")



def stock_in(
    medicine_id,
    batch_no,
    production_date,
    expiry_date,
    quantity,
    note="",
    staff_id=None
):
    """药品入库，使用立即写事务保护库存"""

    batch_no = batch_no.strip()

    if not batch_no:
        raise ValueError("批次号不能为空")

    if quantity <= 0:
        raise ValueError("入库数量必须大于0")

    validate_date(expiry_date, "有效期")

    if production_date:
        validate_date(production_date, "生产日期")

        if production_date > expiry_date:
            raise ValueError("生产日期不能晚于有效期")

    conn = get_connection()

    try:
        # 立即获取数据库写锁
        conn.execute("BEGIN IMMEDIATE")

        medicine = conn.execute(
            "SELECT id FROM medicines WHERE id = ?",
            (medicine_id,)
        ).fetchone()

        if not medicine:
            raise ValueError("药品不存在")

        # 查询是否已有相同批次
        batch = conn.execute(
            """
            SELECT id, production_date, expiry_date
            FROM batches
            WHERE medicine_id = ? AND batch_no = ?
            """,
            (medicine_id, batch_no)
        ).fetchone()

        if batch:

            if (
                (batch["production_date"] or "") != production_date
                or batch["expiry_date"] != expiry_date
            ):
                raise ValueError(
                    "相同批次号的生产日期或有效期不一致"
                )

            batch_id = batch["id"]

            cursor = conn.execute(
                """
                UPDATE batches
                SET quantity = quantity + ?
                WHERE id = ?
                  AND medicine_id = ?
                """,
                (quantity, batch_id, medicine_id)
            )

            if cursor.rowcount != 1:
                raise RuntimeError("批次库存更新失败")

        else:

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
                    batch_no,
                    production_date or None,
                    expiry_date,
                    quantity
                )
            )

            batch_id = cursor.lastrowid

        # 保存入库记录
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
            (medicine_id, batch_id, quantity, note)
        )
        # 保存工作人员操作审计记录
        write_operation_log(
            conn,
            staff_id,
            "IN",
            medicine_id,
            batch_id,
            quantity,
            note
        )
        conn.commit()

        return batch_id

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()



def stock_out(
    medicine_id,
    batch_id,
    quantity,
    note="",
    staff_id=None
):
    """指定批次药品出库，记录工作人员操作审计"""

    if quantity <= 0:
        raise ValueError("出库数量必须大于0")

    conn = get_connection()

    try:
        # 立即获取数据库写锁，防止并发超卖
        conn.execute("BEGIN IMMEDIATE")

        # 查询指定药品批次
        batch = conn.execute(
            """
            SELECT id, quantity
            FROM batches
            WHERE id = ? AND medicine_id = ?
            """,
            (batch_id, medicine_id)
        ).fetchone()

        if not batch:
            raise ValueError("药品批次不存在")

        if batch["quantity"] < quantity:
            raise ValueError(
                f"库存不足，当前批次仅剩{batch['quantity']}"
            )

        # 扣减库存，并再次检查库存条件
        cursor = conn.execute(
            """
            UPDATE batches
            SET quantity = quantity - ?
            WHERE id = ?
              AND medicine_id = ?
              AND quantity >= ?
            """,
            (quantity, batch_id, medicine_id, quantity)
        )

        if cursor.rowcount != 1:
            raise RuntimeError("库存扣减失败，操作已取消")

        # 保存原有出库记录
        conn.execute(
            """
            INSERT INTO inventory_logs (
                medicine_id,
                batch_id,
                action,
                quantity,
                note
            )
            VALUES (?, ?, 'OUT', ?, ?)
            """,
            (medicine_id, batch_id, quantity, note)
        )

        # 保存工作人员操作审计记录
        write_operation_log(
            conn,
            staff_id,
            "OUT",
            medicine_id,
            batch_id,
            quantity,
            note
        )

        # 库存、原始日志、审计日志一起提交
        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()



def get_inventory_batches(keyword=""):
    """查询药品批次库存"""

    conn = get_connection()

    try:
        rows = conn.execute(
            """
            SELECT
                b.id AS batch_id,
                m.id AS medicine_id,
                m.name,
                m.category,
                m.specification,
                m.unit,
                m.min_stock,
                b.batch_no,
                b.production_date,
                b.expiry_date,
                b.quantity
            FROM batches b
            JOIN medicines m
                ON b.medicine_id = m.id
            WHERE m.name LIKE ?
            ORDER BY b.expiry_date ASC
            """,
            (f"%{keyword.strip()}%",)
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def get_stock_summary():
    """查询每种药品的库存汇总"""

    conn = get_connection()

    try:
        rows = conn.execute(
            """
            SELECT
                m.id,
                m.name,
                m.unit,
                m.min_stock,
                COALESCE(SUM(b.quantity), 0) AS total_stock
            FROM medicines m
            LEFT JOIN batches b
                ON m.id = b.medicine_id
            GROUP BY m.id
            ORDER BY m.id DESC
            """
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()







def get_inventory_logs():
    """查询出入库记录及撤销状态"""

    conn = get_connection()

    try:
        rows = conn.execute(
            """
            SELECT
                l.id,
                l.medicine_id,
                l.batch_id,
                l.operation_group_id,
                m.name,
                b.batch_no,
                l.action,
                l.quantity,
                l.note,
                l.created_at,
                l.reversal_of_id,
                CASE
                    WHEN l.reversal_of_id IS NOT NULL
                        THEN '撤销记录'
                    WHEN EXISTS (
                        SELECT 1
                        FROM inventory_logs r
                        WHERE r.reversal_of_id = l.id
                    )
                        THEN '已撤销'
                    ELSE '正常'
                END AS reversal_status
            FROM inventory_logs l
            LEFT JOIN medicines m
                ON l.medicine_id = m.id
            LEFT JOIN batches b
                ON l.batch_id = b.id
            ORDER BY l.id DESC
            """
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()





def stock_out_fefo(
    medicine_id,
    quantity,
    note="FEFO自动出库",
    staff_id=None
):
    """按照有效期优先原则自动出库，并记录工作人员审计"""

    if quantity <= 0:
        raise ValueError("出库数量必须大于0")

    conn = get_connection()

    try:
        # 立即获取数据库写锁
        conn.execute("BEGIN IMMEDIATE")

        # 查询所有未过期且有库存的批次
        batches = conn.execute(
            """
            SELECT id, quantity, expiry_date
            FROM batches
            WHERE medicine_id = ?
              AND quantity > 0
              AND expiry_date >= ?
            ORDER BY expiry_date ASC, id ASC
            """,
            (medicine_id, date.today().isoformat())
        ).fetchall()

        available = sum(
            batch["quantity"] for batch in batches
        )

        if available < quantity:
            raise ValueError(
                f"可用库存不足，目前只有{available}"
            )

        remaining = quantity
        results = []

        group_id = secrets.token_hex(16)
        for batch in batches:

            if remaining <= 0:
                break

            take = min(batch["quantity"], remaining)

            # 扣减当前批次库存
            cursor = conn.execute(
                """
                UPDATE batches
                SET quantity = quantity - ?
                WHERE id = ?
                  AND medicine_id = ?
                  AND quantity >= ?
                """,
                (
                    take,
                    batch["id"],
                    medicine_id,
                    take
                )
            )

            if cursor.rowcount != 1:
                raise RuntimeError(
                    "库存扣减失败，出库操作已取消"
                )

            # 保存原有出库记录

            conn.execute(
                """
                INSERT INTO inventory_logs (
                    medicine_id,
                    batch_id,
                    action,
                    quantity,
                    note,
                    operation_group_id
                )
                VALUES (?, ?, 'OUT', ?, ?, ?)
                """,
                (
                    medicine_id,
                    batch["id"],
                    take,
                    note,
                    group_id
                )
            )


            # 保存当前批次的工作人员审计记录
            write_operation_log(
                conn,
                staff_id,
                "OUT",
                medicine_id,
                batch["id"],
                take,
                note
            )

            results.append({
                "batch_id": batch["id"],
                "quantity": take
            })

            remaining -= take

        # 所有批次库存和日志一起提交
        conn.commit()


        return {
            "group_id": group_id,
            "batches": results
        }


    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

def reverse_fefo_operation(group_id, reason, staff_id=None):
    """整笔撤销FEFO出库，恢复所有原始批次库存"""

    reason = reason.strip()

    if not reason:
        raise ValueError("请填写撤销原因")

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        originals = conn.execute(
            """
            SELECT
                id,
                medicine_id,
                batch_id,
                action,
                quantity
            FROM inventory_logs
            WHERE operation_group_id = ?
            ORDER BY id
            """,
            (group_id,)
        ).fetchall()

        if not originals:
            raise ValueError("找不到对应的FEFO出库记录")

        if any(row["action"] != "OUT" for row in originals):
            raise ValueError("该操作组不是有效的FEFO出库记录")

        for original in originals:

            existing = conn.execute(
                """
                SELECT id
                FROM inventory_logs
                WHERE reversal_of_id = ?
                """,
                (original["id"],)
            ).fetchone()

            if existing:
                raise ValueError("该FEFO操作已经部分撤销，不能重复操作")

        for original in originals:

            cursor = conn.execute(
                """
                UPDATE batches
                SET quantity = quantity + ?
                WHERE id = ? AND medicine_id = ?
                """,
                (
                    original["quantity"],
                    original["batch_id"],
                    original["medicine_id"]
                )
            )

            if cursor.rowcount != 1:
                raise ValueError("原始批次不存在，撤销失败")

            cursor = conn.execute(
                """
                INSERT INTO inventory_logs (
                    medicine_id,
                    batch_id,
                    action,
                    quantity,
                    note,
                    reversal_of_id
                )
                VALUES (?, ?, 'IN', ?, ?, ?)
                """,
                (
                    original["medicine_id"],
                    original["batch_id"],
                    original["quantity"],
                    f"FEFO整笔撤销：{reason}",
                    original["id"]
                )
            )

            write_operation_log(
                conn,
                staff_id,
                "REVERSAL_IN",
                original["medicine_id"],
                original["batch_id"],
                original["quantity"],
                f"FEFO整笔撤销，原流水ID：{original['id']}；原因：{reason}"
            )

        conn.commit()
        return len(originals)

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

def reverse_inventory_log(log_id, reason, staff_id=None):
    """
    撤销单条入库或出库流水。
    原始流水保留，生成反向流水。
    """

    reason = reason.strip()

    if not reason:
        raise ValueError("请填写撤销原因")

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")


        original = conn.execute(
            """
            SELECT
                id,
                medicine_id,
                batch_id,
                action,
                quantity,
                note,
                operation_group_id,
                reversal_of_id
            FROM inventory_logs
            WHERE id = ?
            """,
            (log_id,)
        ).fetchone()

        if not original:
            raise ValueError("找不到原始库存流水")

        if original["reversal_of_id"] is not None:
            raise ValueError("不能撤销一条反向流水")

        if original["operation_group_id"]:
            raise ValueError(
                "这是一笔FEFO多批次出库记录，请使用整笔撤销功能"
            )


        if original["reversal_of_id"] is not None:
            raise ValueError("不能撤销一条撤销流水")

        existing = conn.execute(
            """
            SELECT id
            FROM inventory_logs
            WHERE reversal_of_id = ?
            """,
            (log_id,)
        ).fetchone()

        if existing:
            raise ValueError("这条流水已经撤销，不能重复操作")

        batch = conn.execute(
            """
            SELECT id, quantity
            FROM batches
            WHERE id = ? AND medicine_id = ?
            """,
            (original["batch_id"], original["medicine_id"])
        ).fetchone()

        if not batch:
            raise ValueError("原始批次不存在，无法撤销")

        if original["action"] == "IN":

            if batch["quantity"] < original["quantity"]:
                raise ValueError(
                    "当前批次库存不足，无法撤销这笔入库"
                )

            cursor = conn.execute(
                """
                UPDATE batches
                SET quantity = quantity - ?
                WHERE id = ? AND quantity >= ?
                """,
                (
                    original["quantity"],
                    original["batch_id"],
                    original["quantity"]
                )
            )

            reverse_action = "OUT"

        elif original["action"] == "OUT":

            cursor = conn.execute(
                """
                UPDATE batches
                SET quantity = quantity + ?
                WHERE id = ?
                """,
                (
                    original["quantity"],
                    original["batch_id"]
                )
            )

            reverse_action = "IN"

        else:
            raise ValueError("不支持的库存流水类型")

        if cursor.rowcount != 1:
            raise RuntimeError("库存更新失败")

        cursor = conn.execute(
            """
            INSERT INTO inventory_logs (
                medicine_id,
                batch_id,
                action,
                quantity,
                note,
                reversal_of_id
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                original["medicine_id"],
                original["batch_id"],
                reverse_action,
                original["quantity"],
                "撤销流水ID:"
                + str(log_id)
                + "；原因:"
                + reason,
                log_id
            )
        )

        reversal_id = cursor.lastrowid

        write_operation_log(
            conn,
            staff_id,
            "REVERSAL_" + reverse_action,
            original["medicine_id"],
            original["batch_id"],
            original["quantity"],
            "撤销流水ID:"
            + str(log_id)
            + "；原因:"
            + reason
        )

        conn.commit()

        return reversal_id

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()
       
