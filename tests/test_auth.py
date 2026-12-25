
import pytest

from services.auth_service import (
    create_account,
    authenticate_user,
    deactivate_account
)

from services.staff_service import add_staff


def test_create_account_success(test_db):
    """正常创建工作人员账号"""

    staff_id = add_staff("测试医生", "医生")

    result = create_account(
        staff_id,
        "doctor001",
        "Test123456"
    )

    assert result is True

    user = authenticate_user(
        "doctor001",
        "Test123456"
    )

    assert user is not None
    assert user["staff_id"] == staff_id
    assert user["name"] == "测试医生"


def test_login_wrong_password(test_db):
    """错误密码不能登录"""

    staff_id = add_staff("测试医生", "医生")

    create_account(
        staff_id,
        "doctor002",
        "Test123456"
    )

    user = authenticate_user(
        "doctor002",
        "WrongPassword"
    )

    assert user is None


def test_duplicate_username_rejected(test_db):
    """重复用户名不能创建"""

    staff1 = add_staff("医生A", "医生")
    staff2 = add_staff("医生B", "医生")

    create_account(
        staff1,
        "doctor003",
        "Test123456"
    )

    with pytest.raises(ValueError):
        create_account(
            staff2,
            "doctor003",
            "Test123456"
        )


def test_inactive_staff_cannot_login(test_db):
    """停用工作人员不能登录"""

    from services.staff_service import deactivate_staff

    staff_id = add_staff("停用医生", "医生")

    create_account(
        staff_id,
        "doctor004",
        "Test123456"
    )

    deactivate_staff(staff_id)

    user = authenticate_user(
        "doctor004",
        "Test123456"
    )

    assert user is None


def test_short_password_rejected(test_db):
    """短密码不能创建账号"""

    staff_id = add_staff("测试医生", "医生")

    with pytest.raises(ValueError):
        create_account(
            staff_id,
            "doctor005",
            "123"
        )


def test_inactive_account_cannot_login(test_db):
    """停用账号不能登录"""

    staff_id = add_staff("测试医生", "医生")

    create_account(
        staff_id,
        "doctor006",
        "Test123456"
    )

    deactivate_account("doctor006")

    user = authenticate_user(
        "doctor006",
        "Test123456"
    )

    assert user is None
