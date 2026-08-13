"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

from typing import Any

from .context import field_text
from .quote_rules import number


def detect_price_anomaly_against_baseline(quote: dict[str, Any], baseline: dict[str, Any] | None) -> dict[str, Any]:
    """功能：执行“detect price anomaly against baseline”对应的既有处理步骤，不改变调用约定。

关键参数：quote、baseline；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    current = number(quote.get("标准价") or quote.get("计算总价"))
    if current is None or quote.get("报价类型") != "标准报价" or not baseline:
        return {"is_anomaly": False}
    if str(baseline.get("inquiry_id") or "") == str(quote.get("询价ID") or ""):
        return {"is_anomaly": False}
    baseline_price = number(baseline.get("standard_price"))
    if baseline_price is None:
        return {"is_anomaly": False}
    if abs(current - baseline_price) <= 100:
        return {"is_anomaly": False}
    direction = "高于" if current > baseline_price else "低于"
    return {
        "is_anomaly": True,
        "reason": f"{direction}同供应商同国家同运输方式最近历史标准价{round(baseline_price, 2)}超过100",
        "history_inquiry_id": str(baseline.get("inquiry_id") or ""),
        "history_standard_price": baseline_price,
        "current_standard_price": current,
    }


def detect_price_anomaly(records: list[dict[str, Any]], quote: dict[str, Any], *, quantity_by_inquiry: dict[str, float] | None = None) -> dict[str, Any]:
    """功能：执行“detect price anomaly”对应的既有处理步骤，不改变调用约定。

关键参数：records、quote、quantity_by_inquiry；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    current = number(quote.get("标准价") or quote.get("计算总价"))
    if current is None or quote.get("报价类型") != "标准报价":
        return {"is_anomaly": False}
    history: list[tuple[float, str]] = []
    for record in records:
        if field_text(record, "供应商回复消息ID") == str(quote.get("供应商回复消息ID") or ""):
            continue
        if field_text(record, "询价ID") == str(quote.get("询价ID") or ""):
            continue
        if field_text(record, "供应商名称") != str(quote.get("供应商名称") or ""):
            continue
        if field_text(record, "是否异常") == "是":
            continue
        if field_text(record, "目的地国家代码") != str(quote.get("目的地国家代码") or ""):
            continue
        if field_text(record, "运输方式") != str(quote.get("运输方式") or ""):
            continue
        value = number(field_text(record, "标准价") or field_text(record, "计算总价"))
        if value is not None and field_text(record, "标准价口径") != "单件":
            value /= quantity_by_inquiry.get(field_text(record, "询价ID"), 1) if quantity_by_inquiry else 1
        if value is not None and value > 0:
            history.append((value, field_text(record, "询价ID")))
    if not history:
        return {"is_anomaly": False}
    baseline, inquiry_id = history[-1]
    if abs(current - baseline) <= 100:
        return {"is_anomaly": False}
    direction = "高于" if current > baseline else "低于"
    return {"is_anomaly": True, "reason": f"{direction}同供应商同国家同运输方式最近历史标准价{round(baseline, 2)}超过100", "history_inquiry_id": inquiry_id, "history_standard_price": baseline, "current_standard_price": current}
