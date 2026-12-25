
import pytest

from services.staff_service import (
    add_staff,
    get_all_staff,
    update_staff,
    deactivate_staff
)


def test_add_staff(test_db):
    staff_id = add_staff("张医生", "医生")

    staff = get_all_staff()

    assert len(staff) == 1
    assert staff[0]["id"] == staff_id
    assert staff[0]["name"] == "张医生"


def test_add_staff_empty_name(test_db):
    with pytest.raises(ValueError):
        add_staff("")


def test_update_staff(test_db):
    staff_id = add_staff("张医生", "医生")

    update_staff(staff_id, "李医生", "主管")

    staff = get_all_staff()

    assert staff[0]["name"] == "李医生"
    assert staff[0]["role"] == "主管"


def test_deactivate_staff(test_db):
    staff_id = add_staff("王医生", "医生")

    deactivate_staff(staff_id)

    assert get_all_staff() == []
    assert len(get_all_staff(include_inactive=True)) == 1


def test_deactivate_nonexistent_staff(test_db):
    with pytest.raises(ValueError):
        deactivate_staff(9999)
