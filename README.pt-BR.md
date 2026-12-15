# Ghost Guard

A Ghost Guard inspeciona linhas adicionadas ao índice do Git em repositórios locais. Detecta assinaturas de credenciais e literais de alta entropia. Quando encontra uma ocorrência ou não consegue terminar a análise, o hook impede o commit. O scanner funciona offline com Git e a biblioteca padrão do Python.

[English](README.md) · [Referência dos comandos](docs/USAGE.md) · [Site oficial](https://nyx-0xff.github.io/ghost-guard/pt-br.html) · [Resultados da engenharia](docs/ENGINEERING_REPORT.md)

## Primeira execução

Instale a versão pública no ambiente Python escolhido.

```sh
python -m pip install --upgrade nyx-ghost-guard
ghost-guard --version
```

A release também oferece um wheel para instalação offline, um ZIP standalone Windows x64 e um VSIX. [GitHub Releases](https://github.com/nyx-0xff/ghost-guard/releases/latest)

Entre em um repositório seu, prepare uma alteração e examine o índice. Use `install` uma vez para executar a mesma proteção antes de cada commit.

```sh
git add -- README.md
ghost-guard scan
ghost-guard install
ghost-guard status
```

Também é possível executar `python -m ghost_guard scan` após instalar o pacote, usar `python ghost_guard.py scan` neste checkout ou instalar a partir do código com `python -m pip install .`. Nesse último caso, o pip precisa do backend de build fixado no projeto. [Distribuição offline e release](docs/RELEASE.md)

## Detecção e saídas

O scanner reconhece assinaturas de AWS, GitHub, Google API, Stripe/OpenAI e Slack, formatos JWT e cabeçalhos de chaves privadas. Atribuições de credenciais usam o limite de 3,5 bits por caractere. Literais genéricos usam 4,3 por padrão. O cálculo considera as linhas que entrariam no commit, inclusive no primeiro commit e com staging parcial.

Os alertas apresentam regra, severidade, orientação e linha no índice. Caminhos fora de uma lista pública recebem um identificador que o desenvolvedor pode resolver localmente. Exclusões e limitações aparecem separadamente. [Localização de arquivos](docs/PATHS.md)

| Comando | Uso |
| --- | --- |
| `scan` | Analisa o índice. `--format` aceita `terminal`, `json`, `markdown` e `sarif`. |
| `install`, `uninstall`, `status` | Instalam, removem e inspecionam o hook nativo. Hooks de outros programas são preservados. |
| `review` | Explica os resultados. `--allow-network` autoriza uma consulta agregada ao Gemini nesta execução. |
| `commit` | Gera uma mensagem Conventional Commits. `--yes` autoriza a criação de um commit e respeita os hooks ativos. |
| `doctor` | Verifica configuração, acesso ao Git, estado do hook e resultado do scanner. |
| `init`, `config` | Criam `.ghostguard.json` ou mostram a configuração validada. |

O código `0` indica conclusão sem bloqueio, `1` indica uma regra acionada e `2` indica erro operacional ou análise incompleta. Use `ghost-guard scan --format json` em pipelines e trate ambos os códigos diferentes de zero. Para ajustar o detector genérico nesta execução, use `ghost-guard scan --entropy 4.6`.

## Privacidade e limites

O núcleo não abre conexões nem carrega arquivos `.env`. A integração opcional usa `GEMINI_API_KEY` do processo. O provedor recebe contagens e categorias predefinidas. A resposta serve para orientação e preserva a decisão local. [Modelo de ameaças](docs/THREAT_MODEL.md)

Histórico, arquivos não rastreados, segredos ofuscados e formatos desconhecidos exigem outras verificações. Heurísticas podem gerar falsos positivos. O Gitleaks também oferece análise de histórico e diretórios. O escopo da Ghost Guard é o índice local e sua integração ao commit. [Gitleaks](https://github.com/gitleaks/gitleaks)

## Manutenção

O requisito é Python 3.10+ e Git. O relatório identifica as combinações realmente executadas, os benchmarks, os limites de entrada e a arquitetura por módulos. As próximas verificações de release incluem a matriz hospedada e a repetição das medições em outros sistemas. [Relatório de engenharia](docs/ENGINEERING_REPORT.md) · [Arquitetura](AGENTS.md)

Contribuições devem preservar o núcleo offline, as regressões e a privacidade dos relatórios. [Contribuição](CONTRIBUTING.md) · [Migração da versão 1](CHANGELOG.md) · [Segurança](SECURITY.md)

Autoria original de **nyx-0xff**, sob a [licença MIT](LICENSE).

[Instalação e executáveis](docs/INSTALLATION.md) · [Validação Ascension](docs/ASCENSION.md) · [Resolução de problemas](docs/TROUBLESHOOTING.md)
