"""职责：提供本模块的既有实现，供 Logistics Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from .wecom_form_gateway import WecomFormGateway
from .wecom_form_ledger import claim_template_copy, form_plan, mark_form_ready, mark_template_copy_failed


# 配置常量 TZ：值来自既有运行配置、官方接口约定或当前模块默认值。
TZ = ZoneInfo("Asia/Shanghai")


def provision_forms(*, inquiry_id: str, config: dict[str, Any], gateway: WecomFormGateway, now: datetime | None = None) -> dict[str, Any]:
    """功能：执行“provision forms”对应的既有处理步骤，不改变调用约定。

关键参数：inquiry_id、config、gateway、now；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    plan = form_plan(inquiry_id)
    if not plan:
        return {"ok": False, "reason": "wecom_form_plan_missing", "inquiry_id": inquiry_id}
    options = config.get("wecom_form") if isinstance(config.get("wecom_form"), dict) else {}
    template = str(options.get("template_app_token") or "")
    form_name = str(options.get("template_form_name") or "收集表")
    if not template:
        return {"ok": False, "reason": "wecom_form_template_not_configured", "inquiry_id": inquiry_id}
    moment = now or datetime.now(TZ)
    hours = int((config.get("defaults") or {}).get("quote_window_hours", 24))
    ready, blocked, failed, subscription_failures = [], [], [], []
    for task in plan["tasks"]:
        supplier = str(task["supplier"])
        if task["status"] == "READY":
            ready.append(task); continue
        claimed = claim_template_copy(inquiry_id, supplier)
        if not claimed:
            blocked.append({"supplier": supplier, "status": task["status"], "error": task["last_error"]}); continue
        # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
        try:
            resource = gateway.copy_and_publish(
                template_app_token=template, template_form_name=form_name,
                copied_app_name=f"物流询价 {inquiry_id} {supplier}", inquiry_description=str(claimed["inquiry_body"]),
                shared_limit=str(options.get("shared_limit") or "anyone_editable"),
                submit_limit_once=bool(options.get("submit_limit_once", False)),
            )
            mark_form_ready(inquiry_id, supplier, **resource, started_at=moment.isoformat(), deadline_at=(moment + timedelta(hours=hours)).isoformat())
            # 资源已安全持久化后才请求事件订阅；此处失败不得回写为 FAILED，
            # 否则下一轮会误以为还未复制并创建重复副本。
            # 当以下步骤可能因外部依赖或输入异常失败时，使用保护分支保留原有恢复方式。
            try:
                subscription = gateway.ensure_form_event_subscription(copied_app_token=resource["copied_app_token"])
            except Exception as exc:
                subscription = {"subscribed": False, "error": str(exc)[:500]}
                subscription_failures.append({"supplier": supplier, **subscription})
            ready.append({**claimed, **resource, "status": "READY", "event_subscription": subscription})
        except Exception as exc:
            failed.append({"supplier": supplier, **mark_template_copy_failed(inquiry_id, supplier, str(exc))})
    final = form_plan(inquiry_id) or plan
    all_ready = bool(final["tasks"]) and all(item["status"] == "READY" for item in final["tasks"])
    return {"ok": all_ready, "inquiry_id": inquiry_id, "ready": ready, "blocked": blocked, "failed": failed,
            "subscription_failures": subscription_failures, "tasks": final["tasks"]}
