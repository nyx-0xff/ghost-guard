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
- Validar em uma branch separada no GitHub Actions com a identidade Git de nyx-0xff, conforme autorizado. A nota de 87/100 é a última consolidada.
