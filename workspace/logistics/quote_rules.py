"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo


# 配置常量 OPTIONAL_MISSING：值来自既有运行配置、官方接口约定或当前模块默认值。
OPTIONAL_MISSING = frozenset()
# 配置常量 _NUMERIC_RANGE：值来自既有运行配置、官方接口约定或当前模块默认值。
_NUMERIC_RANGE = re.compile(r"\d+(?:\.\d+)?\s*(?:-|–|—|~|～|至|到)\s*\d+(?:\.\d+)?")


def is_numeric_range(value: Any) -> bool:
    """功能：执行“is numeric range”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return isinstance(value, str) and bool(_NUMERIC_RANGE.search(value.replace(",", "")))


def number(value: Any) -> float | None:
    """功能：执行“number”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if is_numeric_range(str(value)):
        return None
    match = re.search(r"\d+(?:\.\d+)?", str(value).replace(",", ""))
    return float(match.group(0)) if match else None


# 配置常量 _TRANSIT_RANGE：值来自既有运行配置、官方接口约定或当前模块默认值。
_TRANSIT_RANGE = re.compile(
    r"(?P<start>\d+(?:\.\d+)?)\s*(?:-|–|—|~|～|至|到)\s*"
    r"(?P<end>\d+(?:\.\d+)?)\s*(?:天|日|工作日|day(?:s)?)",
    re.I,
)
# 配置常量 _TRANSIT_RANGE_WITHOUT_UNIT：值来自既有运行配置、官方接口约定或当前模块默认值。
_TRANSIT_RANGE_WITHOUT_UNIT = re.compile(
    r"^(?P<start>\d+(?:\.\d+)?)\s*(?:-|–|—|~|～|至|到)\s*"
    r"(?P<end>\d+(?:\.\d+)?)$"
)
# 配置常量 _TRANSIT_DAYS_BY_DELIVERY_DATE：值来自既有运行配置、官方接口约定或当前模块默认值。
_TRANSIT_DAYS_BY_DELIVERY_DATE = re.compile(
    r"\d{1,2}\s*号(?:[^\n]{0,16}?)?(?P<days>\d+(?:\.\d+)?)\s*"
    r"(?:天|日|工作日)\s*(?:内|以内|之内)?\s*(?:到|送达)",
    re.I,
)
# 配置常量 _TRANSIT_DELIVERY_DEADLINE：值来自既有运行配置、官方接口约定或当前模块默认值。
_TRANSIT_DELIVERY_DEADLINE = re.compile(
    r"(?P<day>\d{1,2})\s*号\s*(?:之前|以前|前)?\s*(?:到|送达)",
    re.I,
)


def _display_number(value: float) -> str:
    """功能：执行“ display number”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return str(int(value)) if value.is_integer() else f"{value:g}"


def _delivery_deadline_days(day: str, reference_date: date) -> int | None:
    """功能：执行“ delivery deadline days”对应的既有处理步骤，不改变调用约定。

关键参数：day、reference_date；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
    try:
        target_day = int(day)
        target = date(reference_date.year, reference_date.month, target_day)
    except ValueError:
        return None
    if target < reference_date:
        year = reference_date.year + (1 if reference_date.month == 12 else 0)
        month = 1 if reference_date.month == 12 else reference_date.month + 1
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            target = date(year, month, target_day)
        except ValueError:
            return None
    return (target - reference_date).days


