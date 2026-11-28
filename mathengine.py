"""Motor de matemática passo a passo.

Usa apenas a biblioteca padrão do Python. Todas as contas são feitas com
`fractions.Fraction`, então não há erros de arredondamento.

Cada solver devolve um dicionário:
    {
      "topic": id do tema reconhecido,
      "problem": enunciado em texto,
      "steps": [{"title", "text", "math": [linhas]}],
      "answer": resposta em texto,
      "values": [valores exatos como "3", "-1/2"] ou None se a resposta for irracional,
      "kind": "set" | "num" | "pair" | "info",
    }
"""
from fractions import Fraction
from math import gcd, isqrt, sqrt
import re

MINUS = "−"
F0 = Fraction(0)


class MathError(Exception):
    """Erro de entrada do usuário (mensagem já em português)."""


# --------------------------------------------------------------------------
# Formatação
# --------------------------------------------------------------------------
def sup(d):
    return {1: "", 2: "²", 3: "³"}.get(d, f"^{d}")


def fr(x):
    x = Fraction(x)
    s = str(abs(x.numerator)) + ("" if x.denominator == 1 else f"/{x.denominator}")
    return (MINUS if x < 0 else "") + s


def fr_paren(x):
    x = Fraction(x)
    s = fr(x)
    return f"({s})" if (x < 0 or x.denominator != 1) else s


def terminates(x):
    d = Fraction(x).denominator
    for p in (2, 5):
        while d % p == 0:
            d //= p
    return d == 1


def dec(v, n=4):
    s = f"{v:.{n}f}".replace(".", ",")
    if "," in s:
        s = s.rstrip("0").rstrip(",")
    return s.replace("-", MINUS)


def nstr(x):
    """Número 'humano': inteiro, decimal exato (com vírgula) ou fração + aproximação."""
    x = Fraction(x)
    if x.denominator == 1:
        return fr(x)
    if terminates(x):
        k = 0
        while (x * 10**k).denominator != 1:
            k += 1
        n = int(x * 10**k)
        s = f"{abs(n):0{k + 1}d}"
        s = s[:-k] + "," + s[-k:]
        return (MINUS if n < 0 else "") + s
    return f"{fr(x)} (≈ {dec(float(x))})"


def _join(items):
    """items: [(negativo?, corpo)] -> '3x² − 27'."""
    out = ""
    for neg, body in items:
        if not out:
            out = (MINUS if neg else "") + body
        else:
            out += f" {MINUS if neg else '+'} {body}"
    return out


def _coef_body(a, sym):
    if not sym:
        return fr(a)
    if a == 1:
        return sym
    if a.denominator == 1:
        return f"{a.numerator}{sym}"
    return f"({fr(a)}){sym}"


def join_terms(pairs):
    items = []
    for c, sym in pairs:
        c = Fraction(c)
        if c == 0:
            continue
        items.append((c < 0, _coef_body(abs(c), sym)))
    return _join(items) or "0"


def poly_str(co, var="x"):
    return join_terms([(co[d], (var + sup(d)) if d > 0 else "") for d in sorted(co, reverse=True)])


def mono(c, var):
    return join_terms([(c, var)])


def sgn(c):
    return MINUS if c < 0 else "+"


def subst(co, val):
    """Mostra o polinômio com o valor no lugar de x: 3·3² − 27."""
    items = []
    for d in sorted(co, reverse=True):
        c = Fraction(co[d])
        if c == 0:
            continue
        a = abs(c)
        if d == 0:
            body = fr(a)
        else:
            pw = fr_paren(val) + sup(d)
            body = pw if a == 1 else f"{fr_paren(a)}·{pw}"
        items.append((c < 0, body))
    return _join(items) or "0"


def peval(co, val):
    return sum((Fraction(c) * Fraction(val) ** d for d, c in co.items()), F0)


def pretty(text):
    s = re.sub(r"\s+", " ", text.strip())
    s = s.replace("*", "·").replace("^2", "²").replace("^3", "³").replace("-", MINUS)
    s = re.sub(r"\s*=\s*", " = ", s)
    s = re.sub(r"(?<=[\w)²³])\s*([+−])\s*", r" \1 ", s)
    return s.strip()


def norm(s):
    return re.sub(r"[\s·*]", "", s.replace("-", MINUS)).lower()


def step(title, text, math=None):
    return {"title": title, "text": text, "math": math or []}


def frac_sqrt(q):
    q = Fraction(q)
    if q < 0:
        return None
    rn, rd = isqrt(q.numerator), isqrt(q.denominator)
    if rn * rn == q.numerator and rd * rd == q.denominator:
        return Fraction(rn, rd)
    return None


def simplify_surd(n):
    k, m = 1, n
    f = 2
    while f * f <= m:
        while m % (f * f) == 0:
            m //= f * f
            k *= f
        f += 1
    return k, m


def rad(q):
    q = Fraction(q)
    return "√" + (fr(q) if q.denominator == 1 else f"({fr(q)})")


def roots_text(vals):
    vals = sorted(set(vals))
    return "S = {" + ", ".join(fr(v) for v in vals) + "}" if vals else "S = ∅ (nenhuma solução real)"


def result(topic, problem, steps, answer, values, kind="set"):
    return {
        "topic": topic,
        "problem": problem,
        "steps": steps,
        "answer": answer,
        "values": None if values is None else [str(Fraction(v)) for v in values],
        "kind": kind,
    }


# --------------------------------------------------------------------------
# Polinômios (dict {(expoente_x, expoente_y): Fraction}) e parser
# --------------------------------------------------------------------------
def padd(p, q, s=1):
    r = dict(p)
    for k, v in q.items():
        r[k] = r.get(k, F0) + s * v
        if r[k] == 0:
            del r[k]
    return r


def pmul(p, q):
    r = {}
    for k1, v1 in p.items():
        for k2, v2 in q.items():
            k = (k1[0] + k2[0], k1[1] + k2[1])
            r[k] = r.get(k, F0) + v1 * v2
    return {k: v for k, v in r.items() if v != 0}


def ppow(p, n):
    r = {(0, 0): Fraction(1)}
    for _ in range(n):
        r = pmul(r, p)
    return r


def pconst(p):
    if not p:
        return F0
    if set(p) == {(0, 0)}:
        return p[(0, 0)]
    return None


def dsub(p, q):
    r = dict(p)
    for d, v in q.items():
        r[d] = r.get(d, F0) - v
        if r[d] == 0:
            del r[d]
    return r


TOKEN_RE = re.compile(r"\s*(?:(\d+(?:\.\d+)?)|([xyXY])|([-+*/^()=;]))")


