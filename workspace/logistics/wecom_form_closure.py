"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations
from typing import Any
from .wecom_form_ledger import form_plan, prepare_form_close_tasks, mark_form_close_result


def close_forms_for_inquiry(*, inquiry_id: str, gateway: Any) -> dict[str, Any]:
    """功能：执行“close forms for inquiry”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、gateway；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    plan = form_plan(inquiry_id)
    if not plan:
        return {"ok": True, "skipped": True, "reason": "no_wecom_forms"}
    close_tasks = prepare_form_close_tasks(inquiry_id)
    by_supplier = {str(task["supplier"]): task for task in plan["tasks"]}
    closed, failed, human_required = [], [], []
    for item in close_tasks:
        task = by_supplier.get(item["supplier"], {})
        if item["status"] == "CLOSED":
            closed.append(item["supplier"]); continue
        if item["status"] == "HUMAN_REQUIRED":
            human_required.append({"supplier": item["supplier"], "attempts": item["attempts"], "error": item["last_error"]}); continue
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            gateway.close_public_form(copied_app_token=str(task.get("copied_app_token") or ""), table_id=str(task.get("table_id") or ""), form_id=str(task.get("form_id") or ""))
            mark_form_close_result(inquiry_id, item["supplier"], closed=True)
            closed.append(item["supplier"])
        except Exception as exc:
            result = mark_form_close_result(inquiry_id, item["supplier"], closed=False, error=str(exc))
            detail = {"supplier": item["supplier"], "error": str(exc)[:500], **result}
            (human_required if result["status"] == "HUMAN_REQUIRED" else failed).append(detail)
    return {"ok": not failed and not human_required, "closed": closed, "failed": failed, "human_required": human_required}
