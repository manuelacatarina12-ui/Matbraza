# Passo a Passo — site de ensino de matemática

Ensina **como** resolver (não só o resultado) e obriga o aluno a fazer **3 atividades** antes de liberar outro tema.

## Como rodar
Só precisa de Python 3.10+ (nenhuma biblioteca externa).

    python3 server.py            # abre em http://127.0.0.1:8000

Variáveis opcionais: `PORT`, `HOST` (0.0.0.0 para a rede), `MATH_DB`, `COOKIE_SECURE=1` (com HTTPS),
`ANTHROPIC_API_KEY` (liga o tutor de IA), `CLAUDE_MODEL`.

## Testes
    python3 -m unittest tests.test_engine   # motor + 3.000 atividades geradas conferidas
    python3 tests/test_api.py                # cadastro, login, bloqueio, atividades (sobe o servidor sozinho)

## Estrutura
- `mathengine.py` – parser e solvers passo a passo (frações exatas) + correção de respostas
- `topics.py` – árvore de temas (coluna lateral), aulas curtas e geradores de atividades
- `server.py` – API HTTP + SQLite (usuários, sessões, tarefas, atividades, progresso)
- `static/` – interface (login, busca, coluna de temas, passos, atividades)

## Banco de dados (SQLite, `data/app.db`)
`users` (email, username, password_hash scrypt), `sessions`, `tasks`, `activities` (gabarito só no servidor), `progress`.

## Regra das 3 atividades
Ao resolver uma conta, o servidor cria uma *task* pendente com 3 atividades equivalentes. Enquanto ela existir,
`/api/solve` e `/api/topic/*` retornam 403 e a interface redireciona para as atividades. Após 3 erros numa questão,
mostra-se a resolução dela e troca-se por uma nova parecida.

## Temas atuais
Equações do 1º grau; 2º grau (ax²+c, ax²+bx, Bhaskara); sistemas 2×2; frações (soma/subtração, multiplicação/divisão);
porcentagem; regra de três; MMC e MDC. Para adicionar um tema: criar o solver em `mathengine.py`,
o gerador em `topics.py` (`GENERATORS`) e a entrada em `TOPICS`.

## Tutor de IA (opcional)
Com `ANTHROPIC_API_KEY` definido aparece o campo "Perguntar ao tutor de IA", que recebe a resolução exibida como
contexto e é instruído a não entregar respostas das atividades. Limite de 20 perguntas/hora por usuário.

## Antes de publicar na internet
Use HTTPS (proxy reverso como nginx/Caddy) com `COOKIE_SECURE=1`; o limitador de tentativas é em memória (1 processo).
