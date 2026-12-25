
import pytest

from services.medicine_service import (
    add_medicine,
    get_all_medicines,
    get_medicine_by_id,
    update_medicine,
    delete_medicine
)


def test_add_medicine(test_db):
    """测试新增药品"""

    medicine_id = add_medicine(
        "测试大宠爱",
        "驱虫药",
        "0.4ml",
        "盒",
        10
    )

    assert medicine_id is not None

    medicine = get_medicine_by_id(medicine_id)

    assert medicine is not None
    assert medicine["name"] == "测试大宠爱"
    assert medicine["category"] == "驱虫药"
    assert medicine["unit"] == "盒"
    assert medicine["min_stock"] == 10


def test_get_all_medicines(test_db):
    """测试查询全部药品"""

    add_medicine(
        "测试药品A",
        "驱虫药",
        "规格A",
        "盒",
        5
    )

    add_medicine(
        "测试药品B",
        "消炎药",
        "规格B",
        "瓶",
        10
    )

    medicines = get_all_medicines()

    assert len(medicines) == 2


def test_search_medicine_by_name(test_db):
    """测试按药品名称搜索"""

    add_medicine(
        "测试大宠爱",
        "驱虫药",
        "0.4ml",
        "盒",
        5
    )

    results = get_all_medicines("大宠爱")

    assert len(results) == 1
    assert results[0]["name"] == "测试大宠爱"


def test_search_medicine_by_category(test_db):
    """测试按药品分类搜索"""

    add_medicine(
        "测试药品",
        "抗生素",
        "规格A",
        "盒",
        5
    )

    results = get_all_medicines("抗生素")

    assert len(results) == 1
    assert results[0]["category"] == "抗生素"


def test_update_medicine(test_db):
    """测试修改药品信息"""

    medicine_id = add_medicine(
        "旧药品名称",
        "驱虫药",
        "旧规格",
        "盒",
        5
    )

    update_medicine(
        medicine_id,
        "新药品名称",
        "消炎药",
        "新规格",
        "瓶",
        20
    )

    medicine = get_medicine_by_id(medicine_id)

    assert medicine["name"] == "新药品名称"
    assert medicine["category"] == "消炎药"
    assert medicine["specification"] == "新规格"
    assert medicine["unit"] == "瓶"
    assert medicine["min_stock"] == 20


def test_delete_medicine(test_db):
    """测试删除药品"""

    medicine_id = add_medicine(
        "待删除药品",
        "测试分类",
        "规格",
        "盒",
        5
    )

    delete_medicine(medicine_id)

    medicine = get_medicine_by_id(medicine_id)

    assert medicine is None


def test_add_medicine_with_empty_name(test_db):
    """测试空药品名称拦截"""

    with pytest.raises(ValueError):
        add_medicine(
            "",
            "驱虫药",
            "规格",
            "盒",
            5
        )


def test_add_medicine_with_negative_stock(test_db):
    """测试负数库存预警值拦截"""

    with pytest.raises(ValueError):
        add_medicine(
            "测试药品",
            "驱虫药",
            "规格",
            "盒",
            -1
        )


def test_delete_nonexistent_medicine(test_db):
    """测试删除不存在的药品"""

    with pytest.raises(ValueError):
        delete_medicine(99999)
