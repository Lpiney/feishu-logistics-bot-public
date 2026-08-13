# 开源物流询价系统

版本：`v1.0.0`

一个采用 MIT 许可证、可用于飞书话题的物流询价系统参考实现。它创建询价、归集供应商报价、计算可比较总价、给出候选建议，并保留可审计的 SQLite 工作流账本。

## 部署教程

面向 Windows 与 macOS 的 AI Agent 云端运维教程见[中文部署指南](docs/中文部署指南.md)：从 SSH Key、本机 Codex/Claude Code/OpenCode 控制云端 OpenClaw，到查日志、修 Bug、飞书配置、测试验收和回滚。请先在独立测试群和测试表格中跑通，再接入真实业务。

## 包含内容

- 用于飞书话题路由、建单、报价归一化和工作流投影的 Python Runtime。
- 不访问飞书、多维表格或 LLM 服务的纯 Fake 回归测试。
- 不含生产标识或业务记录的配置与 SKU 目录模板。

## 不包含的内容

- API keys, app secrets, group/topic/message IDs, Bitable IDs, production SQLite files, model prompts and token audits.
- Customer, supplier, product, quotation, incident, or production-operation records.
- Cloud-host-specific OpenClaw configuration and deployment commands.

## 本地启动

1. Copy `.env.example` to a local ignored credentials file such as `workspace/secrets/.env`, then fill in your own credentials.
2. Set the referenced environment variables in the included placeholder configuration `workspace/data/runtime_config.json`. Keep the `.example.json` file as the pristine template.
3. Replace `workspace/data/products-info.example.csv` with your own SKU data, then generate its local catalogue:

   ```sh
   cp workspace/data/products-info.example.csv workspace/data/products-info.csv
   python3 workspace/scripts/build_product_catalog.py
   ```

4. Run the offline regression suite:

   ```sh
   python3 tests/test_runtime.py
   ```

## 安全说明

Never commit credentials, Feishu/Bitable identifiers, runtime databases, token ledgers, production logs, or message exports. Treat all provider keys and business messages as confidential. This repository is a code reference, not a production deployment package.

## 许可证

[MIT](LICENSE)
