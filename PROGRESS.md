# Progresso

- Auditoria concluída em v1.0.0, commit `1679c21`. Três regressões passaram na origem. Baseline sintética registrada.
- Scanner, configuração, relatórios, hooks, CLI, Gemini opcional e automação implementados. A revisão independente encontrou abreviações indevidas de consentimento e perda de estado local em SARIF. Ambas corrigidas.
- Windows e Python 3.14.10 aprovaram 149 testes em 56,62 s com 97,78% de cobertura após o ajuste do hook. Ruff, mypy estrito e Bandit passaram. Schemas JSON e SARIF verificados.
- A matriz detectou uma falha intermitente de instalação concorrente no Windows. A reprodução com rastreamento confirmou EACCES na abertura do launcher durante a publicação. O código tenta novamente por até 70 ms e revalida o tipo, a identidade e o conteúdo a cada leitura. Também revalida a propriedade em caso de colisão na publicação. Duas regressões foram adicionadas.
- Benchmarks pareados concluídos e registrados em `benchmarks/windows-v*.json`. Relatório de arquitetura, auditoria e medições criado.
- Wheel, sdist, Twine, RECORD, instalação offline limpa, pipx e pre-commit aprovados. Artefatos, hashes e SBOM em `dist/`.
- Matriz Windows concluída: 149 aprovados em cada versão de Python 3.10 a 3.15. Resultados, benchmarks, comandos e avaliação de 87/100 registrados em `docs/ENGINEERING_REPORT.md`.
- Pendências externas: CI hospedada, Linux/macOS, Gemini com conta real e, após autorização do mantenedor, aprovação e publicação da release.
- Rodada de melhoria: leitura em lote de blobs novos reduziu a mediana do scan sintético de 24 arquivos em 63,7%. Contrato de saída tipado e medição de cobertura de ramos habilitada. Nova suíte em execução.
- Validação local desta revisão: 152 testes passaram na primeira execução com ramos e um falhou durante a execução do Git. A repetição isolada dele passou. Cobertura combinada de instruções e ramos: 97,78%. Ruff, mypy e Bandit aprovados.
- Branch `overdrive/validation` enviada com autoria e identidade de commit de nyx-0xff. No run 48374036640, seis jobs Windows passaram. Ubuntu falhou no caminho de leitura do Git. Validação local de wheel, sdist, pipx e pre-commit da revisão `8b670c8` passou.
- Revisão `b35a861` acrescenta teste de contrato dos argumentos do Git e usa a sintaxe anexada de `-O`. Run 48374796152: 14 jobs concluídos com sucesso (Linux, Windows, qualidade e distribuição), seis jobs macOS em fila. Job de qualidade: 154 testes e 97,95% de cobertura combinada. Wheel, sdist, instalação offline limpa, pipx e pre-commit desta revisão aprovados.
- Como os runners macOS ARM ainda não receberam jobs, `a85454e` tenta o runner padrão `macos-15-intel` no run 48376357863. A revisão altera só CI, benchmark registrado e documentação. Acompanhar os dois runs antes de encerrar a validação de compatibilidade.
- A revisão Intel também aprovou os 14 jobs de Linux, Windows, qualidade e distribuição. Dois builds offline com timestamp fixo produziram wheel byte a byte idêntico. O usuário escolheu aguardar as duas filas macOS.
- Depois da validação, atualizar o checkout indicado pelo usuário e entregar os comandos de sincronização e publicação. A inspeção somente leitura confirmou uma alteração local em `.gitignore` e um executável anterior em `dist/`. A mesclagem precisa preservar a regra local `*.spec` e o executável anterior. O checkout de destino permanece intacto enquanto o usuário aguarda a CI.
- O procedimento de sincronização foi ensaiado em um clone descartável, com fast-forward de `main`, cópia dos quatro artefatos e preservação de `*.spec` e do executável sintético preexistente. O procedimento deixa uma entrada de stash como cópia da alteração original.
- O GitHub cancelou os seis jobs macOS ARM do run 48374796152 sem atribuir runners. A anotação indica falta de capacidade. Os seis jobs Intel do run 48376357863 continuam em fila.
- Atualização do run Intel: macOS com Python 3.15 passou, Python 3.11 foi cancelado antes dos testes e quatro combinações seguem na fila. A compatibilidade foi observada nos três sistemas. A matriz completa segue pendente.
- O usuário confirmou que a cópia deve aguardar a matriz inteira. A revisão `27f5a9d` concentra as seis versões em um único runner macOS Intel. Run atual: 48383459743.
- Matriz final aprovada na revisão `27f5a9d`: 15 de 15 jobs, CPython 3.10 a 3.15 nos três sistemas. Avaliação de aceite registrada no relatório.
- Checkout de destino sincronizado por fast-forward. Wheel e sdist copiados e conferidos por SHA-256. A regra `*.spec` e o executável anterior foram preservados. Main remota, tag e publicação ficam para o mantenedor.
- Versão 2.0.1 publicada no GitHub e no PyPI como `nyx-ghost-guard`. Tag `e322927` passou na CI 48394425940. Trusted Publishing 48395850171 foi aprovado pela conta autorizada `nyx-0xff`. Os hashes do GitHub e do PyPI e as duas attestations conferem.
- Instalação pública 2.0.1 confirmada em ambiente limpo. Checkout de destino sincronizado, com os quatro artefatos em `dist/v2.0.1` e os arquivos preexistentes preservados.

## Ascension 2.1.0

- Executável Windows x64 produzido e exercitado contra Git em caminho com espaços. O primeiro smoke passou em instalação, bloqueio, commit e desinstalação; a versão final aguarda a reconstrução após as mudanças de parser.
- Captura do índice em paralelo e validações de patch malformado implementadas. Baseline Windows 2.0.1 de 120 KB medido em 510,26 ms. Três mutações dirigidas aos limites e à privacidade foram detectadas.
- Extensão compilada em TypeScript estrito com dois testes iniciais aprovados. Site estático bilíngue e workflows de binários, editor, Pages e Scorecard preparados localmente. Sem publicação externa nesta rodada.
- Validação 2.1.0: 164 testes em cada CPython Windows de 3.10 a 3.15; cobertura combinada de 97,73% no Python 3.14; 3/3 mutações dirigidas detectadas. Executável Windows x64 e migração de hooks em fixtures, VSIX em perfil isolado, pipx, uv tool, WinGet e esquema Scoop verificados. Auditorias pip/npm sem alertas conhecidos na configuração final avaliada.
- Benchmark final de 120 KB: 510,26 ms na 2.0.1 e 473,00 ms na 2.1.0, mediana. Comparação de quatro scanners offline em 16 fixtures, sem validação de tokens. Site passou em oito verificações axe. Pontuação de aceite local: 80/100.
- Checkout local sincronizado por fast-forward. `dist/ghost-guard.exe` agora retorna 2.1.0. O executável v1 foi preservado como backup e a alteração local no `.gitignore` foi reaplicada. Pacotes, VSIX e benchmarks foram copiados para `dist/v2.1.0`.
- Pendências externas: runners nativos adicionais, attestations e Scorecard hospedados, Pages, registries, Homebrew em host macOS e Marketplace. A versão pública continua 2.0.1. Nenhum push ou publicação foi feito para a 2.1.0.
