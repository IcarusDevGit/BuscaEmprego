# Tasks: copia-lote-vagas

## 1. Formatador de Pacote de Vagas

- [x] 1.1 Implementar a função `format_batch_jobs(vagas: List[Vaga]) -> str` em `src/utils.py`, estruturando os dados de cada oportunidade (cargo, empresa, localização, remuneração e link).
- [x] 1.2 Criar testes unitários em `tests/test_batch_export.py` cobrindo cenários com uma ou mais vagas, lista vazia e tratamento de campos de remuneração não informados.

## 2. Controles de Seleção e Cópia no Streamlit

- [x] 2.1 Implementar caixas de seleção (checkbox) em cada card de vaga em `app.py`, gerenciando o conjunto de selecionadas via `st.session_state["vagas_selecionadas"]`.
- [x] 2.2 Implementar na barra superior da listagem os botões "Selecionar Todas as Visíveis" (atuando sobre as vagas do filtro ativo atual) e "Desmarcar Todas", com atualização dinâmica do contador.
- [x] 2.3 Implementar o botão "Copiar Vagas Selecionadas" acionando a cópia para a área de transferência com notificação `st.toast`, e validar a execução da suíte de testes com `pytest`.
