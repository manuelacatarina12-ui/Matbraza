"""Catálogo de temas (menu lateral, aulas curtas) e gerador de atividades.

Cada atividade gerada tem:
    question  - texto mostrado ao aluno
    topic     - id do tema (usado para reabrir a resolução se o aluno errar muito)
    inputs    - entrada para o motor (mathengine.solve)
    answer    - {"kind", "values"} usado só no servidor para corrigir
"""
import random
from fractions import Fraction

from mathengine import MINUS, join_terms, fr

# --------------------------------------------------------------------------
# Árvore de temas
# --------------------------------------------------------------------------
TOPICS = [
    {
        "id": "algebra", "name": "Álgebra", "children": [
            {
                "id": "eq1", "name": "Equações do 1º grau",
                "keywords": "equacao primeiro grau linear incognita isolar x",
                "summary": "Uma equação do 1º grau tem a incógnita (x) elevada só à potência 1. Resolver é descobrir o valor de x que deixa os dois lados iguais. A regra de ouro: tudo o que você faz de um lado da igualdade, faz também do outro.",
                "examples": ["2x + 3 = 11", "5x − 4 = 2x + 8", "3(x + 2) = 21"],
                "placeholder": "Ex.: 2x + 3 = 11",
                "hint": "Junte os termos com x de um lado e os números do outro. Depois divida pelo número que acompanha o x.",
            },
            {
                "id": "eq2", "name": "Equações do 2º grau", "children": [
                    {
                        "id": "eq2_c", "name": "Incompleta: ax² + c = 0",
                        "keywords": "equacao segundo grau incompleta raiz quadrada x ao quadrado b zero",
                        "summary": "Quando não há termo com x (b = 0), a equação fica ax² + c = 0. Isole x² e tire a raiz quadrada dos dois lados. Como (−3)² e 3² dão o mesmo resultado, normalmente há duas soluções: uma positiva e uma negativa.",
                        "examples": ["3x² − 27 = 0", "x² = 49", "2x² − 50 = 0"],
                        "placeholder": "Ex.: 3x² − 27 = 0",
                        "hint": "Isole x² (passe o número para o outro lado e divida) e depois tire a raiz quadrada. Não esqueça do ±: são duas soluções.",
                    },
                    {
                        "id": "eq2_b", "name": "Incompleta: ax² + bx = 0",
                        "keywords": "equacao segundo grau incompleta evidencia fatoracao produto zero c zero",
                        "summary": "Quando falta o termo sozinho (c = 0), os dois termos têm x em comum. Coloque x em evidência: x·(ax + b) = 0. Um produto só é zero se um dos fatores for zero, então x = 0 ou ax + b = 0.",
                        "examples": ["x² − 5x = 0", "2x² + 8x = 0", "x² = 7x"],
                        "placeholder": "Ex.: x² − 5x = 0",
                        "hint": "Coloque x em evidência: x·(ax + b) = 0. Uma das soluções é sempre x = 0.",
                    },
                    {
                        "id": "eq2_full", "name": "Completa (Bhaskara)",
                        "keywords": "bhaskara baskara bascara delta discriminante equacao segundo grau completa formula raizes",
                        "summary": "Na equação completa ax² + bx + c = 0 usamos a fórmula de Bhaskara: primeiro o discriminante Δ = b² − 4ac, depois x = (−b ± √Δ) / 2a. Se Δ > 0 há duas soluções; se Δ = 0, uma; se Δ < 0, nenhuma solução real.",
                        "examples": ["x² − 5x + 6 = 0", "2x² − 3x − 5 = 0", "x² + 2x + 1 = 0"],
                        "placeholder": "Ex.: x² − 5x + 6 = 0",
                        "hint": "Calcule Δ = b² − 4ac com cuidado nos sinais. Depois use x = (−b ± √Δ) / (2a) uma vez com + e outra com −.",
                    },
                ],
            },
            {
                "id": "sys2", "name": "Sistemas lineares 2×2",
                "keywords": "sistema equacoes duas incognitas x y adicao substituicao metodo",
                "summary": "Um sistema tem duas equações e duas incógnitas (x e y). Procuramos o par de valores que torna as duas equações verdadeiras ao mesmo tempo. No método da adição, somamos as equações de modo que uma incógnita desapareça.",
                "examples": ["x + y = 10 ; x − y = 2", "2x + 3y = 12 ; x − y = 1"],
                "placeholder": "Ex.: x + y = 10 ; x − y = 2",
                "hint": "Multiplique as equações para que os coeficientes de uma incógnita fiquem opostos; some e ache a primeira incógnita. Depois substitua para achar a outra.",
            },
        ],
    },
    {
        "id": "aritmetica", "name": "Aritmética", "children": [
            {
                "id": "frac", "name": "Frações", "children": [
                    {
                        "id": "frac_addsub", "name": "Soma e subtração de frações",
                        "keywords": "fracao fracoes somar subtrair mmc denominador comum",
                        "summary": "Só dá para somar ou subtrair frações com o mesmo denominador. Se são diferentes, use o MMC dos denominadores para criar frações equivalentes, opere os numeradores e simplifique.",
                        "examples": ["1/2 + 3/4", "5/6 − 1/4", "2/3 + 1/5"],
                        "placeholder": "Ex.: 1/2 + 3/4",
                        "hint": "Ache o MMC dos denominadores, converta as frações, opere só os numeradores e simplifique no final.",
                    },
                    {
                        "id": "frac_muldiv", "name": "Multiplicação e divisão de frações",
                        "keywords": "fracao fracoes multiplicar dividir inverter produto",
                        "summary": "Para multiplicar, multiplique numerador com numerador e denominador com denominador. Para dividir, mantenha a primeira fração, inverta a segunda e multiplique. No fim, simplifique.",
                        "examples": ["2/3 × 3/5", "2/3 ÷ 4/9", "3/4 × 8/9"],
                        "placeholder": "Ex.: 2/3 × 3/5   (use × ou ÷)",
                        "hint": "Multiplicação: reto. Divisão: mantenha a primeira, inverta a segunda e multiplique. Simplifique no fim.",
                    },
                ],
            },
            {
                "id": "percent", "name": "Porcentagem",
                "keywords": "porcentagem percentual por cento desconto aumento acrescimo %",
                "summary": "Porcentagem quer dizer “por cem”: 20% = 20/100 = 0,2. Para calcular uma porcentagem de um valor, multiplique. Para descobrir quantos % uma parte representa do total, divida a parte pelo total e multiplique por 100.",
                "examples": ["20% de 150", "30 é quantos % de 200", "desconto de 15% em 80"],
                "placeholder": "Ex.: 20% de 150",
                "hint": "Transforme a porcentagem em decimal (divida por 100) e multiplique pelo valor. Para descontos, subtraia do total.",
            },
            {
                "id": "rule3", "name": "Regra de três",
                "keywords": "regra de tres proporcao direta inversa grandezas proporcional",
                "summary": "A regra de três descobre um valor desconhecido a partir de três valores conhecidos. Se as grandezas crescem juntas, é direta; se uma cresce enquanto a outra diminui, é inversa. Monte a proporção e multiplique em cruz.",
                "examples": ["3 kg custam R$ 12 → 5 kg custam?"],
                "form": [
                    {"name": "a", "label": "Valor A (1ª grandeza)", "placeholder": "3"},
                    {"name": "b", "label": "Valor B (2ª grandeza, correspondente a A)", "placeholder": "12"},
                    {"name": "c", "label": "Valor C (1ª grandeza, nova)", "placeholder": "5"},
                    {"name": "mode", "label": "Tipo", "type": "select", "options": [["direta", "Direta (crescem juntas)"], ["inversa", "Inversa (uma cresce, a outra diminui)"]]},
                ],
                "hint": "Veja se é direta ou inversa. Direta: A/B = C/x. Inversa: A/C = x/B. Depois multiplique em cruz.",
            },
            {
                "id": "mmcmdc", "name": "MMC e MDC",
                "keywords": "mmc mdc minimo multiplo comum maximo divisor fatoracao primos",
                "summary": "O MDC é o maior número que divide todos os números dados; o MMC é o menor número que é múltiplo de todos. Ambos saem da fatoração em primos: MDC usa os fatores comuns (menor expoente), MMC usa todos os fatores (maior expoente).",
                "examples": ["12, 18", "8, 12, 20"],
                "form": [{"name": "numbers", "label": "Números (2 ou 3, separados por vírgula)", "placeholder": "12, 18"}],
                "hint": "Fatore cada número em primos. MDC: fatores comuns com o menor expoente. MMC: todos os fatores com o maior expoente.",
            },
        ],
    },
]