def normalize_transit_time(value: Any, raw_text: str = "", *, reference_date: date | None = None) -> str:
    """功能：执行“normalize transit time”对应的既有处理步骤，不改变调用约定。

关键参数：value、raw_text、reference_date；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    reference_date = reference_date or datetime.now(ZoneInfo("Asia/Shanghai")).date()
    for candidate, allow_unitless in ((raw_text, False), (str(value or "").strip(), True)):
        dated_days = _TRANSIT_DAYS_BY_DELIVERY_DATE.search(candidate)
        if dated_days:
            days = float(dated_days.group("days"))
            if days > 0:
                return f"{_display_number(days)}天"
        match = _TRANSIT_RANGE.search(candidate)
        if not match and allow_unitless:
            match = _TRANSIT_RANGE_WITHOUT_UNIT.match(candidate)
        if match:
            start, end = float(match.group("start")), float(match.group("end"))
            if start > 0 and end >= start:
                return f"{_display_number(start)}-{_display_number(end)}天"
        deadline = _TRANSIT_DELIVERY_DEADLINE.search(candidate)
        if deadline:
            days = _delivery_deadline_days(deadline.group("day"), reference_date)
            if days is not None:
                return f"{days}天"
    days = number(value)
    return f"{_display_number(days)}天" if days is not None and days > 0 else ""


def transit_time_sort_days(value: Any) -> float | None:
    """功能：执行“transit time sort days”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    display = normalize_transit_time(value)
    match = _TRANSIT_RANGE.search(display)
    if match:
        return float(match.group("end"))
    return number(display)


def transport_family(value: str) -> str:
    """功能：执行“transport family”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return str(value or "").strip()


def volumetric_rule(
    shipping_method: str,
    volumetric_divisor: Any = None,
    volumetric_kg_per_cbm: Any = None,
) -> dict[str, Any]:
    """功能：执行“volumetric rule”对应的既有处理步骤，不改变调用约定。

关键参数：shipping_method、volumetric_divisor、volumetric_kg_per_cbm；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    kg_per_cbm = number(volumetric_kg_per_cbm)
    if kg_per_cbm is not None and kg_per_cbm > 0:
        return {
            "divisor": 1_000_000 / kg_per_cbm,
            "kg_per_cbm": kg_per_cbm,
            "source": "supplier_kg_per_cbm",
        }
    divisor = number(volumetric_divisor)
    if divisor is not None and divisor > 0:
        return {
            "divisor": divisor,
            "kg_per_cbm": 1_000_000 / divisor,
            "source": "supplier_divisor",
        }
    # Per business rule: 空派/空运 use /6000; every other method uses /5000.
    divisor = 6000 if str(shipping_method or "").strip() in {"空派", "空运"} else 5000
    return {"divisor": divisor, "kg_per_cbm": 1_000_000 / divisor, "source": "shipping_method_default"}


def dimensional_weight(
    volume_raw: str,
    quantity: Any,
    shipping_method: str,
    volume_cbm: Any = None,
    *,
    volumetric_divisor: Any = None,
    volumetric_kg_per_cbm: Any = None,
) -> float | None:
    """功能：执行“dimensional weight”对应的既有处理步骤，不改变调用约定。

关键参数：volume_raw、quantity、shipping_method、volume_cbm、volumetric_divisor、volumetric_kg_per_cbm；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    dimensions = [float(item) for item in re.findall(r"\d+(?:\.\d+)?", volume_raw or "")]
    qty = number(quantity) or 1
    if len(dimensions) >= 3:
        cubic_cm = dimensions[0] * dimensions[1] * dimensions[2] * qty
    else:
        cbm = number(volume_cbm)
        if cbm is None:
            return None
        cubic_cm = cbm * 1_000_000 * qty
    if cubic_cm <= 0:
        return None
    return cubic_cm / float(volumetric_rule(shipping_method, volumetric_divisor, volumetric_kg_per_cbm)["divisor"])


def calculate_total(
    *, quantity: Any, unit_weight_kg: Any, volume_raw: str, volume_cbm: Any,
    shipping_method: str, ticket_price: Any, kg_price: Any,
    minimum_charge: Any, minimum_charge_weight_kg: Any,
    delivery_fee: Any = 0, customs_fee: Any = 0, insurance_fee: Any = 0,
    other_fee: Any = 0, currency_rate_to_cny: Any = 1,
    freight_currency: str = "CNY", delivery_fee_currency: str = "CNY",
    customs_fee_currency: str = "CNY", insurance_fee_currency: str = "CNY",
    other_fee_currency: str = "CNY", minimum_charge_currency: str = "CNY",
    exchange_rates_to_cny: dict[str, Any] | None = None,
    volumetric_divisor: Any = None, volumetric_kg_per_cbm: Any = None,
) -> dict[str, Any]:
    """功能：执行“calculate total”对应的既有处理步骤，不改变调用约定。

