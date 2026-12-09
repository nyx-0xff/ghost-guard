# ghost-guard

CLI em Python sem dependencias externas que roda como hook `pre-commit` no Git para barrar vazamento de credenciais antes do commit. Combina assinaturas de tokens conhecidos com calculo de entropia de Shannon e integracao opcional com a API do Gemini para revisao de seguranca do diff e geracao de commits semanticos.

## o que ele pega

- Chaves AWS (`AKIA...`), tokens do GitHub (`ghp_`, `github_pat_`), Google API (`AIza...`), Stripe/OpenAI (`sk_...`), Slack, JWT e blocos `PRIVATE KEY`.
- Atribuicoes suspeitas (`api_key`, `secret`, `token`, `password`) com alta aleatoriedade.
- Strings genericas de alta entropia (entropia de Shannon >= 4.3 por padrao), mesmo sem formato conhecido.

## requisitos

- Python 3.10+
- Git
- Opcional (apenas para `review` e `commit`): variavel `GEMINI_API_KEY` no ambiente ou em um `.env` local.

## uso

Instalar o hook no repositorio atual:

```bash
python ghost_guard.py install
```

Rodar varredura manual no que esta no stage:

```bash
git add .
python ghost_guard.py scan
```

Ajustar sensibilidade da entropia:

```bash
python ghost_guard.py scan --entropy 4.6
```

Auditar riscos de seguranca no diff usando IA:

```bash
python ghost_guard.py review
```

Gerar mensagem no padrao Conventional Commits e commitar:

```bash
python ghost_guard.py commit
```

Remover o hook:

```bash
python ghost_guard.py uninstall
```

## falsos positivos

- Adicione `ghost-guard:ignore` na mesma linha para pular um alerta pontual.
- Crie um `.ghostignore` na raiz do repo com um caminho de arquivo por linha para ignorar arquivos inteiros.