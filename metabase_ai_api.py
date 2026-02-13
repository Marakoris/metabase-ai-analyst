#!/usr/bin/env python3
"""
Metabase AI Analyst — AI-powered analysis for Metabase dashboards and cards.
Injects a chat panel into Metabase UI via nginx sub_filter + JS.
Uses OpenRouter (LLM) to analyze card/dashboard data.

Config via environment variables or .env file.
"""

import os
from flask import Flask, jsonify, request
from flask_cors import CORS
import requests
import json

app = Flask(__name__)
CORS(app)

# --- Configuration (env vars or .env) ---
METABASE_URL = os.environ.get("METABASE_URL", "http://localhost:3000")
METABASE_USER = os.environ.get("METABASE_USER", "admin@example.com")
METABASE_PASS = os.environ.get("METABASE_PASS", "changeme")

OPENROUTER_KEY = os.environ.get("OPENROUTER_KEY", "")
OPENROUTER_URL = os.environ.get("OPENROUTER_URL", "https://openrouter.ai/api/v1/chat/completions")
AI_MODEL = os.environ.get("AI_MODEL", "google/gemini-2.0-flash-001")

LISTEN_HOST = os.environ.get("LISTEN_HOST", "0.0.0.0")
LISTEN_PORT = int(os.environ.get("LISTEN_PORT", "5050"))

# Language for prompts (ru/en)
LANG = os.environ.get("LANG_PROMPTS", "ru")


# --- Metabase helpers ---

def get_metabase_session():
    r = requests.post(METABASE_URL + "/api/session", json={
        "username": METABASE_USER,
        "password": METABASE_PASS
    })
    return r.json().get("id")


def get_card_data(card_id, session):
    headers = {"X-Metabase-Session": session}
    card = requests.get(f"{METABASE_URL}/api/card/{card_id}", headers=headers).json()
    results = requests.post(f"{METABASE_URL}/api/card/{card_id}/query", headers=headers).json()

    return {
        "name": card.get("name", "Unknown"),
        "columns": [c.get("display_name", c.get("name")) for c in results.get("data", {}).get("cols", [])],
        "rows": results.get("data", {}).get("rows", [])[:100],
        "row_count": len(results.get("data", {}).get("rows", []))
    }


def get_dashboard_data(dashboard_id, session):
    headers = {"X-Metabase-Session": session}
    dash = requests.get(f"{METABASE_URL}/api/dashboard/{dashboard_id}", headers=headers).json()

    dashboard_name = dash.get("name", "Dashboard")
    cards_data = []

    for dashcard in dash.get("dashcards", []):
        card = dashcard.get("card")
        if card and card.get("id"):
            try:
                card_data = get_card_data(card["id"], session)
                cards_data.append(card_data)
            except:
                pass

    return {
        "name": dashboard_name,
        "cards": cards_data
    }


# --- Formatters ---

def format_data_preview(card_data):
    cols = card_data["columns"]
    rows = card_data["rows"]
    total = card_data["row_count"]

    preview = f"Записей: {total}\n"
    preview += "Колонки: " + ", ".join(str(c) for c in cols) + "\n"
    for row in rows[:30]:
        preview += str(row) + "\n"
    return preview


def format_dashboard_preview(dashboard_data):
    preview = f"Дашборд: {dashboard_data['name']}\n"
    preview += f"Карточек: {len(dashboard_data['cards'])}\n\n"

    for i, card in enumerate(dashboard_data['cards'], 1):
        preview += f"--- {card['name']} ---\n"
        preview += f"Записей: {card['row_count']}, Колонки: {card['columns']}\n"
        for row in card['rows'][:5]:
            preview += str(row) + "\n"
        preview += "\n"

    return preview


# --- AI ---

def call_ai(prompt, max_tokens=4000):
    response = requests.post(
        OPENROUTER_URL,
        headers={
            "Authorization": f"Bearer {OPENROUTER_KEY}",
            "Content-Type": "application/json"
        },
        json={
            "model": AI_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens
        },
        timeout=120
    )
    result = response.json()
    return result["choices"][0]["message"]["content"]


