"""职责：提供本模块的既有实现，供 V4 Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

import argparse
import json
import io
import hashlib
import os
import sqlite3
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo


# 配置常量 ROOT：值来自既有运行配置、官方接口约定或当前模块默认值。
ROOT = Path(__file__).resolve().parents[1]
# 配置常量 SCRIPTS：值来自既有运行配置、官方接口约定或当前模块默认值。
SCRIPTS = ROOT / "workspace-v4" / "skills" / "logistics-inquiry-v4" / "scripts"
# 配置常量 WORKSPACE：值来自既有运行配置、官方接口约定或当前模块默认值。
WORKSPACE = ROOT / "workspace-v4"
sys.path[:0] = [str(SCRIPTS), str(WORKSPACE)]

import handle_inquiry_v4  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
import llm_parser  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from feishu_client import FeishuApiError  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from bitable_client import BitableClient, BitableTable  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_runtime import actions as runtime_actions  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from active_inquiry_store import ActiveInquiryStore  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2 import config as runtime_config  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.create_inquiry import create_inquiry, create_transport_change_inquiry  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.create_inquiry import _continued_inquiry_text  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.supplier_fanout import _main_fields_for_projection  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.context import supplier_topic_body  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.quote_normalizer import normalize_quote, project_quote_for_supplier_text_table  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.quote_rules import calculate_total, dimensional_weight, normalize_transit_time, transit_time_sort_days  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.supplier_reply import _main_updates, record_supplier_reply, refresh_status  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2 import internal_reply  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.notifications import deliver_notification, notification_text  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.internal_reply import record_internal_reply  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.questions import remind_unanswered_questions  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.token_audit import runtime_ledger_token_audit  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.anomaly import detect_price_anomaly, detect_price_anomaly_against_baseline  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.operations import check_config, process_deadlines, process_recovery  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.product_catalog import CatalogError, build_catalog, last_line_sku_suffixes, load_catalog  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.questions import track_supplier_question  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.models import InboundTopic, RouteResult  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.topic_routing import TopicRoutingService  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2 import inquiry_audit  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2 import shadow_sqlite  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.shadow_sqlite import SQLiteRuntimeLedger, mark_outbox_sending, prepare_outbox_task, price_anomaly_baseline, runtime_lease, store_price_anomaly_baseline  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.runtime_status import format_runtime_status  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.workflow_projection import migrate_missing_workflow_states, process_workflow_projections  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.cached_bitable import CachedBitableClient  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.wecom_channels import ChannelDirectiveError, extract_channel_directives, resolve_channel_assignments, resolve_configured_supplier_assignments  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.wecom_form_ledger import (  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
    claim_template_copy, form_plan, mark_form_ready, mark_template_copy_failed, prepare_form_plan,
    pending_form_close_inquiries,
)
from logistics_v2.wecom_form_gateway import WecomFormGateway  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.wecom_form_service import provision_forms  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.wecom_form_ingestion import explicit_form_quote_facts, form_record_to_supplier_text, submission_time  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.wecom_form_ledger import mark_form_submission_result, record_form_submission  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.wecom_form_quote import apply_form_quote  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.wecom_form_polling import process_wecom_forms  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.wecom_form_events import accept_form_record_event, process_pending_form_events  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2.wecom_form_closure import close_forms_for_inquiry  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
from logistics_v2 import exchange_rates  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。


class FakeFeishu:
    """Records would-be outbound operations without any network client."""

    def __init__(self) -> None:
        """功能：执行“  init  ”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self.topic_creations: list[tuple[str, str]] = []
        self.topic_replies: list[tuple[str, str]] = []
        self.topic_cards: list[tuple[str, dict[str, Any]]] = []
        self.file_replies: list[tuple[str, str]] = []
        self.reactions: list[tuple[str, str]] = []

    def create_topic(self, chat_id: str, text: str) -> dict[str, str]:
        """功能：执行“create topic”对应的既有处理步骤，不改变调用约定。

关键参数：self、chat_id、text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self.topic_creations.append((chat_id, text))
        index = len(self.topic_creations)
        return {"topic_id": f"topic-{index}", "root_message_id": f"root-{index}"}

    def reply_in_topic(self, message_id: str, text: str) -> dict[str, str]:
        """功能：执行“reply in topic”对应的既有处理步骤，不改变调用约定。

关键参数：self、message_id、text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self.topic_replies.append((message_id, text))
        return {"message_id": f"reply-{len(self.topic_replies)}"}

    def reply_card_in_topic(self, message_id: str, card: dict[str, Any]) -> dict[str, str]:
        self.topic_cards.append((message_id, card))
        return {"message_id": f"card-{len(self.topic_cards)}"}

    def add_message_reaction(self, message_id: str, emoji_type: str) -> dict[str, str]:
        """功能：执行“add message reaction”对应的既有处理步骤，不改变调用约定。

关键参数：self、message_id、emoji_type；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self.reactions.append((message_id, emoji_type))
        return {"reaction_id": f"reaction-{len(self.reactions)}"}

    def upload_message_file(self, filename: str, content: bytes, content_type: str = "application/octet-stream") -> dict[str, str]:
        self.uploaded_files = getattr(self, "uploaded_files", []) + [(filename, content)]
        return {"file_key": f"file-{len(self.uploaded_files)}"}

    def reply_file_in_topic(self, message_id: str, file_key: str) -> dict[str, str]:
        self.file_replies.append((message_id, file_key))
        return {"message_id": f"file-reply-{len(self.file_replies)}"}

class FakeTable:
    def __init__(self, rows: list[dict] | None = None, *, feishu: FakeFeishu | None = None) -> None:
        """功能：执行“  init  ”对应的既有处理步骤，不改变调用约定。

关键参数：self、rows、feishu；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self.rows = list(rows or [])
        self.feishu = feishu

    def list_records(self, page_size: int = 500) -> list[dict]:
        """功能：执行“list records”对应的既有处理步骤，不改变调用约定。

关键参数：self、page_size；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        return list(self.rows)

    def create_record(self, fields: dict) -> dict:
        """功能：执行“create record”对应的既有处理步骤，不改变调用约定。

关键参数：self、fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        normalized = {
            name: json.dumps(value, ensure_ascii=False) if name in {"topic_binding_json", "LLM输出JSON", "脚本输出摘要"} and isinstance(value, (dict, list)) else value
            for name, value in fields.items()
        }
        row = {"record_id": f"record-{len(self.rows) + 1}", "fields": normalized}
        self.rows.append(row)
        return row

    def update_record(self, record_id: str, updates: dict) -> dict:
        """功能：执行“update record”对应的既有处理步骤，不改变调用约定。

关键参数：self、record_id、updates；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        for row in self.rows:
            # 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
            if row["record_id"] == record_id:
                row["fields"].update(updates)
                return row
        raise KeyError(record_id)

    def find_one_by_field(self, name: str, value: str) -> dict | None:
        """功能：执行“find one by field”对应的既有处理步骤，不改变调用约定。

关键参数：self、name、value；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        return next((row for row in self.rows if str(row["fields"].get(name, "")) == str(value)), None)

    def upsert_by_field(self, name: str, value: str, fields: dict) -> dict:
        """功能：执行“upsert by field”对应的既有处理步骤，不改变调用约定。

关键参数：self、name、value、fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        existing = self.find_one_by_field(name, value)
        return self.update_record(existing["record_id"], fields) if existing else self.create_record(fields)

    def ensure_fields(self) -> None:
        """功能：执行“ensure fields”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self.fields_ensured = getattr(self, "fields_ensured", 0) + 1

    def refresh(self) -> dict[str, int]:
        """功能：执行“refresh”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        return {"records": len(self.rows)}


class StrictSupplierTextTable(FakeTable):
    """Test double for the current Bitable supplier schema.

    The production supplier table stores these numeric-looking quote values in
    text columns.  Unlike ``FakeTable``, reject raw Python numbers here so a
    form-ingestion regression cannot silently bypass Bitable's conversion
    rule.
    """

    # 配置常量 TEXT_NUMERIC_FIELDS：值来自既有运行配置、官方接口约定或当前模块默认值。
    TEXT_NUMERIC_FIELDS = {
        "报价单价", "整票价", "低消金额", "计费重量", "起重重量", "抛重系数",
        "每方折算KG", "派送费", "报关费", "保险费", "其他费用", "计算总价", "标准价",
    }

    @classmethod
    def _assert_text_numbers(cls, fields: dict) -> None:
        """功能：执行“ assert text numbers”对应的既有处理步骤，不改变调用约定。

关键参数：cls、fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        invalid = {
            name: value for name, value in fields.items()
            if name in cls.TEXT_NUMERIC_FIELDS and isinstance(value, (int, float)) and not isinstance(value, bool)
        }
        # 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
        if invalid:
            raise TypeError(f"supplier_text_field_requires_string:{sorted(invalid)}")

    def create_record(self, fields: dict) -> dict:
        """功能：执行“create record”对应的既有处理步骤，不改变调用约定。

关键参数：self、fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self._assert_text_numbers(fields)
        return super().create_record(fields)

    def update_record(self, record_id: str, updates: dict) -> dict:
        """功能：执行“update record”对应的既有处理步骤，不改变调用约定。

关键参数：self、record_id、updates；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self._assert_text_numbers(updates)
        return super().update_record(record_id, updates)


class StrictFinalSummaryTable(FakeTable):
    FIELD_TYPES = {
        "文本": 1,
        "询价ID": 1,
        "SKU": 3,
        "产品名": 19,
        "发起时间": 5,
        "发起具体时间": 1,
        "数量": 2,
        "运输方式": 1,
        "目的地": 1,
        "区域": 1,
        "员工确认供应商": 1,
        "最终价格（自动计算结果，非实际支付费用）": 2,
        "最终时效": 1,
        "税费归属": 1,
        "最终物流公司": 1,
        "月份": 20,
        "最终价格": 1,
    }

    def list_fields(self) -> list[dict]:
        return [{"field_name": name, "type": field_type} for name, field_type in self.FIELD_TYPES.items()]

    @classmethod
    def _assert_current_schema_values(cls, fields: dict) -> None:
        if "发起时间" in fields and not isinstance(fields["发起时间"], int):
            raise TypeError("summary_date_field_requires_timestamp")
        if "数量" in fields and not isinstance(fields["数量"], (int, float)):
            raise TypeError("summary_quantity_field_requires_number")
        numeric_price = "最终价格（自动计算结果，非实际支付费用）"
        if numeric_price in fields and not isinstance(fields[numeric_price], (int, float)):
            raise TypeError("summary_final_price_number_field_requires_number")
        if "最终价格" in fields and not isinstance(fields["最终价格"], str):
            raise TypeError("summary_final_price_text_field_requires_string")

    def create_record(self, fields: dict) -> dict:
        self._assert_current_schema_values(fields)
        return super().create_record(fields)

    def update_record(self, record_id: str, updates: dict) -> dict:
        self._assert_current_schema_values(updates)
        return super().update_record(record_id, updates)


class DetachedSnapshotTable(FakeTable):
    """功能：模拟飞书缓存读取返回独立记录快照的行为。

    关键参数：继承的 rows 保存真实写入状态；list_records 返回深度足够的独立 fields 字典。

    可能的异常：与 FakeTable 相同，未知记录更新会抛出 KeyError。
    """

    def list_records(self, page_size: int = 500) -> list[dict]:
        """功能：返回不会因后续 update_record 原地变化的供应商记录快照。

        关键参数：page_size 保持与真实表格客户端一致的调用接口。

        可能的异常：无额外异常，继承的记录结构不合法时由调用方处理。
        """
        return [{"record_id": row["record_id"], "fields": dict(row["fields"])} for row in self.rows]


def parsed_inquiry() -> dict:
    """功能：执行“parsed inquiry”对应的既有处理步骤，不改变调用约定。

关键参数：无；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    return {
        "quantity": 1,
        "quantity_unit": "台",
        "weight_kg": 8.7,
        "volume_raw": "62*25.5*50",
        "destination_country_code": "MEX",
        "destination_display_zh": "墨西哥",
        "shipping_method": "空派",
        "requested_suppliers": ["UPS"],
        "clean_inquiry_text": "墨西哥 1台 8.7kg 62*25.5*50 空派",
    }


class V4RuntimeTests(unittest.TestCase):
    def setUp(self) -> None:
        """功能：执行“setUp”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self.original_chat_json = llm_parser._chat_json
        self.http_blocker = mock.patch("urllib.request.urlopen", side_effect=AssertionError("network access is forbidden in V4 regression tests"))
        self.llm_blocker = mock.patch("llm_parser._chat_json", side_effect=AssertionError("LLM access is forbidden in V4 regression tests"))
        self.http_blocker.start()
        self.llm_blocker.start()
        self.audit_directory = tempfile.TemporaryDirectory()
        self.audit_env = mock.patch.dict(os.environ, {
            "LOGISTICS_AUDIT_LOG_DIR": self.audit_directory.name,
            "LOGISTICS_SHADOW_SQLITE_PATH": str(Path(self.audit_directory.name) / "runtime_shadow.sqlite3"),
        })
        self.audit_env.start()

    def tearDown(self) -> None:
        """功能：执行“tearDown”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
        self.llm_blocker.stop()
        self.http_blocker.stop()
        self.audit_env.stop()
        self.audit_directory.cleanup()

    def test_supplier_request_restores_shipping_method_missing_from_clean_text(self) -> None:
        """结构化运输方式不能因供应商可见正文漏行而丢失。"""
        body = supplier_topic_body("T-SHIPPING", "马来西亚\n正式报关 10.5kg 62.5*26.1*50.7cm", shipping_method="空派")
        self.assertIn("运输方式：空派", body)
        self.assertIn("不带电，不带磁", body)

    def test_cli_declares_the_supported_commands(self) -> None:
        """功能：验证“cli declares the supported commands”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        choices = handle_inquiry_v4.build_parser()._subparsers._group_actions[0].choices
        expected = {
            "resolve-topic-route", "build-inquiry-context",
            "create-inquiry-topic", "process-inbound-topic", "record-supplier-topic-reply", "record-internal-topic-reply", "record-bound-topic-reply",
            "archive-orders", "trace-inquiry", "refresh-status", "check-config", "check-bitable",
            "ensure-bitable-fields", "check-feishu-token", "command-help", "bind-private-chat",
            "refresh-admin-cache", "restart-openclaw", "runtime-status",
            "preview-sku-catalog-sync", "confirm-sku-catalog-sync",
            "preview-add-group", "confirm-add-group", "process-deadlines", "process-recovery", "migrate-optional-transit-time",
            "archive-human-required",
            "process-wecom-check",
            "migrate-runtime-data", "sync-bitable-index", "runtime-health",
            "refresh-exchange-rates",
        }
        self.assertEqual(set(choices), expected)
        self.assertEqual(set(handle_inquiry_v4.CLI_CONTRACTS), expected)
        self.assertTrue(all(isinstance(effect, str) and effect for effect in handle_inquiry_v4.CLI_CONTRACTS.values()))

    def test_wecom_poll_command_is_inert_while_feature_is_disabled(self) -> None:
        """功能：验证“wecom poll command is inert while feature is disabled”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        output = io.StringIO()
        with mock.patch("handle_inquiry_v4.load_runtime_config", return_value={"features": {"wecom_inquiry_form": False}}), \
                mock.patch("handle_inquiry_v4.create_table_clients", side_effect=AssertionError("disabled command must not initialize clients")), \
                redirect_stdout(output):
            handle_inquiry_v4.command_process_wecom_check(argparse.Namespace())
        self.assertEqual(json.loads(output.getvalue())["reason"], "wecom_feature_disabled")

    def test_correction_runtime_surface_is_removed(self) -> None:
        """功能：验证“correction runtime surface is removed”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        commands = handle_inquiry_v4.build_parser()._subparsers._group_actions[0].choices
        self.assertTrue({"preview-correction", "propose-correction", "confirm-correction"}.isdisjoint(commands))

    def test_lark_ingress_patch_waits_for_business_runtime_completion_and_reports_failures(self) -> None:
        """功能：验证“lark ingress patch waits for business runtime completion and reports failures”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        patch_path = WORKSPACE / "skills" / "logistics-maintenance-v4" / "scripts" / "patch_lark_restart_router.py"
        source = patch_path.read_text(encoding="utf-8")
        self.assertIn("const v4RuntimeRun = (workspaceDir, args, label)", source)
        self.assertIn("timeout: 120000", source)
        self.assertIn("v4 runtime failed", source)
        self.assertIn("v4 runtime completed", source)
        self.assertIn(r"v4RawText.split(/\r?\n/)", source)
        self.assertNotIn(r"v4RawText.split(/\\r?\\n/)", source)
        self.assertNotIn("v4RuntimeLaunch", source)
        self.assertFalse(hasattr(llm_parser, "parse_fix_instruction"))
        self.assertNotIn("propose_correction", runtime_actions.ALLOWED_ACTIONS)
        self.assertNotIn("confirm_correction", runtime_actions.ALLOWED_ACTIONS)

    def test_config_declares_bitable_business_facts_and_sqlite_runtime_ledger(self) -> None:
        """功能：验证“config declares bitable business facts and sqlite runtime ledger”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        checked = check_config({
            "version": "v1.1",
            "bitable": {"main_table": {"table_id": "main"}, "supplier_table": {"table_id": "supplier"}},
            "persistence": {
                "business_facts": {"authority": "feishu_bitable", "tables": ["main_table", "supplier_table", "final_summary_table"]},
                "runtime_ledger": {"authority": "sqlite", "path_env": "LOGISTICS_SHADOW_SQLITE_PATH"},
            },
        })["config"]
        self.assertEqual(checked["business_facts"]["authority"], "feishu_bitable")
        self.assertEqual(checked["runtime_ledger"]["authority"], "sqlite")
        self.assertNotIn("ledger", checked["tables"])

    def test_runtime_health_reports_authority_and_projection_index(self) -> None:
        """功能：验证“runtime health reports authority and projection index”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        SQLiteRuntimeLedger().list_records()
        config = {
            "version": "v1.1",
            "persistence": {
                "business_facts": {"authority": "feishu_bitable", "tables": ["main_table", "supplier_table"]},
                "runtime_ledger": {"authority": "sqlite", "path_env": "LOGISTICS_SHADOW_SQLITE_PATH"},
            },
            "group_config_status": {"source": "static-test-config"},
        }
        output = io.StringIO()
        with mock.patch("handle_inquiry_v4.load_runtime_config_for_health", return_value=config), redirect_stdout(output):
            handle_inquiry_v4.command_runtime_health(argparse.Namespace())
        health = json.loads(output.getvalue())
        self.assertEqual(health["config_version"], "v1.1")
        self.assertEqual(health["runtime_ledger"]["integrity"], "ok")
        self.assertEqual(health["business_facts"]["authority"], "feishu_bitable")
        self.assertEqual(health["dynamic_config"]["source"], "static-test-config")
        self.assertIn("business_projection_index", health)

    def test_llm_parser_requests_zero_temperature(self) -> None:
        """功能：验证“llm parser requests zero temperature”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        response = mock.MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = b'{"choices":[{"message":{"content":"{}"}}]}'
        with mock.patch.object(llm_parser, "_llm_configs", return_value=[("key", "https://example.invalid/chat", "test-model", "qwen")]), \
                mock.patch("llm_parser.request.urlopen", return_value=response) as urlopen, \
                mock.patch.object(llm_parser, "_record_token_usage"):
            self.assertEqual(self.original_chat_json("system", {"message": "test"}), {})
        request_body = json.loads(urlopen.call_args.args[0].data.decode("utf-8"))
        self.assertEqual(request_body["temperature"], 0)
        self.assertFalse(request_body["enable_thinking"])

    def test_llm_parser_uses_deepseek_pro_once_after_qwen_timeout(self) -> None:
        """功能：验证“llm parser uses deepseek pro once after qwen timeout”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        response = mock.MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = b'{"choices":[{"message":{"content":"{}"}}]}'
        with mock.patch.object(llm_parser, "_llm_configs", return_value=[
            ("qwen-key", "https://qwen.example.invalid/chat", "qwen-test", "qwen"),
            ("deepseek-key", "https://deepseek.example.invalid/chat", "deepseek-flash", "deepseek"),
        ]), mock.patch(
            "llm_parser.request.urlopen", side_effect=[TimeoutError("slow upstream"), response]
        ) as urlopen, mock.patch.object(llm_parser, "_record_token_usage"):
            self.assertEqual(self.original_chat_json(
                "system", {"message": "test"}, timeout_seconds=60, max_attempts=2,
                providers={"qwen", "deepseek"},
                provider_model_overrides={"deepseek": "deepseek-v4-pro"},
            ), {})
        self.assertEqual(urlopen.call_count, 2)
        self.assertEqual([call.kwargs["timeout"] for call in urlopen.call_args_list], [60, 60])
        fallback_body = json.loads(urlopen.call_args_list[1].args[0].data.decode("utf-8"))
        self.assertEqual(fallback_body["model"], "deepseek-v4-pro")

    def test_all_cli_contracts_accept_required_arguments_and_emit_json(self) -> None:
        """功能：验证“all cli contracts accept required arguments and emit json”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        parser = handle_inquiry_v4.build_parser()
        choices = parser._subparsers._group_actions[0].choices

        def fake_command(args: object) -> None:
            """功能：执行“fake command”对应的既有处理步骤，不改变调用约定。

关键参数：args；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            print(json.dumps({"ok": True, "command": getattr(args, "command")}, ensure_ascii=False))

        for command, subparser in choices.items():
            subparser.set_defaults(func=fake_command)
            argv = [command]
            for action in subparser._actions:
                # 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
                if not action.required or not action.option_strings:
                    continue
                option = action.option_strings[0]
                # 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
                if action.nargs == 0:
                    argv.append(option)
                else:
                    value = action.choices[0] if action.choices else ("1" if action.type is int else "fake")
                    argv.extend([option, str(value)])
            args = parser.parse_args(argv)
            output = io.StringIO()
            with redirect_stdout(output):
                args.func(args)
            self.assertEqual(json.loads(output.getvalue())["command"], command)

    def test_all_cli_handlers_use_injected_fakes_and_emit_json(self) -> None:
        """功能：验证“all cli handlers use injected fakes and emit json”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        parser = handle_inquiry_v4.build_parser()
        choices = parser._subparsers._group_actions[0].choices

        class CliFeishu:
            def ensure_token(self) -> str:
                """功能：执行“ensure token”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
                return "fake-token"
            def reply_text(self, *_: object) -> dict[str, str]:
                """功能：执行“reply text”对应的既有处理步骤，不改变调用约定。

关键参数：self、*_；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
                return {"message_id": "fake"}

        fake_clients = {"main_table": FakeTable(feishu=FakeFeishu()), "supplier_table": FakeTable(), "runtime_ledger": FakeTable()}
        fake_result = lambda *args, **kwargs: {"ok": True, "fake": True}
        patches = {
            "load_runtime_config": lambda: {}, "create_table_clients": lambda _config: fake_clients,
            "runtime_ledger_from_config": lambda _config: fake_clients["runtime_ledger"], "trace_report": fake_result,
            "build_context_view": fake_result,
            "create_inquiry": fake_result, "record_supplier_reply": fake_result, "record_internal_reply": fake_result,
            "trace_report_markdown": lambda _value: json.dumps({"ok": True, "fake": True}), "archive_orders": fake_result,
            "refresh_status": fake_result, "check_config": fake_result, "check_bitable": fake_result,
            "ensure_bitable_fields": fake_result,
            "command_help": fake_result, "bind_private_chat": fake_result,
            "refresh_admin_cache": lambda _config: {"admin_count": 1}, "archive_and_reset_sessions": fake_result,
            "cached_authorized": lambda _sender: True, "restart_gateway": fake_result, "process_deadlines": fake_result,
            "process_recovery": fake_result, "migrate_optional_transit_time": fake_result, "preview_add_group": fake_result,
            "archive_human_required_outbox_tasks": lambda **_kwargs: {"ok": True, "archived": [], "rejected": []},
            "confirm_add_group": fake_result,
            "preview_sku_catalog_sync": fake_result, "confirm_sku_catalog_sync": fake_result,
            "migrate_legacy_runtime_data": fake_result, "runtime_database_summary": fake_result,
            "build_runtime_status": fake_result, "format_runtime_status": lambda _status: "系统状态",
            "refresh_tavily_snapshot": fake_result,
            "FeishuClient": CliFeishu,
        }
        with mock.patch.multiple(handle_inquiry_v4, **patches):
            for command, subparser in choices.items():
                argv = [command]
                for action in subparser._actions:
                    # 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
                    if not action.required or not action.option_strings:
                        continue
                    option = action.option_strings[0]
                    # 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
                    if action.nargs == 0:
                        argv.append(option)
                    else:
                        value = action.choices[0] if action.choices else ("1" if action.type is int else "fake")
                        argv.extend([option, str(value)])
                args = parser.parse_args(argv)
                args.format = "json" if command == "trace-inquiry" else getattr(args, "format", None)
                # 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
                if command == "refresh-admin-cache": args.raw_text = "!更新管理员"
                # 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
                if command == "restart-openclaw": args.raw_text = "!重启"
                # 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
                if command == "runtime-status": args.raw_text = "!状态"
                if command == "archive-human-required": args.confirm = "ARCHIVE_HUMAN_REQUIRED"
                output = io.StringIO()
                with redirect_stdout(output): args.func(args)
                parsed = json.loads(output.getvalue())
                self.assertTrue(parsed.get("ok") or "route" in parsed or "database" in parsed, command)

    def test_runtime_status_shows_latest_processing_time(self) -> None:
        """功能：验证“runtime status shows latest processing time”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        text = format_runtime_status({
            "ok": True, "active_inquiries": 3, "waiting_internal": 1,
            "latest": {"inquiry_id": "T-REDACTED", "operation": "runtime_notification", "timestamp": "2026-07-20T16:20:43.392388+08:00", "context": {"purpose": "internal_inquiry_cancelled"}},
            "database": {"integrity": "ok"}, "outbox": {"PENDING": 2, "FAILED": 1, "UNCERTAIN": 1, "HUMAN_REQUIRED": 1},
        })
        self.assertIn("最近处理：T-REDACTED（通知内部询价已取消，2026-07-20 16:20:43）", text)
        self.assertIn("当前处理中：3 单", text)
        self.assertIn("消息投递：待处理 2，失败 1，结果未知 1，需人工 1", text)

    def test_sqlite_bitable_index_reuses_fresh_snapshot_and_writes_through(self) -> None:
        """功能：验证“sqlite bitable index reuses fresh snapshot and writes through”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        class Remote:
            def __init__(self) -> None:
                """功能：执行“  init  ”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
                self.feishu = FakeFeishu(); self.table = object(); self.records = [{"record_id": "r1", "fields": {"id": "T-001", "询价ID": "T-001", "状态": "未完成"}}, {"record_id": "r2", "fields": {"id": "T-002", "询价ID": "T-002", "状态": "未完成"}}]; self.reads = 0
            def list_records(self, **_: object) -> list[dict]:
                """功能：执行“list records”对应的既有处理步骤，不改变调用约定。

关键参数：self、**_；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
                self.reads += 1; return list(self.records)
            def update_record(self, record_id: str, fields: dict) -> dict:
                """功能：执行“update record”对应的既有处理步骤，不改变调用约定。

关键参数：self、record_id、fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
                self.records[0]["fields"].update(fields); return {"record_id": record_id, "fields": fields}
            def create_record(self, fields: dict) -> dict:
                """功能：执行“create record”对应的既有处理步骤，不改变调用约定。

