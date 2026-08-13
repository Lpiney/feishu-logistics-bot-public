"""将 SQLite 工作流版本顺序投影到飞书业务表。"""

from __future__ import annotations

from typing import Any

from active_inquiry_store import ActiveInquiryStore
from bitable_client import BitableClient

from .context import field_text
from .shadow_sqlite import runtime_lease


def process_workflow_projections(clients: dict[str, BitableClient]) -> dict[str, Any]:
    """消费待投影版本；单询价租约和 revision 阻止旧状态覆盖新状态。"""
    store = ActiveInquiryStore()
    main, supplier = clients["main_table"], clients["supplier_table"]
    processed: list[dict[str, Any]] = []
    for task in store.pending_workflow_projections():
        inquiry_id, revision = str(task["inquiry_id"]), int(task["revision"])
        with runtime_lease(f"workflow-projection:{inquiry_id}") as lease:
            if not lease["acquired"]:
                processed.append({"inquiry_id": inquiry_id, "revision": revision, "skipped": "projection_busy"})
                continue
            try:
                workflow = task["workflow"]
                state = str(workflow.get("state") or "QUOTING")
                main_row = main.find_one_by_field("id", inquiry_id)
                if main_row:
                    main.update_record(main_row["record_id"], {"订单阶段": state, "状态投影版本": str(revision)})
                finder = getattr(supplier, "find_records_by_field", None)
                rows = finder("询价ID", inquiry_id) if callable(finder) else supplier.list_records(page_size=500)
                branches = workflow.get("suppliers", {}) if isinstance(workflow.get("suppliers"), dict) else {}
                for row in rows:
                    company = field_text(row, "供应商名称")
                    if company in branches:
                        supplier.update_record(row["record_id"], {"供应商状态码": str(branches[company]), "状态投影版本": str(revision)})
                if not store.complete_workflow_projection(inquiry_id, revision):
                    processed.append({"inquiry_id": inquiry_id, "revision": revision, "skipped": "not_next_revision"})
                    continue
                processed.append({"inquiry_id": inquiry_id, "revision": revision, "state": state, "ok": True})
            except Exception as exc:
                store.fail_workflow_projection(inquiry_id, revision, str(exc))
                processed.append({"inquiry_id": inquiry_id, "revision": revision, "ok": False, "error": str(exc)[:500]})
    return {"ok": True, "processed": processed}


def migrate_missing_workflow_states(clients: dict[str, BitableClient]) -> dict[str, Any]:
    """受租约保护的一次性存量快照迁移；后续状态机不回读飞书。"""
    store = ActiveInquiryStore()
    main, supplier = clients["main_table"], clients["supplier_table"]
    migrated: list[str] = []
    with runtime_lease("workflow-state-migration", seconds=600) as lease:
        if not lease["acquired"]:
            return {"ok": True, "skipped": "migration_busy", "migrated": migrated}
        finder = getattr(supplier, "find_records_by_field", None)
        for main_row in main.list_records(page_size=500):
            inquiry_id = field_text(main_row, "id")
            if not inquiry_id or store.has_workflow(inquiry_id):
                continue
            stage = field_text(main_row, "订单阶段")
            state = stage if stage in {"QUOTING", "ALL_REPLIED", "ALL_CLOSED", "HUMAN_HANDOFF", "CANCELED"} else "QUOTING"
            rows = finder("询价ID", inquiry_id) if callable(finder) else supplier.list_records(page_size=500)
            branches: dict[str, str] = {}
            for row in rows:
                company = field_text(row, "供应商名称")
                code, quote = field_text(row, "供应商状态码"), field_text(row, "报价状态")
                branches[company] = "REPLIED" if code == "REPLIED" or quote in {"已报价", "无服务"} else "TIMEOUT" if code == "TIMEOUT" or quote == "部分回复超时" else "CANCELED" if code == "CANCELED" else "PENDING"
            if store.initialize_workflow_snapshot(inquiry_id, state=state, suppliers=branches).get("created"):
                migrated.append(inquiry_id)
    return {"ok": True, "migrated": migrated}
