from flask import Flask, render_template, request, jsonify, session
from dotenv import load_dotenv
from groq import Groq
import google.generativeai as genai
import sqlite3
import os
from datetime import datetime

# =========================================
# LOAD ENV
# =========================================

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# =========================================
# FLASK
# =========================================

app = Flask(__name__)

app.secret_key = "nexusai_secret_key"

# =========================================
# DATABASE
# =========================================

DATABASE = "nexusai.db"

def init_db():

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS chats (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_message TEXT,
        ai_response TEXT,
        ai_provider TEXT,
        created_at TEXT
    )
    """)

    conn.commit()
    conn.close()

init_db()

# =========================================
# GROQ
# =========================================

groq_client = Groq(
    api_key=GROQ_API_KEY
)

# =========================================
# GEMINI
# =========================================

genai.configure(
    api_key=GEMINI_API_KEY
)

gemini_model = genai.GenerativeModel(
    "gemini-2.0-flash"
)

# =========================================
# SYSTEM PROMPT
# =========================================

SYSTEM_PROMPT = """
Kamu adalah NexusAI.

Jawab dengan:
- ramah
- pintar
- jelas
- singkat tapi membantu

Jika user bertanya coding:
- berikan code lengkap
- jangan dipotong
- gunakan best practice

Gunakan bahasa yang sama dengan user.
"""

# =========================================
# SAVE CHAT
# =========================================

def save_chat(user_message, ai_response, ai_provider):

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute("""
    INSERT INTO chats (
        user_message,
        ai_response,
        ai_provider,
        created_at
    )
    VALUES (?, ?, ?, ?)
    """, (
        user_message,
        ai_response,
        ai_provider,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))

    conn.commit()
    conn.close()

# =========================================
# GET HISTORY
# =========================================

def get_chat_history(limit=10):

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute("""
    SELECT user_message, ai_response
    FROM chats
    ORDER BY id DESC
    LIMIT ?
    """, (limit,))

    rows = cursor.fetchall()

    conn.close()

    history = []

    for row in reversed(rows):

        history.append({
            "user": row[0],
            "assistant": row[1]
        })

    return history

# =========================================
# GROQ AI
# =========================================

def groq_ai(prompt):

    history = get_chat_history()

    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT
        }
    ]

    for chat in history:

        messages.append({
            "role": "user",
            "content": chat["user"]
        })

        messages.append({
            "role": "assistant",
            "content": chat["assistant"]
        })

    messages.append({
        "role": "user",
        "content": prompt
    })

    chat_completion = groq_client.chat.completions.create(
        messages=messages,
        model="llama-3.3-70b-versatile",
        temperature=0.7,
        max_tokens=2048
    )

    response = chat_completion.choices[0].message.content

    return response

# =========================================
# GEMINI AI
# =========================================

def gemini_ai(prompt):

    history = get_chat_history()

    full_prompt = SYSTEM_PROMPT + "\n\n"

    for chat in history:

        full_prompt += f"""
User: {chat['user']}
Assistant: {chat['assistant']}
"""

    full_prompt += f"\nUser: {prompt}"

    response = gemini_model.generate_content(
        full_prompt
    )

    return response.text

# =========================================
# SMART ROUTER
# =========================================

def smart_router(prompt):

    prompt_lower = prompt.lower()

    coding_keywords = [
        "code",
        "coding",
        "python",
        "bug",
        "error",
        "script",
        "program",
        "html",
        "css",
        "javascript",
        "flask",
        "api",
        "database",
        "sql",
        "login",
        "register"
    ]

    # coding → Gemini
    if any(word in prompt_lower for word in coding_keywords):

        response = gemini_ai(prompt)

        save_chat(
            prompt,
            response,
            "Gemini"
        )

        return {
            "response": response,
            "provider": "Gemini"
        }

    # prompt panjang → Gemini
    if len(prompt) > 500:

        response = gemini_ai(prompt)

        save_chat(
            prompt,
            response,
            "Gemini"
        )

        return {
            "response": response,
            "provider": "Gemini"
        }

    # default → Groq
    response = groq_ai(prompt)

    save_chat(
        prompt,
        response,
        "Groq"
    )

    return {
        "response": response,
        "provider": "Groq"
    }

# =========================================
# FALLBACK SYSTEM
# =========================================

def ask_ai(prompt):

    try:

        return smart_router(prompt)

    except Exception as e:

        print("Router Error:", e)

        try:

            response = gemini_ai(prompt)

            save_chat(
                prompt,
                response,
                "Gemini Fallback"
            )

            return {
                "response": response,
                "provider": "Gemini Fallback"
            }

        except Exception as gemini_error:

            print("Gemini Error:", gemini_error)

            try:

                response = groq_ai(prompt)

                save_chat(
                    prompt,
                    response,
                    "Groq Fallback"
                )

                return {
                    "response": response,
                    "provider": "Groq Fallback"
                }

            except Exception as groq_error:

                return {
                    "response": "Maaf, AI sedang error.",
                    "provider": "Error"
                }

# =========================================
# ROUTES
# =========================================

@app.route("/")
def home():

    return jsonify({
        "message": "NexusAI Running"
    })

@app.route("/chat", methods=["POST"])
def chat():

    data = request.get_json()

    if not data:

        return jsonify({
            "error": "No JSON data"
        }), 400

    message = data.get("message")

    if not message:

        return jsonify({
            "error": "Message kosong"
        }), 400

    result = ask_ai(message)

    return jsonify({
        "success": True,
        "user_message": message,
        "ai_response": result["response"],
        "provider": result["provider"]
    })

@app.route("/history")
def history():

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute("""
    SELECT *
    FROM chats
    ORDER BY id DESC
    LIMIT 50
    """)

    rows = cursor.fetchall()

    conn.close()

    history_data = []

    for row in rows:

        history_data.append({
            "id": row[0],
            "user_message": row[1],
            "ai_response": row[2],
            "provider": row[3],
            "created_at": row[4]
        })

    return jsonify(history_data)

@app.route("/clear", methods=["POST"])
def clear_history():

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute("DELETE FROM chats")

    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "message": "History berhasil dihapus"
    })

# =========================================
# MAIN
# =========================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )