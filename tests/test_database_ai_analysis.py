"""Testes unitários de persistência para pareceres de compatibilidade IA no SQLite."""

import sqlite3
import pytest

from src.database import DatabaseManager
from src.models import Vaga


def _criar_vaga(hash_uid: str, titulo: str, status: str = "NOVA", tipo: str = "EMPREGO") -> Vaga:
    return Vaga(
        hash_uid=hash_uid,
        titulo=titulo,
        empresa="Empresa Teste",
        localizacao="Rio de Janeiro, RJ",
        modalidade="REMOTO",
        categoria="TI_BANCO_DADOS" if tipo == "EMPREGO" else "FREELANCE",
        prioridade=1,
        link=f"https://example.com/{hash_uid}",
        fonte="gupy" if tipo == "EMPREGO" else "99freelas",
        descricao="Requisitos: SQL e Python.",
        status=status,
        tipo_oportunidade=tipo,
    )


def test_migracao_banco_legado_sem_colunas_ia(tmp_path):
    db_file = tmp_path / "legado.db"
    with sqlite3.connect(db_file) as conn:
        conn.execute(
            """
            CREATE TABLE vagas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hash_uid TEXT UNIQUE NOT NULL,
                titulo TEXT NOT NULL,
                empresa TEXT NOT NULL,
                localizacao TEXT,
                modalidade TEXT,
                salario_min REAL,
                salario_max REAL,
                salario_texto TEXT,
                categoria TEXT NOT NULL,
                prioridade INTEGER NOT NULL,
                link TEXT NOT NULL,
                fonte TEXT NOT NULL,
                descricao TEXT,
                data_publicacao TEXT,
                data_coleta TEXT DEFAULT CURRENT_TIMESTAMP,
                status TEXT DEFAULT 'NOVA',
                motivo_descarte TEXT,
                tipo_oportunidade TEXT DEFAULT 'EMPREGO',
                atributos_extras TEXT
            )
            """
        )
        conn.execute(
            """
            INSERT INTO vagas (hash_uid, titulo, empresa, categoria, prioridade, link, fonte, status)
            VALUES ('leg-1', 'Estágio SQL', 'Banco Y', 'TI_BANCO_DADOS', 1, 'https://example.com/leg-1', 'gupy', 'NOVA')
            """
        )

    db = DatabaseManager(str(db_file))
    vagas = db.listar_vagas()
    assert len(vagas) == 1
    assert vagas[0].ia_compatibilidade is None
    assert vagas[0].ia_pontos_fortes == []
    assert vagas[0].ia_gaps == []


def test_salvar_analise_ia_preserva_status_manual_e_sobrevive_reingestao(tmp_path):
    db = DatabaseManager(str(tmp_path / "vagas.db"))
    v_nova = _criar_vaga("v-nova", "Estágio Python", status="NOVA")
    v_fav = _criar_vaga("v-fav", "Analista SQL Júnior", status="FAVORITA")
    v_desc = _criar_vaga("v-desc", "Dev Java Pleno", status="DESCARTADA")
    v_desc.motivo_descarte = "Manual"

    for vaga in (v_nova, v_fav, v_desc):
        db.salvar_vaga(vaga)

    assert db.salvar_analise_ia(
        hash_uid="v-nova",
        compatibilidade="alta",
        score=90,
        resumo="Excelente aderência em Python e SQL.",
        pontos_fortes=["Python", "SQL"],
        gaps=["Desejável Docker"],
        perfil_hash="hash-v1",
        analisada_em="2026-11-16T20:00:00+00:00",
    )
    assert db.salvar_analise_ia(
        hash_uid="v-fav",
        compatibilidade="MEDIA",
        score=65,
        resumo="Boa base SQL, pede experiência adicional.",
        pontos_fortes=["SQL"],
        gaps=["1 ano de experiência"],
        perfil_hash="hash-v1",
    )
    assert db.salvar_analise_ia(
        hash_uid="v-desc",
        compatibilidade="BAIXA",
        score=20,
        resumo="Stack Java fora do perfil.",
        pontos_fortes=[],
        gaps=["Java", "Pleno"],
        perfil_hash="hash-v1",
    )

    por_id = {v.hash_uid: v for v in db.listar_vagas()}
    assert por_id["v-nova"].status == "NOVA"
    assert por_id["v-nova"].ia_compatibilidade == "ALTA"
    assert por_id["v-nova"].ia_score == 90
    assert por_id["v-nova"].ia_pontos_fortes == ["Python", "SQL"]
    assert por_id["v-nova"].ia_gaps == ["Desejável Docker"]
    assert por_id["v-nova"].ia_perfil_hash == "hash-v1"

    assert por_id["v-fav"].status == "FAVORITA"
    assert por_id["v-fav"].ia_compatibilidade == "MEDIA"

    assert por_id["v-desc"].status == "DESCARTADA"
    assert por_id["v-desc"].ia_compatibilidade == "BAIXA"

    # Reingestão de `v-nova` por `salvar_vaga` não deve apagar o parecer IA salvo
    reingestao = _criar_vaga("v-nova", "Estágio Python", status="NOVA")
    assert db.salvar_vaga(reingestao) is False

    apenas_alta = db.listar_vagas(ia_compatibilidade="ALTA")
    assert [v.hash_uid for v in apenas_alta] == ["v-nova"]
    assert apenas_alta[0].ia_score == 90


def test_salvar_analise_ia_valida_nivel(tmp_path):
    db = DatabaseManager(str(tmp_path / "vagas.db"))
    db.salvar_vaga(_criar_vaga("v-1", "Dev SQL"))

    with pytest.raises(ValueError):
        db.salvar_analise_ia(
            hash_uid="v-1",
            compatibilidade="INVALIDA",
            score=50,
            resumo="Teste",
            pontos_fortes=[],
            gaps=[],
            perfil_hash="h1",
        )