def _walk(nodes, path=()):
    for n in nodes:
        p = path + (n["name"],)
        yield n, p
        if "children" in n:
            yield from _walk(n["children"], p)


LEAVES = {}
for _n, _p in _walk(TOPICS):
    if "children" not in _n:
        LEAVES[_n["id"]] = {**_n, "path": list(_p)}


def public_tree(completed):
    def conv(n):
        if "children" in n:
            return {"id": n["id"], "name": n["name"], "children": [conv(c) for c in n["children"]]}
        return {"id": n["id"], "name": n["name"], "done": n["id"] in completed,
                "keywords": n.get("keywords", ""), "path": LEAVES[n["id"]]["path"]}
    return [conv(n) for n in TOPICS]


def public_topic(tid):
    t = LEAVES[tid]
    return {k: t[k] for k in ("id", "name", "summary", "examples", "hint", "path") if k in t} | {
        "placeholder": t.get("placeholder", ""), "form": t.get("form")}


# --------------------------------------------------------------------------
# Geração de atividades equivalentes
# --------------------------------------------------------------------------
def _eq(terms_left, right):
    return f"{join_terms(terms_left)} = {fr(right)}"


def gen_eq1(rng):
    x = rng.choice([v for v in range(-9, 10) if v != 0])
    if rng.random() < 0.5:
        a = rng.choice([2, 3, 4, 5, 6, 7, 8, 9])
        b = rng.choice([v for v in range(-12, 13) if v != 0])
        q = f"{join_terms([(a, 'x'), (b, '')])} = {fr(a * x + b)}"
    else:
        a, c = rng.sample(range(2, 10), 2)
        if a < c:
            a, c = c, a
        b = rng.choice([v for v in range(-10, 11) if v != 0])
        d = a * x + b - c * x
        q = f"{join_terms([(a, 'x'), (b, '')])} = {join_terms([(c, 'x'), (d, '')])}"
    return {"question": f"Resolva a equação: {q}", "inputs": {"text": q}, "answer": {"kind": "set", "values": [str(x)]}}


