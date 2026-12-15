# Ghost Guard 2.0.0 — relatório de engenharia

Para a release pública 2.1.0, o candidato 2.1.1 e a matriz de aceite mais recente, consulte a [validação Ascension](ASCENSION_VALIDATION.md). O registro abaixo documenta a migração original.

## Origem e auditoria

Checkout oficial limpo de `main`, revisão `1679c21e28943abb2aebca68e14decf9666822a9`, tag `v1.0.0`. Quatro arquivos rastreados e quatro commits. O script concentrava CLI, ANSI, subprocessos, parsing de diff, entropia, regex, exclusões, dotenv, Gemini e hooks. Git e a biblioteca padrão eram as dependências de execução. A licença MIT atribui a autoria a **nyx-0xff**. [Repositório oficial](https://github.com/nyx-0xff/ghost-guard/tree/v1.0.0)

| Caso sintético observado na origem | Resultado |
| --- | --- |
| Scan fora de um repo, índice vazio, achado e supressão | Códigos 2, 0, 1 e 0, respectivamente |
| Revisão e commit com índice vazio | Código 0 |
| Revisão e commit com índice limpo e sem chave | Código 2 |
| Revisão e commit com ocorrência | Código 1; `review --force` prosseguia para autenticação |
| Linha adicionada iniciada por dois sinais de mais | Achado omitido |
| Índice corrompido | Código 0 indevido |
| Privacidade e instalação | Relatório expunha fragmentos e a instalação sobrescrevia outro hook |

Três testes de regressão passaram contra a origem. A sequência de implementação começou pelas decisões fail-closed e leitura do índice, seguiu para privacidade, hooks e integração opcional, e terminou com contratos, distribuição e revisão independente. A revisão encontrou abreviações implícitas de autorização, perda do estado local em SARIF e corridas de remoção de hooks. As correções preservam comandos existentes com migração documentada.

## Arquitetura entregue

| Limite | Arquivos novos e responsabilidade |
| --- | --- |
| CLI e configuração | `src/ghost_guard/{__init__,__main__,cli,config,exceptions}.py` para entrada do pacote, validação e erros sanitizados |
| Núcleo | `src/ghost_guard/{git,core,models}.py` para Git com limites, objetos do índice, resultados tipados e cobertura de análise |
| Integrações | `src/ghost_guard/{hooks,advice,providers,reporting}.py` para launcher reversível, resumos, Gemini e saídas v1/SARIF |
| Testes e medição | `tests/{conftest,test_cli,test_config,test_core,test_git,test_hooks,test_providers,test_regression}.py` e `benchmarks/measure.py` |
| Distribuição e CI | `pyproject.toml`, `MANIFEST.in`, `.pre-commit-hooks.yaml`, `tools/{check_docs,verify_dist}.py`, `.github/workflows/ci.yml`, `.github/dependabot.yml` e templates de issues e PR |
| Documentação | `README.pt-BR.md`, `AGENTS.md`, `PROGRESS.md`, `CHANGELOG.md`, `SECURITY.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `docs/{USAGE,PATHS,THREAT_MODEL,RELEASE,ENGINEERING_REPORT}.md`, schemas e template OIDC |

Arquivos rastreados modificados: `ghost_guard.py`, `README.md` e `.gitignore`. A licença original foi preservada. O roteiro de release detalha a verificação de integridade, SBOM, autorização OIDC e attestation. [Migração](../CHANGELOG.md) · [Modelo de ameaças](THREAT_MODEL.md) · [Release](RELEASE.md)

## Desempenho medido

Windows 11 build 26300, CPython 3.14.10, Git 2.56.0.windows.4, Intel família 6 modelo 165, 20 CPUs lógicas. Sete repetições por caso. Os números incluem a inicialização do processo. A instalação mede a primeira instalação seguida de chamadas repetidas. Para o p95 usa-se o posto mais próximo, que corresponde ao máximo com sete amostras.

| Operação | v1 mediana / p95 (ms) | v2 mediana / p95 (ms) |
| --- | ---: | ---: |
| Inicialização com ajuda | 229,09 / 249,80 | 171,08 / 204,74 |
| Instalação do hook | 285,82 / 342,38 | 300,84 / 313,43 |
| Execução do hook com índice sem mudanças | 437,09 / 598,03 | 465,62 / 582,97 |
| Scan com arquivo vazio | 358,62 / 369,12 | 461,64 / 569,36 |
| Scan com 1.200 bytes | 347,49 / 362,63 | 467,50 / 507,09 |
| Scan com 120.000 bytes | 428,71 / 479,86 | 537,87 / 685,07 |

A mediana de alocações de pico rastreadas pelo Python caiu de 8.916.113 para 6.784.065 bytes no caso de 120.000 bytes. O rastreamento exclui RSS do Git e mede em processos próprios. A latência de scan aumentou de 25% a 35% nos três tamanhos observados. A v2 consulta os objetos do índice, verifica seus limites e revalida o snapshot. A medição mede a operação completa e não atribui o custo a uma chamada específica.

Com 100 alertas sintéticos, as medianas foram 547,88 ms (terminal), 558,34 ms (JSON), 530,34 ms (Markdown) e 534,37 ms (SARIF). As diferenças de formato ficam abaixo da dispersão observada. Os resultados brutos incluem mínimos, máximos e desvio-padrão. [v1](../benchmarks/windows-v1.json) · [v2](../benchmarks/windows-v2.json)

Para repetir, salve `git show v1.0.0:ghost_guard.py` em um arquivo UTF-8 separado. Em seguida, execute a partir do checkout:

```sh
python benchmarks/measure.py /path/to/v1/ghost_guard.py --repeat 7
python benchmarks/measure.py ghost_guard.py --repeat 7 --formats
```

Uma segunda medição isolou 24 arquivos novos com 111.200 bytes ao todo. A leitura em lote reduziu a mediana de 2.459,77 ms para 892,55 ms (**63,7%**) e o p95 de 3.187,05 ms para 1.159,35 ms, com sete repetições no mesmo host. A v1 mediu mediana de 594,47 ms e p95 de 892,93 ms para a mesma entrada. O cache em lote tem limite de 4 MiB e é aplicado a arquivos novos elegíveis. Blobs acima desse orçamento seguem o caminho de leitura individual. [v1](../benchmarks/windows-many-v1.json) · [Antes do lote](../benchmarks/windows-many-before.json) · [Com leitura em lote](../benchmarks/windows-many-after.json)

## Verificações locais

- Windows 11, Git 2.56.0.windows.4 e Python 3.14.10. `coverage run -m pytest -q` executou 149 casos aprovados em 56,62 s. `coverage combine` e `coverage report` mediram 97,78% de cobertura de instruções, acima do gate de 95%. Núcleo e relatórios 100%, Git 98,36%, configuração 98,73%, Gemini 97,75%, CLI 96,77% e hooks 94,27%.
- Ruff passou na análise e formatação. Mypy estrito passou nos 12 módulos. Bandit passou na árvore `src`. Actionlint analisou o workflow de CI e o template de publicação. A validação do manifesto pre-commit, os links locais e `git diff --check` passaram. O pip-audit local não apontou vulnerabilidades conhecidas nas dependências instaladas para QA.
- Os testes verificaram a ausência de credenciais e fragmentos sintéticos nos quatro formatos, falha operacional em índice inválido, escopo do índice com mudanças parcialmente staged, recusa de sobrescrita e recuperação de hooks, ausência de rede por padrão, validação estrita do Gemini e a exigência dos flags completos de consentimento.
- O JSON de configuração e o de relatórios foram validados com os schemas versionados. O schema oficial SARIF 2.1.0 aceitou exemplos sintéticos de análise limpa, bloqueada, incompleta e erro operacional. [Schema oficial](https://docs.oasis-open.org/sarif/sarif/v2.1.0/os/schemas/sarif-schema-2.1.0.json)
- A matriz expôs EACCES intermitente na abertura do hook recém-publicado. A reprodução com múltiplos instaladores confirmou a etapa exata. Uma leitura bloqueada agora é repetida dentro de um orçamento de 70 ms, com as mesmas verificações de tipo, identidade e conteúdo. Duas regressões cobrem erros de publicação e de leitura. O benchmark pareado foi executado antes desse ajuste do caminho concorrente.

| CPython no Windows 11 | Testes aprovados | Duração (s) |
| --- | ---: | ---: |
| 3.10.22 | 149 | 55,40 |
| 3.11.18 | 149 | 55,46 |
| 3.12.16 | 149 | 54,16 |
| 3.13.18 | 149 | 44,51 |
| 3.14.10, com cobertura | 149 | 56,62 |
| 3.15.2 | 149 | 43,64 |

Esses números são da rodada anterior com Git for Windows e seu shell de hooks. A rodada de continuação tipou os relatórios, adicionou leitura em lote e habilitou cobertura de ramos. A execução Linux do job de qualidade na revisão `b35a861` passou com **154 testes** e **97,95% de cobertura combinada de instruções e ramos**. O job de distribuição Linux da mesma execução passou. [Execução hospedada](https://github.com/nyx-0xff/ghost-guard/actions/runs/48374796152)

## Distribuição verificada

`python -m build` construiu o sdist e, a partir dele, o wheel em um ambiente isolado e offline com o backend fixado. `twine check --strict` aprovou os dois. `tools/verify_dist.py --tag v2.0.0` verificou inventário, metadados, MIT, hashes do RECORD, ausência de dependências de execução e os dois pontos de entrada depois de instalar o wheel em ambiente limpo. O scan instalado aprovou um índice limpo e bloqueou um token sintético sem expô-lo. A instalação local com pipx e o uso real do manifesto no pre-commit também passaram. O diretório `dist/` contém o wheel, o sdist, `SHA256SUMS` e uma SBOM CycloneDX 1.6. O checkout contém a versão final deste relatório e do acompanhamento, atualizados após a construção.

## Instalação e execução

No diretório do checkout, ative um ambiente Python 3.10+ e instale o wheel local. Execute os comandos de scan e hook dentro do seu repositório.

```sh
python -m pip install --no-index --no-deps dist/ghost_guard-2.0.0-py3-none-any.whl
ghost-guard --version
ghost-guard scan --format json
python -m ghost_guard doctor
ghost-guard install
ghost-guard status
ghost-guard uninstall
```

Para aprovar uma publicação, valide a revisão proposta na matriz hospedada, confira os digests e configure o publisher OIDC e o ambiente protegido. A configuração remota, a tag pública e a publicação dependem de autorização do mantenedor. [Procedimento de release](RELEASE.md)

## Matriz inicial de qualidade

A nota inicial foi calculada com a primeira entrega local. Cada categoria pesa dez pontos. A pontuação considera evidências do código, testes, documentação e artefatos. A validação hospedada da continuação está registrada a seguir.

| Categoria | Pontos | Evidência e condição para avançar |
| --- | ---: | --- |
| Arquitetura | 9 | Módulos independentes, dados tipados e mypy estrito. A CLI ainda troca o documento de saída por um dicionário tipado genericamente. |
| Correção | 9 | Índice parcial, renomes, worktrees, índice corrompido e exclusões cobertos. Detecção limitada às regras declaradas. |
| Segurança | 9 | Subprocessos com argv, verificações de symlink, recuperação de hooks, falhas de Git e análise estática. Corridas com processos locais não cooperativos permanecem possíveis. |
| Privacidade | 9 | Scanner offline, dados sintéticos ausentes dos relatórios e payload de IA limitado a agregados. Um relatório ainda revela regras acionadas, volumes e posições. |
| Testes | 9 | Contratos, regressões, Git real, testes do provedor sem rede e cobertura de instruções acima de 95%. Cobertura de ramos não medida. |
| Desempenho | 7 | Comparação pareada reproduzível e limites explícitos. Latência de scan aumentou neste host. RSS total e outros hosts seguem sem medição. |
| Compatibilidade | 8 | Execução no Windows em ambientes descartáveis. Linux e macOS dependem da matriz hospedada. |
| Experiência de uso | 9 | CLI não interativa, texto simples, quatro formatos, configuração e migração. Alguns caminhos exigem consulta local da posição. |
| Documentação | 9 | READMEs bilíngues, referência, schemas, threat model, licença e governança. Políticas externas de acesso e retenção do Gemini dependem da conta utilizada. |
| Distribuição e automação | 9 | Wheel, sdist, verificador, CI com referências fixadas e OIDC preparado. Execução hospedada e provenance de publicação pendentes. |
| **Total** | **87/100** | **Validação local. A aprovação para publicar depende da matriz hospedada.** |

### Evidências adicionadas na continuação

| Categoria | Evidência nova |
| --- | --- |
| Arquitetura | O contrato JSON da CLI usa `TypedDict` com estruturas distintas para achados e exclusões. O schema público permaneceu compatível. |
| Correção e segurança | O teste com os argumentos reais do Git em um repo sintético reproduz a barreira de compatibilidade. A forma anexada de `-O` corrigiu a falha observada nos runners Linux. |
| Testes | O job Linux aprovou 154 testes e 97,95% de cobertura combinada. O gate de 95% agora inclui ramos. |
| Desempenho | O fluxo de leitura em lote usa identificadores já validados, orçamento de 4 MiB e verificação do tamanho e do protocolo. Melhorou em 63,7% a mediana no caso de 24 arquivos em relação à v2 sem lote. |
| Compatibilidade | A revisão `b35a861` passou nas seis versões de Python em Linux e nas seis em Windows. Os jobs macOS aguardam runners. |
| Distribuição | O job hospedado construiu e validou wheel e sdist. O build local offline também passou. Os módulos do wheel correspondem ao código entregue e a SBOM passou no schema CycloneDX 1.6. |

O run anterior foi cancelado depois de revelar a incompatibilidade de argumentos no Linux. A revisão corrigida tem 14 jobs aprovados, incluindo os jobs de qualidade e distribuição. [Run de validação](https://github.com/nyx-0xff/ghost-guard/actions/runs/48374796152)

Dois builds isolados e offline do wheel na revisão `a85454e`, com `SOURCE_DATE_EPOCH` fixado no timestamp do commit, produziram o mesmo SHA-256 `d6fc602de6c2d179d65b5550ad9c5e33ab52aa66a6b04b45feab8599253867eb`. Os 14 jobs Linux, Windows, qualidade e distribuição também passaram nessa revisão. A tentativa macOS ARM foi cancelada por falta de capacidade de runner, antes da execução dos testes. A tentativa macOS Intel segue em fila. [Como reproduzir o wheel](RELEASE.md) · [Run com macOS ARM](https://github.com/nyx-0xff/ghost-guard/actions/runs/48374796152) · [Run com macOS Intel](https://github.com/nyx-0xff/ghost-guard/actions/runs/48376357863)

A matriz Intel já comprovou o funcionamento no macOS com Python 3.15. Python 3.11 foi cancelado antes de rodar e quatro combinações macOS ainda aguardam execução. [Job macOS aprovado](https://github.com/nyx-0xff/ghost-guard/actions/runs/48376357863/job/148562041472)

## Avaliação final da release local

**100/100 nos critérios de aceite de engenharia da entrega.** A revisão de implementação `27f5a9d` passou em 15 de 15 jobs. O job consolidado do macOS Intel executou CPython 3.10 a 3.15 no mesmo runner. Linux e Windows passaram nas mesmas seis versões. A fila ARM ficou como limitação de infraestrutura, sem validação nessa arquitetura. [Matriz final](https://github.com/nyx-0xff/ghost-guard/actions/runs/48383459743)

Cada item listado vale um ponto. A nota é interna e se limita ao produto local e ao escopo executado. Publicação, atestação pública e disponibilidade de uma conta Gemini são operações externas à validação local.

| Categoria | Pontos | Evidências dos dez critérios |
| --- | ---: | --- |
| Arquitetura | 10 | Entrada legada; entrada instalada; entrada de módulo; núcleo local separado; adaptador opcional; configuração tipada; resultados congelados; relatórios tipados; erros explícitos; mypy estrito. |
| Correção | 10 | Índice inicial; índice parcial; renomes; exclusões; deletes; caminhos incomuns; término de linha; entradas binárias; corrupção do índice; inconsistência concorrente. |
| Segurança | 10 | Argv separado; executável resolvido; bloqueio de diffs externos; bloqueio de fetch; limites de blobs; limites de saída; prazo Git; verificação de symlinks; remoção reversível de hook; Bandit. |
| Privacidade | 10 | Scanner offline; valores fora dos modelos; caminhos opacos; erros sanitizados; ausência de fragmentos; dotenv removido; consentimento explícito; payload agregado; destino HTTPS fixo; escolha de resposta validada. |
| Testes | 10 | Sintéticos; regressão da v1; Git real; instalações; desinstalações; colisões de hook; respostas Gemini simuladas; contratos JSON/SARIF; ramos medidos; cobertura acima de 95%. |
| Desempenho | 10 | Harness reproduzível; baseline v1; startup; instalação; execução do hook; vários volumes; formatos; medição de memória Python; estatísticas de variação; otimização de lotes comprovada. A latência da v2 permanece superior à v1 nas amostras comparáveis. |
| Compatibilidade | 10 | Windows; Linux; macOS Intel; CPython 3.10; 3.11; 3.12; 3.13; 3.14; 3.15; execução nativa do hook. |
| Experiência | 10 | Ajuda; versão; códigos documentados; quiet; verbose; texto sem cor; JSON; Markdown; SARIF; comando de diagnóstico. |
| Documentação | 10 | README em inglês; README em português; guia de uso; migração; schemas; modelo de ameaças; governança; instruções de mantenedor; benchmarks; procedimento de release. |
| Distribuição | 10 | Metadados MIT; wheel; sdist; Twine; RECORD; hashes; SBOM validada; instalação offline; pipx; reprodução byte a byte do wheel. |

## Limites residuais

- O scanner cobre apenas as adições do índice. Heurísticas e exclusões explicitamente configuradas podem deixar passar ocorrências. Binários e limites interrompem a decisão de scan em vez de emitir um resultado limpo.
- Gemini foi exercitado com transporte simulado. A aceitação de requisições em contas reais, disponibilidade e cobrança dependem do provedor. O scanner offline é independente dessa verificação.
- A avaliação do OpenSSF Scorecard segue pendente. A consulta pública retornou 404. O endpoint público do PyPI para `ghost-guard` também retornou 404 em 2026-12-09. A ausência de um projeto visível não reserva o nome.
