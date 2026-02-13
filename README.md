# Metabase AI Analyst

AI-powered analysis panel for Metabase. Adds a floating "AI Анализ" button to every Metabase page that opens a chat panel with AI-generated insights about your dashboards and cards.

## How it works

```
Browser → Nginx (injects JS) → Metabase UI + AI button
                ↓
         Click "AI Анализ"
                ↓
         JS → /api/ai/... → Flask API (port 5050)
                                ↓
                        Metabase API (get card data)
                                ↓
                        OpenRouter LLM (analyze)
                                ↓
                        JSON response → Chat panel
```

## Features

- Analyze any card or dashboard with one click
- Follow-up questions in chat
- Smart hint suggestions based on available data
- Works with any Metabase database (MySQL, PostgreSQL, etc.)
- Customizable prompts via `prompts.json`
- No Metabase modifications — works via nginx injection

## Quick Install

```bash
git clone https://github.com/YOUR_USER/metabase-ai-analyst.git
cd metabase-ai-analyst
sudo bash install.sh
```

Then edit:
1. `/opt/metabase-ai-analyst/.env` — credentials
2. `/etc/nginx/conf.d/metabase-ai.conf` — domain + SSL

```bash
nginx -t && systemctl reload nginx
systemctl restart metabase-ai
```

## Configuration

All config via environment variables (`.env` file):

| Variable | Description | Default |
|---|---|---|
| `METABASE_URL` | Metabase internal URL | `http://localhost:3000` |
| `METABASE_USER` | Metabase admin email | — |
| `METABASE_PASS` | Metabase admin password | — |
| `OPENROUTER_KEY` | OpenRouter API key | — |
| `AI_MODEL` | LLM model ID | `google/gemini-2.0-flash-001` |
| `LISTEN_PORT` | Flask API port | `5050` |

## Custom Prompts

Create `prompts.json` next to `metabase_ai_api.py` to override default prompts:

```json
{
  "card_analyze": "Your custom prompt for card analysis. Available vars: {name}, {data_preview}",
  "card_question": "Your custom prompt. Vars: {name}, {data_preview}, {question}",
  "dashboard_analyze": "Your custom prompt. Vars: {name}, {data_preview}",
  "dashboard_question": "Your custom prompt. Vars: {name}, {data_preview}, {question}"
}
```

## API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/api/analyze/<card_id>` | GET | Analyze a card |
| `/api/analyze/<card_id>/question` | POST | Ask follow-up about card |
| `/api/dashboard/<dashboard_id>` | GET | Analyze a dashboard |
| `/api/dashboard/<dashboard_id>/question` | POST | Ask follow-up about dashboard |
| `/api/health` | GET | Health check |

## File Structure

```
metabase-ai-analyst/
├── metabase_ai_api.py          # Flask API server
├── static/ai-analyst.js        # Injected JS (chat panel UI)
├── nginx/metabase-ai.conf.example  # Nginx config template
├── systemd/metabase-ai.service # Systemd service
├── install.sh                  # Auto-installer
├── requirements.txt            # Python dependencies
├── .env.example                # Config template
└── prompts.json (optional)     # Custom AI prompts
```

## Requirements

- Python 3.8+
- Nginx (as reverse proxy for Metabase)
- Metabase instance
- OpenRouter API key (https://openrouter.ai)
