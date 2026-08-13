"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import csv
import io
import json
import zipfile
from datetime import datetime
from typing import Any
from xml.sax.saxutils import escape

from llm_parser import _normalize_supplier_payload

from .anomaly import detect_price_anomaly_against_baseline
from .context import field_json, field_text
from .notifications import deliver_notification
from .quote_normalizer import normalize_quote, project_quote_for_supplier_text_table
from .supplier_reply import _main_updates, inquiry_rows_after_supplier_upsert
from .supplier_branches import effective_supplier_branches
from .shadow_sqlite import price_anomaly_baseline, store_price_anomaly_baseline


def _binding(ledger: Any, inquiry_id: str) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """功能：执行“ binding”对应的既有处理步骤，不改变调用约定。

关键参数：ledger、inquiry_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    records = ledger.find_records_by_field("询价ID", inquiry_id) if hasattr(ledger, "find_records_by_field") else ledger.list_records(page_size=500)
    for record in records:
        binding = field_json(record, "topic_binding_json")
        if binding:
            return record, binding
    return None


def _raw_submission_xlsx(*, inquiry_id: str, supplier: str, record_id: str, raw_fields: dict[str, Any]) -> bytes:
    row = {"询价ID": inquiry_id, "供应商": supplier, "原始记录ID": record_id}
    for name, value in raw_fields.items():
        row[str(name)] = json.dumps(value, ensure_ascii=False, sort_keys=True) if isinstance(value, (dict, list)) else str(value or "")
    def cell(value: str) -> str:
        return f'<c t="inlineStr"><is><t>{escape(value)}</t></is></c>'
    worksheet = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1">' + ''.join(cell(name) for name in row) + '</row><row r="2">' + ''.join(cell(value) for value in row.values()) + '</row></sheetData></worksheet>'
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
        archive.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        archive.writestr("xl/workbook.xml", '<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="原始答卷" sheetId="1" r:id="rId1"/></sheets></workbook>')
        archive.writestr("xl/_rels/workbook.xml.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
        archive.writestr("xl/worksheets/sheet1.xml", worksheet)
    return output.getvalue()


def _deliver_raw_submission_csv(*, clients: dict[str, Any], inquiry_id: str, supplier: str, record_id: str, root_message_id: str, target_chat_id: str, raw_fields: dict[str, Any]) -> dict[str, Any]:
    key = f"runtime_form_xlsx:{inquiry_id}:{record_id}:{root_message_id}"
    ledger = clients["runtime_ledger"]
    records = ledger.find_records_by_field("幂等键", key) if hasattr(ledger, "find_records_by_field") else ledger.list_records(page_size=500)
    if any(field_text(item, "幂等键") == key and field_text(item, "脚本执行状态") == "success" for item in records):
        return {"ok": True, "idempotent": True}
    filename = f"原始答卷_{inquiry_id}_{supplier}_{record_id}.xlsx"
    try:
        uploaded = clients["main_table"].feishu.upload_message_file(filename, _raw_submission_xlsx(inquiry_id=inquiry_id, supplier=supplier, record_id=record_id, raw_fields=raw_fields), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        sent = clients["main_table"].feishu.reply_file_in_topic(root_message_id, str(uploaded.get("file_key") or ""))
        message_id = str(sent.get("message_id") or "")
        ledger.create_record({"技术记录ID": f"form-xlsx-{inquiry_id}-{record_id[-8:]}", "询价ID": inquiry_id, "消息ID": f"form:{record_id}", "投递消息ID": message_id, "群ID": target_chat_id, "群类型": "内部群", "处理阶段": "原始表单答卷XLSX投递", "脚本执行状态": "success", "幂等键": key, "脚本输出摘要": {"supplier": supplier, "filename": filename}})
        return {"ok": True, "message_id": message_id, "filename": filename}
    except Exception as exc:
        ledger.create_record({"技术记录ID": f"form-xlsx-{inquiry_id}-{record_id[-8:]}", "询价ID": inquiry_id, "消息ID": f"form:{record_id}", "群ID": target_chat_id, "群类型": "内部群", "处理阶段": "原始表单答卷XLSX投递", "脚本执行状态": "failed", "幂等键": key, "错误信息": str(exc)[:500]})
        return {"ok": False, "error": str(exc)[:500]}


def apply_form_quote(*, clients: dict[str, Any], config: dict[str, Any], inquiry_id: str, supplier: str, record_id: str, raw_text: str, parsed: dict[str, Any], raw_fields: dict[str, Any] | None = None) -> dict[str, Any]:
    """功能：执行“apply form quote”对应的既有处理步骤，不改变调用约定。

