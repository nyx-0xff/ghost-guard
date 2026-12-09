# Ghost Guard

CLI em Python sem dependências externas que roda como hook `pre-commit` no Git para barrar vazamento de credenciais antes do commit. Combina assinaturas de tokens conhecidos com cálculo de entropia de Shannon e integração opcional com a API do Gemini para revisão de segurança do diff e geração de commits semânticos.

## O que ele pega

- Chaves AWS (`AKIA...`), tokens do GitHub (`ghp_`, `github_pat_`), Google API (`AIza...`), Stripe/OpenAI (`sk_...`), Slack, JWT e blocos `PRIVATE KEY`.
- Atribuições suspeitas (`api_key`, `secret`, `token`, `password`) com alta aleatoriedade.
- Strings genéricas de alta entropia (entropia de Shannon maior ou igual a 4.3 por padrão), mesmo sem formato conhecido.

## Requisitos

- Python 3.10+
- Git
- Opcional (apenas para `review` e `commit`): variável `GEMINI_API_KEY` no ambiente ou em um arquivo `.env` local.

## Uso

Instalar o hook no repositório atual:

```bash
python ghost_guard.py install
```

Rodar varredura manual no que está no stage:

```bash
git add .
python ghost_guard.py scan
```

Ajustar a sensibilidade da entropia:

```bash
python ghost_guard.py scan --entropy 4.6
```

Auditar riscos de segurança no diff usando IA:

```bash
python ghost_guard.py review
```

Gerar mensagem no padrão Conventional Commits e commitar:

```bash
python ghost_guard.py commit
```

Remover o hook:

```bash
python ghost_guard.py uninstall
```

## Falsos positivos

- Adicione `ghost-guard:ignore` na mesma linha para pular um alerta pontual.
- Crie um `.ghostignore` na raiz do repositório com um caminho de arquivo por linha para ignorar arquivos inteiros.
