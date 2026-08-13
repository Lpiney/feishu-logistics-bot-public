#!/usr/bin/env python3
"""职责：提供本模块的既有实现，供 V4 Runtime 或纯 Fake 测试调用。
能力：封装本文件定义的业务处理、数据模型或运行工具。
输入输出：由调用方传入现有参数，并返回既有调用约定中的结果。
最简示例：from 当前模块 import 公开对象。
"""
from __future__ import annotations

import argparse
from pathlib import Path


# ==================== 补丁常量 ====================
# 当前标记用于幂等安装；旧标记仅用于升级时识别并替换历史版本。
# 配置常量 MARKER：值来自既有运行配置、官方接口约定或当前模块默认值。
MARKER = "// V4_RUNTIME_DETERMINISTIC_INGRESS_V4"
# 配置常量 LEGACY_MARKERS：值来自既有运行配置、官方接口约定或当前模块默认值。
LEGACY_MARKERS = {"// V4_RUNTIME_DETERMINISTIC_INGRESS_V3"}
# 配置常量 IMPORT：值来自既有运行配置、官方接口约定或当前模块默认值。
IMPORT = 'const { spawn: v4RuntimeSpawn, spawnSync: v4RuntimeSpawnSync } = require("node:child_process");\nconst v4RuntimePath = require("node:path");\nconst v4RuntimeCrypto = require("node:crypto");\n'
# 配置常量 BLOCK：值来自既有运行配置、官方接口约定或当前模块默认值。
BLOCK = r'''    // V4_RUNTIME_DETERMINISTIC_INGRESS_V4
    // This fixed openclaw-lark build bypasses workspace inbound_claim hooks.
    // Keep maintenance commands, replies in persisted inquiry topics, and
    // configured internal-group first posts out of the model turn.
    const v4RuntimeRun = (workspaceDir, args, label) => {
        // The OpenClaw ingress worker tears down asynchronous children when
        // this handler returns. Run the deterministic business command to a
        // bounded completion instead, so "claimed" means Runtime ran.
        const result = v4RuntimeSpawnSync('python3', args, {
            cwd: workspaceDir, encoding: 'utf8', timeout: 120000,
            stdio: ['ignore', 'pipe', 'pipe'],
        });
        if (result.error || result.status !== 0) {
            const detail = String(result.stderr || result.error || '').slice(0, 500);
            logger.error(`v4 runtime failed (${label}): status=${result.status}, signal=${result.signal || ''}, detail=${detail}`);
            return false;
        }
        logger.info(`v4 runtime completed (${label})`);
        return true;
    };
    const v4CommandText = ctx.content.trim();
    let v4MaintenanceCommand = '';
    if (v4CommandText === '!状态' || v4CommandText === '！状态') {
        v4MaintenanceCommand = 'runtime-status';
    }
    else if (v4CommandText === '!重启' || v4CommandText === '！重启') {
        v4MaintenanceCommand = 'restart-openclaw';
    }
    else if (/^[!！]加群(?=$|\s|[，,。:：])/.test(v4CommandText)) {
        v4MaintenanceCommand = 'preview-add-group';
    }
    else if (/^确认加群\s+\S+/.test(v4CommandText)) {
        v4MaintenanceCommand = 'confirm-add-group';
    }
    else if (v4CommandText === '!更新SKU' || v4CommandText === '！更新SKU') {
        v4MaintenanceCommand = 'preview-sku-catalog-sync';
    }
    else if (/^确认更新SKU\s+[0-9a-f]{12}$/i.test(v4CommandText)) {
        v4MaintenanceCommand = 'confirm-sku-catalog-sync';
    }
    else if (v4CommandText === '!更新管理员' || v4CommandText === '！更新管理员') {
        v4MaintenanceCommand = 'refresh-admin-cache';
    }
    else if (v4CommandText === '!help' || v4CommandText === '！help') {
        v4MaintenanceCommand = 'command-help';
    }
    else if (['!我的ID', '!我的id', '!我的 ID', '!我的 id', '！我的ID', '！我的id', '！我的 ID', '！我的 id'].includes(v4CommandText)) {
        v4MaintenanceCommand = 'bind-private-chat';
    }
    if (ctx.chatType !== 'group' && v4MaintenanceCommand) {
        const workspaceDir = process.env.V4_WORKSPACE_ROOT;
        if (!workspaceDir) {
            logger.error('V4_WORKSPACE_ROOT is required for V4 Runtime ingress');
            return;
        }
        const runtimeScript = v4RuntimePath.join(workspaceDir, 'skills/logistics-inquiry-v4/scripts/handle_inquiry_v4.py');
        const child = v4RuntimeSpawn('python3', [runtimeScript, v4MaintenanceCommand,
            '--chat-id', String(ctx.chatId || ''), '--message-id', String(ctx.messageId || ''),
            '--sender-id', String(ctx.senderId || ''), '--sender-name', String(ctx.senderName || ''),
            '--raw-text', ctx.content.trim(), '--group-type', '私聊'],
            { cwd: workspaceDir, detached: true, stdio: 'ignore' });
        child.unref();
        log(`feishu[${account.accountId}]: v4 runtime maintenance claimed before agent dispatch (cmd=${v4MaintenanceCommand}, msg=${ctx.messageId})`);
        logger.info(`v4 runtime maintenance claimed before agent dispatch (cmd=${v4MaintenanceCommand}, msg=${ctx.messageId})`);
        return;
    }
    const v4TopicId = String(ctx.threadId || ctx.rootId || '').trim();
    if (ctx.chatType === 'group' && !ctx.senderIsBot && v4TopicId && ctx.content.trim()) {
        const workspaceDir = process.env.V4_WORKSPACE_ROOT;
        if (!workspaceDir) {
            logger.error('V4_WORKSPACE_ROOT is required for V4 Runtime ingress');
            return;
        }
        const runtimeScript = v4RuntimePath.join(workspaceDir, 'skills/logistics-inquiry-v4/scripts/handle_inquiry_v4.py');
        const routeLookup = v4RuntimeSpawnSync('python3', [runtimeScript, 'resolve-topic-route',
            '--chat-id', String(ctx.chatId || ''), '--topic-id', v4TopicId],
            { cwd: workspaceDir, encoding: 'utf8', timeout: 15000, stdio: ['ignore', 'pipe', 'pipe'] });
        let v4Route = '';
        let v4GroupRole = '';
        let v4GroupConfigured = false;
        try {
            const routeResult = JSON.parse(String(routeLookup.stdout || ''));
            v4Route = routeResult.route || '';
            v4GroupRole = routeResult.group_role || '';
            v4GroupConfigured = routeResult.group_configured === true;
        }
        catch (_) {
            // A lookup failure must not swallow a normal group message.
        }
        if (v4Route === 'supplier_reply' || v4Route === 'internal_followup') {
            const completed = v4RuntimeRun(workspaceDir, [runtimeScript, 'record-bound-topic-reply',
                '--chat-id', String(ctx.chatId || ''), '--topic-id', v4TopicId,
                '--message-id', String(ctx.messageId || ''), '--sender-id', String(ctx.senderId || ''),
                '--sender-name', String(ctx.senderName || ''), '--raw-text', ctx.content.trim()],
                `bound:${v4Route}:${ctx.messageId}`);
            log(`feishu[${account.accountId}]: v4 runtime bound topic ${completed ? 'completed' : 'failed'} before agent dispatch (route=${v4Route}, msg=${ctx.messageId})`);
            logger.info(`v4 runtime bound topic ${completed ? 'completed' : 'failed'} before agent dispatch (route=${v4Route}, msg=${ctx.messageId})`);
            return;
        }
        if (v4Route === 'unbound_topic' && v4GroupRole === 'internal' && v4GroupConfigured) {
            // Preserve the exact Feishu payload.  The Runtime receives three
            // independently calculated attestations, so it rejects a payload
            // if any later handoff truncates or changes the original text.
            const v4RawText = String(ctx.content || '');
            const v4RawTextByteLength = String(Buffer.byteLength(v4RawText, 'utf8'));
            const v4RawTextSha256 = v4RuntimeCrypto.createHash('sha256').update(v4RawText, 'utf8').digest('hex');
            const v4RawTextLastNonemptyLine = v4RawText.split(/\r?\n/).reverse().find((line) => line.trim())?.trim() || '';
            const completed = v4RuntimeRun(workspaceDir, [runtimeScript, 'process-inbound-topic',
                '--chat-id', String(ctx.chatId || ''), '--topic-id', v4TopicId,
                '--message-id', String(ctx.messageId || ''), '--sender-id', String(ctx.senderId || ''),
                '--sender-name', String(ctx.senderName || ''), '--raw-text', v4RawText,
                '--raw-text-byte-length', v4RawTextByteLength, '--raw-text-sha256', v4RawTextSha256,
                '--raw-text-last-nonempty-line', v4RawTextLastNonemptyLine],
                `internal_first_post:${ctx.messageId}`);
            log(`feishu[${account.accountId}]: v4 runtime internal first post ${completed ? 'completed' : 'failed'} before agent dispatch (msg=${ctx.messageId})`);
            logger.info(`v4 runtime internal first post ${completed ? 'completed' : 'failed'} before agent dispatch (msg=${ctx.messageId})`);
            return;
        }
    }
'''


