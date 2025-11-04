# server/server.py
from flask import Flask, request, jsonify
from google.oauth2 import service_account
from google.auth.transport.requests import Request
import requests
import os
import uuid
from flask_cors import CORS
import traceback

app = Flask(__name__)
CORS(app)  # permite acesso cross-origin (útil para testes via browser/mobile)

# ===========================
# CONFIGURAÇÃO
# ===========================
# Ajuste o PROJECT_ID se necessário (ou defina a variável DF_PROJECT_ID no ambiente)
PROJECT_ID = os.environ.get("DF_PROJECT_ID", "reusechatbot")

# Caminho para o arquivo service-account.json
SERVICE_ACCOUNT_PATH = os.environ.get(
    "GOOGLE_APPLICATION_CREDENTIALS",
    "server/reusechatbot-84a83dec4517.json"
)

# ===========================
# FUNÇÃO PARA OBTER TOKEN
# ===========================
def get_access_token():
    """
    Gera token de acesso a partir da service account.
    """
    if not os.path.isfile(SERVICE_ACCOUNT_PATH):
        raise FileNotFoundError(f"Service account file not found: {SERVICE_ACCOUNT_PATH}")

    creds = service_account.Credentials.from_service_account_file(
        SERVICE_ACCOUNT_PATH,
        scopes=["https://www.googleapis.com/auth/cloud-platform"],
    )
    creds.refresh(Request())
    return creds.token

# Rota de health para teste de conectividade
@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200

# ===========================
# ROTA DE CHAT
# ===========================
@app.route("/chat", methods=["POST"])
def chat():
    try:
        print("=== /chat received ===")
        print("headers:", dict(request.headers))
        raw = request.get_data(as_text=True)
        print("raw body:", raw)

        body = request.get_json(force=True)
    except Exception as e:
        print("Error parsing request body:", e)
        return jsonify({"error": "invalid_json", "details": str(e)}), 400

    mensagem = body.get("mensagem")
    if not mensagem:
        return jsonify({"error": "mensagem vazia"}), 400

    language = body.get("languageCode", "pt-BR")
    session_id = body.get("sessionId") or str(uuid.uuid4())

    # Obter token de acesso
    try:
        access_token = get_access_token()
    except Exception as e:
        print("Failed to get access token:", e)
        return jsonify({"error": "auth_failed", "details": str(e)}), 500

    # URL do Dialogflow (v2 - detectIntent)
    url = f"https://dialogflow.googleapis.com/v2/projects/{PROJECT_ID}/agent/sessions/{session_id}:detectIntent"
    payload = {
        "queryInput": {
            "text": {
                "text": mensagem,
                "languageCode": language
            }
        }
    }
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }

    try:
        r = requests.post(url, headers=headers, json=payload, timeout=15)
    except requests.exceptions.RequestException as e:
        print("Request to Dialogflow failed:", e)
        return jsonify({"error": "dialogflow_request_failed", "details": str(e)}), 502

    if r.status_code != 200:
        print("Dialogflow returned non-200:", r.status_code, r.text[:1000])
        return jsonify({"error": "dialogflow_error", "details": r.text}), 502

    data = r.json()
    reply = data.get("queryResult", {}).get("fulfillmentText", "")
    return jsonify({"reply": reply, "raw": data, "sessionId": session_id}), 200

# ===========================
# RODANDO O SERVIDOR
# ===========================
if __name__ == "__main__":
    # Em desenvolvimento
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)