def gen_eq2_c(rng):
    x0 = rng.randint(2, 9)
    a = rng.randint(1, 6)
    k = a * x0 * x0
    form = rng.choice(["std", "rhs"])
    q = f"{join_terms([(a, 'x²'), (-k, '')])} = 0" if form == "std" else f"{join_terms([(a, 'x²')])} = {k}"
    return {"question": f"Resolva a equação: {q}", "inputs": {"text": q}, "answer": {"kind": "set", "values": [str(x0), str(-x0)]}}


def gen_eq2_b(rng):
    a = rng.randint(1, 5)
    r = rng.choice([v for v in range(-9, 10) if v != 0])
    q = f"{join_terms([(a, 'x²'), (-a * r, 'x')])} = 0"
    return {"question": f"Resolva a equação: {q}", "inputs": {"text": q}, "answer": {"kind": "set", "values": ["0", str(r)]}}


def gen_eq2_full(rng):
    while True:
        r1, r2 = rng.randint(-7, 8), rng.randint(-7, 8)
        a = rng.choice([1, 1, 1, 2, 3])
        b, c = -a * (r1 + r2), a * r1 * r2
        if b != 0 and c != 0:
            break
    q = f"{join_terms([(a, 'x²'), (b, 'x'), (c, '')])} = 0"
    return {"question": f"Resolva a equação: {q}", "inputs": {"text": q}, "answer": {"kind": "set", "values": sorted({str(r1), str(r2)})}}


def gen_sys2(rng):
    while True:
        x, y = rng.randint(-5, 9), rng.randint(-5, 9)
        a1, b1, a2, b2 = (rng.choice([v for v in range(-4, 5) if v != 0]) for _ in range(4))
        if a1 * b2 - a2 * b1 != 0 and (a1, b1) != (a2, b2):
            break
    e1 = f"{join_terms([(a1, 'x'), (b1, 'y')])} = {fr(a1 * x + b1 * y)}"
    e2 = f"{join_terms([(a2, 'x'), (b2, 'y')])} = {fr(a2 * x + b2 * y)}"
    return {"question": f"Resolva o sistema:\n{e1}\n{e2}\n(responda no formato x = …, y = …)",
            "inputs": {"text": f"{e1} ; {e2}"}, "answer": {"kind": "pair", "values": [str(x), str(y)]}}


def _rf(rng, lo=1, hi=9):
    d = rng.randint(2, hi)
    n = rng.randint(1, d + 3)
    return n, d


def gen_frac_addsub(rng):
    while True:
        n1, d1 = _rf(rng, 8)
        n2, d2 = _rf(rng, 8)
        if d1 != d2 and Fraction(n1, d1) != Fraction(n2, d2):
            break
    op = rng.choice(["+", "−"])
    v = Fraction(n1, d1) + Fraction(n2, d2) if op == "+" else Fraction(n1, d1) - Fraction(n2, d2)
    q = f"{n1}/{d1} {op} {n2}/{d2}"
    return {"question": f"Calcule e simplifique: {q}\n(responda com uma fração, ex.: 7/6, ou decimal)", "inputs": {"text": q},
            "answer": {"kind": "num", "values": [str(v)]}}


def gen_frac_muldiv(rng):
    n1, d1 = _rf(rng, 9)
    n2, d2 = _rf(rng, 9)
    op = rng.choice(["×", "÷"])
    v = Fraction(n1, d1) * Fraction(n2, d2) if op == "×" else Fraction(n1, d1) / Fraction(n2, d2)
    q = f"{n1}/{d1} {op} {n2}/{d2}"
    return {"question": f"Calcule e simplifique: {q}\n(responda com uma fração, ex.: 7/6, ou decimal)", "inputs": {"text": q},
            "answer": {"kind": "num", "values": [str(v)]}}


