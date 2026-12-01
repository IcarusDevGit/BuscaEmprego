---
name: analisar-vagas
description: Analisa vagas de emprego e projetos freelance salvos em `vagas.db` comparando seus requisitos com `config/perfil.yaml`, persiste os pareceres de compatibilidade (`ALTA`/`MEDIA`/`BAIXA`) em lotes incrementais e entrega um ranking comentado no chat.
---

Analisa oportunidades ativas (`EMPREGO` e `FREELANCE`) frente ao perfil do candidato sem estourar o contexto e sem alterar o `status` manual (`NOVA`, `FAVORITA`, `DESCARTADA`).

## Passo 1 — Conferir Estado e Perfil Ativo

Execute o comando de resumo para inspecionar pendências e validar se `config/perfil.yaml` já foi personalizado:

```powershell
.\.venv\Scripts\python -m src.services.ai_matching_service resumo
```

- Se quiser focar em apenas um tipo, adicione `--tipo EMPREGO` ou `--tipo FREELANCE`.
- Se `perfil_salvo` for `false`, informe ao usuário que ele deve preencher seu perfil na aba **`👤 Meu Perfil`** do Streamlit (ou salvar `config/perfil.yaml`) antes da análise definitiva. Só use `--usar-template` se o usuário confirmar explicitamente uma prévia com o modelo padrão.
- Se `sem_descricao > 0` e o usuário quiser tentar obter os requisitos faltantes antes da triagem, inclua `--enriquecer` no passo seguinte.

## Passo 2 — Extrair Lote Enxuto Pendente

Extraia um lote incremental (padrão de 15 oportunidades ainda não analisadas para o `perfil_hash` atual):

```powershell
.\.venv\Scripts\python -m src.services.ai_matching_service extrair-lote --limite 15
```

- Opcionais: `--tipo EMPREGO|FREELANCE`, `--enriquecer --enriquecer-limite 25`.
- Nunca leia dezenas de descrições brutas fora do controle de lote para não saturar o contexto.

## Passo 3 — Critérios de Avaliação (`EMPREGO` vs. `FREELANCE`)

Avalie cada item de `lote` exclusivamente contra `perfil` e com base nos requisitos reais presentes em `titulo` + `descricao`:

### Para `EMPREGO`
1. **Elegibilidade e Formação:** Verifique se a vaga exige superior completo vs. cursando (`escolaridade_atual`, `status_curso`, `semestre_atual`, `turno_livre`), se é vaga afirmativa/exclusiva PcD (`elegivel_pcd`) ou Banco de Talentos (`aceitar_banco_talentos`).
2. **Experiência e Portfólio:** Compare o tempo pedido na descrição com `meses_experiencia_ti` / `meses_experiencia_geral`, aplicando `criterios_ia.tolerancia_experiencia_extra_meses` e considerando `projetos_praticos` conforme `peso_projetos_pessoais`.
3. **Stacks e Área Geral:** Pontue `domino` > `intermediario` > `basico_estudando`; penalize fortemente requisitos obrigatórios listados em `competencias_tecnicas.evitar`. Para vagas administrativas/SAC, verifique `pacote_office_excel`, `atendimento_sac_receptivo`, `rotinas_administrativas` e `telemarketing_ativo_vendas`.
4. **Idiomas e Logística:** Compare inglês exigido com `ingles_leitura`, `ingles_escrita` e `ingles_conversacao`; confira `modalidades_aceitas`, `regioes_aceitas`, `turnos_disponiveis`, `aceita_escala_6x1`, `possui_cnh` e `pretensao_minima_clt_brl`.

### Para `FREELANCE`
1. **Viabilidade Técnica do Escopo:** Priorize aderência prática com `domino`, `intermediario`, `projetos_praticos` e `escopos_freela_interesse`. Formação acadêmica formal só pesa se o projeto exigir explicitamente.
2. **Idioma de Trabalho:** Para projetos em inglês (`freelancer`, `reddit`, `himalayas`), verifique se `ingles_leitura` e `ingles_escrita` suportam compreender o escopo e comunicar entregas.
3. **Orçamento e Disponibilidade:** Compare valor/faixa com `ticket_minimo_freela_brl` / `ticket_minimo_freela_usd` e `disponibilidade_semanal_freela_horas`.

### Escala Objetiva de Compatibilidade
- **`ALTA` (`75–100`):** Atende aos requisitos obrigatórios essenciais (sem bloqueios eliminatórios) e possui forte sinergia de stack/objetivo.
- **`MEDIA` (`45–74`):** Atende ao núcleo principal da oportunidade, mas possui gaps superáveis ou exigência de experiência dentro da tolerância configurada.
- **`BAIXA` (`0–44`):** Possui barreira eliminatória não atendida (ex.: vaga exclusiva PcD sem enquadramento, senioridade/anos de experiência bem acima da tolerância, graduação obrigatória incompatível, stack em `evitar`, CNH obrigatória ausente, escala `6x1`/telemarketing ativo recusado ou idioma incompatível).

## Passo 4 — Persistir Pareceres com Segurança

Monte uma lista JSON contendo, para cada vaga avaliada no lote:

```json
[
  {
    "hash_uid": "<hash_uid_da_vaga>",
    "compatibilidade": "ALTA | MEDIA | BAIXA",
    "score": 85,
    "resumo": "Justificativa objetiva em 1-2 frases.",
    "pontos_fortes": ["Ponto 1", "Ponto 2"],
    "gaps": ["Gap real 1"]
  }
]
```

Salve via CLI (usando `--relatorio` no último lote para atualizar `relatorios/match_YYYY-MM-DD.md`):

```powershell
.\.venv\Scripts\python -m src.services.ai_matching_service salvar-pareceres --input <caminho_json_temporario> --relatorio
```

- **Regra de integridade:** Nunca altere manualmente `status` (`NOVA`/`FAVORITA`/`DESCARTADA`) durante a gravação dos pareceres, a menos que o usuário peça explicitamente depois de revisar o ranking.
- Remova arquivos JSON temporários após confirmar `"salvos"`.

## Passo 5 — Apresentar Curadoria ao Usuário

Responda no chat com:
1. Quantidade analisada neste lote (`ALTA`, `MEDIA`, `BAIXA`) e quantas vagas ainda restam pendentes no banco.
2. Ranking das oportunidades `ALTA` (e principais `MEDIA`), citando score, **pontos fortes**, **gaps reais** e link da vaga.
3. Se `total_pendentes > retornadas_no_lote`, pergunte se o usuário quer avançar para o próximo lote.
