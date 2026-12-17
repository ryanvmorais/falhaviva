# Specs

O FalhaViva é desenvolvido por specs: toda funcionalidade que não é trivial é descrita aqui antes de ser construída, em três documentos (requisitos, design e tarefas). As specs são Markdown comum, legíveis sem nenhuma ferramenta específica.

## Índice

| Spec                                              | O que entrega                                                                       | Status       |
| ------------------------------------------------- | ----------------------------------------------------------------------------------- | ------------ |
| [000](000-fundacao/requirements.md)               | Fundação: portão de qualidade, CI, cadeia de suprimentos e documentos (reversa)     | concluído    |
| [001](001-coleta-e-classificacao/requirements.md) | Coleta do KEV e do GHSA, classificação do que atinge quem programa e modelo em JSON | concluído    |
| [002](002-explicacoes/requirements.md)            | Glossário de tipos de falha, resumo em português e ação de cada item                | concluído    |
| [003](003-paginas/requirements.md)                | Páginas do painel, escolha de tecnologias, dois idiomas e medição com consentimento | concluído    |
| [004](004-publicacao-agendada/requirements.md)    | Publicação duas vezes por dia, cabeçalhos, conferência no ar e aviso de dado velho  | concluído    |
| [005](005-site-em-ingles/requirements.md)         | Site em inglês: os verbetes, as marcas de idioma, a conferência e a medição         | concluído    |
| [006](006-disparo-de-reserva/requirements.md)     | Disparo de reserva: pede a publicação, de fora do GitHub, quando a coleta envelhece | concluído    |

## Convenções

- **Pasta:** `specs/NNN-nome-curto/`, com `NNN` sequencial de três dígitos e o nome em kebab-case, estável depois de criado.
- **Arquivos:** `requirements.md` (o quê e por quê), `design.md` (como) e `tasks.md` (a quebra executável).
- **Frontmatter** igual nos três arquivos:

  ```yaml
  ---
  feature: <título de uma linha>
  status: rascunho | aprovado | em andamento | concluído
  date: AAAA-MM-DD
  related:
    - NNN-outra/requirements.md
  origin: concepção | engenharia reversa
  ---
  ```

  As chaves ficam em inglês e a data em ISO 8601: são estrutura, lida por qualquer ferramenta.

- **Critério de aceite:** cada requisito funcional é um `### RF-NN` com cenários Given/When/Then; os não funcionais são `### RNF-NN` com um critério verificável. As decisões de design são `### ADR-N` (Decisão, Alternativas, Porquê, Trade-off).
- **Rastreabilidade:** toda tarefa cita o requisito ou o ADR que atende (`— RF-03`), e toda etapa termina no portão de qualidade, com o resultado anotado.
- **Idioma:** português, como o resto do projeto.

## Fluxo

```text
requisitos ──► design ──► tarefas ──► implementação
     ok            ok          ok          portão verde
```

Nenhuma fase começa sem a aprovação da anterior. O que mudar durante a implementação vai para a seção `## Desvios` do `design.md`; o texto aprovado não é reescrito. Uma spec concluída muda por correção factual, por adendo no fim dos próprios arquivos ou por uma spec nova que aponte a antiga em `related:`.

## Notas de manutenção

- O nome do job `Qualidade` do CI é check obrigatório da `main`: renomeá-lo trava todo pull request até a proteção da branch acompanhar.
- O cooldown de 7 dias vale em quatro lugares que precisam andar juntos: o `[tool.uv] exclude-newer`, o `--exclude-newer` dos `uvx` nos workflows, o `cooldown` do Dependabot e o `version: latest-known` do setup-uv.
