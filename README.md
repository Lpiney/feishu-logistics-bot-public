# Feishu Logistics Inquiry Bot V4

An MIT-licensed, privacy-safe reference implementation of a Feishu topic-based logistics inquiry workflow. It creates inquiries, gathers supplier quotes, computes comparable totals, recommends candidates, and preserves an auditable SQLite workflow ledger.

## What is included

- Python Runtime for Feishu topic routing, inquiry creation, quote normalization, and workflow projection.
- Pure-Fake regression tests that do not contact Feishu, Bitable, or LLM providers.
- Configuration and SKU catalogue templates with no production identifiers or business records.

## What is deliberately not included

- API keys, app secrets, group/topic/message IDs, Bitable IDs, production SQLite files, model prompts and token audits.
- Customer, supplier, product, quotation, incident, or production-operation records.
- Cloud-host-specific OpenClaw configuration and deployment commands.

## Local setup

1. Copy `.env.example` to a local ignored credentials file such as `workspace-v4/secrets/.env`, then fill in your own credentials.
2. Set the referenced environment variables in the included placeholder configuration `workspace-v4/data/runtime_config_v4.json`. Keep the `.example.json` file as the pristine template.
3. Replace `workspace-v4/data/products-info.example.csv` with your own SKU data, then generate its local catalogue:

   ```sh
   cp workspace-v4/data/products-info.example.csv workspace-v4/data/products-info.csv
   python3 workspace-v4/scripts/build_product_catalog_v08.py
   ```

4. Run the offline regression suite:

   ```sh
   python3 tests/test_v4_runtime.py
   ```

## Security

Never commit credentials, Feishu/Bitable identifiers, runtime databases, token ledgers, production logs, or message exports. Treat all provider keys and business messages as confidential. This repository is a code reference, not a production deployment package.

## License

[MIT](LICENSE)
