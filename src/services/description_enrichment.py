"""Serviço de enriquecimento retroativo de descrições/requisitos a partir dos links salvos."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import logging
import os
import re
from typing import Any, Dict, List, Optional, Tuple
import httpx

from src.database import DatabaseManager
from src.models import Vaga
from src.utils import clean_job_description, is_vaga_encerrada, load_env, sanitize_url

logger = logging.getLogger(__name__)

REMOTIVE_API_URL = "https://remotive.com/api/remote-jobs"
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
}

_NEXT_DATA_RE = re.compile(
    r'<script[^>]+id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>',
    re.DOTALL | re.IGNORECASE,
)
_GITHUB_ISSUE_RE = re.compile(
    r"^https?://github\.com/([^/]+)/([^/]+)/issues/(\d+)",
    re.IGNORECASE,
)


def extract_gupy_description(html_text: str) -> Optional[str]:
    """
    Extrai descrição, responsabilidades e pré-requisitos do JSON SSR (`__NEXT_DATA__`)
    embutido nas páginas públicas de vagas da Gupy.
    """
    if not html_text:
        return None

    match = _NEXT_DATA_RE.search(html_text)
    if not match:
        return None

    try:
        payload = json.loads(match.group(1))
        job = payload.get("props", {}).get("pageProps", {}).get("job") or {}
    except Exception:
        return None

    if not isinstance(job, dict):
        return None

    secoes = [
        ("Descrição da vaga", job.get("description")),
        ("Responsabilidades e atribuições", job.get("responsibilities")),
        ("Requisitos e qualificações", job.get("prerequisites")),
    ]

    blocos: List[str] = []
    for titulo, bruto in secoes:
        limpo = clean_job_description(bruto)
        if limpo:
            blocos.append(f"**{titulo}**\n\n{limpo}")

    if not blocos:
        return None
    return "\n\n---\n\n".join(blocos)


def extract_github_issue_ref(url: str) -> Optional[Tuple[str, str, int]]:
    """Extrai `(owner, repo, issue_number)` de URLs de issues no GitHub."""
    if not url:
        return None
    match = _GITHUB_ISSUE_RE.match(url.strip())
    if not match:
        return None
    return match.group(1), match.group(2), int(match.group(3))


def _build_github_headers() -> Dict[str, str]:
    headers = {
        "Accept": "application/vnd.github.v3+json",
        "User-Agent": "BuscaEmprego-App",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _fetch_remotive_map(client: httpx.Client) -> Dict[str, str]:
    """Obtém descrições do catálogo público da Remotive indexadas por URL limpa."""
    mapa: Dict[str, str] = {}
    try:
        resp = client.get(REMOTIVE_API_URL)
        if resp.status_code != 200:
            return mapa
        for item in (resp.json() or {}).get("jobs", []):
            url = sanitize_url(item.get("url") or "")
            desc = clean_job_description(item.get("description"))
            if url and desc:
                mapa[url] = desc
    except Exception as e:
        logger.warning("Enriquecimento Remotive falhou: %s", e)
    return mapa


def _fetch_github_repo_issues(
    client: httpx.Client,
    repos: set[Tuple[str, str]],
    headers: Dict[str, str],
) -> Dict[Tuple[str, str, int], str]:
    """Carrega em lote as últimas 100 issues por repositório GitHub."""
    cache: Dict[Tuple[str, str, int], str] = {}
    for owner, repo in sorted(repos):
        try:
            url = f"https://api.github.com/repos/{owner}/{repo}/issues"
            resp = client.get(
                url,
                params={"state": "all", "per_page": 100},
                headers=headers,
            )
            if resp.status_code != 200:
                continue
            for item in resp.json() or []:
                num = item.get("number")
                body = clean_job_description(item.get("body"))
                if isinstance(num, int) and body:
                    cache[(owner.lower(), repo.lower(), num)] = body
        except Exception as e:
            logger.warning("Enriquecimento GitHub lote %s/%s falhou: %s", owner, repo, e)
    return cache


def _fetch_single_vaga_description(
    vaga: Vaga,
    client: httpx.Client,
    remotive_map: Dict[str, str],
    github_cache: Dict[Tuple[str, str, int], str],
    github_headers: Dict[str, str],
) -> Tuple[Optional[str], Optional[str]]:
    """
    Tenta obter a descrição de uma vaga a partir de seu link/fonte.
    Retorna `(descricao_limpa, motivo_erro_se_houver)`.
    """
    fonte = (vaga.fonte or "").lower()
    link_limpo = sanitize_url(vaga.link)

    if fonte == "remotive":
        desc = remotive_map.get(link_limpo) or remotive_map.get(vaga.link)
        return (desc, None) if desc else (None, "nao_encontrada_catalogo")

    if fonte == "github_brasil":
        ref = extract_github_issue_ref(vaga.link)
        if not ref:
            return None, "url_invalida"
        owner, repo, num = ref
        cached = github_cache.get((owner.lower(), repo.lower(), num))
        if cached:
            return cached, None
        try:
            resp = client.get(
                f"https://api.github.com/repos/{owner}/{repo}/issues/{num}",
                headers=github_headers,
            )
            if resp.status_code != 200:
                return None, f"http_{resp.status_code}"
            desc = clean_job_description((resp.json() or {}).get("body"))
            return (desc, None) if desc else (None, "sem_conteudo")
        except Exception as e:
            return None, type(e).__name__

    if fonte == "gupy":
        try:
            resp = client.get(vaga.link)
            if resp.status_code != 200:
                return None, f"http_{resp.status_code}"
            desc = extract_gupy_description(resp.text)
            return (desc, None) if desc else (None, "sem_next_data")
        except Exception as e:
            return None, type(e).__name__

    # Demais fontes (ex: adzuna retorna HTTP 403 contra scraping direto)
    return None, "fonte_sem_extrator_direto"


def atualizar_descricoes_pendentes(
    db: DatabaseManager,
    client: Optional[httpx.Client] = None,
    incluir_descartadas: bool = False,
    max_workers: int = 6,
    limite: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Percorre vagas sem `descricao` no banco, consulta os links/fontes suportados
    e atualiza o banco sem modificar `status` ou `motivo_descarte`.
    """
    load_env()
    vagas = db.listar_vagas()
    pendentes = [
        v for v in vagas
        if not (v.descricao and v.descricao.strip())
        and (incluir_descartadas or v.status != "DESCARTADA")
    ]
    if limite is not None and limite > 0:
        pendentes = pendentes[:limite]

    resumo: Dict[str, Any] = {
        "analisadas": len(pendentes),
        "atualizadas": 0,
        "sem_conteudo": 0,
        "erros_por_fonte": {},
    }
    if not pendentes:
        return resumo

    own_client = client is None
    http_client = client or httpx.Client(
        timeout=15.0,
        follow_redirects=True,
        headers=DEFAULT_HEADERS,
    )

    try:
        remotive_map: Dict[str, str] = {}
        if any((v.fonte or "").lower() == "remotive" for v in pendentes):
            remotive_map = _fetch_remotive_map(http_client)

        github_headers = _build_github_headers()
        github_repos: set[Tuple[str, str]] = set()
        for v in pendentes:
            if (v.fonte or "").lower() == "github_brasil":
                ref = extract_github_issue_ref(v.link)
                if ref:
                    github_repos.add((ref[0], ref[1]))
        github_cache = _fetch_github_repo_issues(http_client, github_repos, github_headers) if github_repos else {}

        # Separa vagas resolvidas em cache vs vagas que requerem chamada HTTP individual
        para_http: List[Vaga] = []
        for vaga in pendentes:
            fonte = (vaga.fonte or "").lower()
            if fonte == "remotive":
                desc = remotive_map.get(sanitize_url(vaga.link)) or remotive_map.get(vaga.link)
                if desc and db.atualizar_descricao(vaga.hash_uid, desc):
                    resumo["atualizadas"] += 1
                else:
                    resumo["sem_conteudo"] += 1
                    resumo["erros_por_fonte"].setdefault("remotive", {})["nao_encontrada_catalogo"] = (
                        resumo["erros_por_fonte"].get("remotive", {}).get("nao_encontrada_catalogo", 0) + 1
                    )
                continue

            if fonte == "github_brasil":
                ref = extract_github_issue_ref(vaga.link)
                if ref and (ref[0].lower(), ref[1].lower(), ref[2]) in github_cache:
                    desc = github_cache[(ref[0].lower(), ref[1].lower(), ref[2])]
                    if db.atualizar_descricao(vaga.hash_uid, desc):
                        resumo["atualizadas"] += 1
                    continue

            para_http.append(vaga)

        with ThreadPoolExecutor(max_workers=max(1, max_workers)) as executor:
            futures = {
                executor.submit(
                    _fetch_single_vaga_description,
                    vaga,
                    http_client,
                    remotive_map,
                    github_cache,
                    github_headers,
                ): vaga
                for vaga in para_http
            }
            for future in as_completed(futures):
                vaga = futures[future]
                desc, erro = future.result()
                if desc and db.atualizar_descricao(vaga.hash_uid, desc):
                    resumo["atualizadas"] += 1
                else:
                    resumo["sem_conteudo"] += 1
                    fonte_k = (vaga.fonte or "desconhecida").lower()
                    erro_k = erro or "sem_conteudo"
                    bucket = resumo["erros_por_fonte"].setdefault(fonte_k, {})
                    bucket[erro_k] = bucket.get(erro_k, 0) + 1
    finally:
        if own_client:
            http_client.close()

    return resumo


def descartar_vagas_encerradas_no_banco(
    db: DatabaseManager,
    max_dias_publicacao: Optional[int] = 60,
) -> int:
    """
    Marca como DESCARTADA as vagas ainda com status `NOVA` no banco que estejam
    encerradas ou expiradas, preservando vagas `FAVORITA`, `VISTA` e `CANDIDATADO`.
    """
    atualizacoes = []
    for vaga in db.listar_vagas(status="NOVA"):
        encerrada, motivo = is_vaga_encerrada(
            titulo=vaga.titulo,
            descricao=vaga.descricao,
            data_publicacao=vaga.data_publicacao,
            atributos_extras=vaga.atributos_extras,
            max_dias_publicacao=max_dias_publicacao,
        )
        if encerrada:
            atualizacoes.append((vaga.hash_uid, "DESCARTADA", motivo))
    return db.atualizar_status_lote(atualizacoes)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    db_local = DatabaseManager("vagas.db")
    resultado = atualizar_descricoes_pendentes(db_local)
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