def _ensure_imports(text: str) -> str:
    """功能：执行“ ensure imports”对应的既有处理步骤，不改变调用约定。

关键参数：text；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    """Keep the V4-only Node imports to exactly one declaration each."""
    for line in IMPORT.splitlines():
        text = text.replace(line + "\n", "")
    return text.replace('"use strict";\n', '"use strict";\n' + IMPORT, 1)


def patch(path: Path) -> str:
    """功能：执行“patch”对应的既有处理步骤，不改变调用约定。

关键参数：path；参数含义以现有调用方和类型标注为准。

可能的异常：输入不符合约定，或依赖的文件、数据库、网络服务失败时，可能传播原有异常。
"""
    text = path.read_text(encoding="utf-8")
    legacy_markers = {
        "// V4_RUNTIME_RESTART_FAST_PATH", "// V4_RUNTIME_MAINTENANCE_FAST_PATH",
        "// V4_RUNTIME_MAINTENANCE_FAST_PATH_V2",
    }
    marker = MARKER if MARKER in text else next((value for value in LEGACY_MARKERS if value in text), "")
    if marker:
        text = _ensure_imports(text)
        start = text.index("    " + marker)
        needle = "    // Bot-loop guard: cap consecutive bot↔bot turns so a runaway debate stops\n"
        end = text.find(needle, start)
        if end < 0:
            raise RuntimeError("unsupported patched openclaw-lark handler: insertion end missing")
        updated = text[:start] + BLOCK + text[end:]
        if updated == text:
            return "already_patched"
        path.write_text(updated, encoding="utf-8")
        return "updated"
    if any(marker in text for marker in legacy_markers):
        backup = path.with_suffix(path.suffix + ".v4-restart-router.orig")
        original = backup.read_text(encoding="utf-8") if backup.exists() else text
        if not backup.exists():
            backup.write_text(original, encoding="utf-8")
        text = original
    needle = "    // Bot-loop guard: cap consecutive bot↔bot turns so a runaway debate stops\n"
    if needle not in text:
        raise RuntimeError("unsupported openclaw-lark handler: insertion point missing")
    backup = path.with_suffix(path.suffix + ".v4-restart-router.orig")
    if not backup.exists():
        backup.write_text(text, encoding="utf-8")
    text = _ensure_imports(text)
    path.write_text(text.replace(needle, BLOCK + needle, 1), encoding="utf-8")
    return "patched"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--handler", required=True, help="Path to the target OpenClaw Lark inbound handler")
    args = parser.parse_args()
    print(patch(Path(args.handler)))