def tokenize(s):
    s = (
        s.replace("−", "-").replace("–", "-").replace("—", "-")
        .replace("×", "*").replace("·", "*").replace("÷", "/")
        .replace("²", "^2").replace("³", "^3").replace("⁴", "^4")
    )
    s = re.sub(r"(?<=\d),(?=\d)", ".", s).strip()
    toks, pos = [], 0
    while pos < len(s):
        m = TOKEN_RE.match(s, pos)
        if not m:
            ch = s[pos:].strip()[:1] or s[pos]
            raise MathError(f"Não entendi o símbolo “{ch}”. Use números, x, + − × ÷ ^ e parênteses.")
        pos = m.end()
        if m.group(1) is not None:
            toks.append(("num", Fraction(m.group(1))))
        elif m.group(2) is not None:
            toks.append(("var", m.group(2).lower()))
        else:
            toks.append(("op", m.group(3)))
    out = []
    for t in toks:
        if out:
            p = out[-1]
            ends = p[0] in ("num", "var") or p == ("op", ")")
            starts = t[0] in ("num", "var") or t == ("op", "(")
            if ends and starts:
                if p[0] == "num" and t[0] == "num":
                    raise MathError("Há dois números seguidos sem operação entre eles.")
                out.append(("op", "*"))
        out.append(t)
    return out


class Parser:
    def __init__(self, toks):
        self.t, self.i = toks, 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def eat(self):
        tok = self.peek()
        self.i += 1
        return tok

    def parse_all(self):
        v = self.expr()
        if self.peek() is not None:
            raise MathError("Sobrou algo na expressão (confira os parênteses).")
        return v

    def expr(self):
        v = self.term()
        while self.peek() in (("op", "+"), ("op", "-")):
            op = self.eat()[1]
            v = padd(v, self.term(), 1 if op == "+" else -1)
        return v

    def term(self):
        v = self.unary()
        while self.peek() in (("op", "*"), ("op", "/")):
            op = self.eat()[1]
            w = self.unary()
            if op == "*":
                v = pmul(v, w)
            else:
                c = pconst(w)
                if c is None:
                    raise MathError("Divisão por expressão com incógnita ainda não é suportada.")
                if c == 0:
                    raise MathError("Não existe divisão por zero.")
                v = {k: val / c for k, val in v.items()}
        return v

    def unary(self):
        if self.peek() in (("op", "+"), ("op", "-")):
            op = self.eat()[1]
            v = self.unary()
            return v if op == "+" else {k: -val for k, val in v.items()}
        return self.power()

    def power(self):
        b = self.atom()
        if self.peek() == ("op", "^"):
            self.eat()
            c = pconst(self.unary())
            if c is None or c.denominator != 1 or c < 0 or c > 6:
                raise MathError("O expoente precisa ser um número inteiro de 0 a 6.")
            return ppow(b, int(c))
        return b

    def atom(self):
        t = self.eat()
        if t is None:
            raise MathError("A expressão terminou antes do esperado.")
        if t[0] == "num":
            return {(0, 0): t[1]} if t[1] != 0 else {}
        if t[0] == "var":
            return {(1, 0): Fraction(1)} if t[1] == "x" else {(0, 1): Fraction(1)}
        if t == ("op", "("):
            v = self.expr()
            if self.eat() != ("op", ")"):
                raise MathError("Faltou fechar um parêntese.")
            return v
        raise MathError(f"Símbolo inesperado “{t[1]}”.")


def _split_equation(toks):
    if sum(1 for t in toks if t == ("op", "=")) != 1:
        raise MathError("Escreva uma equação com um único sinal de igual (=). Exemplo: 2x + 3 = 11")
    i = toks.index(("op", "="))
    lt, rt = toks[:i], toks[i + 1:]
    if not lt or not rt:
        raise MathError("Falta um dos lados da equação.")
    return Parser(lt).parse_all(), Parser(rt).parse_all()


def _univ(p, vi):
    co = {}
    for (i, j), v in p.items():
        e, o = (i, j) if vi == 0 else (j, i)
        if o != 0:
            raise MathError("Há duas incógnitas (x e y). Para sistemas, separe as equações com ponto e vírgula (;).")
        co[e] = co.get(e, F0) + v
    return {d: v for d, v in co.items() if v != 0}


# --------------------------------------------------------------------------
# Equações de 1º e 2º grau
# --------------------------------------------------------------------------
def solve_equation(text):
    toks = tokenize(text)
    if any(t == ("op", ";") for t in toks):
        raise MathError("Ponto e vírgula é usado só em sistemas de duas equações.")
    L, R = _split_equation(toks)
    vs = {t[1] for t in toks if t[0] == "var"}
    if not vs:
        raise MathError("Não encontrei a incógnita (x) na equação.")
    if len(vs) > 1:
        raise MathError("Há duas incógnitas (x e y). Para resolver um sistema, escreva as duas equações separadas por ponto e vírgula (;). Exemplo: x + y = 10 ; x − y = 2")
    var = vs.pop()
    vi = 0 if var == "x" else 1
    Lu, Ru = _univ(L, vi), _univ(R, vi)
    P = dsub(Lu, Ru)
    pin = pretty(text)
    if not P:
        st = [step("Entenda o problema", "Os dois lados da equação são sempre iguais.", [pin]),
              step("Conclusão", f"Depois de simplificar, os dois lados ficam idênticos. Isso é uma identidade: qualquer valor de {var} serve.", [f"{poly_str(Lu, var)} = {poly_str(Ru, var)}"])]
        return result("eq1", pin, st, f"Infinitas soluções (qualquer valor de {var})", None, "info")
    deg = max(P)
    if deg == 0:
        st = [step("Entenda o problema", f"Vamos simplificar os dois lados e ver o que sobra de {var}.", [pin]),
              step("Conclusão", f"Os termos com {var} se cancelam e sobra uma igualdade falsa ({fr(-P[0])} = 0 não é verdade). Então nenhum valor de {var} resolve a equação.", [f"{poly_str(Lu, var)} = {poly_str(Ru, var)}"])]
        return result("eq1", pin, st, "Sem solução", [], "set")
    if deg == 1:
        return _linear(text, var, Lu, Ru)
    if deg == 2:
        return _quadratic(text, var, P)
    raise MathError("Por enquanto eu ensino equações do 1º e do 2º grau. Esta tem grau maior que 2.")


