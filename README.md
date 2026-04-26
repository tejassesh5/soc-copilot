# soc-copilot

AI-powered SOC alert triage. Arc position #4 of 4 in the SOC analyst portfolio.

## What it does

- Ingest alerts via webhook (JSON POST) or UI free-text paste
- AI triage: true positive / false positive / needs review + MITRE technique mapping
- Enriched with similar past alerts (Qdrant semantic search) + detection-forge rules
- Analyst confirms TP → promotes to detection-forge as CTI (closes the arc loop)

## Stack

Python 3.11 · FastAPI · SQLite · Qdrant · sentence-transformers · Gemini/Groq · Alpine · Tailwind

## Run

```bash
pip install -e .
python -m uvicorn "soc_copilot.api.app:create_app" --factory --port 7003
```

Open http://localhost:7003

## Webhook

```bash
curl -X POST http://localhost:7003/api/alerts \
  -H "Content-Type: application/json" \
  -d '{"title": "Brute Force SSH", "severity": "high", "src_ip": "10.0.0.99"}'
```

## Arc

detection-forge (rules) → purple-loop (validate) → threat-hunt-rag (hunt) → **soc-copilot (triage)**
                                                                                        ↓
                                                                             confirmed TP → detection-forge
