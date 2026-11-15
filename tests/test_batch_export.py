"""Testes unitários para formatação, ordenação e filtros de exportação em lote de vagas."""

from app import _ordenar_vagas_selecionadas, filtrar_vagas
from src.models import Vaga
from src.utils import format_batch_jobs


def _make_vaga(
    hash_uid: str = "h1",
    titulo: str = "Desenvolvedor Python",
    empresa: str = "Tech Co",
    localizacao: str = "Rio de Janeiro - RJ",
    modalidade: str = "REMOTO",
    salario_texto: str | None = "R$ 8.000,00",
    link: str = "https://empresa.com/vaga/1?utm_source=linkedin&ref=abc",
    status: str = "NOVA",
) -> Vaga:
    return Vaga(
        hash_uid=hash_uid,
        titulo=titulo,
        empresa=empresa,
        localizacao=localizacao,
        modalidade=modalidade,
        salario_min=None,
        salario_max=None,
        salario_texto=salario_texto,
        categoria="TI / Dados",
        prioridade=1,
        link=link,
        fonte="gupy",
        status=status,
    )


def test_format_batch_jobs_empty():
    assert format_batch_jobs([]) == ""


def test_format_batch_jobs_single_without_salary():
    vaga = _make_vaga(salario_texto=None)
    resultado = format_batch_jobs([vaga])

    assert "1 vaga" in resultado
    assert "1. Desenvolvedor Python — Tech Co" in resultado
    assert "📍 Rio de Janeiro - RJ (REMOTO) | 💰 A combinar" in resultado
    assert "🔗 https://empresa.com/vaga/1" in resultado
    assert "utm_source" not in resultado


def test_format_batch_jobs_multiple_jobs():
    vaga1 = _make_vaga(
        hash_uid="h1",
        titulo="Analista de Dados",
        empresa="Data Corp",
        salario_texto="R$ 6.500",
        link="https://datacorp.com/jobs/10?utm_campaign=summer",
    )
    vaga2 = _make_vaga(
        hash_uid="h2",
        titulo="Auxiliar Administrativo",
        empresa="Logística RJ",
        localizacao="Niterói - RJ",
        modalidade="PRESENCIAL",
        salario_texto=None,
        link="https://logistica.com/vagas/22",
    )

    resultado = format_batch_jobs([vaga1, vaga2])

    assert "2 vagas" in resultado
    assert "1. Analista de Dados — Data Corp" in resultado
    assert "💰 R$ 6.500" in resultado
    assert "2. Auxiliar Administrativo — Logística RJ" in resultado
    assert "📍 Niterói - RJ (PRESENCIAL) | 💰 A combinar" in resultado
    assert "utm_campaign" not in resultado


def test_filtrar_vagas_por_status_e_texto():
    v_nova = _make_vaga(hash_uid="n1", titulo="Engenheiro de Dados", status="NOVA")
    v_fav = _make_vaga(hash_uid="f1", titulo="Analista SQL", status="FAVORITA")
    v_desc = _make_vaga(hash_uid="d1", titulo="Analista Jr", status="DESCARTADA")
    todas = [v_nova, v_fav, v_desc]

    ativas = filtrar_vagas(todas, taxonomy={}, status_visao="ATIVAS")
    assert [v.hash_uid for v in ativas] == ["n1", "f1"]

    favoritas = filtrar_vagas(todas, taxonomy={}, status_visao="FAVORITAS")
    assert [v.hash_uid for v in favoritas] == ["f1"]

    descartadas = filtrar_vagas(todas, taxonomy={}, status_visao="DESCARTADAS")
    assert [v.hash_uid for v in descartadas] == ["d1"]

    busca = filtrar_vagas(todas, taxonomy={}, texto_busca="sql", status_visao="ATIVAS")
    assert [v.hash_uid for v in busca] == ["f1"]


def test_ordenar_vagas_selecionadas_prioriza_visiveis_sem_duplicar():
    v1 = _make_vaga(hash_uid="1", titulo="Vaga 1")
    v2 = _make_vaga(hash_uid="2", titulo="Vaga 2")
    v3 = _make_vaga(hash_uid="3", titulo="Vaga 3")

    ordenadas = _ordenar_vagas_selecionadas(
        vagas_filtradas=[v2],
        todas_vagas=[v1, v2, v3],
        selecionadas_ids={"2", "3"},
    )
    assert [v.hash_uid for v in ordenadas] == ["2", "3"]