def _linear(text, var, Lu, Ru):
    pin = pretty(text)
    st = [step(
        "Entenda o problema",
        f"Esta é uma equação do 1º grau: a incógnita {var} aparece só na potência 1. O objetivo é deixar {var} sozinho de um lado da igualdade, fazendo sempre a mesma operação nos dois lados para a igualdade continuar verdadeira.",
        [pin])]
    eq_simpl = f"{poly_str(Lu, var)} = {poly_str(Ru, var)}"
    if any(d > 1 for d in list(Lu) + list(Ru)):
        P = dsub(Lu, Ru)
        st.append(step("Simplifique", f"Passe tudo para o lado esquerdo e junte os termos parecidos. Os termos com {var}² se cancelam e sobra uma equação do 1º grau.", [f"{poly_str(P, var)} = 0"]))
        Lu, Ru = P, {}
    elif norm(pin) != norm(eq_simpl):
        st.append(step("Simplifique cada lado", "Faça as multiplicações (use a propriedade distributiva se houver parênteses) e some os termos parecidos em cada lado.", [eq_simpl]))
    a1, b1 = Lu.get(1, F0), Lu.get(0, F0)
    a2, b2 = Ru.get(1, F0), Ru.get(0, F0)
    if a2 != 0:
        op = "−" if a2 > 0 else "+"
        m = join_terms([(abs(a2), var)])
        l1 = f"{poly_str({1: a1, 0: b1}, var)} {op} {m} = {poly_str({1: a2, 0: b2}, var)} {op} {m}"
        a1 -= a2
        l2 = f"{poly_str({1: a1, 0: b1}, var)} = {fr(b2)}"
        st.append(step(f"Junte os termos com {var}", f"Queremos todos os termos com {var} de um lado só. Como há {mono(a2, var)} no lado direito, {'subtraímos' if a2 > 0 else 'somamos'} {m} dos dois lados (é o mesmo que passar para o outro lado trocando o sinal).", [l1, l2]))
    if b1 != 0:
        op = "−" if b1 > 0 else "+"
        l1 = f"{poly_str({1: a1, 0: b1}, var)} {op} {fr(abs(b1))} = {fr(b2)} {op} {fr(abs(b1))}"
        l2 = f"{poly_str({1: a1}, var)} = {fr(b2 - b1)}"
        st.append(step("Junte os números", f"Agora levamos o número {fr(b1)} para o lado direito: {'subtraímos' if b1 > 0 else 'somamos'} {fr(abs(b1))} dos dois lados.", [l1, l2]))
    A, B = a1, b2 - b1
    val = B / A
    if A != 1:
        if A == -1:
            lines = [f"{poly_str({1: A}, var)} = {fr(B)}", f"Multiplicando os dois lados por {MINUS}1:", f"{var} = {fr(val)}"]
        else:
            lines = [f"{poly_str({1: A}, var)} ÷ {fr_paren(A)} = {fr(B)} ÷ {fr_paren(A)}", f"{var} = {fr(val)}"]
        if val.denominator != 1:
            lines.append(f"({var} = {nstr(val)} em decimal)" if terminates(val) else f"({var} ≈ {dec(float(val))} em decimal)")
        st.append(step(f"Isole {var}", f"O número que multiplica {var} é {fr(A)}. Para deixar {var} sozinho, dividimos os dois lados por {fr(A)}.", lines))
    st.append(_check_lr(var, [val], text))
    return result("eq1", pin, st, f"{var} = {fr(val)}", [val], "set")


def _check_lr(var, roots, text):
    """Confere substituindo na equação digitada (recalculando cada lado)."""
    toks = tokenize(text)
    L, R = _split_equation(toks)
    vi = 0 if var == "x" else 1
    Lu, Ru = _univ(L, vi), _univ(R, vi)
    lines = []
    for r in roots:
        lv, rv = peval(Lu, r), peval(Ru, r)
        lines.append(f"{var} = {fr(r)}")
        lines.append(f"  lado esquerdo: {subst(Lu, r)} = {fr(lv)}")
        lines.append(f"  lado direito:  {subst(Ru, r)} = {fr(rv)}")
        lines.append("  Os dois lados são iguais ✓" if lv == rv else "  ✗ os lados diferem")
    return step("Confira o resultado", f"Substitua o valor encontrado no lugar de {var} na equação. Se os dois lados derem o mesmo número, a solução está correta.", lines)


def _check_zero(P, roots, var):
    lines = []
    for r in roots:
        lines.append(f"{var} = {fr(r)}:  {subst(P, r)} = {fr(peval(P, r))}  ✓")
    return step("Confira o resultado", "Substitua cada valor na equação (na forma geral). Se o resultado for 0, a solução está certa.", lines)


