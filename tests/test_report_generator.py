"""Testes para o gerador de relatórios Markdown."""

import os
from datetime import datetime
import pytest
from src.models import Vaga
from src.report_generator import ReportGenerator


def test_gerar_relatorio_cria_arquivo(tmp_path):
    report_gen = ReportGenerator(output_dir=str(tmp_path))

    vagas = [
        Vaga(
            hash_uid="v1",
            titulo="Administrador de Banco de Dados Júnior",
            empresa="DataTech",
            localizacao="São Paulo, SP",
            modalidade="HIBRIDO",
            salario_texto="R$ 3.000,00",
            categoria="TI_BANCO_DADOS",
            prioridade=1,
            link="https://datatech.com/v1",
            fonte="gupy"
        ),
        Vaga(
            hash_uid="v2",
            titulo="Assistente Comercial",
            empresa="Vendas S.A.",
            localizacao="Remoto",
            modalidade="REMOTO",
            salario_texto="R$ 2.000,00",
            categoria="GERAL",
            prioridade=2,
            link="https://vendassa.com/v2",
            fonte="adzuna"
        ),
        Vaga(
            hash_uid="v3",
            titulo="Desenvolvedor Sênior",
            empresa="Ignore Me",
            link="https://site.com/v3",
            fonte="gupy",
            status="DESCARTADA",
            prioridade=99
        )
    ]

    data_teste = datetime(2026, 11, 13, 10, 0, 0)
    caminho = report_gen.gerar_relatorio(vagas, data_ref=data_teste)

    assert os.path.exists(caminho)
    assert "vagas_2026-11-13.md" in caminho

    with open(caminho, "r", encoding="utf-8") as f:
        conteudo = f.read()

    # Vagas descartadas não devem entrar no relatório
    assert "Desenvolvedor Sênior" not in conteudo

    # Vagas novas devem estar presentes e categorizadas
    assert "Administrador de Banco de Dados Júnior" in conteudo
    assert "Assistente Comercial" in conteudo
    assert "Total de Vagas Novas:** 2" in conteudo
    assert "Prioridade 1: Banco de Dados & TI" in conteudo
    assert "Prioridade 2: Oportunidades Gerais" in conteudo