关键参数：self、fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
                return {"record_id": "new", "fields": fields}
            def delete_record(self, _: str) -> dict:
                """功能：执行“delete record”对应的既有处理步骤，不改变调用约定。

关键参数：self、_；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
                return {}
            def list_fields(self) -> list[dict]:
                """功能：执行“list fields”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
                return []
            def ensure_fields(self) -> None:
                """功能：执行“ensure fields”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
                return None
        remote = Remote(); cached = CachedBitableClient(remote, "main-test")
        self.assertEqual(cached.find_one_by_field("id", "T-001")["record_id"], "r1")
        self.assertEqual(remote.reads, 1)
        self.assertEqual(cached.list_records()[0]["fields"]["状态"], "未完成")
        self.assertEqual(remote.reads, 1)
        self.assertEqual([row["record_id"] for row in cached.find_records_by_field("询价ID", "T-002")], ["r2"])
        self.assertEqual(remote.reads, 1)
        cached.update_record("r1", {"状态": "已完成", "询价ID": "T-003"})
        self.assertEqual(cached.find_one_by_field("id", "T-001")["fields"]["状态"], "已完成")
        self.assertEqual(cached.find_records_by_field("询价ID", "T-001"), [])
        self.assertEqual([row["record_id"] for row in cached.find_records_by_field("询价ID", "T-003")], ["r1"])

    def test_sku_followup_continues_a_sku_validation_failed_draft(self) -> None:
        """功能：验证“sku followup continues a sku validation failed draft”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        original = "泰国 有四台机器 不报关 有空派包税渠道吗\n1126\n转发DHL"
        ledger = FakeTable([{"record_id": "failed-sku", "fields": {"处理阶段": "SKU目录校验", "脚本执行状态": "failed", "群ID": "internal", "internal_topic_id": "topic", "消息ID": "first", "原始消息内容": original}}])
        combined = _continued_inquiry_text(ledger, chat_id="internal", topic_id="topic", message_id="second", raw_text="1126")
        self.assertEqual(combined, original + "\n1126")

    def test_test_profile_does_not_construct_external_clients(self) -> None:
        """功能：验证“test profile does not construct external clients”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        config = {"groups": {"internal": "internal", "suppliers": {"UPS": "ups"}}, "testing": {"disable_dynamic_group_config": True}}
        with mock.patch.object(runtime_config, "FeishuClient") as feishu, mock.patch.object(runtime_config, "BitableClient") as bitable:
            loaded = runtime_config._load_dynamic_groups(config)
        self.assertEqual(loaded["groups"], config["groups"])
        self.assertEqual(loaded["group_config_status"]["source"], "static-test-config")
        feishu.assert_not_called()
        bitable.assert_not_called()

    def test_runtime_loads_wecom_template_token_from_local_runtime_env_file(self) -> None:
        """功能：验证“runtime loads wecom template token from local runtime env file”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = root / "runtime.json"
            env_path = root / "wecom-form.env"
            config_path.write_text(json.dumps({"testing": {"disable_dynamic_group_config": True}, "wecom_form": {"template_form_name": "收集表"}}), encoding="utf-8")
            env_path.write_text("export WECOM_FORM_TEMPLATE_APP_TOKEN='fake-template-token'\n", encoding="utf-8")
            with mock.patch.dict(os.environ, {runtime_config.CONFIG_ENV: str(config_path), runtime_config.WECOM_FORM_ENV_PATH: str(env_path)}, clear=False), \
                    mock.patch.dict(os.environ, {"WECOM_FORM_TEMPLATE_APP_TOKEN": ""}, clear=False):
                loaded = runtime_config.load_runtime_config()
        self.assertEqual(loaded["wecom_form"]["template_app_token"], "fake-template-token")

    def test_config_resolves_env_placeholders_from_environment(self) -> None:
        """功能：验证“config resolves env placeholders from environment”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / "runtime.json"
            config_path.write_text(json.dumps({
                "testing": {"disable_dynamic_group_config": True},
                "bitable": {
                    "app_token": "从 RUNTIME_BITABLE_APP_TOKEN 读取",
                    "main_table": {"table_id": "从 RUNTIME_MAIN_TABLE_ID 读取", "table_name": "主表"},
                },
            }), encoding="utf-8")
            with mock.patch.dict(os.environ, {
                runtime_config.CONFIG_ENV: str(config_path),
                "RUNTIME_BITABLE_APP_TOKEN": "app-token-value",
                "RUNTIME_MAIN_TABLE_ID": "table-id-value",
            }, clear=False):
                loaded = runtime_config.load_runtime_config()
        self.assertEqual(loaded["bitable"]["app_token"], "app-token-value")
        self.assertEqual(loaded["bitable"]["main_table"]["table_id"], "table-id-value")

    def test_config_readiness_report_lists_missing_placeholders_and_python_version(self) -> None:
        """功能：验证“config readiness report lists missing placeholders and python version”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / "runtime.json"
            config_path.write_text(json.dumps({
                "bitable": {"app_token": "从 RUNTIME_MISSING_TOKEN 读取"},
            }), encoding="utf-8")
            with mock.patch.dict(os.environ, {runtime_config.CONFIG_ENV: str(config_path)}, clear=False), \
                    mock.patch.object(runtime_config, "_env_file_values", return_value={}), \
                    mock.patch("logistics_v2.shadow_sqlite.shadow_sqlite_path", return_value=str(Path(directory) / "shadow.sqlite3")):
                report = runtime_config.config_readiness_report()
        self.assertFalse(report["ok"])
        self.assertIn("RUNTIME_MISSING_TOKEN", report["placeholders"]["missing"])
        self.assertTrue(report["python"]["meets_minimum"])
        self.assertEqual(report["sqlite"]["writable"], False)

    def test_dynamic_group_config_keeps_all_enabled_internal_groups(self) -> None:
        """功能：验证“dynamic group config keeps all enabled internal groups”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        records = [
            {"record_id": "internal-a", "fields": {"群ID": "oc_internal_a", "群类型": "内部群", "是否启用": "是"}},
            {"record_id": "supplier", "fields": {"群ID": "oc_supplier", "群类型": "供应商群", "供应商名称": "UPS", "供应商别名": "联合包裹", "IM": "飞书", "是否启用": "是"}},
            {"record_id": "wecom-supplier", "fields": {"群ID": "", "群类型": "供应商群", "供应商名称": "DHL", "IM": "企业微信", "是否启用": "是"}},
            {"record_id": "internal-b", "fields": {"群ID": "oc_internal_b", "群类型": "内部群", "是否启用": "是"}},
        ]
        table = mock.Mock()
        table.ensure_fields.return_value = None
        table.list_records.return_value = records
        feishu = mock.Mock()
        feishu.get_chat.return_value = {"chat_mode": "topic"}
        config = {"bitable": {"app_token": "app", "group_config_table": {"table_id": "table"}}}
        with mock.patch.object(runtime_config, "FeishuClient", return_value=feishu), mock.patch.object(runtime_config, "BitableClient", return_value=table):
            loaded = runtime_config._load_dynamic_groups(config)
        self.assertEqual(loaded["groups"]["internals"], ["oc_internal_a", "oc_internal_b"])
        self.assertEqual(loaded["groups"]["internal"], "oc_internal_a")
        self.assertEqual(loaded["group_config_status"]["internal_group_count"], 2)
        self.assertEqual(loaded["groups"]["suppliers"], {"UPS": "oc_supplier"})
        self.assertEqual(loaded["supplier_directory"], {
            "UPS": {"im": "飞书", "aliases": ["联合包裹"], "has_feishu_chat": True},
            "DHL": {"im": "企业微信", "aliases": [], "has_feishu_chat": False},
        })

    def test_dynamic_group_config_passes_the_im_single_select_schema_to_its_client(self) -> None:
        """功能：验证“dynamic group config passes the im single select schema to its client”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        table = mock.Mock()
        table.list_records.return_value = []
        feishu = mock.Mock()
        schema = {"field_name": "IM", "type": 3, "property": {"options": [{"name": "飞书"}, {"name": "企业微信"}]}}
        config = {"bitable": {"app_token": "app", "group_config_table": {"table_id": "table", "required_fields": [schema]}}}
        with mock.patch.object(runtime_config, "FeishuClient", return_value=feishu), mock.patch.object(runtime_config, "BitableClient", return_value=table) as client_type:
            runtime_config._load_dynamic_groups(config)
        client_type.assert_called_once()
        self.assertEqual(client_type.call_args.args[1].required_fields, [schema])

    def test_bitable_required_field_schema_creates_the_configured_single_select(self) -> None:
        """功能：验证“bitable required field schema creates the configured single select”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        client = BitableClient(mock.Mock(), BitableTable("app", "table", required_fields=[{
            "field_name": "IM", "type": 3,
            "property": {"options": [{"name": "飞书"}, {"name": "企业微信"}]},
        }]))
        with mock.patch.object(client, "_request", side_effect=[{"items": [{"field_name": "群名称"}]}, {}]) as request:
            client.ensure_fields()
        request.assert_called_with(
            "POST", "/bitable/v1/apps/app/tables/table/fields",
            {"field_name": "IM", "type": 3, "property": {"options": [{"name": "飞书"}, {"name": "企业微信"}]}},
        )

    def test_bitable_client_treats_null_record_items_as_an_empty_table(self) -> None:
        """功能：验证“bitable client treats null record items as an empty table”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        client = BitableClient(mock.Mock(), BitableTable("app", "table"))
        with mock.patch.object(client, "_request", return_value={"items": None, "has_more": False}):
            self.assertEqual(client.list_records(), [])

    def test_bitable_client_preserves_numbers_for_number_columns(self) -> None:
        """功能：验证“bitable client preserves numbers for number columns”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        client = BitableClient(mock.Mock(), BitableTable("app", "table"))
        self.assertEqual(client._serialize_fields({"最终价格": 26311.41, "状态": "已完成"}), {"最终价格": 26311.41, "状态": "已完成"})

    def test_channel_directives_are_removed_before_llm_parsing(self) -> None:
        """功能：验证“channel directives are removed before llm parsing”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        directives = extract_channel_directives(
            "墨西哥 1 台，空派\n企业微信：DHL，UPS\n飞书: 顺丰, 云途\n不带电"
        )
        self.assertTrue(directives.has_directives)
        self.assertEqual(directives.clean_text, "墨西哥 1 台，空派\n不带电")
        self.assertEqual(directives.suppliers_for("企业微信"), ("DHL", "UPS"))
        self.assertEqual(directives.suppliers_for("飞书"), ("顺丰", "云途"))

    def test_channel_directives_reject_empty_or_duplicate_supplier_assignments(self) -> None:
        """功能：验证“channel directives reject empty or duplicate supplier assignments”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        with self.assertRaisesRegex(ChannelDirectiveError, "没有供应商"):
            extract_channel_directives("企业微信：")
        with self.assertRaisesRegex(ChannelDirectiveError, "重复指定渠道"):
            extract_channel_directives("企业微信:DHL\n飞书:dhl")

    def test_supplier_configuration_is_the_channel_authority_for_old_directive_lines_and_parser_names(self) -> None:
        """功能：验证“supplier configuration is the channel authority for old directive lines and parser names”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        directives = extract_channel_directives("企业微信：DHL快递\n飞书：UPS")
        directory = {
            "DHL": {"im": "企业微信", "aliases": ["DHL快递"], "has_feishu_chat": False},
            "UPS": {"im": "飞书", "aliases": [], "has_feishu_chat": True},
        }
        self.assertEqual(resolve_channel_assignments(directives, directory), (("DHL", "企业微信"), ("UPS", "飞书")))
        self.assertEqual(resolve_channel_assignments(extract_channel_directives("企业微信：UPS"), directory), (("UPS", "飞书"),))
        self.assertEqual(resolve_configured_supplier_assignments(["DHL快递", "UPS"], directory), (("DHL", "企业微信"), ("UPS", "飞书")))

    def test_wecom_form_plan_is_isolated_and_copy_crash_becomes_uncertain(self) -> None:
        """功能：验证“wecom form plan is isolated and copy crash becomes uncertain”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        created = prepare_form_plan(
            inquiry_id="T-WECOM-001", source_key="create:internal:topic", internal_chat_id="internal",
            internal_topic_id="topic", source_message_id="root", inquiry_body="墨西哥空派询价", suppliers=["DHL", "UPS", "DHL"],
        )
        self.assertEqual([item["supplier"] for item in created["tasks"]], ["DHL", "UPS"])
        self.assertEqual([item["status"] for item in created["tasks"]], ["PENDING_CREATE", "PENDING_CREATE"])
        claimed = claim_template_copy("T-WECOM-001", "DHL")
        self.assertEqual(claimed["status"], "COPYING")
        self.assertEqual(claimed["attempts"], 1)
        recovered = form_plan("T-WECOM-001")
        dhl = next(item for item in recovered["tasks"] if item["supplier"] == "DHL")
        self.assertEqual(dhl["status"], "UNCERTAIN")
        self.assertIsNone(claim_template_copy("T-WECOM-001", "DHL"))

    def test_wecom_form_plan_records_ready_resource_and_bounded_copy_failures(self) -> None:
        """功能：验证“wecom form plan records ready resource and bounded copy failures”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        prepare_form_plan(
            inquiry_id="T-WECOM-002", source_key="create:internal:topic-2", internal_chat_id="internal",
            internal_topic_id="topic-2", source_message_id="root-2", inquiry_body="墨西哥空派询价", suppliers=["DHL"],
        )
        self.assertEqual(claim_template_copy("T-WECOM-002", "DHL")["status"], "COPYING")
        mark_form_ready(
            "T-WECOM-002", "DHL", copied_app_token="copied-app", table_id="table", form_id="form",
            public_url="https://example.invalid/form", started_at="2026-07-21T09:00:00+08:00", deadline_at="2026-07-22T09:00:00+08:00",
        )
        task = form_plan("T-WECOM-002")["tasks"][0]
        self.assertEqual(task["status"], "READY")
        self.assertEqual(task["public_url"], "https://example.invalid/form")

        prepare_form_plan(
            inquiry_id="T-WECOM-003", source_key="create:internal:topic-3", internal_chat_id="internal",
            internal_topic_id="topic-3", source_message_id="root-3", inquiry_body="墨西哥空派询价", suppliers=["UPS"],
        )
        for attempt in range(1, 5):
            self.assertIsNotNone(claim_template_copy("T-WECOM-003", "UPS"))
            failed = mark_template_copy_failed("T-WECOM-003", "UPS", f"failure-{attempt}")
        self.assertEqual(failed["status"], "HUMAN_REQUIRED")
        self.assertEqual(failed["attempts"], 4)

    def test_wecom_gateway_copies_template_publishes_form_and_pages_records(self) -> None:
        """功能：验证“wecom gateway copies template publishes form and pages records”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        class FormFeishu:
            def __init__(self) -> None:
                """功能：执行“  init  ”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
                self.calls: list[tuple[str, str, dict | None]] = []
            def ensure_token(self) -> str:
                """功能：执行“ensure token”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
                return "token"
            def _request(self, method: str, path: str, body: dict | None = None) -> dict:
                """功能：执行“ request”对应的既有处理步骤，不改变调用约定。

