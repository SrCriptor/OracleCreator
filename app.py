import json, os, secrets
from functools import wraps
from flask import Flask, render_template, jsonify, request, redirect, url_for, session
from oracle_bot import (
    ligar_bot_oracle,
    parar_bot_oracle,
    reiniciar_bot_oracle,
    pegar_logs,
    ler_estado
)

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)

def pegar_credenciais_admin():
    dados = {}
    if os.path.exists("oracle_config.json"):
        try:
            with open("oracle_config.json", "r", encoding="utf-8") as f:
                dados_arquivo = json.load(f)
        except (OSError, UnicodeError, json.JSONDecodeError) as erro:
            app.logger.warning("Não foi possível carregar oracle_config.json: %s", erro)
        else:
            if isinstance(dados_arquivo, dict):
                dados = dados_arquivo
            else:
                app.logger.warning("oracle_config.json deve conter um objeto JSON.")

    usuario_config = dados.get("ADMIN_USER")
    senha_config = dados.get("ADMIN_PASSWORD")
    usuario_config = usuario_config.strip() if isinstance(usuario_config, str) else ""
    senha_config = senha_config.strip() if isinstance(senha_config, str) else ""
    usuario_ambiente = os.environ.get("ADMIN_USER", "").strip()
    senha_ambiente = os.environ.get("ADMIN_PASSWORD", "").strip()

    return usuario_config or usuario_ambiente, senha_config or senha_ambiente

def exigir_login(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        usuario, senha = pegar_credenciais_admin()
        if not senha:
            erro = "A senha de administrador não está configurada. Defina ADMIN_PASSWORD nos Secrets."
            if request.path.startswith("/admin/"):
                return jsonify({"erro": erro}), 503
            return render_template("login.html", erro=erro), 503
        if not session.get("autenticado"):
            if request.path.startswith("/admin/"):
                return jsonify({"erro": "Não autorizado"}), 403
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

@app.route("/health")
def health():
    return "OK", 200

@app.route("/login", methods=["GET", "POST"])
def login():
    usuario_real, senha_real = pegar_credenciais_admin()
    if not senha_real:
        erro = "A senha de administrador não está configurada. Defina ADMIN_PASSWORD nos Secrets."
        return render_template("login.html", erro=erro), 503
    if session.get("autenticado"):
        return redirect(url_for("index"))
    erro = None
    if request.method == "POST":
        user_form = request.form.get("usuario", "").strip()
        pass_form = request.form.get("senha", "")

        user_ok = (not usuario_real) or (user_form.lower() == usuario_real.lower())
        pass_ok = (pass_form == senha_real)

        if user_ok and pass_ok:
            session["autenticado"] = True
            return redirect(url_for("index"))
        else:
            erro = "Usuário ou senha incorretos."
    return render_template("login.html", erro=erro)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/")
@exigir_login
def index():
    return render_template("oracle_panel.html", rodando=ler_estado())

@app.route("/admin/oracle-logs-api")
@exigir_login
def logs_api():
    return jsonify({
        "rodando": ler_estado(),
        "logs": pegar_logs()
    })

@app.route("/admin/oracle-start", methods=["POST"])
@exigir_login
def oracle_start():
    if not ler_estado():
        ligar_bot_oracle()
    return jsonify({"status": "iniciado", "rodando": True})

@app.route("/admin/oracle-stop", methods=["POST"])
@exigir_login
def oracle_stop():
    msg = parar_bot_oracle()
    return jsonify({"status": msg, "rodando": False})

@app.route("/admin/oracle-reboot", methods=["POST"])
@exigir_login
def oracle_reboot():
    msg = reiniciar_bot_oracle()
    return jsonify({"status": msg, "rodando": True})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