def _quadratic(text, var, P):
    a, b, c = P.get(2, F0), P.get(1, F0), P.get(0, F0)
    pin = pretty(text)
    general = f"{poly_str(P, var)} = 0"
    v2 = var + "²"
    st = [step("Entenda o problema",
               f"Esta é uma equação do 2º grau: o maior expoente de {var} é 2. Na forma geral ela é a{v2} + b{var} + c = 0 e pode ter até duas soluções reais.",
               [pin])]
    if norm(pin) != norm(general):
        st.append(step("Coloque na forma geral",
                       f"Faça as multiplicações (por exemplo, {var}·{var} = {v2}), passe os termos de lado trocando o sinal e junte os termos parecidos, até o outro lado ficar igual a 0.",
                       [general]))
    st.append(step("Identifique os coeficientes",
                   f"Em a{v2} + b{var} + c = 0, o “a” acompanha {v2}, o “b” acompanha {var} e o “c” é o número sozinho. Se um desses termos não aparece, o coeficiente dele é 0.",
                   [f"a = {fr(a)}", f"b = {fr(b)}", f"c = {fr(c)}"]))

    # ---- b = 0 : a x² + c = 0 -------------------------------------------
    if b == 0:
        q = -c / a
        l1 = f"{join_terms([(a, v2)])} = {fr(-c)}"
        lines = [l1] + ([f"{v2} = {fr(-c)} ÷ {fr_paren(a)}", f"{v2} = {fr(q)}"] if a != 1 else [])
        txt = (f"Como b = 0, não há termo com {var}: podemos isolar {v2}. Passamos o {fr(c)} para o outro lado trocando o sinal"
               + (f" e dividimos tudo por {fr(a)}." if a != 1 else "."))
        if c == 0:
            txt = f"Com b = 0 e c = 0 sobra só {join_terms([(a, v2)])} = 0."
            lines = [f"{join_terms([(a, v2)])} = 0", f"{v2} = 0"]
        st.append(step(f"Isole {v2}", txt, lines))
        if q < 0:
            st.append(step("Analise o sinal", f"Um número real elevado ao quadrado nunca é negativo, mas aqui {v2} = {fr(q)}. Portanto não existe solução real.", []))
            return result("eq2_c", pin, st, roots_text([]), [], "set")
        if q == 0:
            st.append(step("Conclua", f"{v2} = 0 só acontece quando {var} = 0 (uma raiz dupla).", [f"{var} = 0"]))
            st.append(_check_zero(P, [F0], var))
            return result("eq2_c", pin, st, roots_text([F0]), [F0], "set")
        s = frac_sqrt(q)
        txt = f"Se {v2} = {fr(q)}, então {var} é um número cujo quadrado é {fr(q)}. Existem dois: a raiz positiva e a negativa. Por isso usamos o sinal ±."
        if s is not None:
            st.append(step("Tire a raiz quadrada dos dois lados", txt,
                           [f"{var} = ± {rad(q)}", f"{rad(q)} = {fr(s)}", f"{var} = {fr(s)}   ou   {var} = {fr(-s)}"]))
            st.append(_check_zero(P, [-s, s], var))
            return result("eq2_c", pin, st, roots_text([s, -s]), [s, -s], "set")
        r = sqrt(float(q))
        extra = []
        if q.denominator == 1:
            k, m = simplify_surd(int(q))
            if k > 1:
                extra = [f"{rad(q)} = {k}√{m}"]
        st.append(step("Tire a raiz quadrada dos dois lados", txt + f" Como {fr(q)} não é um quadrado perfeito, a raiz é irracional; usamos uma aproximação.",
                       [f"{var} = ± {rad(q)}"] + extra + [f"{var} ≈ {dec(r)}   ou   {var} ≈ {MINUS}{dec(r)}"]))
        return result("eq2_c", pin, st, f"{var} = ± {rad(q)} ≈ ± {dec(r)}", None, "set")

    # ---- c = 0 : a x² + b x = 0 -----------------------------------------
    if c == 0:
        lin = poly_str({1: a, 0: b}, var)
        st.append(step("Coloque x em evidência", f"Como c = 0, os dois termos têm {var} em comum. Colocando {var} em evidência, a equação vira um produto igual a zero.",
                       [f"{poly_str({2: a, 1: b}, var)} = 0", f"{var}·({lin}) = 0"]))
        st.append(step("Use a regra do produto zero", "Se um produto é igual a zero, pelo menos um dos fatores é zero. Então:",
                       [f"{var} = 0", f"ou   {lin} = 0"]))
        r2 = -b / a
        st.append(step(f"Resolva o segundo fator", f"Isolamos {var} em {lin} = 0, como numa equação do 1º grau.",
                       ([f"{mono(a, var)} = {fr(-b)}"] if a != 1 else []) + [f"{var} = {fr(r2)}"]))
        roots = sorted({F0, r2})
        st.append(_check_zero(P, roots, var))
        return result("eq2_b", pin, st, roots_text(roots), roots, "set")

    # ---- completa: Bhaskara ---------------------------------------------
    D = b * b - 4 * a * c
    st.append(step("Escolha o método: fórmula de Bhaskara",
                   f"Como b ≠ 0 e c ≠ 0, a equação é completa. Usamos a fórmula de Bhaskara: primeiro calculamos o discriminante Δ = b² − 4ac, depois {var} = (−b ± √Δ) / 2a.",
                   ["Δ = b² − 4·a·c", f"{var} = (−b ± √Δ) / (2·a)"]))
    st.append(step("Calcule o discriminante Δ", "Troque a, b e c pelos valores encontrados (cuidado com os sinais: use parênteses nos números negativos).",
                   [f"Δ = {fr_paren(b)}² − 4·{fr_paren(a)}·{fr_paren(c)}",
                    f"Δ = {fr(b * b)} − ({fr(4 * a * c)})",
                    f"Δ = {fr(D)}"]))
    if D < 0:
        st.append(step("Interprete o Δ", f"Δ = {fr(D)} é negativo. Não existe raiz quadrada real de número negativo, então a equação não tem solução real.", []))
        return result("eq2_full", pin, st, roots_text([]), [], "set")
    meaning = ("Δ = 0: a equação tem uma única solução (duas raízes iguais)." if D == 0
               else "Δ > 0: a equação tem duas soluções reais diferentes.")
    st.append(step("Interprete o Δ", meaning, []))
    s = frac_sqrt(D)
    two_a = 2 * a
    if s is not None:
        x1, x2 = (-b + s) / two_a, (-b - s) / two_a
        lines = [f"{var} = ({fr(-b)} ± √{fr(D)}) / (2·{fr_paren(a)})",
                 f"√{fr(D)} = {fr(s)}",
                 f"{var} = ({fr(-b)} ± {fr(s)}) / {fr(two_a)}",
                 f"{var}₁ = ({fr(-b)} + {fr(s)}) / {fr(two_a)} = {fr(-b + s)} / {fr(two_a)} = {fr(x1)}"]
        if D != 0:
            lines.append(f"{var}₂ = ({fr(-b)} − {fr(s)}) / {fr(two_a)} = {fr(-b - s)} / {fr(two_a)} = {fr(x2)}")
        st.append(step("Aplique a fórmula", f"Agora substitua b, Δ e a em {var} = (−b ± √Δ) / 2a. O sinal ± gera as duas soluções: uma com “+” e outra com “−”.", lines))
        roots = sorted({x1, x2})
        st.append(_check_zero(P, roots, var))
        return result("eq2_full", pin, st, roots_text(roots), roots, "set")
    r = sqrt(float(D))
    x1, x2 = (-float(b) + r) / float(two_a), (-float(b) - r) / float(two_a)
    lines = [f"{var} = ({fr(-b)} ± √{fr(D)}) / (2·{fr_paren(a)})"]
    if D.denominator == 1:
        k, m = simplify_surd(int(D))
        if k > 1:
            lines.append(f"√{fr(D)} = {k}√{m}")
    lines += [f"√{fr(D)} ≈ {dec(r)}",
              f"{var}₁ ≈ ({fr(-b)} + {dec(r)}) / {fr(two_a)} ≈ {dec(x1)}",
              f"{var}₂ ≈ ({fr(-b)} − {dec(r)}) / {fr(two_a)} ≈ {dec(x2)}"]
    st.append(step("Aplique a fórmula", f"Substitua em {var} = (−b ± √Δ) / 2a. Como {fr(D)} não é quadrado perfeito, as raízes são irracionais e usamos aproximações.", lines))
    return result("eq2_full", pin, st, f"{var}₁ ≈ {dec(x1)}  e  {var}₂ ≈ {dec(x2)}", None, "set")


# --------------------------------------------------------------------------
# Sistemas lineares 2x2
# --------------------------------------------------------------------------
def _eq_str(a, b, c):
    return f"{join_terms([(a, 'x'), (b, 'y')])} = {fr(c)}"


def _lin_subst(a, b, x, y):
    items = []
    for c, v in ((a, x), (b, y)):
        c = Fraction(c)
        if c == 0:
            continue
        items.append((c < 0, f"{fr(abs(c))}·{fr_paren(v)}"))
    return _join(items) or "0"


def _parse_lin(part):
    toks = tokenize(part)
    L, R = _split_equation(toks)
    P = dsub(L, R)
    allowed = {(1, 0), (0, 1), (0, 0)}
    if any(k not in allowed for k in P):
        raise MathError("Só resolvo sistemas lineares (sem x², x·y etc.).")
    a, b, c = P.get((1, 0), F0), P.get((0, 1), F0), -P.get((0, 0), F0)
    if a == 0 and b == 0:
        raise MathError("Cada equação do sistema precisa ter x ou y.")
    return a, b, c