关键参数：quantity、unit_weight_kg、volume_raw、volume_cbm、shipping_method、ticket_price、kg_price、minimum_charge；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    qty = number(quantity) or 1
    actual = (number(unit_weight_kg) or 0) * qty
    rule = volumetric_rule(shipping_method, volumetric_divisor, volumetric_kg_per_cbm)
    volume = dimensional_weight(
        volume_raw, qty, shipping_method, volume_cbm,
        volumetric_divisor=volumetric_divisor,
        volumetric_kg_per_cbm=volumetric_kg_per_cbm,
    ) or 0
    minimum_weight = number(minimum_charge_weight_kg) or 0
    chargeable = max(actual, volume, minimum_weight)
    ticket = number(ticket_price)
    unit = number(kg_price)
    freight = ticket if ticket is not None else (unit * chargeable if unit is not None else 0)
    rates = {str(key).upper(): number(value) for key, value in (exchange_rates_to_cny or {}).items()}
    legacy_rate = number(currency_rate_to_cny) or 1

    def component(label: str, amount: Any, currency: str, *, fallback_rate: float = 1) -> dict[str, Any]:
        """功能：执行“component”对应的既有处理步骤，不改变调用约定。

关键参数：label、amount、currency、fallback_rate；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        raw = number(amount) or 0
        code = str(currency or "CNY").upper().replace("RMB", "CNY")
        rate = 1 if code == "CNY" else (rates.get(code) or fallback_rate)
        return {"name": label, "amount": round(raw, 2), "currency": code, "rate_to_cny": round(float(rate), 8), "cny_amount": round(raw * float(rate), 2)}

    freight_component = component("主运费", freight, freight_currency, fallback_rate=legacy_rate)
    minimum_component = component("低消", minimum_charge, minimum_charge_currency, fallback_rate=legacy_rate)
    base_component = minimum_component if minimum_component["cny_amount"] > freight_component["cny_amount"] else freight_component
    fee_components = [
        component("派送费", delivery_fee, delivery_fee_currency, fallback_rate=legacy_rate),
        component("报关费", customs_fee, customs_fee_currency, fallback_rate=legacy_rate),
        component("保险费", insurance_fee, insurance_fee_currency, fallback_rate=legacy_rate),
        component("其他费用", other_fee, other_fee_currency, fallback_rate=legacy_rate),
    ]
    components = [base_component, *fee_components]
    return {
        "actual_weight_kg": round(actual, 3),
        "volume_weight_kg": round(volume, 3),
        "chargeable_weight_kg": round(chargeable, 3),
        "volumetric_divisor": round(float(rule["divisor"]), 6),
        "volumetric_kg_per_cbm": round(float(rule["kg_per_cbm"]), 6),
        "volumetric_rule_source": rule["source"],
        "base_total_before_fees": round(base_component["amount"], 2),
        "base_total_before_fees_cny": base_component["cny_amount"],
        "currency_components": components,
        "calculated_total_cny": round(sum(item["cny_amount"] for item in components), 2),
    }


def quote_is_eligible(fields: dict[str, Any], *, for_time: bool = False) -> bool:
    """功能：执行“quote is eligible”对应的既有处理步骤，不改变调用约定。

关键参数：fields、for_time；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if str(fields.get("报价状态") or "") != "已报价":
        return False
    if number(fields.get("计算总价") or fields.get("标准价")) is None:
        return False
    return not for_time or transit_time_sort_days(fields.get("时效")) is not None


def recommendation_pool(records: list[dict[str, Any]], *, field_getter: callable, for_time: bool = False) -> tuple[list[dict[str, Any]], bool]:
    """功能：执行“recommendation pool”对应的既有处理步骤，不改变调用约定。

关键参数：records、field_getter、for_time；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    eligible = [record for record in records if quote_is_eligible({key: field_getter(record, key) for key in ("报价状态", "计算总价", "标准价", "时效")}, for_time=for_time)]
    if for_time:
        return eligible, False
    normal = [record for record in eligible if field_getter(record, "是否异常") != "是"]
    return (normal, False) if normal else ((eligible, True) if eligible else ([], False))