关键参数：self、method、path、body；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
                self.calls.append((method, path, body))
                # 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
                if method == "POST" and path.endswith("/copy"):
                    return {"data": {"app": {"app_token": "copied-app"}}}
                # 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
                if path == "/bitable/v1/apps/copied-app/tables?page_size=100":
                    return {"data": {"items": [{"table_id": "table"}]}}
                # 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
                if path == "/bitable/v1/apps/copied-app/tables/table/views?page_size=100":
                    return {"data": {"items": [{"view_type": "form", "view_id": "form"}]}}
                # 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
                if path == "/bitable/v1/apps/copied-app/tables/table/forms/form" and method == "GET":
                    return {"data": {"form": {"name": "收集表"}}}
                # 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
                if path == "/bitable/v1/apps/copied-app/tables/table/forms/form" and method == "PATCH":
                    return {"data": {"form": {"shared_url": "https://example.invalid/public"}}}
                if path == "/drive/v1/permissions/copied-app/public?type=bitable" and method == "PATCH":
                    return {"data": {"permission": "ok"}}
                # 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
                if path.endswith("/records?page_size=500"):
                    return {"data": {"items": [{"record_id": "r1"}], "has_more": True, "page_token": "next"}}
                # 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
                if path.endswith("/records?page_size=500&page_token=next"):
                    return {"data": {"items": [{"record_id": "r2"}], "has_more": False}}
                raise AssertionError((method, path, body))
        feishu = FormFeishu(); gateway = WecomFormGateway(feishu)
        resource = gateway.copy_and_publish(template_app_token="template", template_form_name="收集表", copied_app_name="询价 T-001 DHL", inquiry_description="本次询价", submit_limit_once=False)
        self.assertEqual(resource, {"copied_app_token": "copied-app", "table_id": "table", "form_id": "form", "public_url": "https://example.invalid/public", "public_read": {"permission": "ok"}})
        self.assertIn(("POST", "/bitable/v1/apps/template/copy", {"name": "询价 T-001 DHL", "without_content": True}), feishu.calls)
        self.assertIn(("PATCH", "/drive/v1/permissions/copied-app/public?type=bitable", {"external_access": True, "link_share_entity": "anyone_readable"}), feishu.calls)
        self.assertEqual([item["record_id"] for item in gateway.list_form_records(copied_app_token="copied-app", table_id="table")], ["r1", "r2"])
        gateway.close_public_form(copied_app_token="copied-app", table_id="table", form_id="form")
        self.assertIn(("PATCH", "/bitable/v1/apps/copied-app/tables/table/forms/form", {"shared": False}), feishu.calls)
        self.assertIn(("PATCH", "/drive/v1/permissions/copied-app/public?type=bitable", {"link_share_entity": "closed", "external_access": False}), feishu.calls)

    def test_wecom_gateway_waits_for_async_copy_before_locating_form(self) -> None:
        """功能：验证“wecom gateway waits for async copy before locating form”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        gateway = WecomFormGateway(mock.Mock())
        copying = FeishuApiError("Bitable is copying", is_transient=False, response_detail='{"code":1254036}')
        with mock.patch.object(gateway, "_request", side_effect=[
            copying,
            {"items": [{"table_id": "table"}]},
            {"items": [{"view_type": "form", "view_id": "form"}]},
            {"form": {"name": "收集表"}},
        ]), mock.patch("logistics_v2.wecom_form_gateway.time.sleep") as sleep:
            self.assertEqual(gateway._locate_form("copied-app", "收集表"), ("table", "form"))
        sleep.assert_called_once_with(1)

    def test_wecom_gateway_treats_null_record_items_as_an_empty_form(self) -> None:
        """功能：验证“wecom gateway treats null record items as an empty form”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        gateway = WecomFormGateway(mock.Mock())
        with mock.patch.object(gateway, "_request", return_value={"items": None, "has_more": False}):
            self.assertEqual(gateway.list_form_records(copied_app_token="app", table_id="table"), [])

    def test_wecom_gateway_subscribes_each_copied_bitable_and_confirms_status(self) -> None:
        """功能：验证“wecom gateway subscribes each copied bitable and confirms status”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        gateway = WecomFormGateway(mock.Mock())
        with mock.patch.object(gateway, "_request", side_effect=[{"is_subscribe": False}, {}, {"is_subscribe": True}]) as request:
            result = gateway.ensure_form_event_subscription(copied_app_token="copied-app")
        self.assertEqual(result, {"subscribed": True, "created": True})
        self.assertEqual(request.call_args_list[0].args, ("GET", "/drive/v1/files/copied-app/get_subscribe?file_type=bitable"))
        self.assertEqual(request.call_args_list[1].args, ("POST", "/drive/v1/files/copied-app/subscribe?file_type=bitable"))

    def test_wecom_recovery_reconciles_records_without_rechecking_event_subscription(self) -> None:
        """功能：验证“wecom recovery reconciles records without rechecking event subscription”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        prepare_form_plan(inquiry_id="T-WECOM-SUBSCRIBE", source_key="create:i:subscribe", internal_chat_id="i", internal_topic_id="t", source_message_id="m", inquiry_body="正文", suppliers=["DHL"])
        claim_template_copy("T-WECOM-SUBSCRIBE", "DHL")
        mark_form_ready("T-WECOM-SUBSCRIBE", "DHL", copied_app_token="app", table_id="table", form_id="form", public_url="https://example.invalid/form", started_at="2026-07-21T09:00:00+08:00", deadline_at="2026-07-22T09:00:00+08:00")
        gateway = mock.Mock()
        gateway.ensure_form_event_subscription.side_effect = RuntimeError("temporary subscription failure")
        gateway.list_form_records.return_value = []
        result = process_wecom_forms(
            clients={"main_table": FakeTable(), "supplier_table": FakeTable(), "runtime_ledger": FakeTable()}, config={}, gateway=gateway, parse_quote=mock.Mock(),
        )
        self.assertEqual(result["subscriptions"], [])
        self.assertEqual(result["processed_count"], 0)
        gateway.list_form_records.assert_called_once_with(copied_app_token="app", table_id="table")
        gateway.ensure_form_event_subscription.assert_not_called()

    def test_wecom_form_provisioning_is_durable_and_does_not_retry_uncertain_copy(self) -> None:
        """功能：验证“wecom form provisioning is durable and does not retry uncertain copy”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        prepare_form_plan(inquiry_id="T-WECOM-004", source_key="create:i:t4", internal_chat_id="i", internal_topic_id="t4", source_message_id="m4", inquiry_body="本次询价正文", suppliers=["DHL"])
        gateway = mock.Mock()
        gateway.copy_and_publish.return_value = {"copied_app_token": "app", "table_id": "table", "form_id": "form", "public_url": "https://example.invalid/dhl", "public_read": {"permission": "ok"}}
        config = {"wecom_form": {"template_app_token": "template", "template_form_name": "收集表"}, "defaults": {"quote_window_hours": 24}}
        result = provision_forms(inquiry_id="T-WECOM-004", config=config, gateway=gateway, now=datetime(2026, 7, 21, 9, tzinfo=ZoneInfo("Asia/Shanghai")))
        self.assertTrue(result["ok"])
        self.assertEqual(result["tasks"][0]["status"], "READY")
        self.assertEqual(result["tasks"][0]["deadline_at"], "2026-07-22T09:00:00+08:00")
        self.assertEqual(result["tasks"][0]["public_read"], {"permission": "ok"})
        self.assertTrue(provision_forms(inquiry_id="T-WECOM-004", config=config, gateway=gateway)["ok"])
        self.assertEqual(gateway.copy_and_publish.call_count, 1)

    def test_wecom_bitable_event_queues_and_processes_one_form_record_once(self) -> None:
        """功能：验证“wecom bitable event queues and processes one form record once”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        prepare_form_plan(inquiry_id="T-WECOM-EVENT", source_key="create:i:event", internal_chat_id="internal", internal_topic_id="topic", source_message_id="root", inquiry_body="正文", suppliers=["DHL"])
        claim_template_copy("T-WECOM-EVENT", "DHL")
        mark_form_ready("T-WECOM-EVENT", "DHL", copied_app_token="app", table_id="table", form_id="form", public_url="https://example.invalid/form", started_at="2026-07-21T09:00:00+08:00", deadline_at="2026-07-22T09:00:00+08:00")
        payload = {"header": {"event_id": "evt-1", "event_type": "drive.file.bitable_record_changed_v1"}, "event": {"action": "record_added", "app_token": "app", "table_id": "table", "record_id": "rec-1"}}
        accepted = accept_form_record_event(payload)
        self.assertTrue(accepted["queued"])
        self.assertTrue(accept_form_record_event(payload)["duplicate"])
        feishu = FakeFeishu()
        main = FakeTable([{"record_id": "main", "fields": {"id": "T-WECOM-EVENT", "数量": "1", "订单阶段": "QUOTING"}}], feishu=feishu)
        runtime_ledger = FakeTable([{"record_id": "binding", "fields": {"询价ID": "T-WECOM-EVENT", "LLM输出JSON": json.dumps({**parsed_inquiry(), "requested_suppliers": ["DHL"]}), "topic_binding_json": json.dumps({"internal_topic": {"chat_id": "internal", "root_message_id": "root"}, "supplier_topics": {}})}}])
        gateway = mock.Mock()
        gateway.get_form_record.return_value = {"record_id": "rec-1", "fields": {"提交时间": "2026-07-21T10:00:00+08:00", "状态": "可以", "报价": "100元", "时效": "5天"}}
        processed = process_pending_form_events(
            clients={"main_table": main, "supplier_table": FakeTable(), "runtime_ledger": runtime_ledger},
            config={"defaults": {"currency": "CNY"}}, gateway=gateway,
            parse_quote=lambda *_: {"total_price": 100, "transit_days": "5天", "currency": "CNY"},
        )
        self.assertEqual(len(processed), 1)
        self.assertTrue(processed[0]["ok"])
        self.assertEqual(gateway.get_form_record.call_count, 1)
        self.assertEqual(len(feishu.topic_replies), 1)

    def test_wecom_bitable_event_rejects_other_resources_and_actions(self) -> None:
        """功能：验证“wecom bitable event rejects other resources and actions”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        other = {"header": {"event_id": "evt-other", "event_type": "drive.file.bitable_record_changed_v1"}, "event": {"action": "record_added", "app_token": "other", "table_id": "table", "record_id": "rec"}}
        updated = {"header": {"event_id": "evt-updated", "event_type": "drive.file.bitable_record_changed_v1"}, "event": {"action": "record_updated", "app_token": "app", "table_id": "table", "record_id": "rec"}}
        self.assertEqual(accept_form_record_event(other)["reason"], "unmanaged_form_resource")
        self.assertEqual(accept_form_record_event(updated)["reason"], "not_record_added")

    def test_wecom_bitable_sdk_event_expands_action_list_with_file_token(self) -> None:
        """功能：验证“wecom bitable sdk event expands action list with file token”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        prepare_form_plan(inquiry_id="T-WECOM-SDK-EVENT", source_key="create:i:sdk-event", internal_chat_id="i", internal_topic_id="t", source_message_id="m", inquiry_body="正文", suppliers=["DHL"])
        claim_template_copy("T-WECOM-SDK-EVENT", "DHL")
        mark_form_ready("T-WECOM-SDK-EVENT", "DHL", copied_app_token="app", table_id="table", form_id="form", public_url="https://example.invalid/form", started_at="2026-07-21T09:00:00+08:00", deadline_at="2026-07-22T09:00:00+08:00")
        payload = {"header": {"event_id": "evt-sdk", "event_type": "drive.file.bitable_record_changed_v1"}, "event": {"file_token": "app", "table_id": "table", "action_list": [{"record_id": "rec-added", "action": "record_added"}, {"record_id": "rec-updated", "action": "record_updated"}]}}
        accepted = accept_form_record_event(payload)
        self.assertEqual(accepted["queued"], 1)
        self.assertEqual(accepted["results"][1]["reason"], "not_record_added")

    def test_wecom_form_submission_is_idempotent_and_maps_alternative_fields(self) -> None:
        """功能：验证“wecom form submission is idempotent and maps alternative fields”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        fields = {"提交时间": "2026-07-21T09:00:00+08:00", "可否提供服务": "替代方案", "新运输方式": "海派", "报价（替代方案）": "50元/kg", "时效（替代方案）": "20天", "备注": "不含税"}
        raw, no_service = form_record_to_supplier_text(fields)
        self.assertFalse(no_service); self.assertIn("新运输方式：海派", raw); self.assertIn("报价：50元/kg", raw)
        self.assertEqual(submission_time(fields), "2026-07-21T09:00:00+08:00")
        self.assertTrue(record_form_submission(inquiry_id="T-WECOM-005", supplier="DHL", record_id="rec1", submitted_at=submission_time(fields), fields=fields))
        self.assertFalse(record_form_submission(inquiry_id="T-WECOM-005", supplier="DHL", record_id="rec1", submitted_at=submission_time(fields), fields=fields))
        mark_form_submission_result(inquiry_id="T-WECOM-005", supplier="DHL", record_id="rec1", status="FAILED", result={"reason": "temporary"})
        self.assertTrue(record_form_submission(inquiry_id="T-WECOM-005", supplier="DHL", record_id="rec1", submitted_at=submission_time(fields), fields=fields))

    def test_wecom_form_ingestion_accepts_current_template_labels(self) -> None:
        """功能：验证“wecom form ingestion accepts current template labels”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        fields = {"提交时间": "2026-07-21T09:00:00+08:00", "状态": "替代方案", "替换运输方式": "海派", "替代方案报价": "50元/kg", "替代方案时效": "20天"}
        raw, no_service = form_record_to_supplier_text(fields)
        self.assertFalse(no_service)
        self.assertIn("可否提供服务：替代方案", raw)
        self.assertIn("新运输方式：海派", raw)
        self.assertIn("报价：50元/kg", raw)
        self.assertIn("时效：20天", raw)
        self.assertEqual(form_record_to_supplier_text({"状态": "无服务"}), ("无服务", True))

    def test_wecom_no_service_submission_closes_the_supplier_branch_without_parsing_quote(self) -> None:
        """功能：验证“wecom no service submission closes the supplier branch without parsing quote”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        prepare_form_plan(inquiry_id="T-WECOM-NO-SERVICE", source_key="create:i:no-service", internal_chat_id="internal", internal_topic_id="topic", source_message_id="root", inquiry_body="正文", suppliers=["DHL"])
        claim_template_copy("T-WECOM-NO-SERVICE", "DHL")
        mark_form_ready("T-WECOM-NO-SERVICE", "DHL", copied_app_token="app", table_id="table", form_id="form", public_url="https://example.invalid/form", started_at="2026-07-21T09:00:00+08:00", deadline_at="2026-07-22T09:00:00+08:00")
        feishu = FakeFeishu()
        main = FakeTable([{"record_id": "main", "fields": {"id": "T-WECOM-NO-SERVICE", "数量": "1", "订单阶段": "QUOTING"}}], feishu=feishu)
        ledger = FakeTable([{"record_id": "binding", "fields": {"询价ID": "T-WECOM-NO-SERVICE", "LLM输出JSON": json.dumps({**parsed_inquiry(), "requested_suppliers": ["DHL"]}), "topic_binding_json": json.dumps({"internal_topic": {"chat_id": "internal", "root_message_id": "root"}, "supplier_topics": {}})}}])
        gateway = mock.Mock()
        gateway.list_form_records.return_value = [{"record_id": "no-service", "fields": {"提交时间": "2026-07-21T10:00:00+08:00", "状态": "无服务"}}]
        supplier_table = DetachedSnapshotTable()
        result = process_wecom_forms(
            clients={"main_table": main, "supplier_table": supplier_table, "runtime_ledger": ledger}, config={"defaults": {"currency": "CNY"}}, gateway=gateway,
            parse_quote=mock.Mock(side_effect=AssertionError("无服务不能调用报价解析器")),
        )
        self.assertTrue(result["processed"][0]["ok"])
        self.assertEqual(supplier_table.fields_ensured, 1)
        self.assertEqual(result["processed"][0]["quote"]["报价状态"], "无服务")
        self.assertEqual(main.rows[0]["fields"]["状态"], "已收齐")
        self.assertEqual(main.rows[0]["fields"]["进度"], "已回复 1/1，已超时 0")
        notice = feishu.topic_replies[-1][1]
        self.assertIn("供应商 DHL 反馈：无服务。", notice)
        self.assertIn("无可选择的完整报价", notice)
        self.assertNotIn("待供应商确认缺失字段", notice)

    def test_wecom_form_explicit_price_facts_complete_a_missing_llm_quote(self) -> None:
        """功能：验证“wecom form explicit price facts complete a missing llm quote”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        fields = {"状态": "可以", "报价": "743/KG 200报关费 保险30/kg", "时效": "12-15天"}
        self.assertEqual(explicit_form_quote_facts(fields), {"unit_price": 743.0, "price_unit": "kg", "customs_fee": 200.0, "insurance_fee_per_kg": 30.0})
        prepare_form_plan(inquiry_id="T-WECOM-EXPLICIT", source_key="create:i:explicit", internal_chat_id="internal", internal_topic_id="topic", source_message_id="root", inquiry_body="正文", suppliers=["DHL"])
        claim_template_copy("T-WECOM-EXPLICIT", "DHL")
        mark_form_ready("T-WECOM-EXPLICIT", "DHL", copied_app_token="app", table_id="table", form_id="form", public_url="https://example.invalid/form", started_at="2026-07-21T09:00:00+08:00", deadline_at="2026-07-22T09:00:00+08:00")
        main = FakeTable([{"record_id": "main", "fields": {"id": "T-WECOM-EXPLICIT", "数量": "1", "订单阶段": "QUOTING"}}], feishu=FakeFeishu())
        ledger = FakeTable([{"record_id": "binding", "fields": {"询价ID": "T-WECOM-EXPLICIT", "LLM输出JSON": json.dumps({**parsed_inquiry(), "requested_suppliers": ["DHL"]}), "topic_binding_json": json.dumps({"internal_topic": {"chat_id": "internal", "root_message_id": "root"}, "supplier_topics": {}})}}])
        gateway = mock.Mock()
        gateway.list_form_records.return_value = [{"record_id": "explicit-1", "fields": {"提交时间": "2026-07-21T10:00:00+08:00", **fields}}]
        supplier_table = StrictSupplierTextTable()
        result = process_wecom_forms(
            clients={"main_table": main, "supplier_table": supplier_table, "runtime_ledger": ledger}, config={"defaults": {"currency": "CNY"}}, gateway=gateway,
            parse_quote=lambda *_args: {"transit_days": "12-15天", "currency": "CNY"},
        )
        self.assertTrue(result["processed"][0]["ok"])
        self.assertEqual(result["processed"][0]["quote"]["报价状态"], "已报价")
        self.assertEqual(result["processed"][0]["quote"]["报价单价"], 743.0)
        self.assertEqual(result["processed"][0]["quote"]["报关费"], 200.0)
        self.assertGreater(result["processed"][0]["quote"]["保险费"], 0)
        persisted = supplier_table.rows[0]["fields"]
        self.assertEqual(persisted["报价单价"], "743.0")
        self.assertEqual(persisted["报关费"], "200.0")
        self.assertIsInstance(persisted["计算总价"], str)
        with sqlite3.connect(Path(self.audit_directory.name) / "runtime_shadow.sqlite3") as connection:
            status = connection.execute(
                "SELECT status FROM wecom_form_submissions WHERE inquiry_id = ? AND supplier = ? AND record_id = ?",
                ("T-WECOM-EXPLICIT", "DHL", "explicit-1"),
            ).fetchone()
        self.assertEqual(status, ("PROCESSED",))

    def test_form_quote_uses_existing_business_projection_and_internal_notification(self) -> None:
        """功能：验证“form quote uses existing business projection and internal notification”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main = FakeTable([{"record_id": "main", "fields": {"id": "T-FORM-1", "数量": "1", "订单阶段": "QUOTING"}}], feishu=feishu)
        ledger = FakeTable([{"record_id": "binding", "fields": {"询价ID": "T-FORM-1", "LLM输出JSON": json.dumps({**parsed_inquiry(), "requested_suppliers": ["DHL"]}), "topic_binding_json": json.dumps({"internal_topic": {"chat_id": "internal", "root_message_id": "root"}, "supplier_topics": {}})}}])
        result = apply_form_quote(
            clients={"main_table": main, "supplier_table": FakeTable(), "runtime_ledger": ledger},
            config={"defaults": {"currency": "CNY", "exchange_rates_to_cny": {"USD": 7}}},
            inquiry_id="T-FORM-1", supplier="DHL", record_id="rec-1",
            raw_text="报价：8 USD/kg，最低20kg，报关350 RMB\n时效：5天",
            parsed={"unit_price": 8, "price_unit": "kg", "currency": "USD", "minimum_charge_weight_kg": 20, "customs_fee": 350, "customs_fee_currency": "CNY", "transit_days": "5天"},
        )
        self.assertTrue(result["ok"])
        self.assertEqual(result["quote"]["供应商群ID"], "")
        self.assertEqual(result["quote"]["报价来源"], "飞书公开表单（企业微信转发）")
        self.assertEqual(main.rows[0]["fields"]["状态"], "已收齐")
        summary = feishu.topic_replies[-1][1]
        self.assertIn("主运费 160 USD → 1120 RMB；报关费 350 CNY → 350 RMB；合计 1470 RMB", summary)
        self.assertIn("原始主运费币种：USD（已按汇率换算为人民币）", summary)
        self.assertIn("总价：1470.0 RMB", summary)
        self.assertIn("标准价：1470.0 RMB（无异常）", summary)
        self.assertNotIn("1470.0 USD", summary)
        self.assertIn("价格推荐：DHL 1470.0 RMB", summary)
        self.assertIn("确认选择 <供应商名称>", summary)
        self.assertEqual(price_anomaly_baseline(result["quote"])["inquiry_id"], "T-FORM-1")

    def test_latest_form_quote_replaces_existing_supplier_row_for_main_recommendations(self) -> None:
        """功能：验证同一供应商再次提交公开表单报价时，主表推荐和内部通知使用最新报价。

        关键参数：self；测试通过同一 Fake 供应商表连续提交两份完整报价。

        可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
        """
        feishu = FakeFeishu()
        main = FakeTable([{"record_id": "main", "fields": {"id": "T-FORM-LATEST", "数量": "1", "订单阶段": "QUOTING"}}], feishu=feishu)
        supplier_table = DetachedSnapshotTable()
        ledger = FakeTable([{"record_id": "binding", "fields": {"询价ID": "T-FORM-LATEST", "LLM输出JSON": json.dumps({**parsed_inquiry(), "requested_suppliers": ["DHL"]}), "topic_binding_json": json.dumps({"internal_topic": {"chat_id": "internal", "root_message_id": "root"}, "supplier_topics": {}})}}])
        clients = {"main_table": main, "supplier_table": supplier_table, "runtime_ledger": ledger}
        config = {"defaults": {"currency": "CNY"}}

        # 首次报价建立供应商行和初始推荐，用于确认第二次提交确实覆盖旧结果。
        first = apply_form_quote(
            clients=clients, config=config, inquiry_id="T-FORM-LATEST", supplier="DHL", record_id="rec-first",
            raw_text="报价：30/kg\n时效：12天",
            parsed={"unit_price": 30, "price_unit": "kg", "currency": "CNY", "transit_days": "12天"},
        )
        first_recommendation = main.rows[0]["fields"]["价格推荐"]

        # 同一供应商第二次完整报价包含更高价格和更短时效，必须刷新汇总而不是保留首次快照。
        second = apply_form_quote(
            clients=clients, config=config, inquiry_id="T-FORM-LATEST", supplier="DHL", record_id="rec-second",
            raw_text="报价：35/kg 报关350，派送加收50\n时效：10天",
            parsed={"unit_price": 35, "price_unit": "kg", "currency": "CNY", "customs_fee": 350, "delivery_fee": 50, "transit_days": "10天"},
        )

        expected_total = second["quote"]["计算总价"]
        self.assertNotEqual(first_recommendation, f"DHL {expected_total} RMB")
        self.assertEqual(supplier_table.rows[0]["fields"]["供应商回复消息ID"], "rec-second")
        self.assertEqual(main.rows[0]["fields"]["价格推荐"], f"DHL {expected_total} RMB")
        self.assertEqual(main.rows[0]["fields"]["时效推荐"], "DHL：10天")
        self.assertIn(f"价格推荐：DHL {expected_total} RMB", feishu.topic_replies[-1][1])
        self.assertIn("时效推荐：DHL：10天", feishu.topic_replies[-1][1])

    def test_latest_feishu_topic_quote_replaces_snapshot_for_main_recommendations(self) -> None:
        """功能：验证飞书供应商话题的再次完整报价也刷新主表推荐和内部通知。

        关键参数：self；测试使用独立快照 Fake，确保结果不依赖内存对象原地更新。

        可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
        """
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), DetachedSnapshotTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"DHL": "dhl"}, "supplier_chat_modes": {}}, "defaults": {"currency": "CNY", "quote_window_hours": 24}, "features": {"question_tracking": False}}
        created = create_inquiry(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工",
            raw_text="ignored", parsed_json=json.dumps({**parsed_inquiry(), "requested_suppliers": ["DHL"]}),
        )
        binding = json.loads(ledger.rows[0]["fields"]["topic_binding_json"])
        first = record_supplier_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="dhl", topic_id=binding["supplier_topics"]["DHL"]["topic_id"], message_id="quote-first", sender_id="supplier", sender_name="DHL",
            raw_text="报价30/kg，时效12天", parsed_json=json.dumps({"unit_price": 30, "price_unit": "kg", "currency": "CNY", "transit_days": "12天"}),
        )
        first_recommendation = main.rows[0]["fields"]["价格推荐"]
        second = record_supplier_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="dhl", topic_id=binding["supplier_topics"]["DHL"]["topic_id"], message_id="quote-second", sender_id="supplier", sender_name="DHL",
            raw_text="报价35/kg，报关350，派送50，时效10天", parsed_json=json.dumps({"unit_price": 35, "price_unit": "kg", "currency": "CNY", "customs_fee": 350, "delivery_fee": 50, "transit_days": "10天"}),
        )

        expected_total = second["quote"]["计算总价"]
        self.assertNotEqual(first_recommendation, f"DHL {expected_total} RMB")
        self.assertEqual(supplier.rows[0]["fields"]["供应商回复消息ID"], "quote-second")
        self.assertEqual(main.rows[0]["fields"]["价格推荐"], f"DHL {expected_total} RMB")
        self.assertEqual(main.rows[0]["fields"]["时效推荐"], "DHL：10天")
        internal_notice = next(item["text"] for item in second["deliveries"] if item.get("purpose") == "internal_supplier_update")
        self.assertIn(f"价格推荐：DHL {expected_total} RMB", internal_notice)
        self.assertIn("时效推荐：DHL：10天", internal_notice)

    def test_wecom_close_failure_becomes_human_required_after_three_retries(self) -> None:
        """功能：验证“wecom close failure becomes human required after three retries”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        prepare_form_plan(inquiry_id="T-WECOM-CLOSE", source_key="create:i:close", internal_chat_id="i", internal_topic_id="t", source_message_id="m", inquiry_body="正文", suppliers=["DHL"])
        claim_template_copy("T-WECOM-CLOSE", "DHL")
        mark_form_ready("T-WECOM-CLOSE", "DHL", copied_app_token="app", table_id="table", form_id="form", public_url="https://example.invalid/form", started_at="2026-07-21T09:00:00+08:00", deadline_at="2026-07-22T09:00:00+08:00")
        gateway = mock.Mock()
        gateway.close_public_form.side_effect = RuntimeError("temporary api failure")
        for _ in range(4):
            result = close_forms_for_inquiry(inquiry_id="T-WECOM-CLOSE", gateway=gateway)
        self.assertEqual(result["human_required"][0]["attempts"], 4)
        self.assertEqual(result["human_required"][0]["status"], "HUMAN_REQUIRED")
        self.assertEqual(pending_form_close_inquiries(), [])
        close_forms_for_inquiry(inquiry_id="T-WECOM-CLOSE", gateway=gateway)
        self.assertEqual(gateway.close_public_form.call_count, 4)

    def test_wecom_cron_retries_pending_closure_and_requests_human_once(self) -> None:
        """功能：验证“wecom cron retries pending closure and requests human once”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        prepare_form_plan(inquiry_id="T-WECOM-CLOSE-CRON", source_key="create:i:close-cron", internal_chat_id="internal", internal_topic_id="topic", source_message_id="root", inquiry_body="正文", suppliers=["DHL"])
        claim_template_copy("T-WECOM-CLOSE-CRON", "DHL")
        mark_form_ready("T-WECOM-CLOSE-CRON", "DHL", copied_app_token="app", table_id="table", form_id="form", public_url="https://example.invalid/form", started_at="2026-07-21T09:00:00+08:00", deadline_at="2026-07-22T09:00:00+08:00")
        gateway = mock.Mock()
        gateway.close_public_form.side_effect = RuntimeError("close unavailable")
        gateway.list_form_records.return_value = []
        clients = {"main_table": FakeTable(feishu=feishu), "supplier_table": FakeTable(), "runtime_ledger": FakeTable()}
        close_forms_for_inquiry(inquiry_id="T-WECOM-CLOSE-CRON", gateway=gateway)
        for _ in range(3):
            result = process_wecom_forms(clients=clients, config={"features": {"wecom_inquiry_form": True}}, gateway=gateway, parse_quote=mock.Mock())
        self.assertEqual(gateway.close_public_form.call_count, 4)
        self.assertEqual(result["closures"][-1]["human_required"][0]["attempts"], 4)
        self.assertIn("公开表单关闭已连续失败 4 次", feishu.topic_replies[-1][1])

    def test_wecom_partial_quote_gets_one_extension_then_times_out_once(self) -> None:
        """功能：验证“wecom partial quote gets one extension then times out once”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        prepare_form_plan(inquiry_id="T-WECOM-DEADLINE", source_key="create:i:deadline", internal_chat_id="i", internal_topic_id="t", source_message_id="m", inquiry_body="正文", suppliers=["DHL"])
        claim_template_copy("T-WECOM-DEADLINE", "DHL")
        deadline = datetime(2026, 7, 21, 9, tzinfo=ZoneInfo("Asia/Shanghai"))
        mark_form_ready("T-WECOM-DEADLINE", "DHL", copied_app_token="app", table_id="table", form_id="form", public_url="https://example.invalid/form", started_at="2026-07-20T09:00:00+08:00", deadline_at=deadline.isoformat())
        main = FakeTable([{"record_id": "main", "fields": {"id": "T-WECOM-DEADLINE", "订单阶段": "QUOTING"}}])
        supplier = FakeTable([{"record_id": "quote", "fields": {"询价ID": "T-WECOM-DEADLINE", "供应商名称": "DHL", "报价状态": "部分报价", "供应商状态码": "PENDING"}}])
        ledger = FakeTable([{"record_id": "binding", "fields": {"询价ID": "T-WECOM-DEADLINE", "topic_binding_json": json.dumps({"internal_topic": {}, "supplier_topics": {}})}}])
        config = {"features": {"wecom_inquiry_form": True}, "defaults": {"quote_window_hours": 24}}
        first = process_deadlines({"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config, now=deadline + timedelta(minutes=1))
        self.assertEqual(first["processed"][0]["action"], "wecom_form_deadline_extended")
        self.assertEqual(supplier.rows[0]["fields"]["供应商状态码"], "PARTIAL_DEADLINE_EXTENDED")
        second = process_deadlines({"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config, now=deadline + timedelta(hours=24, minutes=1))
        self.assertEqual(second["processed"][0]["action"], "wecom_form_timeout")
        self.assertEqual(supplier.rows[0]["fields"]["供应商状态码"], "TIMEOUT")
        self.assertEqual(process_deadlines({"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config, now=deadline + timedelta(hours=25)) ["processed_count"], 0)

    def test_deadlines_skip_already_timed_out_feishu_branch(self) -> None:
        """功能：验证“deadlines skip already timed out feishu branch”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        main = FakeTable([{"record_id": "main", "fields": {"id": "T-DEADLINE-IDEM", "状态": "未完成"}}])
        supplier = FakeTable([{"record_id": "quote", "fields": {"询价ID": "T-DEADLINE-IDEM", "供应商名称": "UPS", "报价状态": "供应商未回复", "供应商状态码": "TIMEOUT"}}])
        ledger = FakeTable([{"record_id": "binding", "fields": {"询价ID": "T-DEADLINE-IDEM", "topic_binding_json": json.dumps({"internal_topic": {"chat_id": "internal", "topic_id": "topic", "root_message_id": "root"}, "supplier_topics": {"UPS": {"chat_id": "ups", "topic_id": "ups-topic", "root_message_id": "ups-root", "reply_deadline_at": "2026-07-01T09:00:00+08:00"}}})}}])
        result = process_deadlines({"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, {"defaults": {"quote_window_hours": 24}, "features": {}}, now=datetime(2026, 7, 31, 12, tzinfo=ZoneInfo("Asia/Shanghai")))
        self.assertEqual(result["processed_count"], 0)
        self.assertEqual(supplier.rows[0]["fields"]["供应商状态码"], "TIMEOUT")

    def test_single_wecom_alternative_confirmation_selects_the_only_supplier(self) -> None:
        """单一企业微信供应商确认替代方案后直接进入人工接手。"""
        prepare_form_plan(inquiry_id="T-WECOM-ALT", source_key="create:i:alt", internal_chat_id="internal", internal_topic_id="topic", source_message_id="root", inquiry_body="正文", suppliers=["DHL"])
        claim_template_copy("T-WECOM-ALT", "DHL")
        mark_form_ready("T-WECOM-ALT", "DHL", copied_app_token="app", table_id="table", form_id="form", public_url="https://example.invalid/form", started_at="2026-07-21T09:00:00+08:00", deadline_at="2026-07-22T09:00:00+08:00")
        feishu = FakeFeishu()
        main = FakeTable([{"record_id": "main", "fields": {"id": "T-WECOM-ALT", "数量": "1", "订单阶段": "QUOTING"}}], feishu=feishu)
        supplier, ledger = FakeTable(), FakeTable([{"record_id": "binding", "fields": {"询价ID": "T-WECOM-ALT", "处理阶段": "内部话题建单并转发", "脚本执行状态": "success", "LLM输出JSON": json.dumps({**parsed_inquiry(), "requested_suppliers": ["DHL"]}), "topic_binding_json": json.dumps({"internal_topic": {"chat_id": "internal", "topic_id": "topic", "root_message_id": "root"}, "supplier_topics": {}})}}])
        config = {"features": {"wecom_inquiry_form": True}, "defaults": {"currency": "CNY"}}
        quoted = apply_form_quote(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            inquiry_id="T-WECOM-ALT", supplier="DHL", record_id="alt-1", raw_text="新运输方式：海派\n报价：100元\n时效：10天",
            parsed={"total_price": 100, "transit_days": "10天", "currency": "CNY", "is_alternative": True, "shipping_method": "海派"},
        )
        self.assertTrue(quoted["ok"])
        self.assertIn("提出运输方式变更", feishu.topic_replies[-1][1])
        with mock.patch("logistics_v2.internal_reply.WecomFormGateway"):
            confirmed = record_internal_reply(
                clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
                chat_id="internal", topic_id="topic", message_id="confirm-alt", sender_id="employee", sender_name="员工",
                raw_text="确认运输方式 DHL 海派", parsed_json=json.dumps({"action": "unclear", "confidence": "low"}),
            )
        self.assertTrue(confirmed["ok"], confirmed)
        self.assertEqual(confirmed["action"], "confirm_final_supplier")
        self.assertEqual(len(main.rows), 1)
        self.assertEqual(main.rows[0]["fields"]["订单阶段"], "HUMAN_HANDOFF")
        self.assertEqual(main.rows[0]["fields"]["员工确认供应商"], "DHL")

    def test_multiple_wecom_alternatives_remain_grouped_for_final_selection(self) -> None:
        """多家企业微信供应商的不同运输方式必须分别比价，不能自动完结。"""
        prepare_form_plan(inquiry_id="T-WECOM-MULTI", source_key="create:i:multi", internal_chat_id="internal", internal_topic_id="topic", source_message_id="root", inquiry_body="正文", suppliers=["DHL", "UPS"])
        for company in ("DHL", "UPS"):
            claim_template_copy("T-WECOM-MULTI", company)
            mark_form_ready("T-WECOM-MULTI", company, copied_app_token=f"app-{company}", table_id="table", form_id="form", public_url=f"https://example.invalid/{company}", started_at="2026-07-21T09:00:00+08:00", deadline_at="2026-07-22T09:00:00+08:00")
        feishu = FakeFeishu()
        main = FakeTable([{"record_id": "main", "fields": {"id": "T-WECOM-MULTI", "数量": "1", "订单阶段": "QUOTING"}}], feishu=feishu)
        supplier = FakeTable()
        ledger = FakeTable([{"record_id": "binding", "fields": {"询价ID": "T-WECOM-MULTI", "处理阶段": "内部话题建单并转发", "脚本执行状态": "success", "LLM输出JSON": json.dumps({**parsed_inquiry(), "requested_suppliers": ["DHL", "UPS"]}), "topic_binding_json": json.dumps({"internal_topic": {"chat_id": "internal", "topic_id": "topic", "root_message_id": "root"}, "supplier_topics": {}})}}])
        config = {"features": {"wecom_inquiry_form": True}, "defaults": {"currency": "CNY"}}
        clients = {"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}
        apply_form_quote(clients=clients, config=config, inquiry_id="T-WECOM-MULTI", supplier="DHL", record_id="dhl-alt", raw_text="新运输方式：海派\n报价：100元\n时效：10天", parsed={"total_price": 100, "transit_days": "10天", "currency": "CNY", "is_alternative": True, "shipping_method": "海派"})
        apply_form_quote(clients=clients, config=config, inquiry_id="T-WECOM-MULTI", supplier="UPS", record_id="ups-standard", raw_text="运输方式：空派\n报价：200元\n时效：8天", parsed={"total_price": 200, "transit_days": "8天", "currency": "CNY", "is_alternative": False, "shipping_method": "空派"})
        confirmed = record_internal_reply(
            clients=clients, config=config, chat_id="internal", topic_id="topic", message_id="confirm-dhl-alt", sender_id="employee", sender_name="员工",
            raw_text="确认运输方式 DHL 海派", parsed_json=json.dumps({"action": "unclear", "confidence": "low"}),
        )
        self.assertTrue(confirmed["ok"])
        self.assertEqual(confirmed["action"], "wecom_transport_change_accepted_for_comparison")
        self.assertEqual(main.rows[0]["fields"]["订单阶段"], "ALL_REPLIED")
        self.assertEqual(main.rows[0]["fields"].get("员工确认供应商", ""), "")
        self.assertEqual(main.rows[0]["fields"]["价格推荐"], "海派：DHL 100.0 RMB；空派：UPS 200.0 RMB")
        self.assertEqual(main.rows[0]["fields"]["时效推荐"], "海派：DHL 10天；空派：UPS 8天")
        self.assertEqual(len(feishu.topic_cards), 1)
        card = feishu.topic_cards[-1][1]
        self.assertEqual(card["header"]["title"]["content"], "询价 T-WECOM-MULTI 报价对比")
        columns = card["body"]["elements"][1]["columns"]
        self.assertIn("海派", columns[0]["elements"][0]["content"])
        self.assertIn("空派", columns[0]["elements"][0]["content"])
        self.assertIn("DHL", columns[1]["elements"][0]["content"])

    def test_failed_old_form_submission_retries_only_as_audit_after_newer_quote(self) -> None:
        """功能：验证“failed old form submission retries only as audit after newer quote”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        prepare_form_plan(inquiry_id="T-WECOM-LATEST", source_key="create:i:latest", internal_chat_id="internal", internal_topic_id="topic", source_message_id="root", inquiry_body="正文", suppliers=["DHL"])
        claim_template_copy("T-WECOM-LATEST", "DHL")
        mark_form_ready("T-WECOM-LATEST", "DHL", copied_app_token="app", table_id="table", form_id="form", public_url="https://example.invalid/form", started_at="2026-07-21T09:00:00+08:00", deadline_at="2026-07-22T09:00:00+08:00")
        main = FakeTable([{"record_id": "main", "fields": {"id": "T-WECOM-LATEST", "数量": "1", "订单阶段": "QUOTING"}}], feishu=FakeFeishu())
        supplier = FakeTable()
        ledger = FakeTable([{"record_id": "binding", "fields": {"询价ID": "T-WECOM-LATEST", "LLM输出JSON": json.dumps({**parsed_inquiry(), "requested_suppliers": ["DHL"]}), "topic_binding_json": json.dumps({"internal_topic": {"chat_id": "internal", "root_message_id": "root"}, "supplier_topics": {}})}}])
        gateway = mock.Mock()
        gateway.list_form_records.return_value = [
            {"record_id": "old", "fields": {"提交时间": "2026-07-21T10:00:00+08:00", "可否提供服务": "可以", "报价": "100元", "时效": "5天"}},
            {"record_id": "new", "fields": {"提交时间": "2026-07-21T11:00:00+08:00", "可否提供服务": "可以", "报价": "200元", "时效": "6天"}},
        ]
        first_old = {"value": True}
        def parse_quote(_supplier: str, raw: str, _inquiry: dict[str, object]) -> dict[str, object]:
            """功能：执行“parse quote”对应的既有处理步骤，不改变调用约定。

关键参数：_supplier、raw、_inquiry；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            # 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
            if "100元" in raw and first_old["value"]:
                first_old["value"] = False
                raise RuntimeError("temporary parser failure")
            return {"total_price": 100 if "100元" in raw else 200, "transit_days": "5天" if "100元" in raw else "6天", "currency": "CNY"}
        clients = {"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}
        first = process_wecom_forms(clients=clients, config={"defaults": {"currency": "CNY"}}, gateway=gateway, parse_quote=parse_quote)
        self.assertFalse(first["processed"][0]["ok"])
        self.assertEqual(supplier.rows[0]["fields"]["整票价"], "200.0")
        second = process_wecom_forms(clients=clients, config={"defaults": {"currency": "CNY"}}, gateway=gateway, parse_quote=parse_quote)
        self.assertEqual(second["processed_count"], 1)
        self.assertEqual(second["processed"][0]["reason"], "superseded_by_newer_submission")
        self.assertEqual(supplier.rows[0]["fields"]["整票价"], "200.0")

    def test_mixed_wecom_closed_loop_can_select_form_supplier(self) -> None:
        """功能：验证“mixed wecom closed loop can select form supplier”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        template_gateway = mock.Mock()
        template_gateway.copy_and_publish.return_value = {"copied_app_token": "copied", "table_id": "table", "form_id": "form", "public_url": "https://example.invalid/dhl"}
        config = {
            "group_config_status": {"source": "bitable"},
            "groups": {"internal": "internal", "suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}},
            "supplier_directory": {"UPS": {"im": "飞书", "aliases": [], "has_feishu_chat": True}, "DHL": {"im": "企业微信", "aliases": [], "has_feishu_chat": False}},
            "wecom_form": {"template_app_token": "template", "template_form_name": "收集表"},
            "defaults": {"quote_window_hours": 24, "currency": "CNY"}, "features": {"wecom_inquiry_form": True},
        }
        with mock.patch("logistics_v2.create_inquiry.WecomFormGateway", return_value=template_gateway):
            created = create_inquiry(
                clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
                chat_id="internal", topic_id="topic", message_id="root", sender_id="employee", sender_name="员工",
                raw_text="墨西哥 1台 8.7kg 62*25.5*50 空派\n企业微信:DHL\n飞书:UPS", parsed_json=json.dumps(parsed_inquiry()),
            )
        inquiry_id = created["inquiry_id"]
        binding = json.loads(ledger.rows[0]["fields"]["topic_binding_json"])
        self.assertEqual(set(binding["supplier_topics"]), {"UPS"})

        poll_gateway = mock.Mock()
        poll_gateway.list_form_records.return_value = [{"record_id": "form-1", "fields": {"提交时间": "2026-07-21T10:00:00+08:00", "可否提供服务": "可以", "报价": "100元", "时效": "5天"}}]
        parser_context: dict[str, object] = {}
        def parse_form_quote(_supplier: str, _raw: str, inquiry: dict[str, object]) -> dict[str, object]:
            """功能：执行“parse form quote”对应的既有处理步骤，不改变调用约定。

关键参数：_supplier、_raw、inquiry；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            parser_context.update(inquiry)
            return {"total_price": 100, "transit_days": "5天", "currency": "CNY"}
        polled = process_wecom_forms(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, gateway=poll_gateway,
            parse_quote=parse_form_quote,
        )
        self.assertEqual(polled["processed_count"], 1)
        self.assertEqual(parser_context["shipping_method"], "空派")
        topic_quote = record_supplier_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="ups", topic_id=binding["supplier_topics"]["UPS"]["topic_id"], message_id="ups-quote", sender_id="supplier", sender_name="UPS",
            raw_text="报价：120元，时效6天", parsed_json=json.dumps({"total_price": 120, "transit_days": "6天", "currency": "CNY"}),
        )
        self.assertTrue(topic_quote["ok"])
        close_gateway = mock.Mock()
        with mock.patch("logistics_v2.internal_reply.WecomFormGateway", return_value=close_gateway):
            selected = record_internal_reply(
                clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
                chat_id="internal", topic_id="topic", message_id="select-dhl", sender_id="employee", sender_name="员工",
                raw_text="确认选择 DHL", parsed_json=json.dumps({"action": "confirm_final_supplier", "company": "DHL"}),
            )
        self.assertTrue(selected["ok"])
        self.assertEqual(main.rows[0]["fields"]["订单阶段"], "HUMAN_HANDOFF")
        self.assertEqual(main.rows[0]["fields"]["员工确认供应商"], "DHL")
        close_gateway.close_public_form.assert_called_once()

    def test_each_configured_internal_group_can_create_an_inquiry(self) -> None:
        """功能：验证“each configured internal group can create an inquiry”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"internal": "internal-a", "internals": ["internal-a", "internal-b"], "suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}}
        result = create_inquiry(
            clients={"main_table": FakeTable(feishu=feishu), "supplier_table": FakeTable(), "runtime_ledger": FakeTable()}, config=config,
            chat_id="internal-b", topic_id="new-topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=json.dumps(parsed_inquiry()),
        )
        self.assertTrue(result["ok"])

    def test_supplier_im_configuration_splits_branches_without_channel_lines(self) -> None:
        """功能：验证“supplier im configuration splits branches without channel lines”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        gateway = mock.Mock()
        gateway.copy_and_publish.return_value = {"copied_app_token": "copied", "table_id": "table", "form_id": "form", "public_url": "https://example.invalid/dhl"}
        config = {
            "group_config_status": {"source": "bitable"},
            "groups": {"internal": "internal", "suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}},
            "supplier_directory": {"UPS": {"im": "飞书", "aliases": [], "has_feishu_chat": True}, "DHL": {"im": "企业微信", "aliases": [], "has_feishu_chat": False}},
            "wecom_form": {"template_app_token": "template", "template_form_name": "收集表"},
            "defaults": {"quote_window_hours": 24}, "features": {"wecom_inquiry_form": True},
        }
        raw = "墨西哥 1台 8.7kg 62*25.5*50 空派\n请转发 DHL、UPS"
        parsed = {**parsed_inquiry(), "requested_suppliers": ["DHL", "UPS"]}
        with mock.patch("logistics_v2.create_inquiry.WecomFormGateway", return_value=gateway):
            result = create_inquiry(
                clients={"main_table": FakeTable(feishu=feishu), "supplier_table": FakeTable(), "runtime_ledger": FakeTable()},
                config=config, chat_id="internal", topic_id="topic", message_id="root", sender_id="employee", sender_name="员工", raw_text=raw, parsed_json=json.dumps(parsed),
            )
        self.assertTrue(result["ok"])
        self.assertEqual([chat for chat, _ in feishu.topic_creations], ["ups"])
        self.assertEqual(result["requested_suppliers"], ["DHL", "UPS"])
        self.assertEqual(result["wecom_forms"]["tasks"][0]["public_url"], "https://example.invalid/dhl")

    def test_wecom_only_inquiry_creates_main_and_forms_without_a_feishu_supplier_topic(self) -> None:
        """功能：验证“wecom only inquiry creates main and forms without a feishu supplier topic”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        gateway = mock.Mock()
        gateway.copy_and_publish.return_value = {"copied_app_token": "copied", "table_id": "table", "form_id": "form", "public_url": "https://example.invalid/dhl"}
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {
            "group_config_status": {"source": "bitable"},
            "groups": {"internal": "internal", "suppliers": {}, "supplier_chat_modes": {}},
            "supplier_directory": {"DHL": {"im": "企业微信", "aliases": [], "has_feishu_chat": False}},
            "wecom_form": {"template_app_token": "template", "template_form_name": "收集表"},
            "defaults": {"quote_window_hours": 24}, "features": {"wecom_inquiry_form": True},
        }
        with mock.patch("logistics_v2.create_inquiry.WecomFormGateway", return_value=gateway):
            result = create_inquiry(
                clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
                chat_id="internal", topic_id="topic", message_id="root", sender_id="employee", sender_name="员工",
                raw_text="墨西哥 1台 8.7kg 62*25.5*50 空派\n请转发 DHL", parsed_json=json.dumps({**parsed_inquiry(), "requested_suppliers": ["DHL"]}),
            )
        self.assertTrue(result["ok"])
        self.assertEqual(result["requested_suppliers"], ["DHL"])
        self.assertEqual(feishu.topic_creations, [])
        self.assertEqual(len(main.rows), 1)
        self.assertEqual(result["wecom_forms"]["tasks"][0]["supplier"], "DHL")
        self.assertIn("企业微信表单链接（填写）", feishu.topic_replies[-1][1])
        self.assertIn("企业微信提交查看链接（查看全部提交）", feishu.topic_replies[-1][1])
        self.assertIn("https://example.invalid/base/copied?table=table", feishu.topic_replies[-1][1])

    def test_wecom_form_copy_failure_is_retried_by_cron_and_then_confirms_once(self) -> None:
        """功能：验证“wecom form copy failure is retried by cron and then confirms once”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        copier = mock.Mock()
        copier.copy_and_publish.side_effect = [
            RuntimeError("temporary copy failure"),
            {"copied_app_token": "copied", "table_id": "table", "form_id": "form", "public_url": "https://example.invalid/dhl"},
        ]
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {
            "group_config_status": {"source": "bitable"},
            "groups": {"internal": "internal", "suppliers": {}, "supplier_chat_modes": {}},
            "supplier_directory": {"DHL": {"im": "企业微信", "aliases": [], "has_feishu_chat": False}},
            "wecom_form": {"template_app_token": "template", "template_form_name": "收集表"},
            "defaults": {"quote_window_hours": 24}, "features": {"wecom_inquiry_form": True},
        }
        clients = {"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}
        poll_gateway = mock.Mock()
        poll_gateway.list_form_records.return_value = []
        with mock.patch("logistics_v2.create_inquiry.WecomFormGateway", return_value=copier):
            created = create_inquiry(
                clients=clients, config=config, chat_id="internal", topic_id="retry-topic", message_id="retry-root",
                sender_id="employee", sender_name="员工", raw_text="墨西哥询价", parsed_json=json.dumps({**parsed_inquiry(), "requested_suppliers": ["DHL"]}),
            )
            self.assertFalse(created["ok"])
            recovered = process_wecom_forms(clients=clients, config=config, gateway=poll_gateway, parse_quote=mock.Mock())
        self.assertEqual(copier.copy_and_publish.call_count, 2)
        self.assertTrue(recovered["provisioning"][0]["ok"])
        self.assertIn("企业微信表单链接（填写）", feishu.topic_replies[-1][1])
        self.assertIn("企业微信提交查看链接（查看全部提交）", feishu.topic_replies[-1][1])
        task = recovered["provisioning"][0]["wecom_forms"]["tasks"][0]
        self.assertEqual(task["status"], "READY")

    def test_wecom_form_copy_requests_human_after_initial_attempt_and_three_retries(self) -> None:
        """功能：验证“wecom form copy requests human after initial attempt and three retries”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        copier = mock.Mock()
        copier.copy_and_publish.side_effect = RuntimeError("copy unavailable")
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {
            "group_config_status": {"source": "bitable"},
            "groups": {"internal": "internal", "suppliers": {}, "supplier_chat_modes": {}},
            "supplier_directory": {"DHL": {"im": "企业微信", "aliases": [], "has_feishu_chat": False}},
            "wecom_form": {"template_app_token": "template", "template_form_name": "收集表"},
            "defaults": {"quote_window_hours": 24}, "features": {"wecom_inquiry_form": True},
        }
        clients = {"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}
        with mock.patch("logistics_v2.create_inquiry.WecomFormGateway", return_value=copier):
            create_inquiry(
                clients=clients, config=config, chat_id="internal", topic_id="human-topic", message_id="human-root",
                sender_id="employee", sender_name="员工", raw_text="墨西哥询价", parsed_json=json.dumps({**parsed_inquiry(), "requested_suppliers": ["DHL"]}),
            )
            for _ in range(3):
                recovered = process_wecom_forms(clients=clients, config=config, gateway=mock.Mock(), parse_quote=mock.Mock())
        self.assertEqual(copier.copy_and_publish.call_count, 4)
        task = recovered["provisioning"][-1]["wecom_forms"]["tasks"][0]
        self.assertEqual(task["status"], "HUMAN_REQUIRED")
        self.assertIn("已连续失败 4 次", feishu.topic_replies[-1][1])

    def test_topic_routing_uses_only_chat_and_topic_identifiers(self) -> None:
        """功能：验证“topic routing uses only chat and topic identifiers”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        ledger = FakeTable([{
            "record_id": "binding",
            "fields": {
                "询价ID": "T-001", "处理阶段": "内部话题建单并转发", "脚本执行状态": "success",
                "topic_binding_json": json.dumps({
                    "internal_topic": {"chat_id": "internal", "topic_id": "internal-topic"},
                    "supplier_topics": {"UPS": {"chat_id": "ups", "root_message_id": "ups-root"}},
                }),
            },
        }])
        result = TopicRoutingService(ledger).resolve(InboundTopic("ups", "ups-root")).to_dict(InboundTopic("ups", "ups-root"))
        self.assertEqual(result["route"], "supplier_reply")
        self.assertEqual(result["company"], "UPS")
        self.assertEqual(result["inquiry_id"], "T-001")

    def test_processing_fanout_binding_does_not_claim_followup_before_main_inquiry_exists(self) -> None:
        """功能：验证“processing fanout binding does not claim followup before main inquiry exists”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        ledger = FakeTable([{
            "record_id": "processing-binding",
            "fields": {
                "询价ID": "T-RECOVER", "处理阶段": "内部话题建单并转发", "脚本执行状态": "processing",
                "topic_binding_json": json.dumps({"internal_topic": {"chat_id": "internal", "topic_id": "topic"}, "supplier_topics": {}}),
            },
        }])
        route = TopicRoutingService(ledger, {"groups": {"internal": "internal"}}).resolve(InboundTopic("internal", "topic"))
        self.assertEqual(route.route, "unbound_topic")
        self.assertEqual(route.group_role, "internal")

    def test_recovery_projects_legacy_numeric_measurements_as_bitable_text(self) -> None:
        """功能：验证“recovery projects legacy numeric measurements as bitable text”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        projected = _main_fields_for_projection({"id": "T-RECOVER", "单件重量KG": 8.495, "体积尺寸CM": "62*25.5*50"})
        self.assertEqual(projected["单件重量KG"], "8.495")
        self.assertEqual(projected["体积尺寸CM"], "62*25.5*50")

    def test_supplier_quote_projection_serializes_only_text_table_numeric_fields(self) -> None:
        """功能：验证“supplier quote projection serializes only text table numeric fields”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        projected = project_quote_for_supplier_text_table({"报价单价": 330, "计算总价": 2805.5, "时效": "12天", "计算过程摘要": {"fee": 0}})
        self.assertEqual(projected["报价单价"], "330")
        self.assertEqual(projected["计算总价"], "2805.5")
        self.assertEqual(projected["时效"], "12天")
        self.assertEqual(projected["计算过程摘要"], {"fee": 0})

    def test_topic_routing_rejects_reply_and_notification_message_identifiers(self) -> None:
        """功能：验证“topic routing rejects reply and notification message identifiers”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        ledger = FakeTable([{
            "record_id": "binding",
            "fields": {
                "询价ID": "T-001", "处理阶段": "内部话题建单并转发", "脚本执行状态": "success",
                "topic_binding_json": json.dumps({
                    "supplier_topics": {"UPS": {
                        "chat_id": "ups", "topic_id": "ups-topic", "root_message_id": "ups-root",
                        "message_id": "thread-opening-message", "reply_message_id": "confirmation-reply",
                        "anchor_message_id": "notification-message",
                    }},
                }),
            },
        }])
        service = TopicRoutingService(ledger)
        self.assertEqual(service.resolve(InboundTopic("ups", "ups-topic")).route, "supplier_reply")
        self.assertEqual(service.resolve(InboundTopic("ups", "ups-root")).route, "supplier_reply")
        for non_route_identifier in ("thread-opening-message", "confirmation-reply", "notification-message"):
            self.assertEqual(service.resolve(InboundTopic("ups", non_route_identifier)).route, "unbound_topic")

    def test_topic_routing_keeps_message_id_only_legacy_binding_compatible(self) -> None:
        """功能：验证“topic routing keeps message id only legacy binding compatible”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        ledger = FakeTable([{
            "record_id": "legacy-binding",
            "fields": {
                "询价ID": "legacy-001", "处理阶段": "内部话题建单并转发", "脚本执行状态": "success",
                "topic_binding_json": json.dumps({"supplier_topics": {"UPS": {"chat_id": "ups", "message_id": "legacy-root"}}}),
            },
        }])
        self.assertEqual(TopicRoutingService(ledger).resolve(InboundTopic("ups", "legacy-root")).route, "supplier_reply")

    def test_unbound_topic_returns_group_role_and_next_action(self) -> None:
        """功能：验证“unbound topic returns group role and next action”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        service = TopicRoutingService(
            FakeTable(),
            {"groups": {"internals": ["internal"], "suppliers": {"UPS": "ups"}}},
        )
        internal = service.resolve(InboundTopic("internal", "new-topic")).to_dict(InboundTopic("internal", "new-topic"))
        supplier = service.resolve(InboundTopic("ups", "new-topic")).to_dict(InboundTopic("ups", "new-topic"))
        unknown = service.resolve(InboundTopic("other", "new-topic")).to_dict(InboundTopic("other", "new-topic"))
        self.assertEqual(internal["route"], "unbound_topic")
        self.assertEqual(internal["group_role"], "internal")
        self.assertTrue(internal["group_configured"])
        self.assertTrue(internal["group_configured"])
        self.assertEqual(supplier["group_role"], "supplier")
        self.assertEqual(unknown["group_role"], "unknown")

    def test_internal_unbound_inquiry_with_missing_fields_does_not_create_order(self) -> None:
        """功能：验证“internal unbound inquiry with missing fields does not create order”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {
            "group_config_status": {"source": "bitable"},
            "groups": {"internals": ["internal"], "suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}},
        }
        result = create_inquiry(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger},
            config=config, chat_id="internal", topic_id="new-topic", message_id="root",
            sender_id="employee", sender_name="员工", raw_text="请询价，转发给 UPS",
            parsed_json=json.dumps({"requested_suppliers": ["UPS"]}),
        )
        self.assertFalse(result["ok"])
        self.assertIn("weight_kg", result["missing_fields"])
        self.assertIn("volume_raw", result["missing_fields"])
        self.assertIn("shipping_method", result["missing_fields"])
        self.assertIn("destination_display_zh", result["missing_fields"])
        self.assertEqual(main.rows, [])
        self.assertEqual(len(feishu.topic_replies), 1)

    def test_process_inbound_topic_closes_new_inquiry_to_supplier_reply(self) -> None:
        """功能：验证“process inbound topic closes new inquiry to supplier reply”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {
            "group_config_status": {"source": "bitable"},
            "groups": {"internals": ["internal"], "suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}},
            "defaults": {"currency": "CNY", "quote_window_hours": 24},
        }
        raw_text = "新询价\n1126"
        args = type("Args", (), {
            "chat_id": "internal", "topic_id": "internal-topic", "message_id": "root",
            "sender_id": "employee", "sender_name": "员工", "raw_text": raw_text,
            "raw_text_byte_length": str(len(raw_text.encode("utf-8"))),
            "raw_text_sha256": hashlib.sha256(raw_text.encode("utf-8")).hexdigest(),
            "raw_text_last_nonempty_line": "1126",
            "parsed_json": json.dumps(parsed_inquiry()),
        })()
        created = handle_inquiry_v4._process_inbound_topic(args, config, {"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger})
        self.assertTrue(created["ok"])
        binding = json.loads(ledger.rows[-1]["fields"]["topic_binding_json"])
        supplier_topic = binding["supplier_topics"]["UPS"]
        route = TopicRoutingService(ledger, config).resolve(InboundTopic("ups", supplier_topic["topic_id"]))
        self.assertEqual(route.route, "supplier_reply")
        recorded = record_supplier_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="ups", topic_id=supplier_topic["topic_id"], message_id="supplier-reply", sender_id="supplier", sender_name="UPS",
            raw_text="报价 1000，10 天", parsed_json=json.dumps({"total_price": 1000, "transit_days": 10, "currency": "CNY", "shipping_method": "空派"}),
        )
        self.assertTrue(recorded["ok"])
        self.assertEqual(main.rows[0]["fields"]["状态"], "已收齐")
        self.assertTrue(any("总价：1000.0 RMB" in text for _, text in feishu.topic_replies))

    def test_sqlite_technical_store_replaces_feishu_runtime_ledger_for_bound_reply(self) -> None:
        """功能：验证“sqlite technical store replaces feishu runtime ledger for bound reply”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), SQLiteRuntimeLedger()
        config = {
            "group_config_status": {"source": "bitable"},
            "groups": {"internals": ["internal"], "suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}},
            "defaults": {"currency": "CNY", "quote_window_hours": 24},
        }
        created = create_inquiry(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工",
            raw_text="ignored", parsed_json=json.dumps(parsed_inquiry()),
        )
        self.assertTrue(created["ok"])
        binding_record = next(record for record in ledger.list_records() if record["fields"].get("topic_binding_json"))
        bindings = json.loads(binding_record["fields"]["topic_binding_json"])
        supplier_topic = bindings["supplier_topics"]["UPS"]["topic_id"]
        self.assertEqual(TopicRoutingService(ledger, config).resolve(InboundTopic("ups", supplier_topic)).route, "supplier_reply")
        result = record_supplier_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="ups", topic_id=supplier_topic, message_id="quote", sender_id="supplier", sender_name="UPS",
            raw_text="报价 1000，10 天", parsed_json=json.dumps({"total_price": 1000, "transit_days": 10, "currency": "CNY", "shipping_method": "空派"}),
        )
        self.assertTrue(result["ok"])
        self.assertEqual(main.rows[0]["fields"]["状态"], "已收齐")
        refreshed = refresh_status({"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger})
        self.assertEqual(refreshed["refreshed_count"], 1)
        self.assertEqual(main.rows[0]["fields"]["状态"], "已收齐")
        legacy = [{"record_id": "legacy-binding", "fields": {"询价ID": "legacy-001", "topic_binding_json": {"internal_topic": {"chat_id": "internal", "topic_id": "legacy-topic"}}}}]
        self.assertEqual(ledger.import_legacy_records(legacy), 1)
        self.assertEqual(ledger.import_legacy_records(legacy), 0)
        imported = next(record for record in ledger.list_records() if record["fields"].get("询价ID") == "legacy-001")
        self.assertIsInstance(imported["fields"]["topic_binding_json"], str)

    def test_runtime_ledger_routes_and_deduplicates_without_full_record_scan(self) -> None:
        """功能：验证“runtime ledger routes and deduplicates without full record scan”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        ledger = SQLiteRuntimeLedger()
        ledger.create_record({
            "询价ID": "T-index", "处理阶段": "内部话题建单并转发", "脚本执行状态": "success",
            "topic_binding_json": {"internal_topic": {"chat_id": "internal", "topic_id": "internal-topic"}, "supplier_topics": {"UPS": {"chat_id": "ups", "topic_id": "ups-topic"}}},
        })
        ledger.create_record({"询价ID": "T-index", "幂等键": "runtime_notice:T-index:m:ack:ups:root", "脚本执行状态": "success", "投递消息ID": "already-sent"})
        with mock.patch.object(ledger, "list_records", side_effect=AssertionError("full scan is forbidden")):
            route = TopicRoutingService(ledger, {"groups": {"suppliers": {"UPS": "ups"}}}).resolve(InboundTopic("ups", "ups-topic"))
            duplicate = deliver_notification(clients={"main_table": FakeTable(feishu=feishu), "runtime_ledger": ledger}, inquiry_id="T-index", source_message_id="m", target_chat_id="ups", root_message_id="root", purpose="ack", supplier="UPS", facts={})
        self.assertEqual(route.route, "supplier_reply")
        self.assertTrue(duplicate["idempotent"])
        self.assertEqual(feishu.topic_replies, [])

    def test_topic_routing_reads_binding_candidates_once(self) -> None:
        """功能：验证“topic routing reads binding candidates once”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        class CountingLedger(FakeTable):
            def __init__(self) -> None:
                """功能：执行“  init  ”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
                super().__init__([{"record_id": "binding", "fields": {"询价ID": "T-route", "处理阶段": "内部话题建单并转发", "脚本执行状态": "success", "topic_binding_json": json.dumps({"internal_topic": {"chat_id": "internal", "topic_id": "internal-topic"}, "supplier_topics": {"UPS": {"chat_id": "ups", "topic_id": "ups-topic"}}})}}])
                self.binding_reads = 0

            def find_binding_records(self, chat_id: str, topic_id: str) -> list[dict]:
                """功能：执行“find binding records”对应的既有处理步骤，不改变调用约定。

关键参数：self、chat_id、topic_id；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
                self.binding_reads += 1
                return self.rows

        ledger = CountingLedger()
        route = TopicRoutingService(ledger, {"groups": {"suppliers": {"UPS": "ups"}}}).resolve(InboundTopic("ups", "ups-topic"))
        self.assertEqual(route.route, "supplier_reply")
        self.assertEqual(ledger.binding_reads, 1)

    def test_outbox_marks_interrupted_send_as_uncertain_without_retrying(self) -> None:
        """功能：验证“outbox marks interrupted send as uncertain without retrying”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        task = prepare_outbox_task(task_key="outbox-test", inquiry_id="T-outbox", source_message_id="m", target_chat_id="ups", root_message_id="root", purpose="supplier_ack", payload={"text": "已收到"})
        self.assertEqual(task["status"], "PENDING")
        mark_outbox_sending("outbox-test")
        recovered = prepare_outbox_task(task_key="outbox-test", inquiry_id="T-outbox", source_message_id="m", target_chat_id="ups", root_message_id="root", purpose="supplier_ack", payload={"text": "已收到"})
        self.assertEqual(recovered["status"], "UNCERTAIN")

    def test_runtime_lease_blocks_a_second_worker_until_the_first_releases(self) -> None:
        """功能：验证“runtime lease blocks a second worker until the first releases”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        with runtime_lease("inquiry:T-lock") as first:
            self.assertTrue(first["acquired"])
            with runtime_lease("inquiry:T-lock") as second:
                self.assertFalse(second["acquired"])
        with runtime_lease("inquiry:T-lock") as later:
            self.assertTrue(later["acquired"])

    def test_notification_retries_three_times_then_requests_internal_human_review(self) -> None:
        """功能：验证“notification retries three times then requests internal human review”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        class FailingSupplierFeishu(FakeFeishu):
            def __init__(self) -> None:
                """功能：执行“  init  ”对应的既有处理步骤，不改变调用约定。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
                super().__init__()
                self.supplier_attempts = 0

            def reply_in_topic(self, message_id: str, text: str) -> dict[str, str]:
                """功能：执行“reply in topic”对应的既有处理步骤，不改变调用约定。

关键参数：self、message_id、text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
                # 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
                if message_id == "supplier-root":
                    self.supplier_attempts += 1
                    raise RuntimeError("temporary Feishu failure")
                return super().reply_in_topic(message_id, text)

        feishu = FailingSupplierFeishu()
        ledger = FakeTable()
        ledger.create_record({"询价ID": "T-retry", "topic_binding_json": {"internal_topic": {"chat_id": "internal", "root_message_id": "internal-root"}}})
        result = deliver_notification(
            clients={"main_table": FakeTable(feishu=feishu), "runtime_ledger": ledger},
            inquiry_id="T-retry", source_message_id="supplier-message", target_chat_id="ups", root_message_id="supplier-root",
            purpose="supplier_ack", supplier="UPS", facts={},
        )
        task = prepare_outbox_task(task_key="runtime_notice:T-retry:supplier-message:supplier_ack:ups:supplier-root", inquiry_id="T-retry", source_message_id="supplier-message", target_chat_id="ups", root_message_id="supplier-root", purpose="supplier_ack", payload={"text": "ignored"})
        self.assertEqual(feishu.supplier_attempts, 4)
        self.assertEqual(task["status"], "HUMAN_REQUIRED")
        self.assertEqual(task["attempts"], 4)
        self.assertEqual(result["reason"], "delivery_human_required")
        self.assertTrue(result["human_notice"]["ok"])
        self.assertEqual(feishu.topic_replies[-1][0], "internal-root")
        self.assertIn("连续投递 4 次失败", feishu.topic_replies[-1][1])

    def test_notification_keeps_sent_outbox_state_when_audit_write_fails_after_delivery(self) -> None:
        """功能：验证“notification keeps sent outbox state when audit write fails after delivery”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        class FailingNoticeLedger(FakeTable):
            def create_record(self, fields: dict) -> dict:
                """功能：执行“create record”对应的既有处理步骤，不改变调用约定。

关键参数：self、fields；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
                # 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
                if fields.get("处理阶段") == "Runtime模板投递":
                    raise RuntimeError("ledger write unavailable")
                return super().create_record(fields)

        feishu = FakeFeishu()
        ledger = FailingNoticeLedger()
        first = deliver_notification(
            clients={"main_table": FakeTable(feishu=feishu), "runtime_ledger": ledger},
            inquiry_id="T-sent", source_message_id="source", target_chat_id="internal", root_message_id="internal-root",
            purpose="supplier_ack", facts={},
        )
        second = deliver_notification(
            clients={"main_table": FakeTable(feishu=feishu), "runtime_ledger": ledger},
            inquiry_id="T-sent", source_message_id="source", target_chat_id="internal", root_message_id="internal-root",
            purpose="supplier_ack", facts={},
        )
        self.assertTrue(first["ok"])
        self.assertTrue(first["storage_degraded"])
        self.assertTrue(second["idempotent"])
        self.assertEqual(len(feishu.topic_replies), 1)

    def test_partial_supplier_fanout_keeps_delivered_branch_routable_without_duplicate_roots(self) -> None:
        """功能：验证“partial supplier fanout keeps delivered branch routable without duplicate roots”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        class FailingSecondSupplierFeishu(FakeFeishu):
            def create_topic(self, chat_id: str, text: str) -> dict[str, str]:
                """功能：执行“create topic”对应的既有处理步骤，不改变调用约定。

关键参数：self、chat_id、text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
                # 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
                if chat_id == "dhl":
                    raise RuntimeError("DHL unavailable")
                return super().create_topic(chat_id, text)

        feishu = FailingSecondSupplierFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), SQLiteRuntimeLedger()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups", "DHL": "dhl"}, "supplier_chat_modes": {}}, "defaults": {"currency": "CNY", "quote_window_hours": 24}}
        payload = json.dumps({**parsed_inquiry(), "requested_suppliers": ["UPS", "DHL"]})
        first = create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=payload)
        self.assertFalse(first["ok"])
        self.assertEqual(len(main.rows), 1)
        self.assertEqual(len(feishu.topic_creations), 1)
        self.assertEqual(TopicRoutingService(ledger, config).resolve(InboundTopic("ups", "topic-1")).route, "supplier_reply")
        second = create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=payload)
        self.assertFalse(second["ok"])
        self.assertEqual(len(main.rows), 1)
        self.assertEqual(len(feishu.topic_creations), 1)
        plan = shadow_sqlite.inquiry_fanout_plan("create_topic:internal:internal-topic")
        self.assertEqual(next(task for task in plan["tasks"] if task["supplier"] == "DHL")["status"], "HUMAN_REQUIRED")

    def test_branch_analysis_storage_failure_does_not_discard_confirmed_quote(self) -> None:
        """功能：验证“branch analysis storage failure does not discard confirmed quote”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "defaults": {"currency": "CNY", "quote_window_hours": 24}}
        create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=json.dumps(parsed_inquiry()))
        with mock.patch("logistics_v2.supplier_reply.record_branch_analysis", return_value=False):
            result = record_supplier_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="ups", topic_id="topic-1", message_id="quote", sender_id="supplier", sender_name="UPS", raw_text="报价 1000，10 天", parsed_json=json.dumps({"total_price": 1000, "transit_days": 10, "currency": "CNY", "shipping_method": "空派"}))
        self.assertTrue(result["ok"])
        self.assertTrue(result["storage_degraded"])
        self.assertEqual(supplier.find_one_by_field("供应商名称", "UPS")["fields"]["报价状态"], "已报价")

    def test_process_inbound_topic_rejects_changed_direct_ingress_content_before_creation(self) -> None:
        """功能：验证“process inbound topic rejects changed direct ingress content before creation”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        raw_text = "新询价\n1126"
        args = type("Args", (), {
            "chat_id": "internal", "topic_id": "internal-topic", "message_id": "root",
            "sender_id": "employee", "sender_name": "员工", "raw_text": raw_text,
            "raw_text_byte_length": str(len(raw_text.encode("utf-8"))),
            "raw_text_sha256": hashlib.sha256("新询价".encode("utf-8")).hexdigest(),
            "raw_text_last_nonempty_line": "1126",
            "parsed_json": json.dumps(parsed_inquiry()),
        })()
        config = {"groups": {"internals": ["internal"], "suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}}

        result = handle_inquiry_v4._process_inbound_topic(args, config, {"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger})

        self.assertFalse(result["ok"])
        self.assertTrue(result["ignored"])
        self.assertEqual(result["reason"], "inbound_content_integrity_failed")
        self.assertEqual(main.rows, [])
        self.assertEqual(feishu.topic_creations, [])
        with sqlite3.connect(Path(self.audit_directory.name) / "runtime_shadow.sqlite3") as connection:
            operation = connection.execute("SELECT operation FROM audit_events WHERE inquiry_id LIKE '_pending_%'").fetchone()[0]
        self.assertEqual(operation, "inbound_content_integrity_rejected")

    def test_transport_change_bindings_route_like_normal_inquiry_bindings(self) -> None:
        """功能：验证“transport change bindings route like normal inquiry bindings”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        ledger = FakeTable([{
            "record_id": "transport-binding",
            "fields": {
                "询价ID": "T-002", "处理阶段": "运输方式变更创建独立询价", "脚本执行状态": "success",
                "topic_binding_json": json.dumps({
                    "internal_topic": {"chat_id": "internal", "topic_id": "new-internal-topic"},
                    "supplier_topics": {"UPS": {"chat_id": "ups", "topic_id": "new-ups-topic"}},
                }),
            },
        }])
        service = TopicRoutingService(ledger)
        supplier = service.resolve(InboundTopic("ups", "new-ups-topic")).to_dict(InboundTopic("ups", "new-ups-topic"))
        internal = service.resolve(InboundTopic("internal", "new-internal-topic")).to_dict(InboundTopic("internal", "new-internal-topic"))
        self.assertEqual(supplier["route"], "supplier_reply")
        self.assertEqual(supplier["inquiry_id"], "T-002")
        self.assertEqual(internal["route"], "internal_followup")
        self.assertEqual(internal["inquiry_id"], "T-002")

    def test_bound_topic_ingress_routes_only_persisted_supplier_or_internal_topics(self) -> None:
        """功能：验证“bound topic ingress routes only persisted supplier or internal topics”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        parser = handle_inquiry_v4.build_parser()
        args = parser.parse_args([
            "record-bound-topic-reply", "--chat-id", "ups", "--topic-id", "ups-topic",
            "--message-id", "message-1", "--raw-text", "报价 100",
        ])
        feishu = FakeFeishu()
        clients = {"runtime_ledger": FakeTable(), "main_table": FakeTable(feishu=feishu), "supplier_table": FakeTable()}
        with mock.patch.multiple(
            handle_inquiry_v4,
            load_runtime_config=lambda: {}, create_table_clients=lambda _config: clients,
            record_supplier_reply=lambda **kwargs: {"ok": True, "handled": "supplier", "topic_id": kwargs["topic_id"]},
            record_internal_reply=lambda **kwargs: {"ok": True, "handled": "internal", "topic_id": kwargs["topic_id"]},
        ), mock.patch.object(TopicRoutingService, "resolve", return_value=RouteResult("supplier_reply", inquiry_id="T-001", company="UPS")):
            output = io.StringIO()
            with redirect_stdout(output):
                args.func(args)
            result = json.loads(output.getvalue())
            self.assertEqual(result["handled"], "supplier")
            self.assertEqual(result["completion_reaction"], {"ok": True, "emoji_type": "Get", "reaction_id": "reaction-1"})
            self.assertEqual(feishu.reactions, [("message-1", "Get")])
        with mock.patch.multiple(
            handle_inquiry_v4,
            load_runtime_config=lambda: {}, create_table_clients=lambda _config: clients,
            record_supplier_reply=lambda **kwargs: {"ok": True, "idempotent": True},
        ), mock.patch.object(TopicRoutingService, "resolve", return_value=RouteResult("supplier_reply", inquiry_id="T-001", company="UPS")):
            output = io.StringIO()
            with redirect_stdout(output):
                args.func(args)
            self.assertNotIn("completion_reaction", json.loads(output.getvalue()))
            self.assertEqual(feishu.reactions, [("message-1", "Get")])
        with mock.patch.multiple(
            handle_inquiry_v4,
            load_runtime_config=lambda: {}, create_table_clients=lambda _config: clients,
        ), mock.patch.object(TopicRoutingService, "resolve", return_value=RouteResult("unbound_topic")):
            output = io.StringIO()
            with redirect_stdout(output):
                args.func(args)
            self.assertEqual(json.loads(output.getvalue())["route"], "unbound_topic")

    def test_quote_rules_calculate_air_volume_weight_and_insurance(self) -> None:
        """功能：验证“quote rules calculate air volume weight and insurance”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        self.assertEqual(dimensional_weight("62*25.5*50", 1, "空派"), 13.175)
        self.assertEqual(dimensional_weight("62*25.5*50", 1, "快递"), 15.81)
        self.assertEqual(dimensional_weight("62*25.5*50", 1, "海派"), 15.81)
        total = calculate_total(quantity=1, unit_weight_kg=8.7, volume_raw="62*25.5*50", volume_cbm=None, shipping_method="空派", ticket_price=None, kg_price=80, minimum_charge=0, minimum_charge_weight_kg=None)
        self.assertEqual(total["chargeable_weight_kg"], 13.175)
        fields, missing = normalize_quote(
            parsed={"unit_price": 80, "price_unit": "kg", "insurance_fee_per_kg": 10, "customs_fee": 200, "transit_days": 10, "shipping_method": "空派"},
            inquiry=parsed_inquiry(), config={"defaults": {"currency": "CNY"}}, message_id="m", chat_id="ups", topic_id="topic", raw_text="80/KG", company="UPS",
        )
        self.assertEqual(missing, [])
        self.assertEqual(fields["保险费"], 131.75)
        self.assertEqual(fields["计算总价"], 1385.75)
        self.assertEqual(fields["标准价"], 1385.75)

    def test_supplier_explicit_volumetric_rule_overrides_transport_default(self) -> None:
        """功能：验证“supplier explicit volumetric rule overrides transport default”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        self.assertEqual(dimensional_weight("100*100*100", 1, "海派"), 200)
        self.assertEqual(
            dimensional_weight("100*100*100", 1, "海派", volumetric_kg_per_cbm=167),
            167,
        )
        self.assertAlmostEqual(
            dimensional_weight("100*100*100", 1, "海派", volumetric_divisor=6000),
            166.6666666667,
        )
        inquiry = {**parsed_inquiry(), "quantity": 1, "weight_kg": 15, "volume_raw": "100*100*100", "shipping_method": "海派"}
        fields, missing = normalize_quote(
            parsed={
                "unit_price": 1.5,
                "price_unit": "kg",
                "min_charge": 350,
                "delivery_fee": 500,
                "customs_fee": 200,
                "other_fee": 200,
                "transit_days": 10,
                "volumetric_kg_per_cbm": 167,
            },
            inquiry=inquiry, config={"defaults": {"currency": "CNY"}}, message_id="volumetric", chat_id="supplier", topic_id="topic", raw_text="过港￥1.5/KG（方数1:167 取大为计费重） 低消￥350", company="111",
        )
        self.assertEqual(missing, [])
        self.assertEqual(fields["每方折算KG"], 167)
        self.assertEqual(fields["抛重系数"], "")
        self.assertEqual(fields["计费重量"], 167)
        self.assertEqual(fields["计算总价"], 1250.0)
        self.assertEqual(fields["计算过程摘要"]["volumetric_rule"], {"source": "supplier_kg_per_cbm", "divisor": 5988.023952, "kg_per_cbm": 167.0})

    def test_supplier_parser_keeps_only_explicit_volumetric_rule(self) -> None:
        """功能：验证“supplier parser keeps only explicit volumetric rule”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        captured: dict[str, object] = {}

        def fake_parser(system: str, payload: dict[str, object], **_: object) -> dict[str, object]:
            """功能：执行“fake parser”对应的既有处理步骤，不改变调用约定。

关键参数：system、payload、**_；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            captured["system"] = system
            captured["payload"] = payload
            return {"unit_price": 1.5, "price_unit": "kg", "volumetric_kg_per_cbm": 167}

        with mock.patch.object(llm_parser, "_chat_json", side_effect=fake_parser):
            parsed = llm_parser.parse_supplier_reply("方数1:167 取大为计费重，1.5/KG")
        self.assertEqual(parsed["volumetric_kg_per_cbm"], 167)
        self.assertIn("只有供应商原话明确给出抛重规则", str(captured["system"]))

    def test_standard_price_is_per_unit_while_calculated_total_stays_per_order(self) -> None:
        """功能：验证“standard price is per unit while calculated total stays per order”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        inquiry = {**parsed_inquiry(), "quantity": 2}
        fields, missing = normalize_quote(
            parsed={"total_price": 2000, "currency": "CNY", "transit_days": 10},
            inquiry=inquiry, config={"defaults": {"currency": "CNY"}},
            message_id="two-units", chat_id="ups", topic_id="topic", raw_text="整票 2000，10天", company="UPS",
        )
        self.assertEqual(missing, [])
        self.assertEqual(fields["计算总价"], 2000.0)
        self.assertEqual(fields["标准价"], 1000.0)
        self.assertEqual(fields["标准价口径"], "单件")

        history = [{"fields": {"询价ID": "old", "供应商名称": "UPS", "目的地国家代码": "MEX", "运输方式": "空派", "数量": "2台", "标准价": 2000, "是否异常": "无", "供应商回复消息ID": "old-message"}}]
        anomaly = detect_price_anomaly(history, {"询价ID": "new", "供应商名称": "UPS", "目的地国家代码": "MEX", "运输方式": "空派", "标准价": 1000, "报价类型": "标准报价", "供应商回复消息ID": "new-message"}, quantity_by_inquiry={"old": 2})
        self.assertFalse(anomaly["is_anomaly"])

    def test_price_recommendation_uses_order_total_not_standard_price(self) -> None:
        """功能：验证“price recommendation uses order total not standard price”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        updates = _main_updates([
            {"fields": {"供应商名称": "111", "报价状态": "已报价", "计算总价": "1250", "标准价": "416.67", "是否异常": "无", "时效": "10天"}},
            {"fields": {"供应商名称": "222", "报价状态": "已报价", "计算总价": "1300", "标准价": "433.33", "是否异常": "无", "时效": "16天"}},
        ], 2)
        self.assertEqual(updates["价格推荐"], "111 1250 RMB")
        self.assertEqual(updates["时效推荐"], "111：10天")

    def test_timeout_closure_is_not_reported_as_all_supplier_replies(self) -> None:
        """功能：验证“timeout closure is not reported as all supplier replies”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        updates = _main_updates([
            {"fields": {"供应商名称": "UPS", "报价状态": "已报价", "计算总价": "1000", "是否异常": "否", "时效": "10天"}},
            {"fields": {"供应商名称": "DHL", "报价状态": "供应商未回复", "供应商状态码": "TIMEOUT"}},
        ], 2)
        self.assertEqual(updates["进度"], "已回复 1/2，已超时 1")
        self.assertEqual(updates["状态"], "已收口")
        self.assertEqual(updates["订单阶段"], "ALL_CLOSED")
        self.assertIn("按超时收口", updates["订单状态说明"])
        message = notification_text("internal_supplier_update", {
            "inquiry_id": "T-001", "supplier": "UPS", "main_status": updates["状态"],
            "main_progress": updates["进度"], "price_recommendation": updates["价格推荐"],
        })
        self.assertIn("已按超时收口（已回复 1/2，已超时 1）", message)
        self.assertNotIn("全部供应商回复已收齐", message)
        pending = _main_updates([
            {"fields": {"供应商名称": "UPS", "报价状态": "已报价", "计算总价": "1000", "是否异常": "否", "时效": "10天"}},
            {"fields": {"供应商名称": "DHL", "报价状态": "供应商未回复", "供应商状态码": "PENDING"}},
        ], 2)
        self.assertEqual(pending["状态"], "未完成")
        self.assertEqual(pending["进度"], "已回复 1/2，已超时 0")

    def test_deadline_starts_when_each_supplier_root_is_delivered(self) -> None:
        """功能：验证“deadline starts when each supplier root is delivered”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {
            "group_config_status": {"source": "bitable"},
            "groups": {"suppliers": {"UPS": "ups", "DHL": "dhl"}, "supplier_chat_modes": {}},
            "defaults": {"currency": "CNY", "quote_window_hours": 24},
        }
        created_at = datetime(2026, 7, 21, 9, 0, tzinfo=ZoneInfo("Asia/Shanghai"))
        delivered_at = created_at + timedelta(hours=2)
        with mock.patch("logistics_v2.create_inquiry._now", side_effect=[created_at, created_at, delivered_at, delivered_at]):
            created = create_inquiry(
                clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
                chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工",
                raw_text="ignored", parsed_json=json.dumps({**parsed_inquiry(), "requested_suppliers": ["UPS", "DHL"]}),
            )
        bindings = json.loads(ledger.rows[0]["fields"]["topic_binding_json"])
        self.assertEqual(bindings["supplier_topics"]["UPS"]["delivered_at"], delivered_at.isoformat())
        self.assertEqual(bindings["supplier_topics"]["UPS"]["reply_deadline_at"], (delivered_at + timedelta(hours=24)).isoformat())
        self.assertEqual(main.rows[0]["fields"]["发起时间"], "2026/07/21")
        self.assertEqual(main.rows[0]["fields"]["发起具体时间"], "09:00")
        self.assertEqual(main.rows[0]["fields"]["截止时间"], "2026/07/22")
        self.assertEqual(main.rows[0]["fields"]["截止具体时间"], "11:00")

        record_supplier_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="ups", topic_id=bindings["supplier_topics"]["UPS"]["topic_id"], message_id="ups-quote", sender_id="supplier", sender_name="UPS",
            raw_text="报价 1000，10 天", parsed_json=json.dumps({"total_price": 1000, "transit_days": 10, "currency": "CNY", "shipping_method": "空派"}),
        )
        before_delivery_deadline = process_deadlines(
            {"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config,
            now=created_at + timedelta(hours=25),
        )
        self.assertEqual(before_delivery_deadline["processed_count"], 0)
        after_delivery_deadline = process_deadlines(
            {"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config,
            now=delivered_at + timedelta(hours=25),
        )
        self.assertEqual(after_delivery_deadline["processed_count"], 1)
        self.assertEqual(main.rows[0]["fields"]["进度"], "已回复 1/2，已超时 1")
        self.assertEqual(main.rows[0]["fields"]["状态"], "已收口")
        self.assertEqual(main.rows[0]["fields"]["订单阶段"], "ALL_CLOSED")
        self.assertEqual(supplier.find_one_by_field("供应商名称", "DHL")["fields"]["供应商状态码"], "TIMEOUT")

    def test_partial_supplier_receives_one_extension_before_timeout(self) -> None:
        """功能：验证“partial supplier receives one extension before timeout”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        deadline = datetime(2026, 7, 22, 9, 0, tzinfo=ZoneInfo("Asia/Shanghai"))
        main = FakeTable([{"record_id": "main", "fields": {"id": "T-001", "状态": "未完成", "截止时间": "2026.7.22-9:00AM"}}], feishu=FakeFeishu())
        supplier = FakeTable([{"record_id": "partial", "fields": {"询价ID": "T-001", "供应商名称": "UPS", "报价状态": "部分报价", "供应商状态码": "PENDING"}}])
        ledger = FakeTable([{"record_id": "binding", "fields": {"询价ID": "T-001", "topic_binding_json": json.dumps({"supplier_topics": {"UPS": {"chat_id": "ups", "topic_id": "ups-topic", "reply_deadline_at": deadline.isoformat()}}})}}])
        clients = {"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}
        first = process_deadlines(clients, {"defaults": {"quote_window_hours": 24}}, now=deadline + timedelta(minutes=1))
        self.assertEqual(first["processed"][0]["supplier_actions"][0]["action"], "extend_deadline")
        self.assertEqual(supplier.rows[0]["fields"]["报价状态"], "部分报价")
        extended = json.loads(ledger.rows[0]["fields"]["topic_binding_json"])["supplier_topics"]["UPS"]
        self.assertIn("partial_deadline_extended_at", extended)
        second = process_deadlines(clients, {"defaults": {"quote_window_hours": 24}}, now=datetime.fromisoformat(extended["reply_deadline_at"]) + timedelta(minutes=1))
        self.assertEqual(second["processed"][0]["supplier_actions"][0]["action"], "partial_timeout")
        self.assertEqual(supplier.rows[0]["fields"]["报价状态"], "部分回复超时")

    def test_transit_time_range_is_preserved_and_ranked_by_its_latest_day(self) -> None:
        """功能：验证“transit time range is preserved and ranked by its latest day”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        fields, missing = normalize_quote(
            parsed={"total_price": 1000, "currency": "CNY", "transit_days": 10},
            inquiry=parsed_inquiry(), config={"defaults": {"currency": "CNY"}},
            message_id="range", chat_id="ups", topic_id="topic", raw_text="报价 1000，时效 10-12天", company="UPS",
        )
        self.assertEqual(missing, [])
        self.assertEqual(fields["时效"], "10-12天")
        self.assertEqual(normalize_transit_time("10～12天"), "10-12天")
        self.assertEqual(transit_time_sort_days("10-12天"), 12)
        self.assertEqual(normalize_transit_time("20号前到", reference_date=date(2026, 7, 14)), "6天")
        self.assertEqual(normalize_transit_time("10号到", reference_date=date(2026, 7, 14)), "27天")
        date_deadline_updates = _main_updates([
            {"fields": {"供应商名称": "日期方案", "报价状态": "已报价", "计算总价": "1000", "标准价": "1000", "是否异常": "否", "时效": "6天"}},
            {"fields": {"供应商名称": "区间方案", "报价状态": "已报价", "计算总价": "1100", "标准价": "1100", "是否异常": "否", "时效": "5-10天"}},
        ], 2)
        self.assertEqual(date_deadline_updates["时效推荐"], "日期方案：6天")
        updates = _main_updates([
            {"fields": {"供应商名称": "UPS", "报价状态": "已报价", "计算总价": "1000", "标准价": "1000", "是否异常": "否", "时效": "10-12天"}},
            {"fields": {"供应商名称": "DHL", "报价状态": "已报价", "计算总价": "1100", "标准价": "1100", "是否异常": "否", "时效": "11天"}},
        ], 2)
        self.assertEqual(updates["时效推荐"], "DHL：11天")
        dated, dated_missing = normalize_quote(
            parsed={"total_price": 1000, "currency": "CNY"}, inquiry=parsed_inquiry(), config={"defaults": {"currency": "CNY"}},
            message_id="dated", chat_id="ups", topic_id="topic", raw_text="15号，3天内到，报价 1000", company="UPS",
        )
        self.assertEqual(dated_missing, [])
        self.assertEqual(dated["时效"], "3天")

    def test_price_range_is_not_silently_used_as_a_quote(self) -> None:
        """功能：验证“price range is not silently used as a quote”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        fields, missing = normalize_quote(
            parsed={"total_price": "100-200", "currency": "CNY", "transit_days": 10}, inquiry=parsed_inquiry(),
            config={"defaults": {"currency": "CNY"}}, message_id="range-price", chat_id="ups", topic_id="topic", raw_text="报价100-200元，10天", company="UPS",
        )
        self.assertIn("报价范围需明确", missing)
        self.assertEqual(fields["报价状态"], "部分报价")
        self.assertEqual(fields["计算总价"], "")

    def test_dhl_and_ups_are_carriers_not_express_and_segmented_quote_uses_kg_price(self) -> None:
        """功能：验证“dhl and ups are carriers not express and segmented quote uses kg price”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        dhl, _ = normalize_quote(
            parsed={"carrier": "DHL", "shipping_method": "DHL", "total_price": 800, "currency": "CNY"}, inquiry=parsed_inquiry(), config={"defaults": {"currency": "CNY"}}, message_id="dhl", chat_id="dhl", topic_id="topic", raw_text="DHL 报价 800", company="DHL",
        )
        ups, missing = normalize_quote(
            parsed={"carrier": "UPS", "pricing_mode": "kg_or_cbm_max", "kg_unit_price": 80, "cbm_unit_price": 1200, "transit_days": 8, "currency": "CNY"}, inquiry=parsed_inquiry(), config={"defaults": {"currency": "CNY"}}, message_id="ups", chat_id="ups", topic_id="topic", raw_text="UPS 80/kg 或 1200/cbm", company="UPS",
        )
        self.assertEqual(dhl["物流公司"], "DHL")
        self.assertEqual(dhl["运输方式"], "空派")
        self.assertEqual(ups["报价状态"], "已报价")
        self.assertEqual(missing, [])
        self.assertEqual(ups["报价单价"], 80)

    def test_history_kg_unit_price_is_normalized_as_a_standard_kg_quote(self) -> None:
        """功能：验证“history kg unit price is normalized as a standard kg quote”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        inquiry = {**parsed_inquiry(), "weight_kg": 7.01, "volume_raw": "50.06*26*41.5", "shipping_method": "海派"}
        fields, missing = normalize_quote(
            parsed={
                "carrier": "DHL", "service_name": "墨西哥海派专线", "shipping_method": "海派",
                "pricing_mode": "weight_based", "kg_unit_price": 400, "currency": "CNY",
                "transit_days": "30号之前到", "insurance_fee": 200, "min_charge": 400,
                "volumetric_divisor": 5000,
            },
            inquiry=inquiry, config={"defaults": {"currency": "CNY"}}, message_id="history-kg", chat_id="dhl", topic_id="topic",
            raw_text="走DHL墨西哥海派专线，400/KG，体积除以5000，保险200，低消400", company="DHL",
            reference_date=date(2026, 7, 20),
        )
        self.assertEqual(missing, [])
        self.assertEqual(fields["报价状态"], "已报价")
        self.assertEqual(fields["报价单价"], 400)
        self.assertEqual(fields["报价单位"], "kg")
        self.assertEqual(fields["时效"], "10天")
        self.assertEqual(fields["计算总价"], 4521.18)

    def test_history_parser_prompt_requires_matching_the_destination_zip_quote_tier(self) -> None:
        """功能：验证“history parser prompt requires matching the destination zip quote tier”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        captured: dict[str, object] = {}
        raw_text = (
            "美国空派特快线-A-深圳（7-9开头邮编）：RMB 67/KG，10-12自然日\n"
            "美国空派特快线-B-深圳（0-6开头邮编）：RMB 68/KG，12-15自然日"
        )

        def fake_qwen(system: str, payload: dict[str, object], **_: object) -> dict[str, object]:
            """功能：执行“fake qwen”对应的既有处理步骤，不改变调用约定。

关键参数：system、payload、**_；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            captured["system"] = system
            captured["payload"] = payload
            return {
                "supplier_name": "222",
                "current_quote": {"service_name": "美国空派特快线-B-深圳", "freight_pricing_basis": "per_kg", "freight_amount": 68, "freight_currency": "CNY", "transit_days": "12-15", "requirement_confirmation": "not_applicable"},
                "latest_event": {"type": "quote_update", "changed_fields": ["freight_amount"], "question_text": None},
            }

        with mock.patch.object(llm_parser, "_chat_json", side_effect=fake_qwen):
            parsed, _analysis = llm_parser.parse_supplier_branch_history(
                "222", [{"name": "222", "content": raw_text}], raw_text,
                inquiry_context={"clean_inquiry_text": "Monroe Township NJ 08831\n美国\n空派", "shipping_method": "空派"},
            )
        self.assertIn("目的地邮编", str(captured["system"]))
        self.assertIn("只有当供应商明确按目的地邮编", str(captured["system"]))
        self.assertIn("其他报价不需要邮编", str(captured["system"]))
        self.assertIn("不能因为它排在第一行就选第一档", str(captured["system"]))
        self.assertIn("08831", str(captured["system"]))
        self.assertIn("必须选择68/KG", str(captured["system"]))
        self.assertEqual(parsed["kg_unit_price"], 68)
        self.assertEqual(parsed["transit_days"], "12-15")
        self.assertEqual(parsed["service_name"], "美国空派特快线-B-深圳")

    def test_supplier_branch_history_accepts_blank_supplier_name_from_model(self) -> None:
        captured: dict[str, object] = {}

        def fake_parser(system: str, payload: dict[str, object], **_: object) -> dict[str, object]:
            captured["system"] = system
            captured["payload"] = payload
            return {
                "supplier_name": "",
                "current_quote": {
                    "freight_pricing_basis": "per_kg",
                    "freight_amount": 8,
                    "freight_currency": "USD",
                    "minimum_charge_weight_kg": 21,
                    "delivery_fee_amount": 50,
                    "delivery_fee_currency": "CNY",
                    "customs_fee_amount": 350,
                    "customs_fee_currency": "CNY",
                    "transit_days": 10,
                    "requirement_confirmation": "not_applicable",
                },
                "latest_event": {"type": "quote_update", "changed_fields": ["freight_amount"], "question_text": None},
            }

        with mock.patch.object(llm_parser, "_chat_json", side_effect=fake_parser):
            parsed, analysis = llm_parser.parse_supplier_branch_history(
                "333",
                [{"name": "333", "content": "可否提供服务：可以\n报价：8USD/kg，最低21kg，偏远配送50，报关350\n时效：10"}],
                "可否提供服务：可以\n报价：8USD/kg，最低21kg，偏远配送50，报关350\n时效：10",
                {"shipping_method": "空派"},
            )
        self.assertEqual(analysis["parser_status"], "ok")
        self.assertEqual(analysis["supplier_name"], "333")
        self.assertEqual(parsed["kg_unit_price"], 8)
        self.assertEqual(parsed["minimum_charge_weight_kg"], 21)
        self.assertEqual(parsed["delivery_fee"], 50)
        self.assertEqual(parsed["customs_fee"], 350)
        self.assertIn("当前供应商名称来自 user payload", str(captured["system"]))
        self.assertEqual(captured["payload"]["supplier_name"], "333")

    def test_supplier_branch_history_rejects_wrong_nonblank_supplier_name(self) -> None:
        def fake_parser(system: str, payload: dict[str, object], **_: object) -> dict[str, object]:
            return {
                "supplier_name": "UPS",
                "current_quote": {"freight_pricing_basis": "unknown", "requirement_confirmation": "not_applicable"},
                "latest_event": {"type": "no_business_fact", "changed_fields": [], "question_text": None},
            }

        with mock.patch.object(llm_parser, "_chat_json", side_effect=fake_parser):
            parsed, analysis = llm_parser.parse_supplier_branch_history(
                "333", [{"name": "333", "content": "报价8USD/kg"}], "报价8USD/kg", {"shipping_method": "空派"},
            )
        self.assertEqual(parsed["parser_status"], "needs_human")
        self.assertEqual(parsed["parser_error"], "supplier_name_mismatch")
        self.assertEqual(analysis["parser_error"], "supplier_name_mismatch")

    def test_express_service_wording_keeps_the_requested_transport_method(self) -> None:
        """功能：验证“express service wording keeps the requested transport method”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        fields, missing = normalize_quote(
            parsed={"carrier": "FedEx", "shipping_method": "快递", "is_alternative": True, "unit_price": 100, "price_unit": "kg", "delivery_fee": 200, "transit_days": 10, "currency": "CNY"},
            inquiry=parsed_inquiry(), config={"defaults": {"currency": "CNY"}}, message_id="fedex", chat_id="fedex", topic_id="topic", raw_text="100/KG 走联邦快递 派送费200", company="FedEx",
        )
        self.assertEqual(missing, [])
        self.assertEqual(fields["物流公司"], "FedEx")
        self.assertEqual(fields["运输方式"], "快递")
        self.assertEqual(fields["报价类型"], "运输方式变更")
        self.assertEqual(fields["是否运输方式变更"], "是")
        self.assertEqual(fields["供应商建议运输方式"], "快递")
        self.assertEqual(fields["计费重量"], 15.81)
        self.assertEqual(fields["计算总价"], 1781.0)

    def test_service_name_does_not_create_transport_change_or_change_volume_rule(self) -> None:
        """功能：验证“service name does not create transport change or change volume rule”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        inquiry = {**parsed_inquiry(), "quantity": 2, "weight_kg": 8.495, "volume_raw": "61.5*24.7*48.7", "shipping_method": "空派"}
        fields, missing = normalize_quote(
            parsed={"shipping_method": "空派", "service_name": "空派特快线", "is_alternative": False, "unit_price": 71, "price_unit": "kg", "customs_fee": 350, "minimum_charge_weight_kg": 12, "transit_days": "12-15", "currency": "CNY"},
            inquiry=inquiry, config={"defaults": {"currency": "CNY"}}, message_id="service-name", chat_id="222", topic_id="topic", raw_text="美国空派特快线-B-深圳 71/KG+报关费350", company="222",
        )
        self.assertEqual(missing, [])
        self.assertEqual(fields["运输方式"], "空派")
        self.assertEqual(fields["渠道名称"], "空派特快线")
        self.assertEqual(fields["是否运输方式变更"], "否")
        self.assertEqual(fields["报价类型"], "标准报价")
        self.assertEqual(fields["计费重量"], 24.659)
        self.assertEqual(fields["计算总价"], 2100.81)

    def test_supplier_parser_separates_service_name_from_transport_method(self) -> None:
        """功能：验证“supplier parser separates service name from transport method”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        captured: dict[str, object] = {}

        def fake_parser(system: str, payload: dict[str, object], **_: object) -> dict[str, object]:
            """功能：执行“fake parser”对应的既有处理步骤，不改变调用约定。

关键参数：system、payload、**_；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            captured["system"] = system
            captured["payload"] = payload
            return {"shipping_method": "空派", "service_name": "空派特快线", "is_alternative": False, "unit_price": 71, "price_unit": "kg"}

        with mock.patch.object(llm_parser, "_chat_json", side_effect=fake_parser):
            parsed = llm_parser.parse_supplier_reply("美国空派特快线-B-深圳 71/KG", inquiry_context={"shipping_method": "空派"})
        self.assertEqual(parsed["shipping_method"], "空派")
        self.assertEqual(parsed["service_name"], "空派特快线")
        self.assertFalse(parsed.get("is_alternative"))
        self.assertIn("服务/渠道名另放 service_name", str(captured["system"]))

    def test_unproven_carrier_label_is_removed_and_logistics_company_can_be_empty(self) -> None:
        """功能：验证“unproven carrier label is removed and logistics company can be empty”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        raw_text = "美国空派特快线-B-深圳\nRMB 71/KG，时效12-15天"
        with mock.patch.object(llm_parser, "_chat_json", return_value={
            "carrier": "供应商B", "service_name": "美国空派特快线-B-深圳",
            "unit_price": 71, "price_unit": "kg", "transit_days": "12-15", "currency": "CNY",
        }):
            parsed = llm_parser.parse_supplier_reply(raw_text, inquiry_context={"shipping_method": "空派"})
        self.assertNotIn("carrier", parsed)
        fields, missing = normalize_quote(
            parsed=parsed, inquiry=parsed_inquiry(), config={"defaults": {"currency": "CNY"}},
            message_id="unproven-carrier", chat_id="dhl", topic_id="topic", raw_text=raw_text, company="DHL",
        )
        self.assertEqual(missing, [])
        self.assertEqual(fields["物流公司"], "")
        self.assertEqual(fields["渠道名称"], "美国空派特快线-B-深圳")

    def test_supplier_parser_prompt_requires_attached_brand_ticket_price_to_be_a_total(self) -> None:
        """功能：验证“supplier parser prompt requires attached brand ticket price to be a total”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        raw_text = "香港DHL1885 关税预付手续费150 押金收申报的30%最低1000 报关费350"
        captured: dict[str, object] = {}

        def fake_parser(system: str, payload: dict) -> dict:
            """功能：执行“fake parser”对应的既有处理步骤，不改变调用约定。

关键参数：system、payload；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            captured["system"] = system
            self.assertEqual(payload["current_message"], raw_text)
            return {
                "carrier": "DHL", "service_name": "香港DHL", "customs_fee": 350,
                "other_fee": 150, "shipping_method": "快递", "total_price": 1885,
            }

        with mock.patch.object(llm_parser, "_chat_json", side_effect=fake_parser):
            parsed = llm_parser.parse_supplier_reply(raw_text, inquiry_context={"shipping_method": "快递"})
        self.assertEqual(parsed["total_price"], 1885)
        self.assertEqual(parsed["service_name"], "香港DHL")
        self.assertIn("香港DHL1885", str(captured["system"]))
        self.assertIn("不能把金额吞进 service_name", str(captured["system"]))

    def test_ups_dpd_and_dhl_are_carriers_not_automatic_transport_changes(self) -> None:
        """功能：验证“ups dpd and dhl are carriers not automatic transport changes”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        for carrier in ("UPS", "DPD", "DHL", "FedEx"):
            with self.subTest(carrier=carrier), mock.patch.object(llm_parser, "_chat_json", return_value={"carrier": carrier, "unit_price": 71, "price_unit": "kg"}):
                parsed = llm_parser.parse_supplier_reply(f"{carrier} 71/KG", inquiry_context={"shipping_method": "空派"})
            self.assertEqual(parsed["carrier"], carrier)
            self.assertNotIn("shipping_method", parsed)
            self.assertNotIn("is_alternative", parsed)

    def test_supplier_name_safety_prompt_blocks_name_based_transport_inference(self) -> None:
        """功能：验证“supplier name safety prompt blocks name based transport inference”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        prompts = [
            llm_parser.SUPPLIER_SYSTEM_PROMPT,
            llm_parser.SUPPLIER_BRANCH_HISTORY_SYSTEM_PROMPT,
            llm_parser.SUPPLIER_SEMANTIC_REPAIR_PROMPT,
        ]
        for prompt in prompts:
            with self.subTest(prompt=prompt[:20]):
                self.assertIn("当前供应商名称来自 user payload", prompt)
                self.assertIn("不得根据供应商名称", prompt)
                self.assertIn("未出现明确运输方式证据", prompt)
                self.assertIn("is_alternative 必须为 false", prompt)
                self.assertIn("佳友不能自动识别成佳友海运", prompt)
                self.assertIn("佳友海运不能同时识别为佳友和佳友海运", prompt)
                self.assertIn("每个运输方式判断都必须能对应供应商原话中的明确证据片段", prompt)

    def test_supplier_currency_prompt_defaults_unmarked_prices_to_cny(self) -> None:
        """功能：验证“supplier currency prompt defaults unmarked prices to cny”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        prompts = [
            llm_parser.SUPPLIER_SYSTEM_PROMPT,
            llm_parser.SUPPLIER_BRANCH_HISTORY_SYSTEM_PROMPT,
        ]
        for prompt in prompts:
            with self.subTest(prompt=prompt[:20]):
                self.assertIn("默认币种是人民币", prompt)
                self.assertIn("一律输出 CNY", prompt)
                self.assertIn("特殊币种只作用于原文明确标注的那一个价格类型或费用项", prompt)
                self.assertIn("8USD/kg，报关350", prompt)
                self.assertIn("主运费 USD、报关费 CNY", prompt)
                self.assertIn("报价80/KG，保险10USD/KG", prompt)
                self.assertIn("主运费 CNY、保险费 USD", prompt)
                self.assertIn("不要继承上一项或下一项的特殊币种", prompt)

    def test_supplier_parser_receives_name_overlap_and_dhl_safety_rules(self) -> None:
        """功能：验证“supplier parser receives name overlap and dhl safety rules”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        captured: dict[str, object] = {}

        def fake_parser(system: str, payload: dict[str, object], **_: object) -> dict[str, object]:
            captured["system"] = system
            captured["payload"] = payload
            return {"unit_price": 71, "price_unit": "kg", "currency": "CNY"}

        with mock.patch.object(llm_parser, "_chat_json", side_effect=fake_parser):
            parsed = llm_parser.parse_supplier_reply("佳友海运 71/KG，时效12天", inquiry_context={"shipping_method": "空派"})
        self.assertEqual(parsed["unit_price"], 71)
        self.assertNotIn("shipping_method", parsed)
        self.assertNotIn("is_alternative", parsed)
        system_prompt = str(captured["system"])
        self.assertIn("佳友不能自动识别成佳友海运", system_prompt)
        self.assertIn("名称里出现“海运”", system_prompt)
        self.assertIn("DHL", system_prompt)

    def test_fedex_brand_does_not_by_itself_become_a_transport_change(self) -> None:
        """功能：验证“fedex brand does not by itself become a transport change”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        with mock.patch.object(llm_parser, "_chat_json", return_value={"carrier": "FedEx", "shipping_method": "express", "is_alternative": True, "unit_price": 100, "price_unit": "kg"}):
            parsed = llm_parser.parse_supplier_reply("100/KG 走 FedEx express", inquiry_context={"shipping_method": "空派"})
        self.assertEqual(parsed["carrier"], "FedEx")
        self.assertEqual(parsed["shipping_method"], "express")
        self.assertTrue(parsed["is_alternative"])

    def test_complete_history_parser_detects_supplier_question_and_blocks_brand_only_route_change(self) -> None:
        """功能：验证“complete history parser detects supplier question and blocks brand only route change”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        messages = [
            {"name": "客户", "content": "询价ID：T-001\n空派到美国", "kind": "outbound_inquiry"},
            {"name": "DHL", "content": "走DHL快递，300/kg", "kind": "supplier_reply"},
        ]
        with mock.patch.object(llm_parser, "_chat_json", return_value={
            "supplier_name": "DHL",
            "current_quote": {"carrier": "DHL", "service_name": "DHL快递", "shipping_method": "快递", "freight_pricing_basis": "per_kg", "freight_amount": 300, "freight_currency": "CNY", "is_alternative": True, "requirement_confirmation": "not_applicable"},
            "latest_event": {"type": "quote_update", "changed_fields": ["freight_amount"], "question_text": None},
        }):
            parsed, analysis = llm_parser.parse_supplier_branch_history("DHL", messages, "走DHL快递，300/kg", {"shipping_method": "空派"})
        self.assertEqual(analysis["parser_status"], "ok")
        self.assertEqual(parsed["carrier"], "DHL")
        self.assertEqual(parsed["shipping_method"], "快递")
        self.assertTrue(parsed["is_alternative"])
        self.assertFalse(parsed["requires_confirmation"])
        with mock.patch.object(llm_parser, "_chat_json", return_value={
            "supplier_name": "DHL", "current_quote": {"freight_pricing_basis": "unknown", "requirement_confirmation": "not_applicable"},
            "latest_event": {"type": "supplier_question", "changed_fields": [], "question_text": "有时效要求吗？"},
        }):
            question, _ = llm_parser.parse_supplier_branch_history("DHL", messages, "有时效要求吗？", {"shipping_method": "空派"})
        self.assertEqual(question["question_event"], "question_created")
        self.assertEqual(question["question_text"], "有时效要求吗？")

    def test_history_parser_contract_keeps_supplier_confirmed_requirement_for_later_quote(self) -> None:
        """功能：验证“history parser contract keeps supplier confirmed requirement for later quote”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        messages = [
            {"name": "客户", "kind": "internal_forwarded", "content": "请确认是否可以在 7 天内送达。"},
            {"name": "UPS", "kind": "supplier_reply", "content": "7天没问题"},
            {"name": "UPS", "kind": "supplier_reply", "content": "8USD/kg，最低20kg，报关350rmb"},
        ]
        contract = {
            "supplier_name": "UPS",
            "current_quote": {
                "freight_pricing_basis": "per_kg", "freight_amount": 8, "freight_currency": "USD",
                "minimum_charge_weight_kg": 20, "customs_fee_amount": 350, "customs_fee_currency": "CNY",
                "transit_days": 7, "requirement_confirmation": "confirmed",
            },
            "latest_event": {"type": "quote_update", "changed_fields": ["freight_amount", "customs_fee_amount"], "question_text": None},
        }
        with mock.patch.object(llm_parser, "_chat_json", return_value=contract) as chat:
            parsed, _ = llm_parser.parse_supplier_branch_history("UPS", messages, messages[-1]["content"], {"shipping_method": "空派"})
        self.assertEqual(parsed["kg_unit_price"], 8)
        self.assertEqual(parsed["transit_days"], 7)
        self.assertEqual(parsed["minimum_charge_weight_kg"], 20)
        self.assertEqual(parsed["customs_fee_currency"], "CNY")
        self.assertIn("requirement_confirmation=confirmed", chat.call_args.args[0])

    def test_history_parser_is_given_current_date_for_relative_delivery_time(self) -> None:
        contract = {
            "supplier_name": "UPS",
            "current_quote": {
                "freight_pricing_basis": "per_shipment", "freight_amount": 1000, "freight_currency": "CNY",
                "transit_days": 2, "requirement_confirmation": "not_applicable",
            },
            "latest_event": {"type": "quote_update", "changed_fields": ["transit_days"], "question_text": None},
        }
        context = {"shipping_method": "空派", "current_date": "2026-07-22"}
        with mock.patch.object(llm_parser, "_chat_json", return_value=contract) as chat:
            parsed, _ = llm_parser.parse_supplier_branch_history("UPS", [{"name": "UPS", "kind": "supplier_reply", "content": "这周五到"}], "这周五到", context)
        self.assertEqual(parsed["transit_days"], 2)
        self.assertEqual(chat.call_args.args[1]["inquiry_context"]["current_date"], "2026-07-22")
        self.assertIn("这周五到", chat.call_args.args[0])

    def test_supplier_route_question_becomes_a_pending_transport_change(self) -> None:
        """功能：验证“supplier route question becomes a pending transport change”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        with mock.patch.object(llm_parser, "_chat_json", return_value={"question_event": "question_created", "question_text": "陆运可以吗？", "shipping_method": "陆运", "is_alternative": True, "requires_confirmation": True}):
            parsed = llm_parser.parse_supplier_reply("陆运可以吗？", inquiry_context={"shipping_method": "空派"})
        self.assertEqual(parsed["shipping_method"], "陆运")
        self.assertTrue(parsed["is_alternative"])
        self.assertTrue(parsed["requires_confirmation"])

    def test_internal_parser_receives_only_forwarded_suppliers_and_question_targets(self) -> None:
        """功能：验证“internal parser receives only forwarded suppliers and question targets”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        captured: dict[str, object] = {}
        def fake_parser(prompt: str, payload: dict, **kwargs: object) -> dict:
            """功能：执行“fake parser”对应的既有处理步骤，不改变调用约定。

关键参数：prompt、payload、**kwargs；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            captured["prompt"] = prompt
            captured["payload"] = payload
            captured["kwargs"] = kwargs
            return {"action": "unclear", "target_supplier": "DHL", "question_event": "no_event", "confidence": "high"}
        with mock.patch.object(llm_parser, "_chat_json", side_effect=fake_parser):
            parsed = llm_parser.parse_internal_topic_reply("请 DHL 补充时效", {"forwarded_suppliers": ["UPS", "DHL"]}, [{"question_id": "q-1", "question_text": "有时效要求吗？", "supplier": "UPS"}])
        self.assertEqual(parsed["target_supplier"], "DHL")
        self.assertEqual(captured["payload"]["context"]["forwarded_suppliers"], ["UPS", "DHL"])
        self.assertEqual(captured["payload"]["pending_questions"][0]["supplier"], "UPS")
        self.assertIn("cancel_inquiry", captured["payload"]["allowed_actions"])
        self.assertIn("不能只凭“算了”", captured["prompt"])
        self.assertEqual(captured["kwargs"], {"timeout_seconds": 60, "max_attempts": 2, "providers": {"qwen", "deepseek"}, "provider_model_overrides": {"deepseek": "deepseek-v4-pro"}})

    def test_recommendation_review_action_is_removed_and_cannot_trigger_a_status_refresh(self) -> None:
        """功能：验证“recommendation review action is removed and cannot trigger a status refresh”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        action = internal_reply._normalize_followup_action(
            {"action": "review_recommendation", "confidence": "high"},
            "空派价格也太贵了", [], {}, ["222"],
        )
        self.assertEqual(action["action"], "unclear")
        captured: dict[str, object] = {}

        def fake_parser(_prompt: str, payload: dict, **_: object) -> dict:
            """功能：执行“fake parser”对应的既有处理步骤，不改变调用约定。

关键参数：_prompt、payload、**_；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            captured["payload"] = payload
            return {"action": "unclear", "question_event": "no_event", "confidence": "low"}

        with mock.patch.object(llm_parser, "_chat_json", side_effect=fake_parser):
            llm_parser.parse_internal_topic_reply("空派价格也太贵了", {"forwarded_suppliers": ["222"]})
        self.assertNotIn("review_recommendation", captured["payload"]["allowed_actions"])

    def test_llm_cancelled_inquiry_notifies_every_bound_topic_and_blocks_future_writes(self) -> None:
        """功能：验证“llm cancelled inquiry notifies every bound topic and blocks future writes”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"internals": ["internal"], "suppliers": {"UPS": "ups", "DHL": "dhl"}, "supplier_chat_modes": {}}, "defaults": {"currency": "CNY", "quote_window_hours": 24}}
        created = create_inquiry(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工",
            raw_text="ignored", parsed_json=json.dumps({**parsed_inquiry(), "requested_suppliers": ["UPS", "DHL"]}),
        )
        supplier.create_record({"询价ID": created["inquiry_id"], "供应商名称": "UPS", "报价状态": "供应商未回复", "供应商状态码": "PENDING"})
        supplier.create_record({"询价ID": created["inquiry_id"], "供应商名称": "DHL", "报价状态": "供应商未回复", "供应商状态码": "PENDING"})
        result = record_internal_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="internal", topic_id="internal-topic", message_id="cancel", sender_id="employee", sender_name="员工",
            raw_text="确认取消", parsed_json=json.dumps({"action": "cancel_inquiry", "confidence": "high", "question_event": "no_event"}),
        )
        self.assertTrue(result["ok"])
        self.assertEqual(main.rows[0]["fields"]["状态"], "已取消")
        self.assertEqual(main.rows[0]["fields"]["订单阶段"], "CANCELED")
        self.assertEqual({row["fields"]["供应商状态码"] for row in supplier.rows}, {"CANCELED"})
        self.assertEqual(len(result["deliveries"]), 3)
        self.assertTrue(any("本询价已取消" in text for _, text in feishu.topic_replies))
        self.assertEqual(sum("本次询价已取消" in text for _, text in feishu.topic_replies), 2)
        bindings = json.loads(next(row["fields"]["topic_binding_json"] for row in ledger.rows if row["fields"].get("topic_binding_json")))
        ignored = record_supplier_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="ups", topic_id=bindings["supplier_topics"]["UPS"]["topic_id"], message_id="late-quote", sender_id="supplier", sender_name="UPS",
            raw_text="报价 1000，10 天", parsed_json=json.dumps({"total_price": 1000, "transit_days": 10, "currency": "CNY", "shipping_method": "空派"}),
        )
        self.assertTrue(ignored["ignored"])
        self.assertEqual(ignored["reason"], "inquiry_cancelled")

    def test_internal_parser_receives_recent_topic_messages_for_contextual_cancellation(self) -> None:
        """功能：验证“internal parser receives recent topic messages for contextual cancellation”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        ledger = FakeTable([
            {"record_id": "old", "fields": {"询价ID": "T-001", "群类型": "内部群", "internal_topic_id": "topic", "原始消息内容": "空派价格也太贵了"}},
            {"record_id": "other", "fields": {"询价ID": "T-002", "群类型": "内部群", "internal_topic_id": "topic", "原始消息内容": "不要混入"}},
        ])
        self.assertEqual(internal_reply._recent_internal_messages(ledger, "T-001", "topic"), ["空派价格也太贵了"])

    def test_price_outlier_is_flagged_against_same_supplier_route_history(self) -> None:
        """功能：验证“price outlier is flagged against same supplier route history”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        history = [{"fields": {"询价ID": "old", "供应商名称": "UPS", "目的地国家代码": "MEX", "运输方式": "空派", "标准价": 1000, "是否异常": "无", "供应商回复消息ID": "old-message"}}]
        anomaly = detect_price_anomaly(history, {"询价ID": "new", "供应商名称": "UPS", "目的地国家代码": "MEX", "运输方式": "空派", "标准价": 1300, "报价类型": "标准报价", "供应商回复消息ID": "new-message"})
        self.assertTrue(anomaly["is_anomaly"])
        self.assertEqual(anomaly["history_inquiry_id"], "old")

    def test_sqlite_price_anomaly_baseline_is_route_scoped_and_replaces_only_after_acceptance(self) -> None:
        """功能：验证“sqlite price anomaly baseline is route scoped and replaces only after acceptance”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        baseline_quote = {"询价ID": "old", "报价ID": "old-UPS", "供应商名称": "UPS", "目的地国家代码": "MEX", "运输方式": "空派", "标准价": 1000, "报价类型": "标准报价"}
        self.assertTrue(store_price_anomaly_baseline(baseline_quote))
        incoming = {"询价ID": "new", "报价ID": "new-UPS", "供应商名称": "UPS", "目的地国家代码": "MEX", "运输方式": "空派", "标准价": 1300, "报价类型": "标准报价"}
        anomaly = detect_price_anomaly_against_baseline(incoming, price_anomaly_baseline(incoming))
        self.assertTrue(anomaly["is_anomaly"])
        self.assertEqual(anomaly["history_inquiry_id"], "old")
        self.assertEqual(price_anomaly_baseline(incoming)["standard_price"], 1000)
        self.assertTrue(store_price_anomaly_baseline(incoming))
        self.assertEqual(price_anomaly_baseline(incoming)["inquiry_id"], "new")
        other_route = {**incoming, "供应商名称": "DHL"}
        self.assertIsNone(price_anomaly_baseline(other_route))

    def test_supplier_reply_uses_sqlite_baseline_and_anomaly_does_not_replace_it(self) -> None:
        """功能：验证“supplier reply uses sqlite baseline and anomaly does not replace it”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), SQLiteRuntimeLedger()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "defaults": {"currency": "CNY", "quote_window_hours": 24}}
        first = create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-1", message_id="root-1", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=json.dumps(parsed_inquiry()))
        first_reply = record_supplier_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="ups", topic_id="topic-1", message_id="quote-1", sender_id="supplier", sender_name="UPS", raw_text="报价 1000，10天", parsed_json=json.dumps({"total_price": 1000, "transit_days": 10, "currency": "CNY", "shipping_method": "空派"}))
        second = create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-2", message_id="root-2", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=json.dumps(parsed_inquiry()))
        second_reply = record_supplier_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="ups", topic_id="topic-2", message_id="quote-2", sender_id="supplier", sender_name="UPS", raw_text="报价 1300，10天", parsed_json=json.dumps({"total_price": 1300, "transit_days": 10, "currency": "CNY", "shipping_method": "空派"}))
        self.assertTrue(first_reply["ok"])
        self.assertTrue(second_reply["ok"])
        self.assertEqual(second_reply["quote"]["是否异常"], "是")
        baseline = price_anomaly_baseline(second_reply["quote"])
        self.assertEqual(baseline["inquiry_id"], first["inquiry_id"])
        self.assertEqual(baseline["standard_price"], 1000)
        self.assertNotEqual(first["inquiry_id"], second["inquiry_id"])

    def test_create_inquiry_creates_only_fake_supplier_topic_and_binding(self) -> None:
        """功能：验证“create inquiry creates only fake supplier topic and binding”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "defaults": {"quote_window_hours": 24}}
        result = create_inquiry(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="internal", topic_id="internal-topic", message_id="internal-root", sender_id="employee", sender_name="员工",
            raw_text="ignored", parsed_json=json.dumps(parsed_inquiry()),
        )
        self.assertTrue(result["ok"])
        self.assertEqual(feishu.topic_creations[0][0], "ups")
        binding = json.loads(ledger.rows[0]["fields"]["topic_binding_json"])
        self.assertEqual(binding["supplier_topics"]["UPS"]["chat_id"], "ups")
        self.assertEqual(main.rows[0]["fields"]["状态"], "未完成")

    def test_tax_payer_is_persisted_and_visible_to_the_supplier(self) -> None:
        """功能：验证“tax payer is persisted and visible to the supplier”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        parsed = parsed_inquiry()
        result = create_inquiry(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger},
            config={"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "defaults": {"quote_window_hours": 24}},
            chat_id="internal", topic_id="internal-topic", message_id="internal-root", sender_id="employee", sender_name="员工", raw_text="税费由收货方承担", parsed_json=json.dumps(parsed),
        )
        self.assertTrue(result["ok"])
        self.assertEqual(main.rows[0]["fields"]["税费归属"], "收货方")
        self.assertIn("税费：收货方", feishu.topic_creations[0][1])

    def test_token_usage_is_mirrored_to_fake_runtime_ledger(self) -> None:
        """功能：验证“token usage is mirrored to fake runtime ledger”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        ledger = FakeTable()
        import llm_parser
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(llm_parser, "TOKEN_USAGE_PATH", Path(directory) / "usage.json"), mock.patch.object(llm_parser, "TOKEN_USAGE_LOCK_PATH", Path(directory) / "usage.lock"), runtime_ledger_token_audit(ledger, inquiry_id="T-001", message_id="m-1", chat_id="internal", stage="unit-test"):
            llm_parser._record_token_usage("system", {"task": "fake"}, "{}", {"usage": {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10}})
        record = ledger.rows[0]["fields"]
        self.assertEqual(record["处理阶段"], "LLM Token 用量")
        self.assertEqual(record["总Token"], 10)
        self.assertEqual(json.loads(record["脚本输出摘要"])["stage"], "unit-test")

    def test_supplier_question_uses_the_same_parser_result_without_a_second_llm_call(self) -> None:
        """功能：验证“supplier question uses the same parser result without a second llm call”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        with tempfile.TemporaryDirectory() as directory, mock.patch("active_inquiry_store.active_inquiry_data_path", return_value=Path(directory) / "inquiries.json"):
            result = track_supplier_question(inquiry_id="T-001", message_id="m", topic_id="supplier-topic", bindings={"internal_topic": {"chat_id": "internal", "topic_id": "internal-topic"}}, parsed={"question_event": "question_created", "question_text": "有时效要求吗？", "confidence": "llm"})
        self.assertEqual(result["event"], "question_created")
        self.assertEqual(result["question_text"], "有时效要求吗？")

    def test_unanswered_question_delivers_one_daily_template_reminder(self) -> None:
        """功能：验证“unanswered question delivers one daily template reminder”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        ledger = FakeTable()
        with tempfile.TemporaryDirectory() as directory, mock.patch("active_inquiry_store.active_inquiry_data_path", return_value=Path(directory) / "inquiries.json"):
            store = ActiveInquiryStore()
            store.refresh_context("T-001", facts={}, bindings={"internal_topic": {"chat_id": "internal", "topic_id": "internal-topic"}, "supplier_topics": {"UPS": {"chat_id": "ups", "topic_id": "ups-topic"}}}, events=[])
            question = store.create_question("T-001", question_text="交货期多久？", questioner_role="supplier", expected_responder_role="internal", question_message_id="q-message", question_topic_id="ups-topic")
            clients = {"main_table": FakeTable(feishu=FakeFeishu()), "supplier_table": FakeTable(), "runtime_ledger": ledger}
            created = datetime.fromisoformat(question["created_at"])
            result = process_deadlines(clients, {"features": {}}, now=created + timedelta(hours=25))["question_reminders"]
            again = remind_unanswered_questions(clients=clients, config={"features": {}}, now=created + timedelta(hours=25))
            repeated = process_deadlines(clients, {"features": {}}, now=created + timedelta(hours=49))["question_reminders"]
        self.assertEqual(result["reminded_count"], 1)
        self.assertEqual(again["reminded_count"], 0)
        self.assertEqual(repeated["reminded_count"], 1)
        self.assertEqual(len(ledger.rows), 4)  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。
        record = next(row["fields"] for row in ledger.rows if row["fields"].get("处理阶段") == "未回复问题提醒")
        self.assertEqual(record["未回复问题数量"], 1)
        self.assertEqual(record["未回复问题状态"], "reminder_delivered")

    def test_answered_question_is_not_reminded_again(self) -> None:
        """功能：验证“answered question is not reminded again”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        ledger = FakeTable()
        with tempfile.TemporaryDirectory() as directory, mock.patch("active_inquiry_store.active_inquiry_data_path", return_value=Path(directory) / "inquiries.json"):
            store = ActiveInquiryStore()
            store.refresh_context("T-001", facts={}, bindings={"internal_topic": {"chat_id": "internal", "topic_id": "internal-topic"}}, events=[])
            question = store.create_question("T-001", question_text="交货期？", questioner_role="supplier", expected_responder_role="internal", question_message_id="q", question_topic_id="supplier-topic")
            store.answer_question(question["question_id"], answer_text="三天", answer_message_id="a", responder_role="internal", confidence="high")
            result = process_deadlines({"main_table": FakeTable(feishu=FakeFeishu()), "supplier_table": FakeTable(), "runtime_ledger": ledger}, {"features": {}}, now=datetime.fromisoformat(question["created_at"]) + timedelta(days=2))
        self.assertEqual(result["question_reminders"]["reminded_count"], 0)

    def test_workflow_state_rejects_terminal_and_branch_regressions(self) -> None:
        with tempfile.TemporaryDirectory() as directory, mock.patch("active_inquiry_store.active_inquiry_data_path", return_value=Path(directory) / "inquiries.json"):
            store = ActiveInquiryStore()
            initial = store.initialize_workflow("T-STATE", ["UPS"])
            replied = store.transition_workflow("T-STATE", event="supplier_reply", supplier="UPS", supplier_state="REPLIED", inquiry_state="ALL_REPLIED")
            replayed = store.transition_workflow("T-STATE", event="supplier_reply_replay", supplier="UPS", supplier_state="REPLIED", inquiry_state="ALL_REPLIED")
            handed_off = store.transition_workflow("T-STATE", event="final_selection", inquiry_state="HUMAN_HANDOFF")
            rejected = store.transition_workflow("T-STATE", event="late_reply", supplier="UPS", supplier_state="PENDING", inquiry_state="QUOTING")
        self.assertEqual(initial["state"], "QUOTING")
        self.assertTrue(replied["ok"])
        self.assertEqual(replied["suppliers"]["UPS"], "REPLIED")
        self.assertEqual(replayed["revision"], replied["revision"])
        self.assertTrue(handed_off["ok"])
        self.assertFalse(rejected["ok"])
        self.assertEqual(rejected["reason"], "invalid_inquiry_transition")

    def test_workflow_projection_requires_each_revision_in_order(self) -> None:
        with tempfile.TemporaryDirectory() as directory, mock.patch("active_inquiry_store.active_inquiry_data_path", return_value=Path(directory) / "inquiries.json"):
            store = ActiveInquiryStore()
            initial = store.initialize_workflow("T-PROJECTION", ["UPS"])
            replied = store.transition_workflow("T-PROJECTION", event="supplier_reply", supplier="UPS", supplier_state="REPLIED", inquiry_state="ALL_REPLIED")
            tasks = store.pending_workflow_projections("T-PROJECTION")
            self.assertEqual([task["revision"] for task in tasks], [initial["revision"], replied["revision"]])
            self.assertFalse(store.complete_workflow_projection("T-PROJECTION", replied["revision"]))
            self.assertTrue(store.complete_workflow_projection("T-PROJECTION", initial["revision"]))
            self.assertTrue(store.complete_workflow_projection("T-PROJECTION", replied["revision"]))
            self.assertEqual(store.workflow("T-PROJECTION")["projected_revision"], replied["revision"])

    def test_workflow_projection_writes_versions_in_order_without_stale_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as directory, mock.patch("active_inquiry_store.active_inquiry_data_path", return_value=Path(directory) / "inquiries.json"):
            store = ActiveInquiryStore()
            initial = store.initialize_workflow("T-PROJECT-WRITE", ["UPS"])
            replied = store.transition_workflow("T-PROJECT-WRITE", event="supplier_reply", supplier="UPS", supplier_state="REPLIED", inquiry_state="ALL_REPLIED")
            main = FakeTable([{"record_id": "main", "fields": {"id": "T-PROJECT-WRITE"}}])
            supplier = FakeTable([{"record_id": "ups", "fields": {"询价ID": "T-PROJECT-WRITE", "供应商名称": "UPS"}}])
            result = process_workflow_projections({"main_table": main, "supplier_table": supplier})
            self.assertEqual([item["revision"] for item in result["processed"] if item.get("ok")], [initial["revision"], replied["revision"]])
            self.assertEqual(main.rows[0]["fields"]["状态投影版本"], str(replied["revision"]))
            self.assertEqual(main.rows[0]["fields"]["订单阶段"], "ALL_REPLIED")
            self.assertEqual(supplier.rows[0]["fields"]["供应商状态码"], "REPLIED")
            self.assertEqual(process_workflow_projections({"main_table": main, "supplier_table": supplier})["processed"], [])

    def test_workflow_migration_reads_legacy_bitable_once_then_uses_sqlite(self) -> None:
        with tempfile.TemporaryDirectory() as directory, mock.patch("active_inquiry_store.active_inquiry_data_path", return_value=Path(directory) / "inquiries.json"):
            main = FakeTable([{"record_id": "main", "fields": {"id": "T-MIGRATE", "订单阶段": "ALL_CLOSED"}}])
            supplier = FakeTable([{"record_id": "ups", "fields": {"询价ID": "T-MIGRATE", "供应商名称": "UPS", "供应商状态码": "TIMEOUT"}}])
            first = migrate_missing_workflow_states({"main_table": main, "supplier_table": supplier})
            second = migrate_missing_workflow_states({"main_table": main, "supplier_table": supplier})
            state = ActiveInquiryStore().workflow("T-MIGRATE")
        self.assertEqual(first["migrated"], ["T-MIGRATE"])
        self.assertEqual(second["migrated"], [])
        self.assertEqual(state["state"], "ALL_CLOSED")
        self.assertEqual(state["suppliers"]["UPS"], "TIMEOUT")

    def test_supplier_reply_updates_fake_tables_without_outbound_network(self) -> None:
        """功能：验证“supplier reply updates fake tables without outbound network”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "defaults": {"currency": "CNY", "quote_window_hours": 24}}
        create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=json.dumps(parsed_inquiry()))
        result = record_supplier_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="ups", topic_id="topic-1", message_id="supplier-reply", sender_id="supplier", sender_name="UPS", raw_text="报价 1000，10 天",
            parsed_json=json.dumps({"total_price": 1000, "transit_days": 10, "currency": "CNY", "shipping_method": "空派"}),
        )
        self.assertTrue(result["ok"])
        quote = supplier.find_one_by_field("供应商名称", "UPS")
        self.assertEqual(quote["fields"]["报价状态"], "已报价")
        self.assertEqual(main.rows[0]["fields"]["状态"], "已收齐")
        summary = feishu.topic_replies[-1][1]
        self.assertIn("计算：整票价 1000 RMB；合计 1000 RMB\n总价：1000.0 RMB", summary)
        self.assertIn("总价：1000.0 RMB", summary)
        self.assertIn("时效：10天", summary)
        self.assertIn("标准价：1000.0 RMB（无异常）", summary)
        self.assertIn("价格推荐：UPS 1000.0 RMB", summary)
        self.assertIn("时效推荐：UPS：10天", summary)

    def test_internal_supplier_update_shows_kg_price_formula_and_fees(self) -> None:
        """功能：验证“internal supplier update shows kg price formula and fees”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        message = notification_text("internal_supplier_update", {
            "inquiry_id": "T-001", "supplier": "DHL", "main_status": "未完成", "total_price": 140,
            "currency": "CNY", "unit_price": 20, "price_unit": "kg", "minimum_charge": 0,
            "calculation_summary": {
                "chargeable_weight_kg": 5, "base_total_before_fees": 100,
                "fees": {"delivery": 0, "customs": 30, "insurance": 10, "other": 0},
            },
        })
        self.assertIn("计算：5 KG × 20 RMB/KG = 100 RMB；报关费 30 RMB；保险费 10 RMB；合计 140 RMB", message)
        self.assertIn("总价：140 RMB", message)

    def test_partial_usd_quote_never_labels_raw_freight_as_rmb_total(self) -> None:
        """功能：验证“partial usd quote never labels raw freight as rmb total”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        quote, missing = normalize_quote(
            parsed={
                "kg_unit_price": 8,
                "currency": "USD",
                "minimum_charge_weight_kg": 20,
                "customs_fee": 350,
                "customs_fee_currency": "CNY",
            },
            inquiry={"quantity": 1, "weight_kg": 10.5, "volume_raw": "62.5*26.1*50.7cm", "shipping_method": "空派", "internal_requirements": {"items": [{"type": "max_transit_days", "max_transit_days": 7, "status": "active"}]}},
            config={"defaults": {"currency": "CNY", "exchange_rates_to_cny": {"USD": 6.77}}},
            message_id="m", chat_id="c", topic_id="t", raw_text="8USD/kg，最低20kg，报关350rmb", company="UPS",
        )
        self.assertEqual(missing, ["时效"])
        self.assertEqual(quote["报价状态"], "部分报价")
        self.assertEqual(quote["起重重量"], 20.0)
        self.assertEqual(quote["计算过程摘要"]["calculated_total_cny"], 1433.2)
        message = notification_text("internal_supplier_update", {
            "inquiry_id": "T-USD-PARTIAL", "supplier": "UPS", "main_status": "未完成",
            "quote_currency": quote["货币"], "total_price": quote["计算总价"],
            "unit_price": quote["报价单价"], "price_unit": quote["报价单位"],
            "ticket_price": quote["整票价"], "minimum_charge": quote["低消金额"],
            "calculation_summary": quote["计算过程摘要"], "transit": quote["时效"],
            "standard_price": quote["标准价"],
            "internal_requirements": {"items": [{"type": "max_transit_days", "max_transit_days": 7, "status": "active"}]},
        })
        self.assertIn("主运费 160 USD → 1083.2 RMB", message)
        self.assertIn("报关费 350 CNY → 350 RMB", message)
        self.assertIn("总价：待供应商确认缺失字段后生成", message)
        self.assertIn("待供应商明确确认实际时效", message)
        self.assertNotIn("总价：160 RMB", message)

    def test_quote_without_internal_transit_requirement_does_not_require_transit(self) -> None:
        fields, missing = normalize_quote(
            parsed={"unit_price": 80, "price_unit": "kg"},
            inquiry=parsed_inquiry(), config={"defaults": {"currency": "CNY"}},
            message_id="no-transit", chat_id="supplier", topic_id="topic", raw_text="80/KG", company="UPS",
        )
        self.assertNotIn("时效", missing)
        self.assertEqual(fields["报价状态"], "已报价")

    def test_partial_quote_without_internal_transit_requirement_does_not_claim_requirement_forwarded(self) -> None:
        message = notification_text("internal_supplier_update", {
            "inquiry_id": "T-NO-TRANSIT-REQ", "supplier": "UPS", "main_status": "未完成",
            "total_price": "", "transit": "", "internal_requirements": {"items": []},
        })
        self.assertNotIn("内部时效要求已转发给供应商", message)

    def test_supplier_parser_rejects_misspelled_minimum_weight_field(self) -> None:
        """功能：验证“supplier parser rejects misspelled minimum weight field”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        parsed = llm_parser._normalize_supplier_payload({"kg_unit_price": 8, "min_charge_weight_kg": 20})
        self.assertEqual(parsed["parser_status"], "needs_human")
        self.assertIn("min_charge_weight_kg", parsed["parser_error"])

    def test_latest_complete_supplier_quote_replaces_price_and_transit_time(self) -> None:
        """功能：验证“latest complete supplier quote replaces price and transit time”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "defaults": {"currency": "CNY", "quote_window_hours": 24}}
        create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=json.dumps(parsed_inquiry()))
        record_supplier_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="ups", topic_id="topic-1", message_id="first-quote", sender_id="supplier", sender_name="UPS", raw_text="报价 1000，时效 10-12天", parsed_json=json.dumps({"total_price": 1000, "transit_days": "10-12", "currency": "CNY", "shipping_method": "空派"}))
        record_supplier_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="ups", topic_id="topic-1", message_id="last-quote", sender_id="supplier", sender_name="UPS", raw_text="更新报价 1500，时效 15天", parsed_json=json.dumps({"total_price": 1500, "transit_days": 15, "currency": "CNY", "shipping_method": "空派"}))
        quote = supplier.find_one_by_field("供应商名称", "UPS")["fields"]
        self.assertEqual(quote["整票价"], "1500.0")
        self.assertEqual(quote["标准价"], "1500.0")
        self.assertEqual(quote["时效"], "15天")
        self.assertIn("报价 1000", quote["原始回复内容"])
        self.assertIn("更新报价 1500", quote["原始回复内容"])
        self.assertEqual(len(supplier.rows), 1)
        self.assertIn("总价：1500.0 RMB", feishu.topic_replies[-1][1])
        self.assertIn("时效：15天", feishu.topic_replies[-1][1])

    def test_supplier_volumetric_rule_survives_a_later_quote_supplement(self) -> None:
        """功能：验证“supplier volumetric rule survives a later quote supplement”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "defaults": {"currency": "CNY", "quote_window_hours": 24}}
        create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=json.dumps(parsed_inquiry()))
        first = record_supplier_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="ups", topic_id="topic-1", message_id="first-volumetric", sender_id="supplier", sender_name="UPS", raw_text="80/KG，方数1:167 取大", parsed_json=json.dumps({"unit_price": 80, "price_unit": "kg", "volumetric_kg_per_cbm": 167, "currency": "CNY"}),
        )
        second = record_supplier_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="ups", topic_id="topic-1", message_id="later-time", sender_id="supplier", sender_name="UPS", raw_text="时效10天", parsed_json=json.dumps({"transit_days": 10}),
        )
        quote = supplier.find_one_by_field("供应商名称", "UPS")["fields"]
        self.assertEqual(first["quote"]["每方折算KG"], 167)
        self.assertEqual(second["quote"]["每方折算KG"], 167)
        self.assertEqual(quote["每方折算KG"], "167.0")
        self.assertEqual(quote["时效"], "10天")

    def test_recommendations_appear_only_when_all_supplier_replies_are_complete(self) -> None:
        """功能：验证“recommendations appear only when all supplier replies are complete”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups", "DHL": "dhl"}, "supplier_chat_modes": {}}, "defaults": {"currency": "CNY", "quote_window_hours": 24}}
        create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=json.dumps({**parsed_inquiry(), "requested_suppliers": ["UPS", "DHL"]}))
        first = record_supplier_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="ups", topic_id="topic-1", message_id="ups-reply", sender_id="supplier", sender_name="UPS", raw_text="报价 1000，10 天", parsed_json=json.dumps({"total_price": 1000, "transit_days": 10, "currency": "CNY", "shipping_method": "空派"}))
        self.assertEqual(first["main_update"]["状态"], "未完成")
        self.assertNotIn("价格推荐：", feishu.topic_replies[-1][1])
        second = record_supplier_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="dhl", topic_id="topic-2", message_id="dhl-reply", sender_id="supplier", sender_name="DHL", raw_text="报价 900，8 天", parsed_json=json.dumps({"total_price": 900, "transit_days": 8, "currency": "CNY", "shipping_method": "空派"}))
        self.assertEqual(second["main_update"]["状态"], "已收齐")
        summary = feishu.topic_replies[-1][1]
        self.assertIn("全部供应商回复已收齐。", summary)
        self.assertIn("价格推荐：DHL 900.0 RMB", summary)
        self.assertIn("时效推荐：DHL：8天", summary)
        self.assertIn("确认选择 <供应商名称>", summary)
        self.assertIn("确认后本询价才会完成", summary)

    def test_explicit_supplier_confirmation_completes_the_inquiry_without_parser_guessing(self) -> None:
        """功能：验证“explicit supplier confirmation completes the inquiry without parser guessing”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {
            "group_config_status": {"source": "bitable"},
            "groups": {"suppliers": {"UPS": "ups", "DHL": "dhl"}, "supplier_chat_modes": {}},
            "supplier_aliases": {"供应商A": "UPS"}, "defaults": {"quote_window_hours": 24},
        }
        created = create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=json.dumps({**parsed_inquiry(), "requested_suppliers": ["UPS", "DHL"]}))
        bindings = json.loads(ledger.rows[0]["fields"]["topic_binding_json"])
        bindings["internal_topic"]["root_message_id"] = "internal-root"
        ledger.rows[0]["fields"]["topic_binding_json"] = json.dumps(bindings, ensure_ascii=False)
        supplier.create_record({"询价ID": created["inquiry_id"], "供应商名称": "UPS", "报价状态": "已报价", "标准价": 1200, "时效": "10天", "物流公司": "UPS"})
        supplier.create_record({"询价ID": created["inquiry_id"], "供应商名称": "DHL", "报价状态": "供应商未回复"})
        result = record_internal_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="internal", topic_id="internal-topic", message_id="choose-ups", sender_id="employee", sender_name="员工",
            raw_text="确认选择 供应商A", parsed_json=json.dumps({"action": "unclear", "confidence": "low"}),
        )
        self.assertTrue(result["ok"])
        self.assertEqual(result["action"], "confirm_final_supplier")
        self.assertEqual(result["company"], "UPS")
        self.assertEqual(main.rows[0]["fields"]["状态"], "已完成")
        self.assertEqual(main.rows[0]["fields"]["订单阶段"], "HUMAN_HANDOFF")
        self.assertEqual(main.rows[0]["fields"]["最终价格"], "1200")
        self.assertTrue(result["completion_delivery"]["ok"])
        self.assertEqual(feishu.topic_replies[-1][0], "internal-root")
        self.assertIn("本询价已完成，已选择最终供应商：UPS。", feishu.topic_replies[-1][1])
        self.assertIn("最终价格：1200 RMB。", feishu.topic_replies[-1][1])
        self.assertIn("最终时效：10天。", feishu.topic_replies[-1][1])
        refreshed = refresh_status({"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger})
        self.assertEqual(refreshed["skipped"], [{"inquiry_id": created["inquiry_id"], "reason": "inquiry_human_handoff"}])
        self.assertEqual(main.rows[0]["fields"]["订单阶段"], "HUMAN_HANDOFF")

    def test_terminal_supplier_reply_is_audited_without_business_write(self) -> None:
        """最终选择后，供应商新消息只能进入审计，不能改表或外发。"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "defaults": {"currency": "CNY", "quote_window_hours": 24}}
        created = create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=json.dumps(parsed_inquiry()))
        main.update_record(main.rows[0]["record_id"], {"订单阶段": "HUMAN_HANDOFF", "状态": "已完成"})
        main_before = json.loads(json.dumps(main.rows[0]["fields"], ensure_ascii=False))
        supplier_before = json.loads(json.dumps(supplier.rows, ensure_ascii=False))
        replies_before = len(feishu.topic_replies)

        with mock.patch("logistics_v2.supplier_reply.append_event") as append_audit:
            result = record_supplier_reply(
                clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
                chat_id="ups", topic_id="topic-1", message_id="late-supplier-message", sender_id="supplier", sender_name="UPS", raw_text="终态后补充报价", parsed_json=json.dumps({"total_price": 1}),
            )

        self.assertEqual(result, {"ok": True, "ignored": True, "reason": "inquiry_human_handoff", "inquiry_id": created["inquiry_id"], "company": "UPS"})
        self.assertEqual(main.rows[0]["fields"], main_before)
        self.assertEqual(supplier.rows, supplier_before)
        self.assertEqual(len(feishu.topic_replies), replies_before)
        self.assertTrue(any(row["fields"].get("处理阶段") == "人工接手订单供应商消息审计" for row in ledger.rows))
        append_audit.assert_called_once()

    def test_recovery_retries_a_failed_completion_notice_against_the_internal_root_message(self) -> None:
        """功能：验证“recovery retries a failed completion notice against the internal root message”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main = FakeTable([{"record_id": "main", "fields": {"id": "T-001", "员工确认供应商": "UPS", "最终价格": "1200", "最终时效": "10天", "最终物流公司": "UPS"}}], feishu=feishu)
        ledger = FakeTable()
        ledger.create_record({"询价ID": "T-001", "处理阶段": "内部话题建单并转发", "脚本执行状态": "success", "topic_binding_json": {"internal_topic": {"chat_id": "internal", "topic_id": "topic-id", "root_message_id": "internal-root"}}})
        ledger.create_record({"询价ID": "T-001", "消息ID": "selection", "处理阶段": "Runtime模板投递", "脚本执行状态": "failed", "脚本输出摘要": {"purpose": "internal_inquiry_completed"}})
        result = process_recovery({"main_table": main, "supplier_table": FakeTable(), "runtime_ledger": ledger}, {})
        legacy = next(item for item in result["processed"] if item.get("recovered"))
        self.assertTrue(legacy["recovered"])
        self.assertEqual(feishu.topic_replies[-1][0], "internal-root")
        self.assertIn("本询价已完成", feishu.topic_replies[-1][1])

    def test_recovery_delivers_a_pending_outbox_task_from_its_persisted_payload(self) -> None:
        """功能：验证“recovery delivers a pending outbox task from its persisted payload”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, ledger = FakeTable(feishu=feishu), FakeTable()
        prepare_outbox_task(
            task_key="runtime_notice:T-recovery:source:supplier_ack:ups:root",
            inquiry_id="T-recovery", source_message_id="source", target_chat_id="ups", root_message_id="root",
            purpose="supplier_ack", payload={"text": "已持久化的原始通知", "supplier": "UPS", "facts": {}},
        )
        result = process_recovery({"main_table": main, "supplier_table": FakeTable(), "runtime_ledger": ledger}, {})
        outbox = next(item for item in result["processed"] if item.get("kind") == "notification_outbox")
        self.assertEqual(outbox["status_before"], "PENDING")
        self.assertTrue(outbox["result"]["ok"])
        self.assertEqual(feishu.topic_replies, [("root", "已持久化的原始通知")])
        task = prepare_outbox_task(task_key="runtime_notice:T-recovery:source:supplier_ack:ups:root", inquiry_id="T-recovery", source_message_id="source", target_chat_id="ups", root_message_id="root", purpose="supplier_ack", payload={"text": "ignored"})
        self.assertEqual(task["status"], "SENT")

    def test_recovery_replays_pending_internal_action_from_saved_json_without_llm(self) -> None:
        """内部动作恢复只使用已保存 JSON，不能再次解析员工消息。"""
        ledger = FakeTable([{"record_id": "pending-action", "fields": {
            "询价ID": "T-internal-recovery", "消息ID": "confirm-message", "群ID": "internal", "internal_topic_id": "topic",
            "发送人ID": "employee", "发送人名称": "员工", "原始消息内容": "确认运输方式 DHL 海派",
            "处理阶段": "内部话题后续动作", "脚本执行状态": "FAILED", "恢复尝试次数": 1,
            "LLM输出JSON": json.dumps({"action": "confirm_transport_change", "company": "DHL", "method": "海派"}),
        }}])
        clients = {"main_table": FakeTable(feishu=FakeFeishu()), "supplier_table": FakeTable(), "runtime_ledger": ledger}
        with mock.patch("logistics_v2.operations.record_internal_reply", return_value={"ok": True, "action": "recovered"}) as replay:
            result = process_recovery(clients, {})
        self.assertEqual(result["processed"][-1]["kind"], "internal_action")
        self.assertEqual(json.loads(replay.call_args.kwargs["parsed_json"])["method"], "海派")
        self.assertEqual(replay.call_args.kwargs["_recovery_record_id"], "pending-action")

    def test_recovery_marks_stale_sending_outbox_as_uncertain_without_resending(self) -> None:
        """功能：验证“recovery marks stale sending outbox as uncertain without resending”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        prepare_outbox_task(task_key="outbox-stale", inquiry_id="T-stale", source_message_id="source", target_chat_id="ups", root_message_id="root", purpose="supplier_ack", payload={"text": "不要重发"})
        mark_outbox_sending("outbox-stale")
        task = next(item for item in shadow_sqlite.outbox_recovery_tasks(stale_sending_seconds=0) if item["task_key"] == "outbox-stale")
        self.assertEqual(task["status"], "UNCERTAIN")
        feishu = FakeFeishu()
        result = process_recovery({"main_table": FakeTable(feishu=feishu), "supplier_table": FakeTable(), "runtime_ledger": FakeTable()}, {})
        outbox = next(item for item in result["processed"] if item.get("task_key") == "outbox-stale")
        self.assertEqual(outbox["status_before"], "UNCERTAIN")
        self.assertTrue(outbox["result"]["ignored"])
        self.assertEqual(feishu.topic_replies, [])

    def test_archive_human_required_reminder_keeps_audit_and_excludes_recovery(self) -> None:
        """历史人工提醒只能显式归档，归档后不得再进入恢复或产生外发。"""
        task_key = "archive-target"
        prepare_outbox_task(
            task_key=task_key, inquiry_id="T-archive", source_message_id="source", target_chat_id="internal",
            root_message_id="root", purpose="internal_question_reminder", payload={"text": "历史提醒"},
        )
        mark_outbox_sending(task_key)
        shadow_sqlite.mark_outbox_failed(task_key, "invalid historical anchor", max_attempts=1)
        result = shadow_sqlite.archive_human_required_outbox_tasks(
            task_keys=[task_key], reason="RL-004 historical notification cleanup",
        )
        self.assertTrue(result["ok"])
        self.assertEqual(result["archived"], [task_key])
        self.assertNotIn(task_key, [item["task_key"] for item in shadow_sqlite.outbox_recovery_tasks()])
        events = inquiry_audit.audit_events_for_inquiry("T-archive")
        self.assertEqual(events[-1]["operation"], "outbox_archived")
        duplicate = shadow_sqlite.archive_human_required_outbox_tasks(task_keys=[task_key], reason="again")
        self.assertFalse(duplicate["ok"])
        self.assertEqual(duplicate["rejected"][0]["reason"], "not_historical_human_reminder")

    def test_recovery_skips_legacy_failed_record_with_omt_topic_anchor(self) -> None:
        """功能：验证“recovery skips legacy failed record with omt topic anchor”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        ledger = FakeTable([{"record_id": "legacy-44", "fields": {
            "询价ID": "T-legacy", "消息ID": "om_legacy", "群ID": "internal",
            "处理阶段": "供应商回复同步内部话题", "脚本执行状态": "failed", "原始消息内容": "旧通知文本",
            "topic_binding_json": json.dumps({"internal_topic": {"chat_id": "internal", "topic_id": "omt_thread123", "root_message_id": ""}}, ensure_ascii=False),
        }}])
        result = process_recovery({"main_table": FakeTable(feishu=feishu), "supplier_table": FakeTable(), "runtime_ledger": ledger}, {})
        legacy = next(item for item in result["processed"] if item.get("source_record_id") == "legacy-44")
        self.assertEqual(legacy["reason"], "invalid_message_anchor")
        self.assertFalse(legacy["recovered"])
        self.assertEqual(feishu.topic_replies, [])
        archived = next(row for row in ledger.rows if row["fields"].get("处理阶段") == "恢复任务" and json.loads(row["fields"]["脚本输出摘要"]).get("source_record_id") == "legacy-44")
        self.assertEqual(json.loads(archived["fields"]["脚本输出摘要"])["reason"], "invalid_message_anchor")
        second = process_recovery({"main_table": FakeTable(feishu=feishu), "supplier_table": FakeTable(), "runtime_ledger": ledger}, {})
        self.assertNotIn("legacy-44", [str(item.get("source_record_id") or "") for item in second["processed"]])

    def test_deliver_notification_rejects_omt_topic_anchor_without_sending(self) -> None:
        """功能：验证“deliver notification rejects omt topic anchor without sending”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, ledger = FakeTable(feishu=feishu), FakeTable()
        result = deliver_notification(
            clients={"main_table": main, "runtime_ledger": ledger},
            inquiry_id="T-anchor", source_message_id="source", target_chat_id="internal",
            root_message_id="omt_thread123", purpose="internal_question_reminder",
            facts={"question": "时效要求？"},
        )
        self.assertFalse(result["ok"])
        self.assertEqual(result["reason"], "invalid_message_anchor")
        self.assertEqual(feishu.topic_replies, [])
        task = prepare_outbox_task(task_key=result["task_key"], inquiry_id="T-anchor", source_message_id="source", target_chat_id="internal", root_message_id="omt_thread123", purpose="internal_question_reminder", payload={"text": "ignored"})
        self.assertEqual(task["status"], "HUMAN_REQUIRED")

    def test_recovery_skips_outbox_task_with_omt_topic_anchor(self) -> None:
        """功能：验证“recovery skips outbox task with omt topic anchor”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        prepare_outbox_task(
            task_key="runtime_notice:T-anchor-recovery:source:internal_question_reminder:internal:omt_thread123",
            inquiry_id="T-anchor-recovery", source_message_id="source", target_chat_id="internal",
            root_message_id="omt_thread123", purpose="internal_question_reminder",
            payload={"text": "旧提醒（无效锚点）", "supplier": "", "facts": {}},
        )
        result = process_recovery({"main_table": FakeTable(feishu=feishu), "supplier_table": FakeTable(), "runtime_ledger": FakeTable()}, {})
        outbox = next(item for item in result["processed"] if item.get("kind") == "notification_outbox")
        self.assertEqual(outbox["status_before"], "PENDING")
        self.assertEqual(outbox["result"]["reason"], "invalid_message_anchor")
        self.assertTrue(outbox["result"]["ignored"])
        self.assertEqual(feishu.topic_replies, [])
        task = prepare_outbox_task(task_key="runtime_notice:T-anchor-recovery:source:internal_question_reminder:internal:omt_thread123", inquiry_id="T-anchor-recovery", source_message_id="source", target_chat_id="internal", root_message_id="omt_thread123", purpose="internal_question_reminder", payload={"text": "ignored"})
        self.assertEqual(task["status"], "HUMAN_REQUIRED")

    def test_runtime_does_not_infer_transit_time_from_affirmative_text(self) -> None:
        """功能：验证“runtime does not infer transit time from affirmative text”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {
            "group_config_status": {"source": "bitable"},
            "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}},
            "defaults": {"currency": "CNY", "quote_window_hours": 24},
            "features": {"question_tracking": True},
        }
        with tempfile.TemporaryDirectory() as directory, mock.patch("active_inquiry_store.active_inquiry_data_path", return_value=Path(directory) / "inquiries.json"):
            created = create_inquiry(
                clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
                chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工",
                raw_text="ignored", parsed_json=json.dumps(parsed_inquiry()),
            )
            asked = record_supplier_reply(
                clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
                chat_id="ups", topic_id="topic-1", message_id="supplier-question", sender_id="supplier", sender_name="UPS",
                raw_text="时效有什么要求吗？", parsed_json=json.dumps({"question_event": "question_created", "question_text": "时效有什么要求吗？"}),
            )
            record_internal_reply(
                clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
                chat_id="internal", topic_id="internal-topic", message_id="internal-answer", sender_id="employee", sender_name="员工",
                raw_text="10号之前可以到吗", parsed_json=json.dumps({"action": "ask_supplier_clarification", "target_supplier": "UPS", "question_event": "question_answered", "question_id": asked["question_tracking"]["question_id"], "answer_text": "10号之前", "confidence": "high"}),
            )
            with mock.patch("logistics_v2.supplier_reply._processing_date", return_value=date(2026, 7, 14)):
                confirmed = record_supplier_reply(
                    clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
                    chat_id="ups", topic_id="topic-1", message_id="supplier-confirmed", sender_id="supplier", sender_name="UPS",
                    raw_text="那没问题的", parsed_json=json.dumps({"currency": "CNY"}),
                )
        self.assertEqual(created["inquiry_id"], confirmed["inquiry_id"])
        self.assertEqual(confirmed["quote"]["时效"], "")
        self.assertNotIn("时效", confirmed["missing_fields"])

    def test_runtime_does_not_merge_a_deadline_into_direct_quote_json(self) -> None:
        """功能：验证“runtime does not merge a deadline into direct quote json”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {
            "group_config_status": {"source": "bitable"},
            "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}},
            "defaults": {"currency": "CNY", "quote_window_hours": 24},
            "features": {"question_tracking": True},
        }
        with tempfile.TemporaryDirectory() as directory, mock.patch("active_inquiry_store.active_inquiry_data_path", return_value=Path(directory) / "inquiries.json"):
            create_inquiry(
                clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
                chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工",
                raw_text="ignored", parsed_json=json.dumps(parsed_inquiry()),
            )
            asked = record_supplier_reply(
                clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
                chat_id="ups", topic_id="topic-1", message_id="supplier-question", sender_id="supplier", sender_name="UPS",
                raw_text="时效有什么要求吗？", parsed_json=json.dumps({"question_event": "question_created", "question_text": "时效有什么要求吗？"}),
            )
            record_internal_reply(
                clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
                chat_id="internal", topic_id="internal-topic", message_id="internal-answer", sender_id="employee", sender_name="员工",
                raw_text="10号之前", parsed_json=json.dumps({"action": "ask_supplier_clarification", "target_supplier": "UPS", "question_event": "question_answered", "question_id": asked["question_tracking"]["question_id"], "answer_text": "10号之前", "confidence": "high"}),
            )
            with mock.patch("logistics_v2.supplier_reply._processing_date", return_value=date(2026, 7, 14)):
                confirmed = record_supplier_reply(
                    clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
                    chat_id="ups", topic_id="topic-1", message_id="supplier-quote", sender_id="supplier", sender_name="UPS",
                    raw_text="可以，单价59/kg 走DHL", parsed_json=json.dumps({"unit_price": 59, "price_unit": "kg", "carrier": "DHL", "currency": "CNY"}),
                )
        self.assertEqual(confirmed["quote"]["时效"], "")
        self.assertEqual(confirmed["quote"]["报价单价"], 59)
        self.assertEqual(supplier.find_one_by_field("供应商名称", "UPS")["fields"]["时效"], "")

    def test_final_supplier_confirmation_keeps_inquiry_open_without_a_quote(self) -> None:
        """功能：验证“final supplier confirmation keeps inquiry open without a quote”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "defaults": {"quote_window_hours": 24}}
        created = create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=json.dumps(parsed_inquiry()))
        supplier.create_record({"询价ID": created["inquiry_id"], "供应商名称": "UPS", "报价状态": "供应商未回复"})
        result = record_internal_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="internal", topic_id="internal-topic", message_id="choose-ups", sender_id="employee", sender_name="员工",
            raw_text="确认选择 UPS", parsed_json=json.dumps({"action": "unclear", "confidence": "low"}),
        )
        self.assertTrue(result["ignored"])
        self.assertEqual(result["reason"], "supplier_quote_not_ready")
        self.assertEqual(main.rows[0]["fields"]["状态"], "未完成")

    def test_llm_final_selection_without_confirm_command_does_not_close_an_inquiry(self) -> None:
        """功能：验证“llm final selection without confirm command does not close an inquiry”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "defaults": {"quote_window_hours": 24}}
        created = create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=json.dumps(parsed_inquiry()))
        supplier.create_record({"询价ID": created["inquiry_id"], "供应商名称": "UPS", "报价状态": "已报价", "标准价": 1200})
        result = record_internal_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="internal", topic_id="internal-topic", message_id="model-select", sender_id="employee", sender_name="员工",
            raw_text="UPS 的价格看起来不错", parsed_json=json.dumps({"action": "confirm_final_supplier", "company": "UPS", "confidence": "high"}),
        )
        self.assertTrue(result["ignored"])
        self.assertEqual(result["reason"], "unsupported_internal_action")
        self.assertEqual(main.rows[0]["fields"]["状态"], "未完成")

    def test_multiple_final_supplier_confirmations_do_not_close_an_inquiry(self) -> None:
        """功能：验证“multiple final supplier confirmations do not close an inquiry”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups", "DHL": "dhl"}, "supplier_chat_modes": {}}, "defaults": {"quote_window_hours": 24}}
        created = create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=json.dumps({**parsed_inquiry(), "requested_suppliers": ["UPS", "DHL"]}))
        supplier.create_record({"询价ID": created["inquiry_id"], "供应商名称": "UPS", "报价状态": "已报价", "标准价": 1200})
        supplier.create_record({"询价ID": created["inquiry_id"], "供应商名称": "DHL", "报价状态": "已报价", "标准价": 1100})
        result = record_internal_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="internal", topic_id="internal-topic", message_id="choose-two", sender_id="employee", sender_name="员工",
            raw_text="确认选择 UPS、确认选择 DHL", parsed_json=json.dumps({"action": "confirm_final_supplier", "company": "UPS", "confidence": "high"}),
        )
        self.assertTrue(result["ignored"])
        self.assertEqual(result["reason"], "unsupported_internal_action")
        self.assertEqual(main.rows[0]["fields"]["状态"], "未完成")

    def test_final_supplier_confirmation_upserts_the_final_summary_row(self) -> None:
        """功能：验证“final supplier confirmation upserts the final summary row”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger, summary = FakeTable(feishu=feishu), FakeTable(), FakeTable(), StrictFinalSummaryTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "defaults": {"quote_window_hours": 24}}
        created = create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger, "final_summary_table": summary}, config=config, chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=json.dumps({**parsed_inquiry(), "tax_payer": "客户"}))
        main.rows[0]["fields"]["SKU"] = "300000001170"
        supplier.create_record({"询价ID": created["inquiry_id"], "供应商名称": "UPS", "报价状态": "已报价", "计算总价": 1250, "时效": "8天", "物流公司": "UPS"})
        result = record_internal_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger, "final_summary_table": summary}, config=config,
            chat_id="internal", topic_id="internal-topic", message_id="choose-ups", sender_id="employee", sender_name="员工",
            raw_text="确认选择 UPS", parsed_json=json.dumps({"action": "confirm_final_supplier", "company": "UPS", "confidence": "high"}),
        )
        self.assertTrue(result["final_summary_sync"]["ok"])
        self.assertEqual(len(summary.rows), 1)
        fields = summary.rows[0]["fields"]
        self.assertEqual(fields["询价ID"], created["inquiry_id"])
        self.assertEqual(fields["SKU"], "300000001170")
        self.assertIsInstance(fields["发起时间"], int)
        self.assertGreater(fields["发起时间"], 0)
        self.assertEqual(fields["发起具体时间"], main.rows[0]["fields"]["发起具体时间"])
        self.assertEqual(fields["数量"], 1)
        self.assertEqual(fields["员工确认供应商"], "UPS")
        self.assertEqual(fields["最终价格（自动计算结果，非实际支付费用）"], 1250.0)
        self.assertEqual(fields["最终价格"], "1250")
        self.assertEqual(fields["最终时效"], "8天")
        self.assertEqual(fields["最终物流公司"], "UPS")
        self.assertEqual(fields["税费归属"], "客户")

    def test_inquiry_audit_promotes_failed_pre_id_event_into_inquiry_sqlite(self) -> None:
        """功能：验证“inquiry audit promotes failed pre id event into inquiry sqlite”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu(); main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "defaults": {"quote_window_hours": 24}}
        missing = create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="原始询价", parsed_json=json.dumps({**parsed_inquiry(), "requested_suppliers": []}))
        created = create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="topic", message_id="root-2", sender_id="employee", sender_name="员工", raw_text="原始询价\nUPS", parsed_json=json.dumps(parsed_inquiry()))
        self.assertFalse(missing["ok"])
        events = inquiry_audit.audit_events_for_inquiry(created["inquiry_id"])
        self.assertEqual([event["operation"] for event in events], ["internal_inquiry", "internal_inquiry"])
        self.assertEqual(events[0]["result"]["missing_fields"], ["requested_suppliers"])
        self.assertEqual(events[1]["analysis"]["requested_suppliers"], ["UPS"])
        self.assertEqual(inquiry_audit.audit_events_for_inquiry("_pending_" + inquiry_audit.pending_key("internal", "topic")), [])

    def test_inquiry_audit_mirrors_each_unique_event_to_shadow_sqlite(self) -> None:
        """功能：验证“inquiry audit mirrors each unique event to shadow sqlite”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        inquiry_audit.append_event(
            "T-REDACTED", event_key="event-1", operation="supplier_reply",
            actor="supplier", raw_text="800元，7天", analysis={"total_price": 800},
            result={"ok": True}, context={"supplier": "DHL"},
        )
        inquiry_audit.append_event(
            "T-REDACTED", event_key="event-1", operation="supplier_reply",
            actor="supplier", raw_text="should not duplicate",
        )
        database = Path(self.audit_directory.name) / "runtime_shadow.sqlite3"
        with sqlite3.connect(database) as connection:
            rows = connection.execute(
                "SELECT inquiry_id, event_key, raw_text, analysis_json, context_json FROM audit_events"
            ).fetchall()
        self.assertEqual(rows, [("T-REDACTED", "event-1", "800元，7天", '{"total_price":800}', '{"supplier":"DHL"}')])

    def test_supplier_branch_history_is_isolated_and_qwen_receives_the_full_branch(self) -> None:
        """功能：验证“supplier branch history is isolated and qwen receives the full branch”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {
            "group_config_status": {"source": "bitable"},
            "groups": {"suppliers": {"UPS": "ups", "DHL": "dhl"}, "supplier_chat_modes": {}},
            "defaults": {"currency": "CNY", "quote_window_hours": 24},
            "features": {"question_tracking": True},
        }
        with tempfile.TemporaryDirectory() as directory, mock.patch("active_inquiry_store.active_inquiry_data_path", return_value=Path(directory) / "inquiries.json"):
            created = create_inquiry(
                clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
                chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工",
                raw_text="ignored", parsed_json=json.dumps({**parsed_inquiry(), "requested_suppliers": ["UPS", "DHL"]}),
            )
            asked = record_supplier_reply(
                clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
                chat_id="dhl", topic_id="topic-2", message_id="dhl-question", sender_id="supplier", sender_name="DHL",
                raw_text="有时效要求吗？", parsed_json=json.dumps({"question_event": "question_created", "question_text": "有时效要求吗？"}),
            )
            record_internal_reply(
                clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
                chat_id="internal", topic_id="internal-topic", message_id="internal-answer", sender_id="employee", sender_name="员工",
                raw_text="回复DHL，15号之前能到吗", parsed_json=json.dumps({"action": "ask_supplier_clarification", "target_supplier": "DHL", "question_event": "question_answered", "question_id": asked["question_tracking"]["question_id"], "answer_text": "15号之前能到吗", "confidence": "high"}),
            )
            record_supplier_reply(
                clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
                chat_id="dhl", topic_id="topic-2", message_id="dhl-confirm", sender_id="supplier", sender_name="DHL",
                raw_text="可以", parsed_json=json.dumps({"question_event": "no_event", "currency": "CNY"}),
            )
        dhl_history = shadow_sqlite.branch_messages(created["inquiry_id"], "DHL")
        ups_history = shadow_sqlite.branch_messages(created["inquiry_id"], "UPS")
        self.assertIn("询价ID：", dhl_history[0]["content"])
        self.assertEqual([item["content"] for item in dhl_history[1:]], ["有时效要求吗？", "15号之前能到吗", "可以"])
        self.assertEqual(len(ups_history), 1)
        self.assertNotIn("有时效要求吗？", [item["content"] for item in ups_history])
        with sqlite3.connect(Path(self.audit_directory.name) / "runtime_shadow.sqlite3") as connection:
            stored_shadow = connection.execute(
                "SELECT analysis_json FROM branch_analyses WHERE inquiry_id = ? AND supplier = ? AND message_id = ?",
                (created["inquiry_id"], "DHL", "dhl-confirm"),
            ).fetchone()
        self.assertEqual(json.loads(stored_shadow[0])["parser_status"], "compatibility_parsed_json")
        captured: dict[str, object] = {}

        def fake_qwen(system: str, payload: dict[str, object], **kwargs: object) -> dict[str, object]:
            """功能：执行“fake qwen”对应的既有处理步骤，不改变调用约定。

关键参数：system、payload、**kwargs；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            captured["payload"] = payload
            captured["kwargs"] = kwargs
            return {"supplier_name": "DHL", "current_quote": {"freight_pricing_basis": "unknown", "transit_days": "15号前到", "requirement_confirmation": "confirmed"}, "latest_event": {"type": "requirement_confirmation", "changed_fields": ["transit_days"], "question_text": None}}

        with mock.patch.object(llm_parser, "_chat_json", side_effect=fake_qwen):
            analysis = llm_parser.analyze_supplier_branch_history("DHL", dhl_history, "可以")
        self.assertEqual(analysis["parser_status"], "ok")
        self.assertEqual(captured["kwargs"], {"timeout_seconds": 60, "max_attempts": 2, "max_tokens": 1400, "providers": {"qwen", "deepseek"}, "provider_model_overrides": {"deepseek": "deepseek-v4-pro"}})
        self.assertEqual([item["content"] for item in captured["payload"]["messages"]], [item["content"] for item in dhl_history])
        self.assertNotIn("UPS", json.dumps(captured["payload"], ensure_ascii=False))

    def test_audit_event_is_authoritatively_stored_in_sqlite(self) -> None:
        """功能：验证“audit event is authoritatively stored in sqlite”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        inquiry_audit.append_event(
            "T-REDACTED", event_key="event-1", operation="supplier_reply",
            actor="supplier", raw_text="still recorded",
        )
        events = inquiry_audit.audit_events_for_inquiry("T-REDACTED")
        self.assertEqual(events[0]["raw_text"], "still recorded")

    def test_supplier_question_is_parsed_once_and_directly_synced_to_internal_topic(self) -> None:
        """功能：验证“supplier question is parsed once and directly synced to internal topic”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "defaults": {"currency": "CNY", "quote_window_hours": 24}, "features": {"question_tracking": True}}
        created = create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=json.dumps(parsed_inquiry()))
        branch_result = ({"question_event": "question_created", "question_text": "有时效要求吗？", "confidence": "history_qwen"}, {"parser_status": "ok", "supplier_name": "UPS", "global_analysis": {"current_quote": {}, "summary": ""}, "latest_message_analysis": {"event_type": "supplier_question", "updates": {}, "question_text": "有时效要求吗？"}})
        with tempfile.TemporaryDirectory() as directory, mock.patch("active_inquiry_store.active_inquiry_data_path", return_value=Path(directory) / "inquiries.json"), mock.patch("logistics_v2.supplier_reply.parse_supplier_branch_history", return_value=branch_result) as history_parser:
            result = record_supplier_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="ups", topic_id="topic-1", message_id="supplier-question", sender_id="supplier", sender_name="UPS", raw_text="有时效要求吗？")
        self.assertEqual(history_parser.call_args.args[0], "UPS")
        self.assertEqual(history_parser.call_args.args[2], "有时效要求吗？")
        self.assertIn("询价ID：", history_parser.call_args.args[1][0]["content"])
        self.assertEqual(result["question_tracking"]["event"], "question_created")
        self.assertEqual(len(result["deliveries"]), 2)
        self.assertTrue(all(item["ok"] for item in result["deliveries"]))
        self.assertIn("供应商 UPS 提问：有时效要求吗？", feishu.topic_replies[-1][1])

    def test_unparseable_supplier_quote_requests_internal_help_with_raw_text(self) -> None:
        """功能：验证“unparseable supplier quote requests internal help with raw text”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"DHL": "dhl"}, "supplier_chat_modes": {}}, "defaults": {"currency": "CNY", "quote_window_hours": 24}}
        create_inquiry(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工",
            raw_text="ignored", parsed_json=json.dumps({**parsed_inquiry(), "requested_suppliers": ["DHL"]}),
        )
        raw_text = "香港DHL 关税预付手续费150，报关费350，时效待确认"
        result = record_supplier_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="dhl", topic_id="topic-1", message_id="incomplete-quote", sender_id="supplier", sender_name="DHL",
            raw_text=raw_text, parsed_json=json.dumps({"carrier": "DHL", "service_name": "香港DHL", "customs_fee": 350, "other_fee": 150, "shipping_method": "快递"}),
        )
        self.assertTrue(result["ok"])
        help_messages = [text for root, text in feishu.topic_replies if root == "root"]
        self.assertTrue(any("请协助判断或补充处理方式" in text and raw_text in text and "报价" in text for text in help_messages))
        self.assertEqual(sum("请协助判断或补充处理方式" in text for text in help_messages), 1)

    def test_time_only_supplier_reply_updates_progress_without_quote_help(self) -> None:
        """功能：验证“time only supplier reply updates progress without quote help”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"DHL": "dhl"}, "supplier_chat_modes": {}}, "defaults": {"currency": "CNY", "quote_window_hours": 24}}
        create_inquiry(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工",
            raw_text="ignored", parsed_json=json.dumps({**parsed_inquiry(), "requested_suppliers": ["DHL"]}),
        )
        with mock.patch("logistics_v2.supplier_reply._processing_date", return_value=date(2026, 7, 20)):
            result = record_supplier_reply(
                clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
                chat_id="dhl", topic_id="topic-1", message_id="time-only", sender_id="supplier", sender_name="DHL",
                raw_text="30号之前到", parsed_json=json.dumps({"transit_days": "30号之前到", "currency": "CNY"}),
            )
        self.assertEqual(result["quote"]["时效"], "10天")
        self.assertIn("报价", result["missing_fields"])
        self.assertNotIn("internal_supplier_help", [item["purpose"] for item in result["deliveries"]])
        self.assertFalse(any("无法形成可处理报价" in text for _root, text in feishu.topic_replies))

    def test_supplier_reply_without_new_business_facts_does_not_notify_internal_topic(self) -> None:
        """功能：验证“supplier reply without new business facts does not notify internal topic”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"DHL": "dhl"}, "supplier_chat_modes": {}}, "defaults": {"currency": "CNY", "quote_window_hours": 24}}
        create_inquiry(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工",
            raw_text="ignored", parsed_json=json.dumps({**parsed_inquiry(), "requested_suppliers": ["DHL"]}),
        )
        first = record_supplier_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="dhl", topic_id="topic-1", message_id="quoted", sender_id="supplier", sender_name="DHL",
            raw_text="报价 1000，时效10天", parsed_json=json.dumps({"total_price": 1000, "transit_days": 10, "currency": "CNY"}),
        )
        repeated = record_supplier_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="dhl", topic_id="topic-1", message_id="ack-only", sender_id="supplier", sender_name="DHL",
            raw_text="好的", parsed_json=json.dumps({"currency": "CNY"}),
        )
        self.assertIn("internal_supplier_update", [item["purpose"] for item in first["deliveries"]])
        self.assertEqual([item["purpose"] for item in repeated["deliveries"]], ["supplier_ack"])

    def test_transport_change_creates_a_separate_fake_inquiry(self) -> None:
        """功能：验证“transport change creates a separate fake inquiry”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main = FakeTable([{"record_id": "old", "fields": {"id": "T-001", "运输方式": "空派", "状态": "已收齐"}}], feishu=feishu)
        supplier, ledger = FakeTable(), FakeTable()
        source = {"parsed": parsed_inquiry(), "bindings": {"internal_topic": {"chat_id": "internal", "topic_id": "old-topic", "root_message_id": "old-root"}, "supplier_topics": {"UPS": {"chat_id": "ups", "topic_id": "ups-topic", "root_message_id": "ups-root"}}}}
        result = create_transport_change_inquiry(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config={"defaults": {"quote_window_hours": 24}},
            source_binding=source, source_inquiry_id="T-001", company="UPS", shipping_method="海运", source_message_id="confirm", sender_id="employee", sender_name="员工", raw_text="接受海运",
        )
        self.assertTrue(result["ok"])
        self.assertEqual(main.rows[0]["fields"]["运输方式"], "空派")
        self.assertEqual(main.rows[1]["fields"]["运输方式"], "海运")
        self.assertNotEqual(result["inquiry_id"], "T-001")
        internal_chat, internal_text = feishu.topic_creations[0]
        self.assertEqual(internal_chat, "internal")
        self.assertIn(f"询价ID：{result['inquiry_id']}", internal_text)
        self.assertIn("请转发给 UPS", internal_text)
        self.assertIn("墨西哥 1台 8.7kg 62*25.5*50 空派", internal_text)
        self.assertIn("运输方式：海运", internal_text)
        self.assertNotIn("请在本话题跟进新询价", internal_text)

    def test_transport_change_inquiry_routes_and_records_supplier_reply_end_to_end(self) -> None:
        """功能：验证“transport change inquiry routes and records supplier reply end to end”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main = FakeTable([{"record_id": "old", "fields": {"id": "T-001", "运输方式": "空派", "状态": "已收齐"}}], feishu=feishu)
        supplier, ledger = FakeTable(), FakeTable()
        source = {"parsed": parsed_inquiry(), "bindings": {"internal_topic": {"chat_id": "internal", "topic_id": "old-topic", "root_message_id": "old-root"}, "supplier_topics": {"UPS": {"chat_id": "ups", "topic_id": "ups-topic", "root_message_id": "ups-root"}}}}
        config = {"defaults": {"currency": "CNY", "quote_window_hours": 24}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "features": {"question_tracking": False}}
        created = create_transport_change_inquiry(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            source_binding=source, source_inquiry_id="T-001", company="UPS", shipping_method="海运", source_message_id="accept", sender_id="employee", sender_name="员工", raw_text="接受海运",
        )
        route = TopicRoutingService(ledger).resolve(InboundTopic("ups", created["supplier_topic_id"]))
        self.assertEqual(route.route, "supplier_reply")
        recorded = record_supplier_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="ups", topic_id=created["supplier_topic_id"], message_id="new-topic-reply", sender_id="supplier", sender_name="UPS", raw_text="报价 900，时效 8 天",
            parsed_json=json.dumps({"total_price": 900, "currency": "CNY", "transit_days": 8, "shipping_method": "海运"}),
        )
        new_main = main.find_one_by_field("id", created["inquiry_id"])
        self.assertTrue(recorded["ok"])
        self.assertEqual(recorded["quote"]["报价状态"], "已报价")
        self.assertEqual(new_main["fields"]["状态"], "已收齐")
        self.assertEqual(new_main["fields"]["进度"], "已回复 1/1，已超时 0")
        self.assertEqual(len(recorded["deliveries"]), 2)
        self.assertTrue(all(item["ok"] for item in recorded["deliveries"]))
        self.assertTrue(any(row["fields"].get("处理阶段") == "供应商话题回复记录" for row in ledger.rows))

    def test_transport_change_preserves_transport_restrictions_in_source_text(self) -> None:
        feishu = FakeFeishu()
        main = FakeTable([{"record_id": "old", "fields": {"id": "T-001", "SKU": "SKU-1", "运输方式": "空派", "状态": "已收齐"}}], feishu=feishu)
        supplier, ledger = FakeTable(), FakeTable()
        parsed = {
            **parsed_inquiry(),
            "shipping_method": "空派",
            "clean_inquiry_text": "墨西哥 1台 8.7kg 62*25.5*50\n运输方式：空派\n限制说明：空派特快线不可用",
        }
        source = {"parsed": parsed, "bindings": {"internal_topic": {"chat_id": "internal", "topic_id": "old-topic", "root_message_id": "old-root"}, "supplier_topics": {"UPS": {"chat_id": "ups", "topic_id": "ups-topic", "root_message_id": "ups-root"}}}}
        result = create_transport_change_inquiry(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config={"defaults": {"quote_window_hours": 24}},
            source_binding=source, source_inquiry_id="T-001", company="UPS", shipping_method="海运", source_message_id="confirm", sender_id="employee", sender_name="员工", raw_text="确认运输方式 UPS 海运",
        )
        internal_text = feishu.topic_creations[0][1]
        stored = json.loads(ledger.rows[-1]["fields"]["LLM输出JSON"])
        self.assertTrue(result["ok"])
        self.assertEqual(main.rows[-1]["fields"]["运输方式"], "海运")
        self.assertIn("运输方式：海运", internal_text)
        self.assertIn("空派特快线不可用", internal_text)
        self.assertNotIn("运输方式：空派", internal_text)
        self.assertEqual(stored["shipping_method"], "海运")
        self.assertIn("运输方式：空派", stored["source_clean_inquiry_text"])

    def test_supplier_group_cannot_trigger_internal_inquiry_completion_prompt(self) -> None:
        """功能：验证“supplier group cannot trigger internal inquiry completion prompt”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {
            "group_config_status": {"source": "bitable"},
            "groups": {"internal": "internal", "suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}},
        }
        result = create_inquiry(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="ups", topic_id="supplier-topic", message_id="supplier-root", sender_id="supplier",
            sender_name="UPS", raw_text="400/KG，200派送费", parsed_json=json.dumps({}),
        )
        self.assertFalse(result["ok"])
        self.assertTrue(result["ignored"])
        self.assertEqual(result["reason"], "non_internal_chat")
        self.assertEqual(feishu.topic_replies, [])
        self.assertEqual(len(main.rows), 0)
        self.assertEqual(ledger.rows[-1]["fields"]["处理阶段"], "内部话题建单路由拒绝")

    def test_transport_change_requires_explicit_confirmation_after_answering_supplier_question(self) -> None:
        """功能：验证“transport change requires explicit confirmation after answering supplier question”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "defaults": {"currency": "CNY", "quote_window_hours": 24}, "features": {"question_tracking": True}}
        with tempfile.TemporaryDirectory() as directory, mock.patch("active_inquiry_store.active_inquiry_data_path", return_value=Path(directory) / "inquiries.json"):
            created = create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=json.dumps(parsed_inquiry()))
            supplier_result = record_supplier_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="ups", topic_id="topic-1", message_id="route-question", sender_id="supplier", sender_name="UPS", raw_text="陆运可以吗？", parsed_json=json.dumps({"question_event": "question_created", "question_text": "陆运可以吗？", "shipping_method": "陆运", "is_alternative": True, "requires_confirmation": True, "confidence": "high"}))
            question_id = supplier_result["question_tracking"]["question_id"]
            answered = record_internal_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="accept-route", sender_id="employee", sender_name="员工", raw_text="可以", parsed_json=json.dumps({"action": "unclear", "question_event": "question_answered", "question_id": question_id, "answer_text": "可以", "confidence": "high"}))
            result = record_internal_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="confirm-route", sender_id="employee", sender_name="员工", raw_text="确认运输方式 UPS 陆运", parsed_json=json.dumps({"action": "unclear", "confidence": "low"}))
            repeated = record_internal_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="confirm-route", sender_id="employee", sender_name="员工", raw_text="确认运输方式 UPS 陆运", parsed_json=json.dumps({"action": "unclear", "confidence": "low"}))
        self.assertEqual(supplier_result["quote"]["是否运输方式变更"], "是")
        internal_update = supplier_result["deliveries"][1]["text"]
        self.assertIn("供应商 UPS 提出运输方式变更：空派 → 陆运。", internal_update)
        self.assertIn("请在本话题明确回复", internal_update)
        self.assertEqual(answered["action"], "question_answered")
        self.assertEqual(len(main.rows), 2)
        self.assertEqual(result["action"], "transport_change_inquiry_created")
        self.assertEqual(result["new_inquiry"]["shipping_method"], "陆运")
        self.assertEqual(main.rows[0]["fields"]["运输方式"], "空派")
        self.assertEqual(main.rows[1]["fields"]["运输方式"], "陆运")
        self.assertTrue(repeated["idempotent"])
        self.assertEqual(len(main.rows), 2)

    def test_multi_supplier_internal_question_requires_a_parser_selected_target(self) -> None:
        """功能：验证“multi supplier internal question requires a parser selected target”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups", "DHL": "dhl"}, "supplier_chat_modes": {}}, "defaults": {"quote_window_hours": 24}, "features": {"question_tracking": True}}
        created = create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=json.dumps({**parsed_inquiry(), "requested_suppliers": ["UPS", "DHL"]}))
        ambiguous = record_internal_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="ask-ambiguous", sender_id="employee", sender_name="员工", raw_text="请补充时效", parsed_json=json.dumps({"action": "ask_supplier_clarification", "requested_next_step": "请补充时效", "confidence": "high"}))
        routed = record_internal_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="ask-dhl", sender_id="employee", sender_name="员工", raw_text="请 DHL 补充时效", parsed_json=json.dumps({"action": "ask_supplier_clarification", "target_supplier": "DHL", "requested_next_step": "请补充时效", "confidence": "high"}))
        self.assertTrue(created["ok"])
        self.assertTrue(ambiguous["ignored"])
        self.assertEqual(ambiguous["reason"], "unsupported_internal_action")
        self.assertEqual(routed["action"], "ask_supplier_clarification")
        self.assertEqual(routed["company"], "DHL")
        self.assertEqual(feishu.topic_replies[-1][0], "root-2")

    def test_internal_delivery_requirement_never_sends_parser_enum_to_supplier(self) -> None:
        """功能：验证“internal delivery requirement never sends parser enum to supplier”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "defaults": {"quote_window_hours": 24}, "features": {"question_tracking": False}}
        created = create_inquiry(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工",
            raw_text="ignored", parsed_json=json.dumps(parsed_inquiry()),
        )
        result = record_internal_reply(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="internal", topic_id="internal-topic", message_id="require-7-days", sender_id="employee", sender_name="员工",
            raw_text="要求UPS 7天之内必须到",
            parsed_json=json.dumps({"action": "ask_supplier_clarification", "target_supplier": "UPS", "requested_next_step": "confirm_7_day_delivery", "confidence": "high"}),
        )
        text = feishu.topic_replies[-1][1]
        binding = json.loads(ledger.rows[0]["fields"]["topic_binding_json"])
        self.assertTrue(result["ok"])
        self.assertEqual(text, f"询价ID：{created['inquiry_id']}\n请确认是否可以在 7 天内送达。")
        self.assertNotIn("confirm_7_day_delivery", text)
        self.assertEqual(binding["internal_requirements_json"]["items"][0]["max_transit_days"], 7)

    def test_multi_supplier_question_answer_rejects_a_mismatched_target(self) -> None:
        """功能：验证“multi supplier question answer rejects a mismatched target”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups", "DHL": "dhl"}, "supplier_chat_modes": {}}, "defaults": {"quote_window_hours": 24}, "features": {"question_tracking": True}}
        with tempfile.TemporaryDirectory() as directory, mock.patch("active_inquiry_store.active_inquiry_data_path", return_value=Path(directory) / "inquiries.json"):
            create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=json.dumps({**parsed_inquiry(), "requested_suppliers": ["UPS", "DHL"]}))
            asked = record_supplier_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="ups", topic_id="topic-1", message_id="ups-question", sender_id="supplier", sender_name="UPS", raw_text="有时效要求吗？", parsed_json=json.dumps({"question_event": "question_created", "question_text": "有时效要求吗？", "confidence": "high"}))
            question_id = asked["question_tracking"]["question_id"]
            replies_before = len(feishu.topic_replies)
            wrong = record_internal_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="wrong-target", sender_id="employee", sender_name="员工", raw_text="DHL 10天", parsed_json=json.dumps({"action": "unclear", "target_supplier": "DHL", "question_event": "question_answered", "question_id": question_id, "answer_text": "10天", "confidence": "high"}))
            correct = record_internal_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="right-target", sender_id="employee", sender_name="员工", raw_text="UPS 10天", parsed_json=json.dumps({"action": "unclear", "target_supplier": "UPS", "question_event": "question_answered", "question_id": question_id, "answer_text": "10天", "confidence": "high"}))
        self.assertTrue(wrong["ignored"])
        self.assertEqual(len(feishu.topic_replies), replies_before + 1)
        self.assertEqual(correct["action"], "question_answered")
        self.assertEqual(feishu.topic_replies[-1][0], "root-1")

    def test_internal_followups_do_not_start_a_speaker_session(self) -> None:
        """功能：验证“internal followups do not start a speaker session”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "defaults": {"quote_window_hours": 24}, "features": {"question_tracking": False}}
        created = create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=json.dumps(parsed_inquiry()))
        quote = supplier.create_record({"询价ID": created["inquiry_id"], "报价ID": f"{created['inquiry_id']}-UPS", "供应商名称": "UPS", "目的地国家代码": "MEX", "是否运输方式变更": "是", "供应商建议运输方式": "海运", "运输方式": "海运", "报价类型": "标准报价", "是否异常": "是", "异常原因": "高于历史报价", "报价状态": "已报价", "标准价": 999})
        rejected = record_internal_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="reject-1", sender_id="employee", sender_name="员工", raw_text="拒绝 UPS 海运", parsed_json=json.dumps({"action": "reject_transport_change", "company": "UPS", "method": "海运", "requested_next_step": "提供空派方案", "confidence": "high"}))
        accepted = record_internal_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="accept-1", sender_id="employee", sender_name="员工", raw_text="接受 UPS 异常报价", parsed_json=json.dumps({"action": "accept_anomalous_quote", "company": "UPS", "confidence": "high"}))
        self.assertTrue(created["ok"])
        self.assertEqual(rejected["action"], "reject_transport_change")
        self.assertFalse(rejected["speech_intents"])
        self.assertEqual(accepted["action"], "accept_anomalous_quote")
        self.assertEqual(quote["fields"]["是否异常"], "无")
        self.assertEqual(price_anomaly_baseline(quote["fields"])["inquiry_id"], created["inquiry_id"])
        self.assertEqual(len(feishu.topic_replies), 2)  # 此处保留既有兼容性、安全性或流程约束，具体行为由相邻代码与测试验证。

    def test_supplier_topics_are_isolated_and_replies_are_idempotent(self) -> None:
        """功能：验证“supplier topics are isolated and replies are idempotent”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu()
        main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        parsed = {**parsed_inquiry(), "requested_suppliers": ["UPS", "DHL"]}
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups", "DHL": "dhl"}, "supplier_chat_modes": {}}, "defaults": {"currency": "CNY", "quote_window_hours": 24}, "features": {"question_tracking": False}}
        create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="internal-topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="ignored", parsed_json=json.dumps(parsed))
        first = record_supplier_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="ups", topic_id="topic-1", message_id="same-message", sender_id="supplier", sender_name="UPS", raw_text="1000", parsed_json=json.dumps({"total_price": 1000, "currency": "CNY", "transit_days": 8}))
        repeated = record_supplier_reply(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="ups", topic_id="topic-1", message_id="same-message", sender_id="supplier", sender_name="UPS", raw_text="1000", parsed_json=json.dumps({"total_price": 1000, "currency": "CNY", "transit_days": 8}))
        self.assertTrue(first["ok"])
        self.assertTrue(repeated["idempotent"])
        self.assertEqual(len(supplier.rows), 1)
        self.assertEqual(supplier.rows[0]["fields"]["供应商名称"], "UPS")


    def test_v08_catalog_build_rejects_duplicate_suffixes_and_loads_unique_index(self) -> None:
        """功能：验证“v08 catalog build rejects duplicate suffixes and loads unique index”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, output = root / "products.csv", root / "catalog.json"
            source.write_text("SKU,产品名,外包装尺寸 (长x宽x高）,重量\nABC0001,一,10*20*30cm,1kg\nXYZ0002,二,11*21*31cm,2kg\n", encoding="utf-8")
            result = build_catalog(source, output)
            self.assertEqual(result["item_count"], 2)
            self.assertEqual(load_catalog(output)["0001"]["sku"], "ABC0001")
            self.assertEqual(load_catalog(output)["0001"]["weight_kg"], "1")
            self.assertEqual(load_catalog(output)["0001"]["volume_raw"], "10*20*30cm")
            self.assertEqual(json.loads(output.read_text(encoding="utf-8"))["source_summary"]["item_count"], 2)
            source.write_text("SKU,产品名,外包装尺寸 (长x宽x高）,重量\nABC0001,一,10*20*30cm,1kg\nXYZ0001,二,11*21*31cm,2kg\n", encoding="utf-8")
            with self.assertRaises(CatalogError):
                build_catalog(source, output)

    def test_v08_catalog_rejects_empty_or_invalid_sku_and_corrupt_index(self) -> None:
        """功能：验证“v08 catalog rejects empty or invalid sku and corrupt index”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, output = root / "products.csv", root / "catalog.json"
            source.write_text("SKU\n\n", encoding="utf-8")
            with self.assertRaises(CatalogError):
                build_catalog(source, output)
            source.write_text("SKU\nABC12XY\n", encoding="utf-8")
            with self.assertRaises(CatalogError):
                build_catalog(source, output)
            output.write_text('{"schema_version": 1, "items": [{"sku": "ABC0001", "sku_suffix": "0001"}, {"sku": "XYZ0001", "sku_suffix": "0001"}]}', encoding="utf-8")
            with self.assertRaises(CatalogError):
                load_catalog(output)

    def test_v08_sku_success_creates_main_field_and_invalid_sku_blocks_inquiry(self) -> None:
        """功能：验证“v08 sku success creates main field and invalid sku blocks inquiry”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "defaults": {"quote_window_hours": 24}, "features": {"v08_sku_matching": True}}
        success_parsed = {**parsed_inquiry(), "sku_suffix": "1234"}
        with mock.patch("logistics_v2.create_inquiry.validate_inquiry_sku", return_value={"sku": "RAW-1234", "sku_suffix": "1234", "weight_kg": "8.7", "volume_raw": "62*25.5*50cm"}):
            feishu = FakeFeishu(); main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
            created = create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="SKU: 1234", parsed_json=json.dumps(success_parsed))
        self.assertTrue(created["ok"])
        self.assertEqual(main.rows[0]["fields"]["SKU"], "RAW-1234")
        self.assertEqual(main.fields_ensured, 1)
        with mock.patch("logistics_v2.create_inquiry.validate_inquiry_sku", side_effect=CatalogError("未找到简化 SKU：9999")):
            feishu = FakeFeishu(); main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
            blocked = create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="SKU: 9999", parsed_json=json.dumps({**parsed_inquiry(), "sku_suffix": "9999"}))
        self.assertEqual(blocked["reason"], "sku_validation_failed")
        self.assertEqual(main.rows, [])
        self.assertEqual(ledger.rows[0]["fields"]["处理阶段"], "SKU目录校验")

    def test_v09_sku_fills_missing_measurements_before_creating_supplier_topic(self) -> None:
        """功能：验证“v09 sku fills missing measurements before creating supplier topic”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "defaults": {"quote_window_hours": 24}, "features": {"v09_sku_required": True}}
        parsed = {**parsed_inquiry(), "weight_kg": None, "volume_raw": "", "clean_inquiry_text": "一台机器 空派 税客户自己付", "sku_suffix": "1170"}
        catalog_row = {"sku": "300000001170", "sku_suffix": "1170", "weight_kg": "6.8", "volume_raw": "50.06*26*41.5cm"}
        feishu = FakeFeishu(); main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        with mock.patch("logistics_v2.create_inquiry.validate_inquiry_sku", return_value=catalog_row):
            created = create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="一台机器 空派 税客户自己付\n1170", parsed_json=json.dumps(parsed))
        self.assertTrue(created["ok"])
        self.assertEqual(main.rows[0]["fields"]["单件重量KG"], "6.8")
        self.assertEqual(main.rows[0]["fields"]["体积尺寸CM"], "50.06*26*41.5cm")
        self.assertIn("6.8kg 50.06*26*41.5cm", feishu.topic_creations[0][1])
        persisted = json.loads(ledger.rows[0]["fields"]["LLM输出JSON"])
        self.assertEqual(persisted["weight_kg"], 6.8)
        self.assertEqual(persisted["volume_raw"], "50.06*26*41.5cm")

    def test_v08_only_accepts_one_explicit_last_line_sku(self) -> None:
        """功能：验证“v08 only accepts one explicit last line sku”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        self.assertEqual(last_line_sku_suffixes("重量 1234kg\nSKU: 5678"), ["5678"])
        self.assertEqual(last_line_sku_suffixes("重量 1234kg\nSKU: 5678, 9012"), ["5678", "9012"])
        self.assertEqual(last_line_sku_suffixes("SKU: ABCD"), [])
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "defaults": {"quote_window_hours": 24}, "features": {"v08_sku_matching": True}}
        feishu = FakeFeishu(); main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        blocked = create_inquiry(clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config, chat_id="internal", topic_id="topic", message_id="root", sender_id="employee", sender_name="员工", raw_text="普通询价\nSKU: 1234 5678", parsed_json=json.dumps({**parsed_inquiry(), "sku_suffix": "1234"}))
        self.assertEqual(blocked["reason"], "sku_validation_failed")
        self.assertIn("多个", blocked["error"])

    def test_v08_parser_uses_only_the_last_nonempty_line_as_sku_hint(self) -> None:
        """功能：验证“v08 parser uses only the last nonempty line as sku hint”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        import llm_parser
        captured: dict = {}
        def fake_chat(_system: str, payload: dict, **_: object) -> dict:
            """功能：执行“fake chat”对应的既有处理步骤，不改变调用约定。

