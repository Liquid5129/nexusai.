from flask import Flask, request, jsonify
from dotenv import load_dotenv
from groq import Groq
import google.generativeai as genai
import os

load_dotenv()

app = Flask(__name__)

# =========================
# API KEYS
# =========================

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# =========================
# GROQ
# =========================

groq_client = Groq(
    api_key=GROQ_API_KEY
)

# =========================
# GEMINI
# =========================

genai.configure(
    api_key=GEMINI_API_KEY
)

gemini_model = genai.GenerativeModel(
    "gemini-2.0-flash"
)

# =========================
# AI
# =========================

def groq_ai(prompt):

    chat_completion = groq_client.chat.completions.create(
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],
        model="llama-3.3-70b-versatile"
    )

    return chat_completion.choices[0].message.content


def gemini_ai(prompt):

    response = gemini_model.generate_content(prompt)

    return response.text


def smart_ai(prompt):

    if len(prompt) > 300:
        return gemini_ai(prompt)

    return groq_ai(prompt)

# =========================
# ROUTES
# =========================

@app.route("/")
def home():

    return jsonify({
        "message": "NexusAI Online"
    })

@app.route("/chat", methods=["POST"])
def chat():

    data = request.get_json()

    message = data.get("message")

    response = smart_ai(message)

    return jsonify({
        "response": response
    })

if __name__ == "__main__":
    app.run()