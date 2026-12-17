import os
import json
from flask import Flask, render_template, request, redirect, url_for, jsonify, session
from google import genai

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "ekeb-super-secret-key-2026")

DATA_FILE = 'specialties.json'
ADMIN_PIN = '1234'

# Вставь сюда свой ключ из Google AI Studio или задай переменную окружения GEMINI_API_KEY
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "ВСТАВЬ_СЮДА_СВОЙ_API_КЛЮЧ")

ai_client = None
if GEMINI_API_KEY and GEMINI_API_KEY != "ВСТАВЬ_СЮДА_СВОЙ_API_КЛЮЧ":
    ai_client = genai.Client(api_key=GEMINI_API_KEY)


def load_data():
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_data(data):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


@app.route('/')
def index():
    specialties = load_data()
    is_admin = bool(session.get('is_admin', False))
    return render_template('index.html', specialties=specialties, is_admin=is_admin)


@app.route('/admin/login', methods=['POST'])
def admin_login():
    data = request.get_json(silent=True) or {}
    pin = (data.get('pin') or '').strip()
    if pin == ADMIN_PIN:
        session['is_admin'] = True
        return jsonify({"success": True})
    return jsonify({"success": False, "error": "Неверный PIN-код"}), 401


@app.route('/admin/logout', methods=['POST'])
def admin_logout():
    session.pop('is_admin', None)
    return jsonify({"success": True})


@app.route('/add', methods=['POST'])
def add_specialty():
    if not session.get('is_admin'):
        return redirect(url_for('index'))

    specialties = load_data()
    new_spec = {
        "code": request.form.get('code', '').strip(),
        "name": request.form.get('name', '').strip(),
        "qualification": request.form.get('qualification', '').strip(),
        "duration_9": request.form.get('duration_9', '').strip(),
        "duration_11": request.form.get('duration_11', '').strip(),
        "form": request.form.get('form', '').strip() or "Очная",
        "grant": request.form.get('grant', '').strip() or "Нет",
        "price": request.form.get('price', '').strip() or "380 000 ₸",
        "skills": request.form.get('skills', '').strip(),
        "description": request.form.get('description', '').strip(),
        "status": "Добавлено администратором"
    }
    specialties.append(new_spec)
    save_data(specialties)
    return redirect(url_for('index'))


@app.route('/edit/<int:index>', methods=['POST'])
def edit_specialty(index):
    if not session.get('is_admin'):
        return redirect(url_for('index'))

    specialties = load_data()
    if 0 <= index < len(specialties):
        specialties[index]["code"] = request.form.get('code', '').strip()
        specialties[index]["name"] = request.form.get('name', '').strip()
        specialties[index]["qualification"] = request.form.get('qualification', '').strip()
        specialties[index]["duration_9"] = request.form.get('duration_9', '').strip()
        specialties[index]["duration_11"] = request.form.get('duration_11', '').strip()
        specialties[index]["form"] = request.form.get('form', '').strip()
        specialties[index]["grant"] = request.form.get('grant', '').strip()
        specialties[index]["price"] = request.form.get('price', '').strip()
        specialties[index]["skills"] = request.form.get('skills', '').strip()
        specialties[index]["description"] = request.form.get('description', '').strip()
        save_data(specialties)
    return redirect(url_for('index'))


@app.route('/delete/<int:index>', methods=['POST'])
def delete_specialty(index):
    if not session.get('is_admin'):
        return redirect(url_for('index'))

    specialties = load_data()
    if 0 <= index < len(specialties):
        specialties.pop(index)
        save_data(specialties)
    return redirect(url_for('index'))


@app.route('/api/chat', methods=['POST'])
def api_chat():
    data = request.get_json(silent=True) or {}
    user_message = (data.get('message') or '').strip()
    history = data.get('history') or []
    lang = data.get('lang') or 'ru'

    if not user_message:
        return jsonify({"error": "Empty message"}), 400

    if not ai_client:
        return jsonify({"fallback": True, "reason": "API key not configured"}), 200

    specialties = load_data()
    specs_json = json.dumps(specialties, ensure_ascii=False, indent=2)

    lang_instruction = {
        "ru": "Отвечай на живом, дружелюбном русском языке.",
        "kz": "Тірі, достық қарым-қатынастағы қазақ тілінде жауап бер.",
        "en": "Reply in natural, friendly, conversational English."
    }.get(lang, "Отвечай на живом, дружелюбном русском языке.")

    system_prompt = f"""
Ты — живой, энергичный и дружелюбный AI-помощник приёмной комиссии колледжа EKEB (ЕКЕБ, г. Актобе).
Общайся естественно, как старший студент-наставник, который искренне хочет помочь абитуриенту выбрать профессию: используй уместные эмодзи, короткие абзацы и списки.

{lang_instruction}

Правила:
1. Опирайся ТОЛЬКО на актуальную базу специальностей колледжа ниже (не выдумывай несуществующие коды, цены или специальности):
{specs_json}
2. Если спрашивают про документы для поступления: заявление, копия удостоверения личности/свидетельства о рождении, подлинник аттестата (9 или 11 класс), медсправка формы № 075-У + флюорография, 4 фото 3×4 см.
3. Если абитуриент сомневается — задай ему 1 уточняющий вопрос и предложи пройти 12-вопросный тест в меню сайта.
4. Отвечай лаконично (3–6 предложений или компактный список), чтобы ответ красиво читался в мини-окне чата.
"""

    conversation_lines = [system_prompt, "\n--- История диалога ---"]
    for msg in history[-8:]:
        role_label = "Абитуриент" if msg.get("role") == "user" else "Консультант EKEB"
        conversation_lines.append(f"{role_label}: {msg.get('text', '')}")
    conversation_lines.append(f"Абитуриент: {user_message}\nКонсультант EKEB:")

    try:
        response = ai_client.models.generate_content(
            model="gemini-2.5-flash",
            contents="\n".join(conversation_lines)
        )
        reply_text = (response.text or "").strip()
        return jsonify({"reply": reply_text, "fallback": False})
    except Exception as e:
        print("Gemini API error:", e)
        return jsonify({"fallback": True, "reason": str(e)}), 200


if __name__ == '__main__':
    app.run(debug=True)