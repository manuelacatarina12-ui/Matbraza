"""Teste de integração: sobe o servidor e percorre o fluxo completo (use: python3 tests/test_api.py)."""
import json, os, re, subprocess, sys, tempfile, time, urllib.request, urllib.error, http.cookiejar
from fractions import Fraction

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
import mathengine as eng

PORT = 8799
db = os.path.join(tempfile.mkdtemp(), "t.db")
env = dict(os.environ, MATH_DB=db, PORT=str(PORT))
proc = subprocess.Popen([sys.executable, os.path.join(ROOT, "server.py")], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
time.sleep(1.2)
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

def call(method, path, body=None, anon=False, ctype="application/json"):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=data, method=method, headers={"Content-Type": ctype} if data else {})
    o = urllib.request.build_opener() if anon else op
    try:
        with o.open(req) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")

def check(cond, msg):
    print(("OK   " if cond else "FAIL ") + msg)
    if not cond: raise SystemExit(1)

try:
    check(call("GET", "/api/topics", anon=True)[0] == 401, "API exige login")
    check(call("POST", "/api/register", {"email": "x", "username": "joao", "password": "12345678"})[0] == 400, "e-mail inválido recusado")
    check(call("POST", "/api/register", {"email": "j@x.com", "username": "joao", "password": "123"})[0] == 400, "senha curta recusada")
    s, r = call("POST", "/api/register", {"email": "joao@escola.com", "username": "joao", "password": "senha-segura1"})
    check(s == 200 and r["user"]["username"] == "joao", "cadastro")
    check(call("POST", "/api/register", {"email": "JOAO@escola.com", "username": "outro", "password": "senha-segura1"})[0] == 409, "e-mail duplicado (sem diferenciar maiúsculas)")
    check(call("POST", "/api/register", {"email": "b@escola.com", "username": "Joao", "password": "senha-segura1"})[0] == 409, "usuário duplicado")
    check(call("POST", "/api/login", {"login": "joao", "password": "errada"}, anon=True)[0] == 401, "login com senha errada")
    s, _ = call("POST", "/api/login", {"login": "joao@escola.com", "password": "senha-segura1"}); check(s == 200, "login por e-mail")
    check(call("POST", "/api/solve", {"inputs": {"text": "1+1"}}, ctype="text/plain")[0] == 415, "POST sem JSON recusado (CSRF)")
    s, r = call("GET", "/api/topics"); check(s == 200 and not r["locked"], "lista de temas")

    # senha armazenada com hash
    import sqlite3
    row = sqlite3.connect(db).execute("select email, username, password_hash from users").fetchone()
    check(row[2].startswith("scrypt$") and "senha-segura1" not in row[2], f"senha com hash no banco ({row[0]}, {row[1]})")

    # caso do João
    s, r = call("POST", "/api/solve", {"inputs": {"text": "3x*x-27=0"}})
    check(s == 200 and r["task"]["topic"]["id"] == "eq2_c", "João resolve 3x*x-27=0 -> tema reconhecido")
    sol = r["task"]["solution"]; check(len(sol["steps"]) >= 5 and set(sol["values"]) == {"3", "-3"}, f"passo a passo ({len(sol['steps'])} passos) e resposta {sol['answer']}")
    check(len(r["task"]["activities"]) == 3, "3 atividades criadas")
    check("answer" not in json.dumps(r["task"]["activities"]), "gabarito não vaza para o cliente")

    # bloqueio
    s, r2 = call("POST", "/api/solve", {"inputs": {"text": "2x+1=5"}}); check(s == 403 and r2.get("locked"), "novo tema bloqueado")
    check(call("GET", "/api/topic/eq1")[0] == 403, "página de outro tema bloqueada")

    # responder: pegar gabarito direto do banco só para o teste
    def answers():
        c = sqlite3.connect(db)
        return {i: json.loads(a) for i, a in c.execute("select id, answer_json from activities")}
    acts = call("GET", "/api/task")[1]["task"]["activities"]
    ans = answers()
    s, r = call("POST", "/api/task/answer", {"activity_id": acts[0]["id"], "answer": "banana"})
    check(s == 200 and not r["correct"] and r["task"]["activities"][0]["attempts"] == 0, "resposta ilegível não conta tentativa")
    for _ in range(2):
        s, r = call("POST", "/api/task/answer", {"activity_id": acts[0]["id"], "answer": "9999"})
    check(not r["correct"] and r.get("attempts_left") == 1, "2 erros -> resta 1 tentativa")
    old_q = acts[0]["question"]
    s, r = call("POST", "/api/task/answer", {"activity_id": acts[0]["id"], "answer": "9999"})
    check("revealed" in r and r["revealed"]["steps"] and r["task"]["activities"][0]["question"] != old_q, "3º erro revela resolução e troca a questão")
    ans = answers()
    def fmt(spec): return ", ".join(spec["values"])
    for i, a in enumerate(r["task"]["activities"]):
        s, r = call("POST", "/api/task/answer", {"activity_id": a["id"], "answer": fmt(answers()[a["id"]])})
        check(s == 200 and r["correct"], f"atividade {i+1} correta")
    check(r.get("unlocked") and r["task"]["correct"] == 3, "3 atividades concluídas -> libera")
    check(call("GET", "/api/task")[1]["task"] is None, "sem tarefa pendente")
    s, r = call("GET", "/api/topics"); done = [l for g in r["tree"] for c in g["children"] for l in (c.get("children") or [c]) if l.get("done")]
    check([d["id"] for d in done] == ["eq2_c"], "progresso salvo (eq2_c dominado)")
    s, r = call("POST", "/api/solve", {"inputs": {"text": "2x+1=5"}}); check(s == 200 and r["task"]["topic"]["id"] == "eq1", "novo tema liberado")

    # isolamento entre usuários
    jar2 = http.cookiejar.CookieJar(); op2 = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar2))
    def call2(method, path, body=None):
        req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=json.dumps(body).encode() if body is not None else None, method=method, headers={"Content-Type": "application/json"})
        try:
            with op2.open(req) as r: return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e: return e.code, json.loads(e.read())
    call2("POST", "/api/register", {"email": "maria@x.com", "username": "maria", "password": "outra-senha-1"})
    a_id = call("GET", "/api/task")[1]["task"]["activities"][0]["id"]
    check(call2("POST", "/api/task/answer", {"activity_id": a_id, "answer": "1"})[0] == 404, "outro usuário não acessa atividade alheia")
    check(call2("GET", "/api/task")[1]["task"] is None, "maria começa sem bloqueio")

    # IA desligada
    check(call("POST", "/api/ai/ask", {"question": "oi"})[0] == 503, "IA desligada sem chave (503)")
    s, _ = call("POST", "/api/logout", {}); check(call("GET", "/api/me", anon=False)[0] == 401, "logout encerra a sessão")
    print("\nTODOS OS TESTES DE API PASSARAM")
finally:
    proc.terminate()