def solve_system(text):
    parts = [p.strip() for p in re.split(r"[;\n]", text) if p.strip()]
    if len(parts) != 2:
        raise MathError("Escreva as duas equações separadas por ponto e vírgula. Exemplo: x + y = 10 ; x − y = 2")
    (a1, b1, c1), (a2, b2, c2) = _parse_lin(parts[0]), _parse_lin(parts[1])
    p1, p2 = pretty(parts[0]), pretty(parts[1])
    problem = f"{p1}  ;  {p2}"
    st = [step("Entenda o problema",
               "Um sistema tem duas equações e duas incógnitas. Procuramos o par (x, y) que torna as duas equações verdadeiras ao mesmo tempo. Vamos usar o método da adição: multiplicar as equações para que uma incógnita tenha coeficientes opostos e, ao somar, ela desapareça.",
               [f"(I)   {p1}", f"(II)  {p2}"])]
    e1s, e2s = _eq_str(a1, b1, c1), _eq_str(a2, b2, c2)
    if norm(f"{p1}{p2}") != norm(f"{e1s}{e2s}"):
        st.append(step("Organize as equações", "Coloque cada equação na forma ax + by = c (x e y de um lado, o número do outro).", [f"(I)   {e1s}", f"(II)  {e2s}"]))
    det = a1 * b2 - a2 * b1
    if det == 0:
        same = (a1 * c2 == a2 * c1) and (b1 * c2 == b2 * c1)
        txt = ("As duas equações representam a mesma reta: há infinitas soluções." if same
               else "As duas equações representam retas paralelas: nunca se cruzam, então o sistema não tem solução.")
        st.append(step("Analise o sistema", "Os coeficientes de x e de y são proporcionais nas duas equações (a₁·b₂ − a₂·b₁ = 0), então não existe uma solução única. " + txt, [f"{fr(a1)}·{fr_paren(b2)} − {fr(a2)}·{fr_paren(b1)} = 0"]))
        return result("sys2", problem, st, "Infinitas soluções" if same else "Sem solução", None if same else [], "info" if same else "set")

    e1, e2 = [a1, b1, c1], [a2, b2, c2]
    names = ["x", "y"]
    elim = next((i for i in (1, 0) if e1[i] != 0 and e2[i] != 0), None)
    if elim is None:
        # cada equação tem uma só incógnita
        vals = [None, None]
        lines = []
        for e in (e1, e2):
            i = 0 if e[0] != 0 else 1
            vals[i] = e[2] / e[i]
            lines.append(f"{mono(e[i], names[i])} = {fr(e[2])}   →   {names[i]} = {fr(vals[i])}")
        st.append(step("Resolva cada equação", "Aqui cada equação tem uma única incógnita, então basta resolvê-las separadamente.", lines))
        x, y = vals
    else:
        s = 1 - elim
        p1_, p2_ = e1[elim], e2[elim]
        if p1_.denominator == 1 and p2_.denominator == 1:
            g = gcd(abs(p1_.numerator), abs(p2_.numerator))
            m1, m2 = p2_ / g, -p1_ / g
        else:
            m1, m2 = p2_, -p1_
        if m1 < 0:
            m1, m2 = -m1, -m2
        n1 = [v * m1 for v in e1]
        n2 = [v * m2 for v in e2]
        if m1 == 1 and m2 == 1:
            st.append(step(f"Escolha a incógnita a eliminar", f"Os coeficientes de {names[elim]} já são opostos ({fr(e1[elim])} e {fr(e2[elim])}), então podemos somar as equações direto.", []))
        else:
            how = []
            if m1 != 1:
                how.append(f"(I) por {fr_paren(m1)}")
            if m2 != 1:
                how.append(f"(II) por {fr_paren(m2)}")
            st.append(step(f"Prepare para eliminar {names[elim]}",
                           f"Para o {names[elim]} sumir na soma, os coeficientes dele precisam ser opostos ({fr(e1[elim])} e {fr(e2[elim])} não são). Multiplicamos {' e '.join(how)}; assim os coeficientes de {names[elim]} viram {fr(n1[elim])} e {fr(n2[elim])}.",
                           [f"(I)   {_eq_str(*n1)}", f"(II)  {_eq_str(*n2)}"]))
        sums = [n1[k] + n2[k] for k in range(3)]
        val_s = sums[2] / sums[s]
        st.append(step(f"Some as equações e ache {names[s]}",
                       f"Somando (I) e (II), o {names[elim]} desaparece e sobra uma equação só com {names[s]}.",
                       [f"({fr(n1[s])} + {fr_paren(n2[s])}){names[s]} = {fr(n1[2])} + {fr_paren(n2[2])}",
                        f"{mono(sums[s], names[s])} = {fr(sums[2])}",
                        f"{names[s]} = {fr(val_s)}"]))
        # substituir na equação I
        rhs = e1[2] - e1[s] * val_s
        val_e = rhs / e1[elim]
        st.append(step(f"Descubra {names[elim]}", f"Troque {names[s]} por {fr(val_s)} em uma das equações originais (usamos a (I)) e resolva.",
                       [f"{fr(e1[s])}·{fr_paren(val_s)} {sgn(e1[elim])} {mono(abs(e1[elim]), names[elim])} = {fr(e1[2])}",
                        f"{mono(e1[elim], names[elim])} = {fr(e1[2])} − ({fr(e1[s] * val_s)}) = {fr(rhs)}"]
                       + ([f"{names[elim]} = {fr(val_e)}"] if e1[elim] != 1 else [])))
        x, y = (val_s, val_e) if s == 0 else (val_e, val_s)
    chk = []
    for tag, (a, b, c) in (("(I) ", (a1, b1, c1)), ("(II)", (a2, b2, c2))):
        v = a * x + b * y
        chk.append(f"{tag} {_lin_subst(a, b, x, y)} = {fr(v)}  {'✓' if v == c else '✗'}")
    st.append(step("Confira o resultado", "Substitua x e y nas duas equações originais. As duas precisam ficar verdadeiras.", chk))
    return result("sys2", problem, st, f"x = {fr(x)}  e  y = {fr(y)}", [x, y], "pair")


# --------------------------------------------------------------------------
# Frações
# --------------------------------------------------------------------------
NUM = r"(-?\d+)\s*(?:/\s*(\d+))?"
FRAC_OP_RE = re.compile(
    rf"^\s*\(?\s*{NUM}\s*\)?\s*([+\-−×x*÷:/])\s*\(?\s*{NUM}\s*\)?\s*$"
)


def match_fraction_expr(text):
    t = text.strip().replace("−", "-")
    m = FRAC_OP_RE.match(t)
    if not m:
        return None
    n1, d1, op, n2, d2 = m.groups()
    if op == "/" and d1 is None and d2 is None:
        return None
    return int(n1), int(d1 or 1), op, int(n2), int(d2 or 1)


def _mmc(a, b):
    return a * b // gcd(a, b)


