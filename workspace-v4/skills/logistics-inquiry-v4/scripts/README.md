# Scripts

This directory contains the V4 runtime for Feishu topic-mode groups.

Planned main entry:

```bash
python3 handle_inquiry_v4.py create-inquiry-topic ...
python3 handle_inquiry_v4.py record-supplier-topic-reply ...
```

V4 keeps the Feishu main and supplier tables for business facts.  A local
SQLite runtime ledger now owns:

- topic binding
- idempotency
- context recovery
- delivery audit

The retired Feishu technical table is historical backup only; the Runtime no
longer reads or writes it.