def parse_ai_response(response_text):
    try:
        response_text = response_text.strip()
        if response_text.startswith("```"):
            response_text = response_text.split("```")[1]
            if response_text.startswith("json"):
                response_text = response_text[4:]
        data = json.loads(response_text)
        return data.get("analysis", response_text), data.get("hints", [])
    except:
        return response_text, []


# --- Prompt templates ---
# Loaded from prompts.json if exists, otherwise defaults

def load_prompts():
    prompts_file = os.path.join(os.path.dirname(__file__), "prompts.json")
    if os.path.exists(prompts_file):
        with open(prompts_file, "r") as f:
            return json.load(f)
    return None

CUSTOM_PROMPTS = load_prompts()

FORMAT_INSTRUCTION = """
ВАЖНО по форматированию:
- НЕ используй markdown (никаких **, *, ```, ###)
- Используй эмодзи как заголовки секций
- Используй перенос строки для разделения секций
- Для списков используй тире (-)
- Числа выделяй скобками или просто пиши как есть
"""

HINTS_INSTRUCTION = """
"hints" - это 5 ВОПРОСОВ для дальнейшего анализа данных.
ВАЖНО: это должны быть именно ВОПРОСЫ (со знаком ?), а НЕ рекомендации или решения!

КРИТИЧЕСКИ ВАЖНО: вопросы должны быть ТОЛЬКО про те данные, которые реально есть в предоставленных карточках.
Не задавай вопросы про данные, которых нет в карточках (география, время суток и т.п. — только если это есть в колонках).

Примеры ПРАВИЛЬНЫХ hints:
- "📈 Какой тренд за последний месяц?"
- "🔝 Какие топ-5 позиций по выручке?"
- "📉 Где самые большие потери?"
- "🔍 Какие аномалии видны в данных?"
- "📊 Как соотносятся показатели между группами?"
"""


def get_prompt(prompt_type, **kwargs):
    """Get prompt from custom prompts.json or use default."""
    if CUSTOM_PROMPTS and prompt_type in CUSTOM_PROMPTS:
        return CUSTOM_PROMPTS[prompt_type].format(**kwargs)

    if prompt_type == "card_analyze":
        return f"""Ты — аналитик. Проанализируй данные карточки "{kwargs['name']}".

{kwargs['data_preview']}

Напиши РАЗВЁРНУТЫЙ анализ по структуре:

📊 Что показывают данные — опиши ключевые цифры и что они означают для бизнеса

📈 Выводы — какие тренды и закономерности видны, что хорошо, что плохо, сравни показатели между собой

⚡ Рекомендации — конкретные действия для улучшения показателей (минимум 3 пункта)

{FORMAT_INSTRUCTION}

Ответь JSON:
{{
  "analysis": "Полный текст анализа со всеми тремя секциями",
  "hints": ["вопрос1?", "вопрос2?", "вопрос3?", "вопрос4?", "вопрос5?"]
}}

{HINTS_INSTRUCTION}

Только JSON, без markdown."""

    elif prompt_type == "card_question":
        return f"""Ты — аналитик. Данные карточки "{kwargs['name']}":
{kwargs['data_preview']}

Вопрос пользователя: {kwargs['question']}

Дай развёрнутый ответ с конкретными цифрами из данных. Если уместно — добавь выводы и рекомендации.

{FORMAT_INSTRUCTION}

JSON:
{{
  "analysis": "Развёрнутый ответ с цифрами и эмодзи",
  "hints": ["вопрос1?", "вопрос2?", "вопрос3?"]
}}

{HINTS_INSTRUCTION}

Только JSON."""

    elif prompt_type == "dashboard_analyze":
        return f"""Ты — senior аналитик. Проанализируй ВСЕ данные дашборда "{kwargs['name']}".

{kwargs['data_preview']}

Напиши РАЗВЁРНУТЫЙ комплексный анализ по следующей структуре:

📊 Общая картина — ключевые метрики дашборда, общее состояние

📈 Тренды — какая динамика видна в данных

🔍 Проблемные зоны — что требует внимания

💡 Выводы — 3-5 ключевых инсайтов из данных

⚡ Рекомендации — минимум 5 конкретных действий для улучшения показателей

Указывай КОНКРЕТНЫЕ цифры и проценты из данных. Пиши подробно.
Рекомендации и выводы делай ТОЛЬКО на основе предоставленных данных. Не предполагай наличие данных, которых нет.

{FORMAT_INSTRUCTION}

Ответь JSON:
{{
  "analysis": "Полный текст анализа со всеми секциями",
  "hints": ["вопрос1?", "вопрос2?", "вопрос3?", "вопрос4?", "вопрос5?"]
}}

{HINTS_INSTRUCTION}

Только JSON."""

    elif prompt_type == "dashboard_question":
        return f"""Ты — senior аналитик. Данные дашборда "{kwargs['name']}":
{kwargs['data_preview']}

Вопрос пользователя: {kwargs['question']}

Дай развёрнутый ответ с конкретными цифрами из данных. Добавь выводы и рекомендации где уместно.

{FORMAT_INSTRUCTION}

JSON:
{{
  "analysis": "Развёрнутый ответ с цифрами и эмодзи",
  "hints": ["вопрос1?", "вопрос2?", "вопрос3?"]
}}

{HINTS_INSTRUCTION}

Только JSON."""


