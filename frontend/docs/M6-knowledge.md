# Milestone 6 — Knowledge and Answers with Sources

## Run

Stop backend and frontend. From the existing project root (where app and frontend folders exist):

```powershell
python apply_lumi_m6.py
python apply_lumi_m6.py --apply
python -m pip install pypdf openpyxl python-docx
python -m unittest discover -s tests -p "test_ui_knowledge.py" -v
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The three optional parsers are needed only for PDF, XLSX, DOCX. No new npm dependency.
In another terminal:

```powershell
cd frontend
npm run build
npm run dev
```

Use the existing local access token to connect. Grant workspace/knowledge in Files if not already allowed; choose it (or its absolute path as a subfolder under the allowed root) in Index. Do not grant the whole disk.

## Demo (fictional data only)

```powershell
New-Item -ItemType Directory -Force workspace/knowledge/demo | Out-Null
Set-Content -Encoding utf8 workspace/knowledge/demo/budget-original.txt 'Project budget is $100,000.'
Set-Content -Encoding utf8 workspace/knowledge/demo/budget-revised.txt 'Project budget is $120,000.'
```

Choose the allowed knowledge/demo directory (absolute path), Start / refresh index. Both files should be changed on first index, unchanged on second. Ask "What is the project budget?" with model unchecked. Both sources appear; potential contradiction shown side by side. Choose A, B, or Ignore. The preference is recorded, not a change to documents. Click a citation/view matching passage; terms highlighted. Ask "What is the unicorn policy?" → no supporting evidence. Update one file, verify old citations become unavailable, refresh, and see changed counts. Revoke folder from Files; new retrieval and source read must fail, including agent search. Existing prior chat transcripts cannot be revoked. Open Quality, add a question with expected source, run evaluation, repeat after changes; chart shows Hit@5 and MRR.

## Flow and architecture

Document → recursive allowlisted scan → format parser → 1,200-char passages with 150-char overlap → SHA-256 dedup/change detection → SQLite FTS5 BM25 keyword retrieval → exact excerpts → optional configured Gemini/Claude selects source IDs → permission and hash recheck → answer cards and citations. Default is entirely local. The optional model call sends excerpts and question with best-effort PII masking; it cannot use tools or invent quotes in this screen. It uses M5 model catalog, fallback and accounting. Failed/invalid model selection falls back to local excerpts.

Index and quality tables are in data/ui_knowledge.db (or configured data directory). Retries re-scan and skip unchanged content; files are capped at 500, 20 MiB each, 200k extracted characters; archive and PDF limits apply. PDF OCR, legacy .xls, embeddings/vector similarity, semantic contradiction classification, true generative synthesis and real provider tests are not part of this essential implementation. Contradiction detection is a numeric same-topic heuristic, not a fact verdict. Scores measure lexical retrieval, not answer correctness. Progress is files processed; an interrupted scan can be retried. Existing browser cache can briefly show already returned evidence until revalidation; local security model trusts this machine and is not a hardened multi-user sandbox. Data already sent to providers or stored in old conversations cannot be recalled.

This M6 replaces the mounted /knowledge/stats, /knowledge/refresh, /knowledge/search router with a new implementation (refresh returns a job, search returns ranked passages). Existing legacy index files are untouched. Rebuild selected folder; no import of old index. Chat/workflow policy tools use the new index. Other historical APIs and old graph checkpoints are not audited. Local token authentication stays in place. Purge removes inaccessible cached entries logically from the new index; it is not secure disk erasure. Only one folder is indexed at a time. Use one backend worker, not multi-process workers.

## New endpoints

GET /api/ui/knowledge/status
POST /api/ui/knowledge/index {folder}
GET /api/ui/knowledge/jobs/{id}
POST /api/ui/knowledge/jobs/{id}/cancel or /retry
POST /api/ui/knowledge/purge
POST /api/ui/knowledge/ask {question,use_model}
GET /api/ui/knowledge/sources/{id}
POST /api/ui/knowledge/judgment {a,b,choice}
GET/POST /api/ui/knowledge/questions
DELETE /api/ui/knowledge/questions/{id}
GET/POST /api/ui/knowledge/evaluations

## Git

Review git status and diff; never commit .env, data databases, access token, private workspace files, virtual environments or backup folders. Stage only application code and tests. Commit after successful build and live smoke tests.
