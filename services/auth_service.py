
import bcrypt
import secrets
import hashlib

from datetime import datetime, timedelta

from database.db import get_connection


def create_account(staff_id, username, password):
    """为工作人员创建登录账号"""

    username = username.strip()

    if not username:
        raise ValueError("用户名不能为空")

    if len(password) < 8:
        raise ValueError("密码至少需要8位")

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        staff = conn.execute(
            """
            SELECT id
            FROM staff
            WHERE id = ? AND is_active = 1
            """,
            (staff_id,)
        ).fetchone()

        if not staff:
            raise ValueError("工作人员不存在或已停用")

        existing = conn.execute(
            """
            SELECT id
            FROM staff_accounts
            WHERE username = ?
            """,
            (username,)
        ).fetchone()

        if existing:
            raise ValueError("用户名已经存在")

        password_hash = bcrypt.hashpw(
            password.encode("utf-8"),
            bcrypt.gensalt()
        ).decode("utf-8")

        conn.execute(
            """
            INSERT INTO staff_accounts (
                staff_id,
                username,
                password_hash
            )
            VALUES (?, ?, ?)
            """,
            (staff_id, username, password_hash)
        )

        conn.commit()

        return True

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def authenticate_user(username, password):
    """验证工作人员账号和密码"""

    username = username.strip()

    conn = get_connection()

    try:
        account = conn.execute(
            """
            SELECT
                a.id,
                a.staff_id,
                a.username,
                a.password_hash,
                a.is_active,
                s.name,
                s.role,
                s.is_active AS staff_active
            FROM staff_accounts a
            JOIN staff s
                ON a.staff_id = s.id
            WHERE a.username = ?
            """,
            (username,)
        ).fetchone()

        if not account:
            return None

        if not account["is_active"] or not account["staff_active"]:
            return None

        password_valid = bcrypt.checkpw(
            password.encode("utf-8"),
            account["password_hash"].encode("utf-8")
        )

        if not password_valid:
            return None

        conn.execute(
            """
            UPDATE staff_accounts
            SET last_login_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (account["id"],)
        )

        conn.execute(
            """
            INSERT INTO login_logs (
                staff_id,
                username,
                action
            )
            VALUES (?, ?, 'LOGIN_SUCCESS')
            """,
            (account["staff_id"], username)
        )

        conn.commit()

        return {
            "staff_id": account["staff_id"],
            "username": account["username"],
            "name": account["name"],
            "role": account["role"]
        }

    finally:
        conn.close()


def deactivate_account(username):
    """停用登录账号"""

    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            UPDATE staff_accounts
            SET is_active = 0
            WHERE username = ?
            """,
            (username,)
        )

        if cursor.rowcount == 0:
            raise ValueError("登录账号不存在")

        conn.commit()

    finally:
        conn.close()
def create_remember_token(staff_id, days=30):
    """创建30天记住登录令牌"""

    token = secrets.token_urlsafe(32)

    token_hash = hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()

    expires_at = (
        datetime.now() + timedelta(days=days)
    ).isoformat(timespec="seconds")

    conn = get_connection()

    try:
        conn.execute(
            """
            INSERT INTO remember_tokens (
                staff_id,
                token_hash,
                expires_at
            )
            VALUES (?, ?, ?)
            """,
            (staff_id, token_hash, expires_at)
        )

        conn.commit()

        return token

    finally:
        conn.close()



def verify_remember_token(token):
    """验证记住登录令牌"""

    if not token:
        return None

    token_hash = hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()

    conn = get_connection()

    try:
        row = conn.execute(
            """
            SELECT
                r.staff_id,
                r.expires_at,
                a.username,
                s.name,
                s.role,
                s.is_active
            FROM remember_tokens r
            JOIN staff s ON s.id = r.staff_id
            JOIN staff_accounts a ON a.staff_id = s.id
            WHERE r.token_hash = ?
              AND a.is_active = 1
              AND s.is_active = 1
            """,
            (token_hash,)
        ).fetchone()

        if not row:
            return None

        if datetime.fromisoformat(
            row["expires_at"]
        ) < datetime.now():

            conn.execute(
                "DELETE FROM remember_tokens WHERE token_hash = ?",
                (token_hash,)
            )
            conn.commit()

            return None

        return {
            "staff_id": row["staff_id"],
            "username": row["username"],
            "name": row["name"],
            "role": row["role"]
        }

    finally:
        conn.close()



def delete_remember_token(token):
    """退出登录时删除记住登录令牌"""

    if not token:
        return

    token_hash = hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()

    conn = get_connection()

    try:
        conn.execute(
            "DELETE FROM remember_tokens WHERE token_hash = ?",
            (token_hash,)
        )
        conn.commit()

    finally:
        conn.close()