
from services.inventory_service import (
    get_stock_summary,
    get_inventory_batches,
    get_inventory_logs
)

from services.alert_service import (
    get_expiry_alerts,
    get_low_stock_alerts
)


def answer_question(question):
    """
    PetMed AI 第一版查询助手。
    根据常见问题调用数据库查询函数。
    当前版本使用规则识别，尚未接入大语言模型。
    """

    question = question.strip()

    if not question:
        return "请输入你想查询的问题。"

    # 查询临期药品
    if any(word in question for word in [
        "临期", "即将过期", "快过期", "快到期"
    ]):

        alerts = get_expiry_alerts(30)

        expiring = [
            item for item in alerts
            if item["status"] == "即将过期"
        ]

        if not expiring:
            return "目前没有发现未来30天内到期的药品批次。"

        result = ["未来30天内即将过期的药品："]

        for item in expiring:
            result.append(
                f"药品：{item['name']}，"
                f"批次：{item['batch_no']}，"
                f"库存：{item['quantity']}{item['unit']}，"
                f"有效期：{item['expiry_date']}，"
                f"剩余：{item['remaining_days']}天。"
            )

        return "\n".join(result)

    # 查询已经过期的药品
    if any(word in question for word in [
        "已经过期", "过期药品", "过期的药"
    ]):

        alerts = get_expiry_alerts(36500)

        expired = [
            item for item in alerts
            if item["status"] == "已过期"
        ]

        if not expired:
            return "目前没有发现已过期且仍有库存的药品批次。"

        result = ["已经过期的药品："]

        for item in expired:
            result.append(
                f"{item['name']}，"
                f"批次：{item['batch_no']}，"
                f"库存：{item['quantity']}{item['unit']}，"
                f"有效期：{item['expiry_date']}。"
            )

        return "\n".join(result)

    # 查询库存不足
    if any(word in question for word in [
        "库存不足", "缺货", "需要补货", "库存预警"
    ]):

        alerts = get_low_stock_alerts()

        if not alerts:
            return "目前没有发现库存不足的药品。"

        result = ["库存不足的药品："]

        for item in alerts:
            result.append(
                f"{item['name']}："
                f"当前库存{item['total_stock']}{item['unit']}，"
                f"预警值{item['min_stock']}{item['unit']}。"
            )

        return "\n".join(result)

    # 查询出入库记录
    if any(word in question for word in [
        "出入库记录", "出库记录", "入库记录"
    ]):

        logs = get_inventory_logs()

        if not logs:
            return "目前没有出入库记录。"

        result = ["最近的出入库记录："]

        for item in logs[:10]:
            action = "入库" if item["action"] == "IN" else "出库"

            result.append(
                f"{item['name']}，"
                f"批次：{item['batch_no'] or '未记录'}，"
                f"{action}{item['quantity']}，"
                f"时间：{item['created_at']}。"
            )

        return "\n".join(result)

    # 查询全部药品库存
    if any(word in question for word in [
        "库存", "还剩多少", "药品数量", "药品总量"
    ]):

        medicines = get_stock_summary()

        if not medicines:
            return "数据库中暂时没有药品资料。"

        # 如果问题包含具体药品名称，优先筛选
        matched = [
            item for item in medicines
            if item["name"] in question
        ]

        if matched:
            items = matched
        else:
            items = medicines

        result = ["药品库存查询结果："]

        for item in items:
            result.append(
                f"{item['name']}："
                f"{item['total_stock']}{item['unit']}，"
                f"库存预警值：{item['min_stock']}。"
            )

        return "\n".join(result)

    return (
        "暂时无法识别这个问题。\n"
        "你可以尝试询问：\n"
        "1. 哪些药品未来30天内即将过期？\n"
        "2. 哪些药品已经过期？\n"
        "3. 哪些药品库存不足？\n"
        "4. 大宠爱还剩多少盒？\n"
        "5. 最近有哪些出库记录？"
    )
