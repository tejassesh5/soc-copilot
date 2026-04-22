# soc-copilot — Design Spec
**Date:** 2026-04-22  
**Status:** Approved  
**Arc position:** #4 of 4 (detect → validate → hunt → **triage**)

---

## Purpose

AI-powered SOC alert triage tool. Ingest security alerts via webhook or UI paste, enrich with similar past alerts and detection-forge rules, run Gemini triage to produce verdict + reasoning + MITRE mapping, let analyst confirm true positives which are automatically promoted to detection-forge as new CTI — closing the full arc loop.

---

## Architecture

```
Alert (webhook JSON POST / UI free-text paste)
        │
        ▼
   [Normalizer]   JSON dict / free-text → Alert(id, title, severity, source, raw, fields)
        │
        ▼
   [Enricher]     two steps:
                  1. embed alert → search own Qdrant (alert history) → similar_alerts[]
                  2. GET detection-forge /api/rules → rules[]
        │
        ▼
   [Triager]      alert + similar_alerts + rules → Gemini → TriageResult
                  (verdict: tp/fp/needs_review, reasoning, MITRE techniques, suggested action)
        │
        ▼
   [Closer]       analyst confirms TP → POST detection-forge /api/cti/ingest/text
                  (closes arc: new CTI → new rule → cycle restarts)
        │
        ▼
   FastAPI + HTMX/Alpine/Tailwind web UI  (port 7003)
```

**Key decisions:**
- Own Qdrant collection (`soc_alerts`) for alert history — semantic dedup + past-context for triage
- detection-forge queried via REST (`GET /api/rules`) — no direct Qdrant coupling between projects
- Same Gemini/Groq gateway fallback pattern as detection-forge and threat-hunt-rag
- SQLite for alert + triage metadata (same aiosqlite pattern)
- Port 7003 (detection-forge=8000, purple-loop=7001, threat-hunt-rag=7002)

---

## Project Structure

```
src/soc_copilot/
├── ingestor/
│   ├── models.py        Alert dataclass
│   └── normalizer.py    JSON dict / free-text → Alert
├── enricher/
│   ├── rule_client.py   GET detection-forge /api/rules → list[dict]
│   └── store.py         Qdrant async wrapper (lazy encoder, same pattern as threat-hunt-rag)
├── triager/
│   ├── gateway.py       Gemini/Groq LLM gateway with fallback
│   ├── models.py        TriageResult, Verdict(tp/fp/needs_review)
│   └── engine.py        alert + similar_alerts + rules → Gemini → TriageResult
├── closer/
│   └── client.py        POST detection-forge /api/cti/ingest/text
├── api/
│   ├── app.py           FastAPI + lifespan (DB init, Qdrant init)
│   ├── deps.py          get_db, get_settings
│   └── routes/
│       ├── alerts.py    POST/GET /api/alerts, GET/DELETE /api/alerts/{id}
│       └── triage.py    POST /api/alerts/{id}/triage, POST /api/alerts/{id}/confirm
├── web/
│   └── templates/
│       ├── index.html        alert list + paste/webhook form
│       └── alert_detail.html triage result + confirm buttons
├── db.py                AlertRecord, TriageRecord (SQLAlchemy async)
└── config.py            Settings: db_url, qdrant_*, gemini_api_key, groq_api_key,
                                   detection_forge_url, port
```

---

## Data Models

### AlertRecord
| field | type | notes |
|---|---|---|
| id | str(36) UUID | |
| title | str | alert name / rule name |
| source | str | webhook source or "manual" |
| severity | str | info/low/medium/high/critical |
| raw | str | original alert text |
| fields | JSON | parsed key-value pairs |
| triaged | bool | False until triage run |
| created_at | datetime | |

### TriageRecord
| field | type | notes |
|---|---|---|
| id | str(36) UUID | |
| alert_id | FK → AlertRecord | |
| verdict | str | tp/fp/needs_review |
| reasoning | str | Gemini explanation |
| techniques | JSON | list of MITRE technique IDs |
| matched_rule_ids | JSON | rule IDs from detection-forge |
| suggested_action | str | hunt/escalate/close/monitor |
| confirmed | bool | analyst has confirmed verdict |
| confirmed_cti_id | str\|None | CTI ID returned from detection-forge on TP confirm |
| created_at | datetime | |

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| POST | /api/alerts | Ingest alert (JSON body or `{"text": "..."}` free-text) |
| GET | /api/alerts | List alerts (newest first) |
| GET | /api/alerts/{id} | Alert detail + triage result |
| DELETE | /api/alerts/{id} | Delete alert + Qdrant point |
| POST | /api/alerts/{id}/triage | Run triage (embed → enrich → Gemini) |
| POST | /api/alerts/{id}/confirm | Confirm verdict; if TP → promote to detection-forge |
| GET | /health | Health check |

---

## Error Handling

| Scenario | Behaviour |
|---|---|
| detection-forge unavailable on enrich | triage proceeds with rules=[] (degraded, not broken) |
| Qdrant unavailable on startup | `app.state.vector_store = None`, triage skips similar-alert search |
| Both LLMs fail | TriageResult with verdict=`needs_review`, error field set |
| Alert already triaged | re-triage allowed (overwrites existing TriageRecord) |
| Already confirmed | confirm returns 409 |
| Free-text with no parseable fields | Alert created with fields={}, raw=full text — normalizer never raises |

---

## Testing

- **Unit:** normalizer (JSON + free-text), engine (mocked gateway + store), gateway fallback, rule_client, closer client
- **Unit:** Qdrant store wrapper (mock client), triage verdict parsing
- **Integration:** full alert→triage flow (in-memory SQLite + mocked Gemini + mocked detection-forge)
- **Target:** ~25 tests, pytest-asyncio, same patterns as threat-hunt-rag

---

## Out of Scope (v0.1.0)

- Real-time alert streaming (SSE/WebSocket)
- Multi-analyst collaboration / alert assignment
- SOAR playbook execution
- Auth / multi-user
- Elastic/Splunk native connector (webhook covers integration)

---

## Integration with SOC Arc

```
detection-forge  →  purple-loop  →  threat-hunt-rag  →  soc-copilot
  forge rules       validate          hunt logs          triage alerts
                                                              ↓
                                                      confirm TP finding
                                                              ↓
                                                      detection-forge
                                                        (new CTI → new rule)
```
