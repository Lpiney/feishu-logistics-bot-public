"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

from datetime import date
from typing import Any

from llm_parser import normalize_carrier_name

from .quote_rules import calculate_total, is_numeric_range, normalize_transit_time, number
from .exchange_rates import effective_snapshot, rate_to_cny
from .internal_requirements import maximum_transit_days


# 配置常量 SUPPLIER_TEXT_NUMERIC_FIELDS：值来自既有运行配置、官方接口约定或当前模块默认值。
SUPPLIER_TEXT_NUMERIC_FIELDS = frozenset({
    "报价单价", "整票价", "低消金额", "计费重量", "起重重量", "抛重系数",
    "每方折算KG", "派送费", "报关费", "保险费", "其他费用", "计算总价", "标准价",
})


def project_quote_for_supplier_text_table(fields: dict[str, Any]) -> dict[str, Any]:
    """功能：执行“project quote for supplier text table”对应的既有处理步骤，不改变调用约定。

关键参数：fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    projected = dict(fields)
    for name in SUPPLIER_TEXT_NUMERIC_FIELDS:
        value = projected.get(name)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            projected[name] = str(value)
    return projected


def _supplier_state(status: str) -> str:
    """功能：执行“ supplier state”对应的既有处理步骤，不改变调用约定。

关键参数：status；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return {"已报价": "REPLIED", "部分报价": "NEED_CLARIFY", "无服务": "INVALID", "供应商未回复": "TIMEOUT", "部分回复超时": "TIMEOUT"}.get(status, "PENDING")


def _method(raw_text: str, requested: str, candidate: str) -> str:
    """功能：执行“ method”对应的既有处理步骤，不改变调用约定。

关键参数：raw_text、requested、candidate；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return str(candidate or requested or "").strip()


def _currency(value: Any, fallback: str) -> str:
    """功能：执行“ currency”对应的既有处理步骤，不改变调用约定。

关键参数：value、fallback；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    if isinstance(value, dict):
        value = value.get("currency") or value.get("currency_code")
    code = str(value or fallback or "CNY").upper().strip()
    return "CNY" if code in {"RMB", "人民币"} else code


def _amount(value: Any) -> float | None:
    """功能：执行“ amount”对应的既有处理步骤，不改变调用约定。

关键参数：value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return number(value.get("amount") if isinstance(value, dict) else value)


def _fee_value(parsed: dict[str, Any], fees: dict[str, Any], *keys: str) -> tuple[float, str]:
    """功能：执行“ fee value”对应的既有处理步骤，不改变调用约定。

关键参数：parsed、fees、*keys；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    for key in keys:
        value = parsed.get(key)
        if value not in (None, ""):
            return _amount(value) or 0, _currency(parsed.get(f"{key}_currency") or (value if isinstance(value, dict) else ""), "")
        value = fees.get(key.replace("_fee", ""))
        if value not in (None, ""):
            return _amount(value) or 0, _currency(value, "")
    return 0, ""