关键参数：_system、payload、**_；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
            captured.update(payload); return {**parsed_inquiry(), "sku_suffix": "1234"}
        with mock.patch.object(llm_parser, "_chat_json", side_effect=fake_chat):
            parsed = llm_parser.parse_internal_topic_post("尺寸 1234*20*30\nSKU: 1234", known_suppliers=["UPS"], extract_sku=True)
        self.assertEqual(captured["sku_last_line"], "SKU: 1234")
        self.assertEqual(parsed["sku_suffix"], "1234")

    def test_mixed_currency_quote_converts_each_fee_independently(self) -> None:
        """功能：验证“mixed currency quote converts each fee independently”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        fields, missing = normalize_quote(
            parsed={"unit_price": 8, "price_unit": "kg", "currency": "USD", "minimum_charge_weight_kg": 20, "customs_fee": 350, "customs_fee_currency": "CNY", "transit_days": 7},
            inquiry={**parsed_inquiry(), "quantity": 1, "weight_kg": 8.7, "volume_raw": "62*25.5*50"},
            config={"defaults": {"currency": "CNY", "exchange_rates_to_cny": {"USD": 7}}},
            message_id="mixed", chat_id="supplier", topic_id="topic", raw_text="8USD/kg，最低20kg，报关350rmb，7天", company="DHL",
        )
        self.assertEqual(missing, [])
        self.assertEqual(fields["计费重量"], 20.0)
        self.assertEqual(fields["计算总价"], 1470.0)
        self.assertEqual(fields["费用币种JSON"]["主运费"], "USD")
        self.assertEqual(fields["费用币种JSON"]["报关费"], "CNY")
        components = fields["计算过程摘要"]["currency_components"]
        self.assertEqual(next(item for item in components if item["name"] == "报关费")["cny_amount"], 350.0)

    def test_missing_transit_is_partial_and_cannot_enter_recommendation(self) -> None:
        """功能：验证“missing transit is partial and cannot enter recommendation”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        fields, missing = normalize_quote(
            parsed={"total_price": 1000, "currency": "CNY"}, inquiry={**parsed_inquiry(), "internal_requirements": {"items": [{"type": "max_transit_days", "max_transit_days": 7, "status": "active"}]}},
            config={"defaults": {"currency": "CNY"}}, message_id="time", chat_id="supplier", topic_id="topic", raw_text="整票1000", company="UPS",
        )
        self.assertEqual(fields["报价状态"], "部分报价")
        self.assertIn("时效", missing)
        update = _main_updates([{"fields": fields}], 1)
        self.assertEqual(update["状态"], "未完成")
        self.assertEqual(update["价格推荐"], "")

    def test_initial_internal_requirement_is_persisted_and_sent_to_supplier(self) -> None:
        """功能：验证“initial internal requirement is persisted and sent to supplier”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        feishu = FakeFeishu(); main, supplier, ledger = FakeTable(feishu=feishu), FakeTable(), FakeTable()
        config = {"group_config_status": {"source": "bitable"}, "groups": {"suppliers": {"UPS": "ups"}, "supplier_chat_modes": {}}, "defaults": {"quote_window_hours": 24}}
        result = create_inquiry(
            clients={"main_table": main, "supplier_table": supplier, "runtime_ledger": ledger}, config=config,
            chat_id="internal", topic_id="topic", message_id="root", sender_id="employee", sender_name="员工",
            raw_text="一周内必须到\nSKU: 1234", parsed_json=json.dumps(parsed_inquiry()),
        )
        self.assertTrue(result["ok"])
        binding = json.loads(ledger.rows[0]["fields"]["topic_binding_json"])
        self.assertEqual(binding["internal_requirements_json"]["items"][0]["max_transit_days"], 7)
        self.assertIn("内部附加要求：一周内必须到", feishu.topic_creations[0][1])

    def test_tavily_refresh_saves_only_a_complete_exchange_snapshot(self) -> None:
        """功能：验证“tavily refresh saves only a complete exchange snapshot”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        answers = {"USD": "1 USD = 7.1 CNY", "EUR": "1 EUR = 7.8 CNY", "JPY": "1 JPY = 0.05 CNY", "HKD": "1 HKD = 0.91 CNY"}
        with mock.patch.object(exchange_rates, "_tavily_search", side_effect=lambda currency, _key: {"answer": answers[currency], "results": [{"url": "https://example.invalid/rate"}]}):
            result = exchange_rates.refresh_tavily_snapshot(api_key="test-key")
        self.assertTrue(result["ok"])
        snapshot = exchange_rates.latest_snapshot()
        self.assertEqual(snapshot["rates_to_cny"]["USD"], 7.1)
        self.assertEqual(snapshot["rates_to_cny"]["CNY"], 1.0)

    def test_tavily_rate_extraction_accepts_yuan_and_per_currency_wording(self) -> None:
        """功能：验证“tavily rate extraction accepts yuan and per currency wording”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        yuan_rate, _, yuan_evidence = exchange_rates._extract_tavily_rate("USD", {"answer": "1 USD = 7.25 Chinese Yuan", "results": []})
        per_rate, _, per_evidence = exchange_rates._extract_tavily_rate("EUR", {"answer": "7.80 CNY per EUR", "results": []})
        self.assertEqual(yuan_rate, 7.25)
        self.assertEqual(per_rate, 7.8)
        self.assertEqual(yuan_evidence["matched_pattern"], 0)
        self.assertEqual(per_evidence["matched_pattern"], 1)

    def test_tavily_key_is_loaded_from_ignored_workspace_secrets_file(self) -> None:
        """功能：验证“tavily key is loaded from ignored workspace secrets file”场景是否符合既有业务规则。

关键参数：self；参数含义以现有调用方和类型标注为准。

可能的异常：断言失败时抛出 AssertionError，以便测试框架报告回归问题。
"""
        with tempfile.TemporaryDirectory() as directory:
            secret_path = Path(directory) / ".env"
            secret_path.write_text("TAVILY_API_KEY='from-secrets'\n", encoding="utf-8")
            with mock.patch.object(exchange_rates, "SECRETS_ENV_PATH", secret_path), mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("TAVILY_API_KEY", None)
                self.assertEqual(exchange_rates._secret_value("TAVILY_API_KEY"), "from-secrets")


# 当条件成立时进入该分支，以维持既有业务约束和处理顺序。
if __name__ == "__main__":
    unittest.main()
