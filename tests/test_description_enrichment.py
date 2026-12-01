"""Testes unitários para enriquecimento retroativo de descrições a partir dos links."""

import json
import httpx

from src.database import DatabaseManager
from src.models import Vaga
from src.services.description_enrichment import (
    atualizar_descricoes_pendentes,
    extract_github_issue_ref,
    extract_gupy_description,
)


def _make_vaga(
    hash_uid: str,
    fonte: str,
    link: str,
    status: str = "NOVA",
    descricao: str | None = None,
) -> Vaga:
    return Vaga(
        hash_uid=hash_uid,
        titulo=f"Vaga {hash_uid}",
        empresa="Empresa Teste",
        localizacao="Rio de Janeiro, RJ",
        modalidade="HIBRIDO",
        categoria="TI_BANCO_DADOS",
        prioridade=1,
        link=link,
        fonte=fonte,
        descricao=descricao,
        status=status,
    )


def test_extract_gupy_description_combines_sections():
    next_payload = {
        "props": {
            "pageProps": {
                "job": {
                    "description": "<p>Sobre a empresa.</p>",
                    "responsibilities": "<ul><li>Manter bancos SQL</li></ul>",
                    "prerequisites": "<p>Requisitos:</p><ul><li>PostgreSQL</li><li>Python</li></ul>",
                }
            }
        }
    }
    html = f'<html><head></head><body><script id="__NEXT_DATA__" type="application/json">{json.dumps(next_payload)}</script></body></html>'

    res = extract_gupy_description(html)
    assert res is not None
    assert "Sobre a empresa." in res
    assert "- Manter bancos SQL" in res
    assert "- PostgreSQL" in res
    assert "Requisitos e qualificações" in res


def test_extract_github_issue_ref():
    assert extract_github_issue_ref("https://github.com/backend-br/vagas/issues/12494") == ("backend-br", "vagas", 12494)
    assert extract_github_issue_ref("https://empresa.gupy.io/job/123") is None


def test_atualizar_descricoes_pendentes_gupy_github_remotive_e_403(tmp_path):
    db = DatabaseManager(db_path=str(tmp_path / "enrich.db"))

    db.salvar_vaga(_make_vaga("g1", "gupy", "https://empresa.gupy.io/job/111"))
    db.salvar_vaga(_make_vaga("g_exp", "gupy", "https://empresa.gupy.io/job/999"))
    db.salvar_vaga(_make_vaga("gh1", "github_brasil", "https://github.com/backend-br/vagas/issues/99"))
    db.salvar_vaga(_make_vaga("r1", "remotive", "https://remotive.com/remote-jobs/dev-1"))
    db.salvar_vaga(_make_vaga("a1", "adzuna", "https://www.adzuna.com.br/details/444"))
    db.salvar_vaga(_make_vaga("desc_ign", "gupy", "https://empresa.gupy.io/job/222", status="DESCARTADA"))

    gupy_html = (
        '<html><script id="__NEXT_DATA__">'
        + json.dumps({"props": {"pageProps": {"job": {"prerequisites": "<ul><li>SQL Avançado</li></ul>"}}}})
        + "</script></html>"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "empresa.gupy.io/job/111" in url:
            return httpx.Response(200, text=gupy_html)
        if "empresa.gupy.io/job/999" in url:
            return httpx.Response(404, text="Not Found")
        if "api.github.com/repos/backend-br/vagas/issues" in url:
            return httpx.Response(200, json=[{"number": 99, "body": "## Requisitos\n- FastAPI\n- Docker"}])
        if "remotive.com/api/remote-jobs" in url:
            return httpx.Response(200, json={"jobs": [{"url": "https://remotive.com/remote-jobs/dev-1", "description": "<p>Remote Python role</p>"}]})
        return httpx.Response(404)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    resumo = atualizar_descricoes_pendentes(db, client=client, incluir_descartadas=False, max_workers=2)

    assert resumo["analisadas"] == 5
    assert resumo["atualizadas"] == 3
    assert resumo["sem_conteudo"] == 2
    assert resumo["erros_por_fonte"]["gupy"]["http_404"] == 1
    assert resumo["erros_por_fonte"]["adzuna"]["fonte_sem_extrator_direto"] == 1

    por_id = {v.hash_uid: v for v in db.listar_vagas()}
    assert "- SQL Avançado" in (por_id["g1"].descricao or "")
    assert "FastAPI" in (por_id["gh1"].descricao or "")
    assert "Remote Python role" in (por_id["r1"].descricao or "")
    assert por_id["a1"].descricao is None
    assert por_id["desc_ign"].descricao is None


def test_atualizar_descricoes_pendentes_respeita_limite(tmp_path):
    db = DatabaseManager(db_path=str(tmp_path / "enrich_limit.db"))
    for idx in range(4):
        db.salvar_vaga(_make_vaga(f"g{idx}", "gupy", f"https://empresa.gupy.io/job/{idx}"))

    gupy_html = (
        '<html><script id="__NEXT_DATA__">'
        + json.dumps({"props": {"pageProps": {"job": {"prerequisites": "<ul><li>SQL</li></ul>"}}}})
        + "</script></html>"
    )
    client = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, text=gupy_html)))
    resumo = atualizar_descricoes_pendentes(db, client=client, limite=2, max_workers=1)

    assert resumo["analisadas"] == 2
    assert resumo["atualizadas"] == 2