# --- Routes ---

@app.route("/api/analyze/<int:card_id>", methods=["GET"])
def analyze_card(card_id):
    try:
        session = get_metabase_session()
        card_data = get_card_data(card_id, session)
        data_preview = format_data_preview(card_data)
        name = card_data["name"]

        prompt = get_prompt("card_analyze", name=name, data_preview=data_preview)
        response_text = call_ai(prompt)
        analysis, hints = parse_ai_response(response_text)

        return jsonify({"success": True, "card_name": name, "analysis": analysis, "hints": hints})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


@app.route("/api/analyze/<int:card_id>/question", methods=["POST"])
def analyze_question(card_id):
    try:
        question = request.json.get("question", "")
        session = get_metabase_session()
        card_data = get_card_data(card_id, session)
        data_preview = format_data_preview(card_data)
        name = card_data["name"]

        prompt = get_prompt("card_question", name=name, data_preview=data_preview, question=question)
        response_text = call_ai(prompt)
        analysis, hints = parse_ai_response(response_text)

        return jsonify({"success": True, "card_name": name, "analysis": analysis, "hints": hints})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


@app.route("/api/dashboard/<int:dashboard_id>", methods=["GET"])
def analyze_dashboard(dashboard_id):
    try:
        session = get_metabase_session()
        dashboard_data = get_dashboard_data(dashboard_id, session)
        data_preview = format_dashboard_preview(dashboard_data)
        name = dashboard_data["name"]

        prompt = get_prompt("dashboard_analyze", name=name, data_preview=data_preview)
        response_text = call_ai(prompt, max_tokens=6000)
        analysis, hints = parse_ai_response(response_text)

        return jsonify({"success": True, "dashboard_name": name, "analysis": analysis, "hints": hints, "cards_count": len(dashboard_data["cards"])})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


@app.route("/api/dashboard/<int:dashboard_id>/question", methods=["POST"])
def dashboard_question(dashboard_id):
    try:
        question = request.json.get("question", "")
        session = get_metabase_session()
        dashboard_data = get_dashboard_data(dashboard_id, session)
        data_preview = format_dashboard_preview(dashboard_data)
        name = dashboard_data["name"]

        prompt = get_prompt("dashboard_question", name=name, data_preview=data_preview, question=question)
        response_text = call_ai(prompt, max_tokens=4000)
        analysis, hints = parse_ai_response(response_text)

        return jsonify({"success": True, "dashboard_name": name, "analysis": analysis, "hints": hints})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "model": AI_MODEL, "metabase": METABASE_URL})


if __name__ == "__main__":
    app.run(host=LISTEN_HOST, port=LISTEN_PORT, debug=False)