def _multiples(n, upto):
    return [n * k for k in range(1, upto // n + 1)]


def solve_fractions(text):
    mt = match_fraction_expr(text)
    if not mt:
        raise MathError("Não entendi a conta. Exemplos: 1/2 + 3/4   ou   2/3 × 3/5   ou   2/3 ÷ 4/9")
    n1, d1, op, n2, d2 = mt
    if d1 == 0 or d2 == 0:
        raise MathError("O denominador de uma fração não pode ser zero.")
    f1, f2 = f"{n1}/{d1}", f"{n2}/{d2}"
    shown_op = {"+": "+", "-": MINUS, "−": MINUS, "×": "×", "x": "×", "*": "×", "÷": "÷", ":": "÷", "/": "÷"}[op]
    problem = f"{f1} {shown_op} {f2}"
    if op in "+-−":
        add = op == "+"
        st = [step("Entenda o problema",
                   f"Só dá para {'somar' if add else 'subtrair'} frações que têm o mesmo denominador. Se os denominadores são diferentes, trocamos cada fração por uma equivalente com denominador comum, usando o MMC.",
                   [problem])]
        if d1 == d2:
            m = d1
            st.append(step("Confira os denominadores", f"Os denominadores já são iguais ({m}); não precisa converter.", []))
            c1, c2 = n1, n2
        else:
            m = _mmc(d1, d2)
            lines = []
            if m <= 120:
                lines = [f"múltiplos de {d1}: {', '.join(map(str, _multiples(d1, m)))}",
                         f"múltiplos de {d2}: {', '.join(map(str, _multiples(d2, m)))}"]
            lines.append(f"MMC({d1}, {d2}) = {m}")
            st.append(step("Ache o denominador comum (MMC)", f"O menor número que é múltiplo de {d1} e de {d2} ao mesmo tempo é o MMC dos denominadores.", lines))
            k1, k2 = m // d1, m // d2
            c1, c2 = n1 * k1, n2 * k2
            lines = []
            for n, d, k, c in ((n1, d1, k1, c1), (n2, d2, k2, c2)):
                lines.append(f"{m} ÷ {d} = {k}   →   {n}/{d} = ({n}×{k})/({d}×{k}) = {c}/{m}")
            st.append(step("Converta as frações", f"Para chegar ao denominador {m}, multiplique numerador e denominador de cada fração pelo mesmo número.", lines))
        res_n = c1 + c2 if add else c1 - c2
        st.append(step(f"{'Some' if add else 'Subtraia'} os numeradores", "Com o mesmo denominador, opera-se só com os numeradores e o denominador é mantido.",
                       [f"{c1}/{m} {shown_op} {c2}/{m} = ({fr_paren(c1)} {shown_op} {fr_paren(c2)})/{m}", f"= {fr(res_n)}/{m}"]))
        den = m
    else:
        mul = op in "×x*"
        st = [step("Entenda o problema",
                   "Para multiplicar frações, multiplicamos numerador com numerador e denominador com denominador." if mul
                   else "Para dividir frações, mantemos a primeira, invertemos a segunda e multiplicamos.",
                   [problem])]
        if not mul:
            if n2 == 0:
                raise MathError("Não dá para dividir por zero.")
            st.append(step("Inverta a segunda fração", "Dividir por uma fração é o mesmo que multiplicar pelo seu inverso (troque numerador e denominador de lugar).",
                           [f"{f1} ÷ {f2} = {f1} × {d2}/{n2}"]))
            n2, d2 = d2, n2
            if d2 < 0:
                n2, d2 = -n2, -d2
        st.append(step("Multiplique", "Numerador × numerador e denominador × denominador.",
                       [f"({fr_paren(n1)} × {fr_paren(n2)}) / ({d1} × {d2}) = {fr(n1 * n2)}/{d1 * d2}"]))
        res_n, den = n1 * n2, d1 * d2
    val = Fraction(res_n, den)
    g = gcd(abs(res_n), den) if res_n else den
    if res_n == 0:
        st.append(step("Simplifique", "O numerador é 0, então o resultado é 0.", ["= 0"]))
    elif g > 1:
        st.append(step("Simplifique", f"Divida numerador e denominador pelo maior divisor comum, que é {g}.",
                       [f"{fr(res_n)}/{den} = ({fr(res_n)}÷{g})/({den}÷{g}) = {fr(val)}"]))
    else:
        st.append(step("Simplifique", "A fração já está na forma mais simples (não há divisor comum maior que 1).", [f"{fr(val)}"]))
    extra = []
    if val.denominator != 1:
        if abs(val) > 1:
            w, r = divmod(abs(val.numerator), val.denominator)
            extra.append(f"Número misto: {MINUS if val < 0 else ''}{w} {r}/{val.denominator}")
        extra.append(f"Em decimal: {nstr(val)}" if terminates(val) else f"Em decimal: ≈ {dec(float(val))}")
    if extra:
        st.append(step("Outras formas de escrever", "O mesmo valor pode ser escrito como número misto ou decimal.", extra))
    topic = "frac_addsub" if op in "+-−" else "frac_muldiv"
    return result(topic, problem, st, f"{problem} = {fr(val)}", [val], "num")


# --------------------------------------------------------------------------
# Porcentagem
# --------------------------------------------------------------------------
N = r"(\d+(?:[.,]\d+)?)"


def _num(s):
    return Fraction(s.replace(",", "."))


P_ADJ = re.compile(rf"(desconto|aumento|acr[eé]scimo)\s+de\s+{N}\s*%\s*(?:em|sobre|de|no|na)\s+(?:r\$\s*)?{N}", re.I)
P_WHAT = re.compile(rf"{N}\s*(?:é|e|eh)\s*quant[oa]s?\s*(?:%|por\s*cento)\s*(?:de|do|da)\s*{N}", re.I)
P_OF = re.compile(rf"{N}\s*%\s*(?:de|do|da)\s*(?:r\$\s*)?{N}", re.I)


def solve_percent(text):
    t = text.strip()
    m = P_ADJ.search(t)
    if m:
        kind, p, v = m.group(1).lower(), _num(m.group(2)), _num(m.group(3))
        desc = kind == "desconto"
        part = p / 100 * v
        final = v - part if desc else v + part
        st = [step("Entenda o problema", f"“{p}%” significa “{p} por cem”, ou seja, {nstr(p)}/100. Vamos calcular quanto vale {nstr(p)}% de {nstr(v)} e depois {'tirar' if desc else 'juntar'} esse valor do total.", [pretty(t)]),
              step("Transforme a porcentagem em fração", "Divida o número da porcentagem por 100.", [f"{nstr(p)}% = {nstr(p)}/100 = {nstr(p / 100)}"]),
              step(f"Calcule o {'desconto' if desc else 'aumento'}", "Em porcentagem, “de” significa multiplicar.", [f"{nstr(p / 100)} × {nstr(v)} = {nstr(part)}"]),
              step("Calcule o valor final", f"{'Subtraia' if desc else 'Some'} o {'desconto' if desc else 'aumento'} do valor original.",
                   [f"{nstr(v)} {'−' if desc else '+'} {nstr(part)} = {nstr(final)}",
                    f"(atalho: {nstr(v)} × {nstr(1 - p / 100 if desc else 1 + p / 100)} = {nstr(final)})"])]
        return result("percent", pretty(t), st, f"Valor final = {nstr(final)}", [final], "num")
    m = P_WHAT.search(t)
    if m:
        a, b = _num(m.group(1)), _num(m.group(2))
        if b == 0:
            raise MathError("O total não pode ser zero.")
        ratio = a / b
        pc = ratio * 100
        st = [step("Entenda o problema", f"Queremos saber que parte {nstr(a)} é de {nstr(b)}, em porcentagem. Primeiro fazemos a razão (parte ÷ total) e depois multiplicamos por 100.", [pretty(t)]),
              step("Calcule a razão", "Divida a parte pelo total.", [f"{nstr(a)} ÷ {nstr(b)} = {nstr(ratio)}"]),
              step("Converta para porcentagem", "Multiplique por 100 e acrescente o símbolo %.", [f"{nstr(ratio)} × 100 = {nstr(pc)}%"])]
        return result("percent", pretty(t), st, f"{nstr(a)} é {nstr(pc)}% de {nstr(b)}", [pc], "num")
    m = P_OF.search(t)
    if m:
        p, v = _num(m.group(1)), _num(m.group(2))
        part = p / 100 * v
        st = [step("Entenda o problema", f"“{nstr(p)}%” significa “{nstr(p)} por cem”. Calcular {nstr(p)}% de {nstr(v)} é multiplicar {nstr(p)}/100 por {nstr(v)}.", [pretty(t)]),
              step("Transforme a porcentagem em fração", "Divida o número da porcentagem por 100.", [f"{nstr(p)}% = {nstr(p)}/100 = {nstr(p / 100)}"]),
              step("Multiplique pelo valor", "Em porcentagem, “de” significa multiplicar.", [f"{nstr(p / 100)} × {nstr(v)} = {nstr(part)}"])]
        return result("percent", pretty(t), st, f"{nstr(p)}% de {nstr(v)} = {nstr(part)}", [part], "num")
    raise MathError("Não entendi a porcentagem. Exemplos: 20% de 150   |   30 é quantos % de 200   |   desconto de 15% em 80")


# --------------------------------------------------------------------------
# Regra de três e MMC/MDC (entradas por campos)
# --------------------------------------------------------------------------
def parse_number(s):
    s = str(s).strip().lower().replace("−", "-").replace("–", "-").replace(" ", "")
    s = s.replace("r$", "").rstrip("%")
    m = re.fullmatch(r"(-?\d+(?:[.,]\d+)?)(?:/(\d+(?:[.,]\d+)?))?", s)
    if not m:
        return None
    try:
        v = Fraction(m.group(1).replace(",", "."))
        if m.group(2) is not None:
            d = Fraction(m.group(2).replace(",", "."))
            if d == 0:
                return None
            v /= d
        return v
    except (ValueError, ZeroDivisionError):
        return None


def solve_rule3(inputs):
    vals = []
    for k in ("a", "b", "c"):
        v = parse_number(inputs.get(k, ""))
        if v is None or v <= 0:
            raise MathError("Preencha os três valores com números positivos (ex.: 3, 12 e 5).")
        vals.append(v)
    a, b, c = vals
    mode = inputs.get("mode", "direta")
    if mode not in ("direta", "inversa"):
        raise MathError("Escolha se a regra de três é direta ou inversa.")
    A, B, C = nstr(a), nstr(b), nstr(c)
    problem = f"{A} → {B}   |   {C} → x   ({mode})"
    st = [step("Organize os dados", "Monte uma tabelinha: cada linha tem um valor da 1ª grandeza e o valor correspondente da 2ª. O x é o que queremos descobrir.",
               [f"{A}  ───  {B}", f"{C}  ───  x"])]
    if mode == "direta":
        x = b * c / a
        st.append(step("Veja se é direta ou inversa", "As grandezas são diretamente proporcionais: quando uma aumenta, a outra aumenta na mesma proporção (e quando uma diminui, a outra também diminui).", []))
        st.append(step("Monte a proporção", "Numa regra de três direta, as razões são iguais, mantendo a mesma ordem.", [f"{A}/{B} = {C}/x"]))
        st.append(step("Multiplique em cruz", "Multiplique os termos em diagonal (o produto dos “cruzados” é igual).", [f"{A}·x = {B}·{C}", f"{A}·x = {nstr(b * c)}"]))
        st.append(step("Isole x", f"Divida os dois lados por {A}.", [f"x = {nstr(b * c)} ÷ {A}", f"x = {nstr(x)}"]))
        st.append(step("Confira", "Se a resposta está certa, as duas razões têm o mesmo valor.", [f"{A}/{B} = {nstr(a / b)}", f"{C}/{nstr(x)} = {nstr(c / x)}"]))
    else:
        x = a * b / c
        st.append(step("Veja se é direta ou inversa", "As grandezas são inversamente proporcionais: quando uma aumenta, a outra diminui (por exemplo, mais operários → menos dias). Por isso invertemos uma das razões.", []))
        st.append(step("Monte a proporção", "Numa regra de três inversa, invertemos a razão da 2ª grandeza.", [f"{A}/{C} = x/{B}"]))
        st.append(step("Multiplique em cruz", "Multiplique os termos em diagonal.", [f"{C}·x = {A}·{B}", f"{C}·x = {nstr(a * b)}"]))
        st.append(step("Isole x", f"Divida os dois lados por {C}.", [f"x = {nstr(a * b)} ÷ {C}", f"x = {nstr(x)}"]))
        st.append(step("Confira", "Numa relação inversa, o produto das duas grandezas permanece o mesmo.", [f"{A} × {B} = {nstr(a * b)}", f"{C} × {nstr(x)} = {nstr(c * x)}"]))
    return result("rule3", problem, st, f"x = {nstr(x)}", [x], "num")


def factorize(n):
    f, d = {}, 2
    while d * d <= n:
        while n % d == 0:
            f[d] = f.get(d, 0) + 1
            n //= d
        d += 1 if d == 2 else 2
    if n > 1:
        f[n] = f.get(n, 0) + 1
    return f


def fstr(f):
    if not f:
        return "1"
    return " × ".join(f"{p}{sup(e) if e > 1 else ''}" for p, e in sorted(f.items()))


def fval(f):
    r = 1
    for p, e in f.items():
        r *= p**e
    return r


def solve_mmc(inputs):
    raw = str(inputs.get("numbers", ""))
    parts = [p for p in re.split(r"[,;\s]+|\be\b", raw.lower()) if p]
    try:
        nums = [int(p) for p in parts]
    except ValueError:
        raise MathError("Digite dois ou três números inteiros separados por vírgula. Exemplo: 12, 18")
    if not 2 <= len(nums) <= 3:
        raise MathError("Digite dois ou três números inteiros. Exemplo: 12, 18")
    if any(n < 2 or n > 1_000_000 for n in nums):
        raise MathError("Use números inteiros entre 2 e 1.000.000.")
    facs = [factorize(n) for n in nums]
    problem = "MMC e MDC de " + ", ".join(map(str, nums))
    st = [step("Entenda o problema",
               "O MDC é o maior número que divide todos eles. O MMC é o menor número que é múltiplo de todos. Os dois saem da fatoração em números primos.",
               [problem])]
    lines = []
    for n, f in zip(nums, facs):
        n_, seq = n, []
        for p, e in sorted(f.items()):
            for _ in range(e):
                seq.append(f"{n_} ÷ {p} = {n_ // p}")
                n_ //= p
        lines.append(f"{n} = {fstr(f)}      ({', '.join(seq)})")
    st.append(step("Fatore cada número", "Divida repetidamente pelos menores números primos até chegar em 1.", lines))
    primes = sorted(set().union(*[set(f) for f in facs]))
    common = {p: min(f.get(p, 0) for f in facs) for p in primes if all(p in f for f in facs)}
    mdc = fval(common)
    st.append(step("Calcule o MDC", "MDC = fatores primos que aparecem em todos os números, cada um com o menor expoente.",
                   [f"fatores comuns: {fstr(common) if common else 'nenhum'}", f"MDC = {fstr(common) if common else '1'} = {mdc}"]))
    allf = {p: max(f.get(p, 0) for f in facs) for p in primes}
    mmc = fval(allf)
    st.append(step("Calcule o MMC", "MMC = todos os fatores primos (comuns ou não), cada um com o maior expoente.",
                   [f"todos os fatores: {fstr(allf)}", f"MMC = {fstr(allf)} = {mmc}"]))
    if len(nums) == 2:
        st.append(step("Confira", "Para dois números, MMC × MDC = produto dos números.", [f"{mmc} × {mdc} = {mmc * mdc}", f"{nums[0]} × {nums[1]} = {nums[0] * nums[1]}"]))
    r = result("mmcmdc", problem, st, f"MDC = {mdc}   |   MMC = {mmc}", [mdc, mmc], "pair")
    return r


# --------------------------------------------------------------------------
# Entrada principal
# --------------------------------------------------------------------------
def solve(topic_hint, inputs):
    if topic_hint == "rule3":
        return solve_rule3(inputs)
    if topic_hint == "mmcmdc":
        return solve_mmc(inputs)
    text = str(inputs.get("text", "")).strip()
    if not text:
        raise MathError("Digite a conta ou a equação que você quer aprender a resolver.")
    if len(text) > 200:
        raise MathError("O texto está muito longo (máximo 200 caracteres).")
    if ";" in text or "\n" in text:
        return solve_system(text)
    if "=" in text:
        return solve_equation(text)
    low = text.lower()
    if "%" in text or "por cento" in low:
        return solve_percent(text)
    if match_fraction_expr(text):
        return solve_fractions(text)
    if re.search(r"[xy]", low) and re.search(r"[\d()]", low):
        raise MathError("Parece uma expressão sem sinal de igual. Para resolver uma equação, escreva também o “= …”. Exemplo: 3x² − 27 = 0")
    raise MathError("Não entendi o que resolver. Exemplos: 3x² − 27 = 0   |   x + y = 10 ; x − y = 2   |   1/2 + 3/4   |   20% de 150")


# --------------------------------------------------------------------------
# Correção de respostas
# --------------------------------------------------------------------------
def _clean_answer(s):
    s = s.lower().replace("−", "-").replace("–", "-")
    s = re.sub(r"[xy][₁₂12]?\s*=\s*", "", s)
    s = re.sub(r"\bs\s*=\s*", "", s)
    for ch in "{}()":
        s = s.replace(ch, "")
    return s.strip()


def parse_answer_candidates(s):
    """Interpretações possíveis da resposta (a vírgula pode ser decimal ou separador)."""
    s = _clean_answer(s)
    if not s:
        return []
    cands = []
    for pattern in (r";|\bou\b|\be\b|,\s+", r";|\bou\b|\be\b|,"):
        vals = []
        for p in re.split(pattern, s):
            p = p.strip()
            if not p:
                continue
            v = parse_number(p)
            if v is None:
                vals = None
                break
            vals.append(v)
        if vals and vals not in cands:
            cands.append(vals)
    return cands


def check_answer(spec, user_text):
    """Devolve {"ok", "message", "countable"}. countable=False -> não conta como tentativa."""
    kind = spec["kind"]
    expected = [Fraction(v) for v in spec["values"]]
    user_text = (user_text or "").strip()
    if not user_text or len(user_text) > 80:
        return {"ok": False, "message": "Digite sua resposta.", "countable": False}
    if kind == "num":
        v = parse_number(_clean_answer(user_text))
        if v is None:
            return {"ok": False, "message": "Não entendi sua resposta. Use um número (ex.: 12, 3/4 ou 2,5).", "countable": False}
        ok = v == expected[0]
        return {"ok": ok, "message": "" if ok else "Ainda não é essa. Confira as contas com calma e tente de novo.", "countable": True}
    if kind == "pair":
        low = user_text.lower().replace("−", "-")
        num_re = r"(-?\d+(?:[.,]\d+)?(?:/\d+)?)"
        mx = re.search(r"x\s*=\s*" + num_re, low)
        my = re.search(r"y\s*=\s*" + num_re, low)
        if mx and my:
            got = [parse_number(mx.group(1)), parse_number(my.group(1))]
        else:
            got = [parse_number(t) for t in re.findall(r"-?\d+(?:[.,]\d+)?(?:/\d+)?", low)]
        if len(got) != 2 or any(g is None for g in got):
            return {"ok": False, "message": "Informe os dois valores. Exemplo: x = 4 e y = 3 (ou apenas: 4, 3).", "countable": False}
        ok = got == expected
        return {"ok": ok, "message": "" if ok else "Pelo menos um dos valores não confere. Teste seus valores nas duas equações.", "countable": True}
    # set
    cands = parse_answer_candidates(user_text)
    if not cands:
        return {"ok": False, "message": "Não entendi sua resposta. Separe as soluções com vírgula ou “ou”. Exemplo: 3, −3", "countable": False}
    exp = set(expected)
    for c in cands:
        if set(c) == exp:
            return {"ok": True, "message": "", "countable": True}
    got = set(cands[0])
    if got < exp:
        return {"ok": False, "message": "Faltou alguma solução. Lembre que equações do 2º grau podem ter duas soluções.", "countable": True}
    if got > exp:
        return {"ok": False, "message": "Alguma das soluções que você escreveu não está certa.", "countable": True}
    return {"ok": False, "message": "Ainda não é essa. Confira as contas com calma e tente de novo.", "countable": True}