关键参数：clients、config、inquiry_id、supplier、record_id、raw_text、parsed；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    # 表单入站与供应商话题入站共用同一报价字段契约，不能让表单成为绕过点。
    parsed = _normalize_supplier_payload(parsed, config.get("carrier_aliases", {}))
    if parsed.get("parser_status") == "needs_human":
        return {"ok": False, "reason": "invalid_quote_schema", "detail": parsed.get("parser_error", "")}
    bound = _binding(clients["runtime_ledger"], inquiry_id)
    if not bound:
        return {"ok": False, "reason": "wecom_form_binding_missing"}
    binding_record, bindings = bound
    inquiry = field_json(binding_record, "LLM输出JSON")
    main, table = clients["main_table"], clients["supplier_table"]
    main_row = main.find_one_by_field("id", inquiry_id)
    if not main_row or field_text(main_row, "订单阶段") in {"CANCELED", "SELECTED", "HUMAN_HANDOFF"}:
        return {"ok": True, "ignored": True, "reason": "inquiry_terminal"}
    finder = getattr(table, "find_records_by_field", None)
    inquiry_rows = finder("询价ID", inquiry_id) if callable(finder) else table.list_records(page_size=500)
    existing = next((row for row in inquiry_rows if field_text(row, "询价ID") == inquiry_id and field_text(row, "供应商名称") == supplier), None)
    fields, missing = normalize_quote(parsed=parsed, inquiry=inquiry, config=config, message_id=f"form:{record_id}", chat_id="", topic_id="", raw_text=raw_text, company=supplier, reference_date=datetime.now().date())
    fields.update({"询价ID": inquiry_id, "报价ID": f"{inquiry_id}-{supplier}", "供应商群ID": "", "供应商话题ID": "", "供应商回复消息ID": record_id, "原始回复内容": raw_text, "报价来源": "飞书公开表单（企业微信转发）", "外部提交记录ID": record_id})
    anomaly = detect_price_anomaly_against_baseline(fields, price_anomaly_baseline(fields))
    if anomaly.get("is_anomaly"):
        fields.update({"是否异常": "是", "异常原因": anomaly["reason"], "历史对比询价ID": anomaly["history_inquiry_id"]})
    table_fields = project_quote_for_supplier_text_table(fields)
    row = table.update_record(existing["record_id"], table_fields) if existing else table.create_record(table_fields)
    if fields.get("是否异常") != "是":
        store_price_anomaly_baseline(fields)
    rows = inquiry_rows_after_supplier_upsert(
        snapshot_rows=inquiry_rows,
        inquiry_id=inquiry_id,
        persisted_row=row,
        replaced_record_id=str(existing["record_id"]) if existing else None,
    )
    branches = effective_supplier_branches(inquiry_id=inquiry_id, bindings=bindings, include_wecom_forms=True)
    requested = inquiry.get("requested_suppliers", []) if isinstance(inquiry.get("requested_suppliers"), list) else []
    count = len(branches) or len(requested)
    updates = _main_updates(rows, count)
    main.update_record(main_row["record_id"], updates)
    internal = bindings.get("internal_topic", {}) if isinstance(bindings, dict) else {}
    deliveries = []
    root = str(internal.get("root_message_id") or internal.get("topic_id") or "")
    if root:
        deliveries.append(deliver_notification(clients=clients, inquiry_id=inquiry_id, source_message_id=f"form:{record_id}", target_chat_id=str(internal.get("chat_id") or ""), root_message_id=root, purpose="internal_supplier_update", facts={"supplier": supplier, "main_status": updates["状态"], "main_progress": updates["进度"], "quote_status": fields.get("报价状态"), "total_price": fields.get("计算总价"), "quote_currency": fields.get("货币"), "unit_price": fields.get("报价单价"), "price_unit": fields.get("报价单位"), "ticket_price": fields.get("整票价"), "minimum_charge": fields.get("低消金额"), "calculation_summary": fields.get("计算过程摘要"), "transit": fields.get("时效"), "standard_price": fields.get("标准价"), "price_recommendation": updates.get("价格推荐", ""), "time_recommendation": updates.get("时效推荐", ""), "is_anomaly": fields.get("是否异常"), "is_transport_change": fields.get("是否运输方式变更"), "original_shipping_method": fields.get("原运输方式"), "suggested_shipping_method": fields.get("供应商建议运输方式"), "internal_chat_id": str(internal.get("chat_id") or "")},))
        if raw_fields is not None:
            deliveries.append(_deliver_raw_submission_csv(clients=clients, inquiry_id=inquiry_id, supplier=supplier, record_id=record_id, root_message_id=root, target_chat_id=str(internal.get("chat_id") or ""), raw_fields=raw_fields))
    return {"ok": True, "inquiry_id": inquiry_id, "supplier": supplier, "quote": fields, "missing_fields": missing, "main_update": updates, "deliveries": deliveries}
