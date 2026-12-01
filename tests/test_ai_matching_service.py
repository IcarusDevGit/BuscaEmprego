"""Testes unitários e CLI para AIMatchingService (`src/services/ai_matching_service.py`)."""

import json
import pytest

from src.database import DatabaseManager
from src.models import Vaga
from src.profile import UserProfile, save_profile
from src.services.ai_matching_service import (
    AIMatchingService,
    ProfileNotConfiguredError,
    main as matching_cli_main,
)


def _criar_vaga(
    uid: str,
    titulo: str,
    tipo: str = "EMPREGO",
    status: str = "NOVA",
    descricao: str = "Requisitos: SQL, Python e Git.",
) -> Vaga:
    return Vaga(
        hash_uid=uid,
        titulo=titulo,
        empresa="Empresa Teste",
        localizacao="Rio de Janeiro, RJ",
        modalidade="REMOTO",
        categoria="TI_BANCO_DADOS" if tipo == "EMPREGO" else "FREELANCE",
        prioridade=1,
        link=f"https://example.com/{uid}",
        fonte="gupy" if tipo == "EMPREGO" else "99freelas",
        descricao=descricao,
        status=status,
        tipo_oportunidade=tipo,
    )


def test_extrair_lote_bloqueia_quando_perfil_pessoal_nao_existe(tmp_path):
    db = DatabaseManager(str(tmp_path / "vagas.db"))
    db.salvar_vaga(_criar_vaga("v1", "Estágio Python"))
    service = AIMatchingService(
        db=db,
        profile_path=tmp_path / "perfil_inexistente.yaml",
        example_path="config/perfil.example.yaml",
    )

    with pytest.raises(ProfileNotConfiguredError):
        service.extrair_lote()

    res = service.extrair_lote(usar_template=True)
    assert res["retornadas_no_lote"] == 1
    assert res["perfil_salvo"] is False


def test_extrair_lote_incremental_reavalia_ao_mudar_perfil_e_exclui_descartadas(tmp_path):
    db = DatabaseManager(str(tmp_path / "vagas.db"))
    perfil_path = tmp_path / "perfil.yaml"
    perfil = UserProfile()
    perfil.competencias_tecnicas.domino = ["Python", "SQL"]
    hash_v1 = save_profile(perfil, profile_path=perfil_path)

    db.salvar_vaga(_criar_vaga("emp-1", "Estágio SQL", tipo="EMPREGO", status="NOVA"))
    db.salvar_vaga(_criar_vaga("emp-sem-desc", "Sem Desc", tipo="EMPREGO", status="NOVA", descricao=None))
    db.salvar_vaga(_criar_vaga("emp-desc", "Descartada", tipo="EMPREGO", status="DESCARTADA"))
    db.salvar_vaga(_criar_vaga("frl-1", "Bot Python", tipo="FREELANCE", status="NOVA"))

    service = AIMatchingService(db=db, profile_path=perfil_path, report_dir=tmp_path / "relatorios")

    resumo_inicial = service.resumo()
    assert resumo_inicial["pendentes_analise"] == 2
    assert resumo_inicial["sem_descricao"] == 1

    lote_emp = service.extrair_lote(tipo_oportunidade="EMPREGO", limite=10)
    assert [v["hash_uid"] for v in lote_emp["lote"]] == ["emp-1"]
    assert lote_emp["sem_descricao"] == 1

    # Grava parecer para emp-1 no hash_v1
    salvo = service.salvar_pareceres(
        [
            {
                "hash_uid": "emp-1",
                "compatibilidade": "ALTA",
                "score": 88,
                "resumo": "Bate com SQL e Python.",
                "pontos_fortes": ["SQL", "Python"],
                "gaps": [],
            }
        ],
        gerar_relatorio=True,
    )
    assert salvo["salvos"] == 1
    assert salvo["relatorio_path"] is not None

    # Já analisada no mesmo hash não volta para o lote
    lote_emp_2 = service.extrair_lote(tipo_oportunidade="EMPREGO", limite=10)
    assert lote_emp_2["retornadas_no_lote"] == 0

    # Alterando o perfil, o hash muda e emp-1 volta a ficar pendente
    perfil.experiencia_portfolio.meses_experiencia_ti = 12
    hash_v2 = save_profile(perfil, profile_path=perfil_path)
    assert hash_v2 != hash_v1

    lote_apos_mudanca = service.extrair_lote(tipo_oportunidade="EMPREGO", limite=10)
    assert [v["hash_uid"] for v in lote_apos_mudanca["lote"]] == ["emp-1"]


def test_cli_resumo_extrair_e_salvar_pareceres(tmp_path, capsys):
    db_path = tmp_path / "cli.db"
    perfil_path = tmp_path / "perfil.yaml"
    db = DatabaseManager(str(db_path))
    db.salvar_vaga(_criar_vaga("cli-1", "Dev Python Jr", status="FAVORITA"))

    perfil = UserProfile()
    perfil_hash = save_profile(perfil, profile_path=perfil_path)

    assert matching_cli_main(["resumo", "--db", str(db_path), "--perfil", str(perfil_path)]) == 0
    out_resumo = json.loads(capsys.readouterr().out)
    assert out_resumo["pendentes_analise"] == 1
    assert out_resumo["perfil_hash"] == perfil_hash

    assert matching_cli_main(["extrair-lote", "--db", str(db_path), "--perfil", str(perfil_path), "--limite", "5"]) == 0
    out_lote = json.loads(capsys.readouterr().out)
    assert [item["hash_uid"] for item in out_lote["lote"]] == ["cli-1"]

    pareceres_json = tmp_path / "pareceres.json"
    pareceres_json.write_text(
        json.dumps(
            [
                {
                    "hash_uid": "cli-1",
                    "compatibilidade": "MEDIA",
                    "score": 68,
                    "resumo": "Boa aderência em Python, atenção à experiência.",
                    "pontos_fortes": ["Python"],
                    "gaps": ["Experiência prévia"],
                }
            ]
        ),
        encoding="utf-8",
    )

    assert (
        matching_cli_main(
            ["salvar-pareceres", "--db", str(db_path), "--perfil", str(perfil_path), "--input", str(pareceres_json)]
        )
        == 0
    )
    out_save = json.loads(capsys.readouterr().out)
    assert out_save["salvos"] == 1

    atualizada = db.listar_vagas()[0]
    assert atualizada.status == "FAVORITA"
    assert atualizada.ia_compatibilidade == "MEDIA"
    assert atualizada.ia_score == 68


def test_extrair_lote_com_enriquecer_passa_limite_sem_erro(tmp_path, monkeypatch):
    db = DatabaseManager(str(tmp_path / "enrich.db"))
    perfil_path = tmp_path / "perfil.yaml"
    save_profile(UserProfile(), profile_path=perfil_path)
    db.salvar_vaga(_criar_vaga("v1", "Estágio SQL", descricao=None))

    captured = {}

    def fake_enriquecer(target_db, limite=None, **kwargs):
        captured["limite"] = limite
        target_db.atualizar_descricao("v1", "Requisitos: SQL e Python")
        return {"analisadas": 1, "atualizadas": 1, "sem_conteudo": 0, "erros_por_fonte": {}}

    monkeypatch.setattr("src.services.ai_matching_service.atualizar_descricoes_pendentes", fake_enriquecer)
    service = AIMatchingService(db=db, profile_path=perfil_path)

    res = service.extrair_lote(enriquecer=True, enriquecer_limite=7)
    assert captured["limite"] == 7
    assert res["retornadas_no_lote"] == 1
    assert res["enriquecimento"]["atualizadas"] == 1