def normalize_quote(*, parsed: dict[str, Any], inquiry: dict[str, Any], config: dict[str, Any], message_id: str, chat_id: str, topic_id: str, raw_text: str, company: str, reference_date: date | None = None) -> tuple[dict[str, Any], list[str]]:
    """功能：执行“normalize quote”对应的既有处理步骤，不改变调用约定。

关键参数：parsed、inquiry、config、message_id、chat_id、topic_id、raw_text、company；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    defaults = config.get("defaults", {}) if isinstance(config.get("defaults"), dict) else {}
    currency = _currency(parsed.get("currency"), str(defaults.get("currency") or "CNY"))
    snapshot = effective_snapshot(config)
    total_raw = parsed.get("total_price") or parsed.get("total_amount") or parsed.get("整票价")
    unit_raw = parsed.get("unit_price") or parsed.get("shipping_rate_per_kg") or parsed.get("freight_unit_price") or parsed.get("price") or parsed.get("报价单价")
    kg_unit_raw = parsed.get("kg_unit_price") or parsed.get("shipping_rate_per_kg") or parsed.get("freight_unit_price")
    cbm_unit_raw = parsed.get("cbm_unit_price") or parsed.get("unsupported_unit_price")
    ambiguous_price_range = any(is_numeric_range(str(value)) for value in (total_raw, unit_raw, kg_unit_raw, cbm_unit_raw) if value not in (None, ""))
    total_price = number(total_raw)
    unit_price = number(unit_raw)
    kg_unit_price = number(kg_unit_raw)
    cbm_unit_price = number(cbm_unit_raw)
    price_unit = str(parsed.get("price_unit") or parsed.get("unit") or parsed.get("报价单位") or "").lower()
    if unit_price is None and kg_unit_price is not None:
        unit_price, price_unit = kg_unit_price, "kg"
    if unit_price is not None and price_unit in {"shipment", "ticket", "order", "票", "整票", "单", "单票"}:
        total_price, unit_price, price_unit = total_price or unit_price, None, ""
    kg_priced = unit_price is not None and (price_unit in {"kg", "kgs", "/kg", "公斤", "千克"} or "kg" in price_unit or "公斤" in price_unit)
    unsupported_price_unit = str(parsed.get("unsupported_price_unit") or "").lower() in {"cbm", "方", "立方"}
    pricing_mode = str(parsed.get("pricing_mode") or "")
    if pricing_mode == "kg_or_cbm_max":
        if kg_unit_price is not None:
            unit_price, price_unit, kg_priced = kg_unit_price, "kg", True
        elif cbm_unit_price is not None:
            unsupported_price_unit = True
    elif unit_price is not None and (price_unit in {"cbm", "方", "立方"} or "cbm" in price_unit or "方" in price_unit):
        unsupported_price_unit = True
    fees = parsed.get("fees", {}) if isinstance(parsed.get("fees"), dict) else {}
    delivery, delivery_currency = _fee_value(parsed, fees, "delivery_fee", "派送费")
    customs, customs_currency = _fee_value(parsed, fees, "customs_fee", "customs_clearance_fee", "报关费")
    insurance, insurance_currency = _fee_value(parsed, fees, "insurance_fee", "保险费")
    insurance_per_kg, insurance_per_kg_currency = _fee_value(parsed, fees, "insurance_fee_per_kg", "insurance_rate_per_kg")
    other, other_currency = _fee_value(parsed, fees, "other_fee", "其他费用")
    delivery_currency = _currency(delivery_currency, currency)
    customs_currency = _currency(customs_currency, currency)
    insurance_currency = _currency(insurance_currency, currency)
    insurance_per_kg_currency = _currency(insurance_per_kg_currency, currency)
    other_currency = _currency(other_currency, currency)
    minimum_charge = number(parsed.get("min_charge") or parsed.get("低消金额")) or 0
    minimum_charge_currency = _currency(parsed.get("min_charge_currency") or parsed.get("minimum_charge_currency"), currency)
    # 最低计费重量只接受供应商解析契约中的 minimum_charge_weight_kg。
    # 旧名称或表字段名称不能在此处兜底，避免字段错配时静默少算主运费。
    minimum_weight = number(parsed.get("minimum_charge_weight_kg")) or 0
    volumetric_divisor = number(parsed.get("volumetric_divisor") or parsed.get("抛重系数"))
    volumetric_kg_per_cbm = number(parsed.get("volumetric_kg_per_cbm") or parsed.get("每方折算KG"))
    if volumetric_divisor is not None and volumetric_divisor <= 0:
        volumetric_divisor = None
    if volumetric_kg_per_cbm is not None and volumetric_kg_per_cbm <= 0:
        volumetric_kg_per_cbm = None
    requested = str(inquiry.get("shipping_method") or "")
    candidate = str(parsed.get("shipping_method") or parsed.get("运输方式") or "")
    service_name = str(parsed.get("service_name") or parsed.get("渠道名称") or parsed.get("service") or "").strip()
    carrier = normalize_carrier_name(parsed.get("carrier") or parsed.get("logistics_carrier") or parsed.get("logistics_company") or parsed.get("物流公司"), config.get("carrier_aliases", {}))
    if normalize_carrier_name(candidate, config.get("carrier_aliases", {})):
        carrier = carrier or normalize_carrier_name(candidate, config.get("carrier_aliases", {}))
        candidate = ""
    alternative = bool(parsed.get("is_alternative") or parsed.get("is_alternative_hint") or str(parsed.get("是否运输方式变更") or "") == "是")
    changed = alternative and bool(candidate) and (not requested or candidate.strip() != requested.strip())
    if not changed and candidate and candidate.strip() != requested.strip():
        service_name = service_name or candidate.strip()
    method = _method(raw_text, requested, candidate if changed else "")
    if total_price is None and unit_price is not None and not kg_priced and not unsupported_price_unit:
        total_price = unit_price
    def calculate() -> dict[str, Any]:
        """功能：执行“calculate”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        return calculate_total(quantity=inquiry.get("quantity"), unit_weight_kg=inquiry.get("weight_kg"), volume_raw=str(inquiry.get("volume_raw") or ""), volume_cbm=inquiry.get("volume_cbm"), shipping_method=method or requested, ticket_price=total_price, kg_price=unit_price if kg_priced else None, minimum_charge=minimum_charge, minimum_charge_weight_kg=minimum_weight, delivery_fee=delivery, customs_fee=customs, insurance_fee=insurance, other_fee=other, freight_currency=currency, minimum_charge_currency=minimum_charge_currency, delivery_fee_currency=delivery_currency, customs_fee_currency=customs_currency, insurance_fee_currency=insurance_currency, other_fee_currency=other_currency, exchange_rates_to_cny=snapshot.get("rates_to_cny", {}), volumetric_divisor=volumetric_divisor, volumetric_kg_per_cbm=volumetric_kg_per_cbm)
    calculation = calculate()
    if total_price is None and kg_priced and unit_price is not None:
        total_price = unit_price * calculation["chargeable_weight_kg"]
    if insurance <= 0 and insurance_per_kg > 0:
        insurance = insurance_per_kg * calculation["chargeable_weight_kg"]
        insurance_currency = insurance_per_kg_currency
        calculation = calculate()
    no_service = bool(parsed.get("no_service") or parsed.get("无法承运")) and total_price is None and unit_price is None
    missing: list[str] = []
    if ambiguous_price_range:
        missing.append("报价范围需明确")
    elif unsupported_price_unit:
        missing.append("KG报价或整票价")
    elif total_price is None and unit_price is None:
        missing.append("报价")
    transit = normalize_transit_time(
        parsed.get("transit_days") or parsed.get("days") or parsed.get("时效"), raw_text, reference_date=reference_date,
    )
    max_transit = maximum_transit_days(inquiry.get("internal_requirements"))
    if not transit and max_transit is not None:
        missing.append("时效")
    if not currency:
        missing.append("货币")
    used_currencies = {item["currency"] for item in calculation.get("currency_components", []) if number(item.get("amount"))}
    unavailable_currencies = sorted(currency_code for currency_code in used_currencies if rate_to_cny(currency_code, snapshot) is None)
    if unavailable_currencies:
        missing.append("汇率:" + ",".join(unavailable_currencies))
    transit_days = number(transit.split("-")[-1]) if transit else None
    if max_transit is not None and transit_days is not None and transit_days > max_transit:
        missing.append("不满足内部时效要求")
    blocking = list(missing)
    status = "无服务" if no_service else ("已报价" if not blocking else "部分报价")
    if no_service:
        missing = []
    total = "" if blocking or no_service else calculation["calculated_total_cny"]
    quantity = number(inquiry.get("quantity")) or 1
    standard = "" if total == "" else round(float(total) / quantity, 2)
    return {
        "询价ID": "", "报价ID": "", "供应商回复消息ID": message_id, "供应商名称": company, "供应商群ID": chat_id, "供应商话题ID": topic_id,
        "物流公司": carrier, "渠道名称": service_name, "报价状态": status, "供应商状态码": _supplier_state(status), "缺失字段": "、".join(missing),
        "报价类型": "运输方式变更" if changed else "标准报价", "原始回复内容": raw_text,
        "报价单价": "" if unit_price is None else unit_price, "报价单位": price_unit, "整票价": "" if total_price is None else total_price,
        "低消金额": minimum_charge, "计价模式": pricing_mode or ("整票价" if total_price is not None and unit_price is None else "单价"),
        "计费重量": calculation["chargeable_weight_kg"], "起重重量": minimum_weight,
        "抛重系数": "" if volumetric_divisor is None else volumetric_divisor,
        "每方折算KG": "" if volumetric_kg_per_cbm is None else volumetric_kg_per_cbm, "时效": transit,
        "派送费": delivery, "报关费": customs, "保险费": insurance, "其他费用": other,
        "计算总价": total, "标准价": standard, "标准价口径": "单件", "货币": currency, "是否含货币转换": "是" if currency != "CNY" else "否",
        "费用币种JSON": {"主运费": currency, "低消": minimum_charge_currency, "派送费": delivery_currency, "报关费": customs_currency, "保险费": insurance_currency, "其他费用": other_currency},
        "汇率快照JSON": {"snapshot_id": snapshot.get("snapshot_id", ""), "fetched_at": snapshot.get("fetched_at", ""), "rates_to_cny": {item["currency"]: item["rate_to_cny"] for item in calculation.get("currency_components", [])}},
        "目的地国家代码": inquiry.get("destination_country_code", ""), "运输方式": method,
        "是否运输方式变更": "是" if changed else "否", "原运输方式": requested, "供应商建议运输方式": method if changed else "",
        "是否异常": "无", "异常原因": "", "历史对比询价ID": "",
        "计算过程摘要": {"actual_weight_kg": calculation["actual_weight_kg"], "volume_weight_kg": calculation["volume_weight_kg"], "chargeable_weight_kg": calculation["chargeable_weight_kg"], "minimum_charge_weight_kg": minimum_weight, "volumetric_rule": {"source": calculation["volumetric_rule_source"], "divisor": calculation["volumetric_divisor"], "kg_per_cbm": calculation["volumetric_kg_per_cbm"]}, "pricing_mode": pricing_mode or ("total" if total_price is not None and unit_price is None else "unit"), "base_total_before_fees": calculation["base_total_before_fees"], "base_total_before_fees_cny": calculation["base_total_before_fees_cny"], "calculated_total_cny": calculation["calculated_total_cny"], "fees": {"delivery": delivery, "customs": customs, "insurance": insurance, "other": other}, "currency_components": calculation["currency_components"], "exchange_rate_snapshot_id": snapshot.get("snapshot_id", "")},
    }, missing
