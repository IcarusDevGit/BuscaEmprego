"""Testes unitários para FreelanceSearchService e roteamento CLI `--freelance`."""

from datetime import datetime, timedelta, timezone
import sys
from unittest.mock import MagicMock, patch

import main as cli_main
from src.database import DatabaseManager
from src.models import VagaRaw
from src.services.freelance_service import FreelanceSearchService


def _iso_days_ago(days: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()


def test_freelance_service_janela_14_dias_e_orcamento_sem_piso_clt(tmp_path):
    db = DatabaseManager(str(tmp_path / "vagas.db"))

    freelas_mock = MagicMock()
    freelas_mock.coletar.return_value = [
        VagaRaw(
            fonte="99freelas",
            id_externo="p-recente",
            titulo="Script Python pequeno",
            empresa="Cliente 99Freelas",
            localizacao="Brasil (Remoto)",
            modalidade="REMOTO",
            salario_bruto_texto="R$ 300",
            salario_min=300.0,
            salario_max=300.0,
            link="https://www.99freelas.com.br/project/p-recente",
            descricao="Automação rápida abaixo de R$ 1500",
            data_publicacao=_iso_days_ago(5),
            tipo_oportunidade="FREELANCE",
        ),
        VagaRaw(
            fonte="99freelas",
            id_externo="p-expirado",
            titulo="Projeto antigo",
            empresa="Cliente 99Freelas",
            link="https://www.99freelas.com.br/project/p-expirado",
            data_publicacao=_iso_days_ago(20),
            tipo_oportunidade="FREELANCE",
        ),
    ]

    freelancer_mock = MagicMock()
    freelancer_mock.coletar.return_value = [
        VagaRaw(
            fonte="freelancer",
            id_externo="f-usd",
            titulo="API Integration",
            empresa="Client #12",
            salario_bruto_texto="USD 250 - 750 (Fixo)",
            salario_min=250.0,
            salario_max=750.0,
            link="https://www.freelancer.com/projects/f-usd",
            data_publicacao=_iso_days_ago(2),
            tipo_oportunidade="FREELANCE",
        )
    ]

    service = FreelanceSearchService(
        db=db,
        freelas99_collector=freelas_mock,
        freelancer_collector=freelancer_mock,
    )
    res = service.buscar_sob_demanda(
        termos=["python"],
        use_99freelas=True,
        use_freelancer=True,
        use_reddit=False,
        use_himalayas=False,
    )

    assert res["coletadas"] == 2
    assert res["novas_salvas"] == 2
    assert res["duplicadas"] == 0
    assert res["expiradas"] == 1
    assert res["fontes_consultadas"] == ["99freelas", "freelancer"]

    salvas = db.listar_vagas(tipo_oportunidade="FREELANCE")
    assert len(salvas) == 2
    textos_salarios = {v.fonte: v.salario_texto for v in salvas}
    assert textos_salarios["99freelas"] == "R$ 300"
    assert textos_salarios["freelancer"] == "USD 250 - 750 (Fixo)"

    # Reexecução detecta duplicatas
    res_dup = service.buscar_sob_demanda(
        termos=["python"],
        use_99freelas=True,
        use_freelancer=True,
        use_reddit=False,
        use_himalayas=False,
    )
    assert res_dup["novas_salvas"] == 0
    assert res_dup["duplicadas"] == 2


def test_freelance_service_isola_falha_por_fonte(tmp_path):
    db = DatabaseManager(str(tmp_path / "vagas.db"))

    broken_collector = MagicMock()
    broken_collector.coletar.side_effect = RuntimeError("Timeout 504")

    healthy_collector = MagicMock()
    healthy_collector.coletar.return_value = [
        VagaRaw(
            fonte="reddit",
            id_externo="t3_555",
            titulo="[Hiring] Python scraper",
            empresa="r/forhire",
            salario_bruto_texto="$35/hr",
            link="https://www.reddit.com/r/forhire/comments/555/",
            data_publicacao=_iso_days_ago(1),
            tipo_oportunidade="FREELANCE",
        )
    ]

    service = FreelanceSearchService(
        db=db,
        freelas99_collector=broken_collector,
        reddit_collector=healthy_collector,
    )
    res = service.buscar_sob_demanda(
        termos=["python"],
        use_99freelas=True,
        use_freelancer=False,
        use_reddit=True,
        use_himalayas=False,
    )

    assert "99freelas" in res["erros_por_fonte"]
    assert res["novas_salvas"] == 1
    assert res["vagas"][0].salario_texto == "$35/hr"


def test_cli_roteia_flag_freelance_sem_pipeline_tradicional(tmp_path):
    db_file = str(tmp_path / "cli_freela.db")
    with patch.object(cli_main, "executar_freelance") as mock_freela, patch.object(
        cli_main, "executar_pipeline"
    ) as mock_pipeline:
        with patch.object(
            sys,
            "argv",
            ["main.py", "--freelance", "--termos", "python, scraping", "--db", db_file, "--dry-run"],
        ):
            cli_main.main()

    mock_pipeline.assert_not_called()
    mock_freela.assert_called_once_with(
        db_path=db_file,
        termos_customizados=["python", "scraping"],
        limite_por_termo=50,
        dry_run=True,
    )
