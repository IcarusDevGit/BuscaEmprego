"""Teste de integração ponta a ponta (E2E) simulando coleta, filtragem, banco e relatório."""

import os
import pytest
from src.collectors.base import BaseCollector
from src.database import DatabaseManager
from src.filter_engine import FilterEngine
from src.models import VagaRaw
from src.report_generator import ReportGenerator


class MockE2ECollector(BaseCollector):
    def __init__(self):
        super().__init__(nome_fonte="mock_portal")

    def coletar(self, termos, limite_por_termo=15):
        return [
            # Vaga 1: TI / Banco de Dados (Prioridade 1, Aprovada)
            VagaRaw(
                fonte=self.nome_fonte,
                id_externo="e2e_1",
                titulo="Estagiário em Administração de Banco de Dados (PostgreSQL)",
                empresa="DB Corp",
                localizacao="Remoto",
                modalidade="REMOTO",
                salario_bruto_texto="R$ 1.800,00",
                link="https://site.com/vagas/1?utm_source=teste",
                descricao="Atuação com modelagem relacional, queries SQL e backups.",
                atributos_extras={"skills": ["SQL", "Postgres"]}
            ),
            # Vaga 2: Geral > 1 Salário Mínimo no RJ (Prioridade 2, Aprovada)
            VagaRaw(
                fonte=self.nome_fonte,
                id_externo="e2e_2",
                titulo="Assistente de Atendimento ao Cliente",
                empresa="SAC Brasil",
                localizacao="Rio de Janeiro, RJ",
                modalidade="HIBRIDO",
                salario_bruto_texto="R$ 2.100,00",
                link="https://site.com/vagas/2",
                descricao="Atendimento via chat e suporte inicial."
            ),
            # Vaga 3: Eliminada por Título (Sênior)
            VagaRaw(
                fonte=self.nome_fonte,
                id_externo="e2e_3",
                titulo="Arquiteto de Banco de Dados Sênior",
                empresa="Enterprise Inc",
                link="https://site.com/vagas/3",
                descricao="Liderança técnica e 10 anos de experiência."
            ),
            # Vaga 4: Eliminada por Salário Abaixo do Piso
            VagaRaw(
                fonte=self.nome_fonte,
                id_externo="e2e_4",
                titulo="Recepcionista",
                empresa="Clínica Saúde",
                salario_bruto_texto="R$ 1.100,00",
                link="https://site.com/vagas/4",
                descricao="Recepção presencial."
            )
        ]


def test_pipeline_end_to_end(tmp_path):
    db_file = tmp_path / "e2e_vagas.db"
    reports_dir = tmp_path / "relatorios"

    engine = FilterEngine(config_path="config/filtros.yaml")
    db = DatabaseManager(db_path=str(db_file))
    report_gen = ReportGenerator(output_dir=str(reports_dir))
    collector = MockE2ECollector()

    # 1. Coleta
    brutas = collector.coletar(["banco de dados"])
    assert len(brutas) == 4

    # 2. Filtragem e Avaliação
    processadas = [engine.avaliar(r) for r in brutas]
    novas = [v for v in processadas if v.status == "NOVA"]
    descartadas = [v for v in processadas if v.status == "DESCARTADA"]

    assert len(novas) == 2
    assert len(descartadas) == 2

    # 3. Persistência no SQLite
    for v in processadas:
        db.salvar_vaga(v)

    banco_novas = db.listar_vagas(status="NOVA")
    assert len(banco_novas) == 2

    banco_descartadas = db.listar_vagas(status="DESCARTADA")
    assert len(banco_descartadas) == 2

    # 4. Geração de Relatório
    caminho_relatorio = report_gen.gerar_relatorio(banco_novas)
    assert os.path.exists(caminho_relatorio)

    with open(caminho_relatorio, "r", encoding="utf-8") as f:
        relatorio = f.read()

    assert "Estagiário em Administração de Banco de Dados" in relatorio
    assert "Assistente de Atendimento ao Cliente" in relatorio
    assert "Arquiteto de Banco de Dados Sênior" not in relatorio
    assert "Recepcionista" not in relatorio
    assert "Total de Vagas Novas:** 2" in relatorio

