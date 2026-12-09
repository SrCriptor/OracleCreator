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
    if os.path.exists("oracle_config.json"):
        try:
            with open("oracle_config.json", "r", encoding="utf-8") as f:
                dados = json.load(f)
                return dados.get("ADMIN_USER", "").strip(), dados.get("ADMIN_PASSWORD", "").strip()
        except Exception:
            pass
    return os.environ.get("ADMIN_USER", "").strip(), os.environ.get("ADMIN_PASSWORD", "").strip()

def exigir_login(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        usuario, senha = pegar_credenciais_admin()
        if not senha:
            return f(*args, **kwargs)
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
    if session.get("autenticado"):
        return redirect(url_for("index"))
    erro = None
    if request.method == "POST":
        user_form = request.form.get("usuario", "").strip()
        pass_form = request.form.get("senha", "")
        usuario_real, senha_real = pegar_credenciais_admin()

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