def gen_percent(rng):
    p = rng.choice([5, 10, 15, 20, 25, 30, 40, 50, 60, 75])
    v = rng.choice(range(20, 501, 20))
    kind = rng.choice(["of", "of", "disc", "inc", "what"])
    if kind == "of":
        q, ans, t = f"{p}% de {v}", Fraction(p * v, 100), f"Quanto é {p}% de {v}?"
    elif kind == "disc":
        q, ans, t = f"desconto de {p}% em {v}", v - Fraction(p * v, 100), f"Um produto custa R$ {v} e recebe desconto de {p}%. Qual o preço final (em R$)?"
    elif kind == "inc":
        q, ans, t = f"aumento de {p}% em {v}", v + Fraction(p * v, 100), f"Um valor de {v} sofre aumento de {p}%. Qual o valor final?"
    else:
        part = Fraction(p * v, 100)
        q, ans, t = f"{part} é quantos % de {v}", Fraction(p), f"{part} é quantos por cento de {v}? (responda só o número)"
    return {"question": t, "inputs": {"text": q}, "answer": {"kind": "num", "values": [str(ans)]}}


CONTEXTS_DIRECT = [
    ("{a} kg de arroz custam R$ {b}. Quanto custam {c} kg?", ""),
    ("Um carro percorre {b} km com {a} litros de combustível. Quantos km percorre com {c} litros?", ""),
    ("{a} cadernos custam R$ {b}. Quanto custam {c} cadernos?", ""),
]
CONTEXTS_INV = [
    "{a} operários constroem um muro em {b} dias. Em quantos dias {c} operários constroem o mesmo muro?",
    "Um carro a {a} km/h faz um trajeto em {b} horas. Quantas horas leva a {c} km/h?",
    "{a} torneiras iguais enchem um tanque em {b} horas. Quantas horas levam {c} torneiras?",
]


def gen_rule3(rng):
    if rng.random() < 0.6:
        a = rng.randint(2, 9)
        r = rng.randint(2, 12)
        b = a * r
        c = rng.choice([v for v in range(2, 13) if v != a])
        tpl, _ = rng.choice(CONTEXTS_DIRECT)
        return {"question": tpl.format(a=a, b=b, c=c) + " (responda só o número)",
                "inputs": {"a": str(a), "b": str(b), "c": str(c), "mode": "direta"},
                "answer": {"kind": "num", "values": [str(c * r)]}}
    while True:
        a = rng.randint(2, 12)
        b = rng.randint(2, 12)
        P = a * b
        cands = [d for d in range(2, 25) if P % d == 0 and d != a]
        if cands:
            c = rng.choice(cands)
            break
    tpl = rng.choice(CONTEXTS_INV)
    return {"question": tpl.format(a=a, b=b, c=c) + " (responda só o número)",
            "inputs": {"a": str(a), "b": str(b), "c": str(c), "mode": "inversa"},
            "answer": {"kind": "num", "values": [str(Fraction(a * b, c))]}}


def gen_mmcmdc(rng):
    from math import gcd
    while True:
        a, b = rng.randint(4, 60), rng.randint(4, 60)
        if a != b and gcd(a, b) > 1:
            break
    which = rng.choice(["MMC", "MDC"])
    g = gcd(a, b)
    ans = a * b // g if which == "MMC" else g
    return {"question": f"Calcule o {which} de {a} e {b}.", "inputs": {"numbers": f"{a}, {b}"},
            "answer": {"kind": "num", "values": [str(ans)]}}


GENERATORS = {
    "eq1": gen_eq1, "eq2_c": gen_eq2_c, "eq2_b": gen_eq2_b, "eq2_full": gen_eq2_full,
    "sys2": gen_sys2, "frac_addsub": gen_frac_addsub, "frac_muldiv": gen_frac_muldiv,
    "percent": gen_percent, "rule3": gen_rule3, "mmcmdc": gen_mmcmdc,
}


def make_activity(topic_id, rng=None, avoid=()):
    rng = rng or random.SystemRandom()
    for _ in range(200):
        act = GENERATORS[topic_id](rng)
        if act["question"] not in avoid:
            act["topic"] = topic_id
            return act
    raise RuntimeError("não foi possível gerar atividade distinta")


def make_activities(topic_id, n=3, rng=None, avoid=()):
    out, seen = [], set(avoid)
    for _ in range(n):
        a = make_activity(topic_id, rng, seen)
        seen.add(a["question"])
        out.append(a)
    return out
