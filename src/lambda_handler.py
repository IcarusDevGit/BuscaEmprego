"""Handler AWS Lambda para execução diária agendada (Empregos + Freelance + limpeza)."""

from concurrent.futures import ThreadPoolExecutor
import logging
import os
from typing import Any, Callable, Dict, Optional

import main as cli_main
from src.database import DatabaseManager
from src.services.description_enrichment import descartar_vagas_encerradas_no_banco
from src.services.freelance_service import DEFAULT_FREELANCE_TERMS, FreelanceSearchService

logger = logging.getLogger("BuscaEmpregoLambda")
if not logger.handlers:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


def _env_flag(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "sim", "on")


def _resolve_database_url(ssm_client: Any = None) -> str:
    """Resolve a DATABASE_URL direta do ambiente ou via AWS SSM Parameter Store (SecureString)."""
    direct_url = (os.environ.get("DATABASE_URL") or "").strip()
    if direct_url:
        return direct_url

    ssm_param = (os.environ.get("DATABASE_URL_SSM_PARAM") or "").strip()
    if ssm_param:
        client = ssm_client
        if client is None:
            import boto3

            client = boto3.client("ssm")
        resp = client.get_parameter(Name=ssm_param, WithDecryption=True)
        param_val = ((resp.get("Parameter") or {}).get("Value") or "").strip()
        if param_val:
            return param_val

    raise RuntimeError(
        "DATABASE_URL não configurada. Defina DATABASE_URL ou DATABASE_URL_SSM_PARAM no ambiente."
    )


def handler(
    event: Optional[Dict[str, Any]] = None,
    context: Any = None,
    *,
    db_factory: Optional[Callable[[str], DatabaseManager]] = None,
    pipeline_fn: Optional[Callable[..., Any]] = None,
    freelance_service_factory: Optional[Callable[[DatabaseManager], FreelanceSearchService]] = None,
    cleanup_fn: Optional[Callable[[DatabaseManager], int]] = None,
    ssm_client: Any = None,
) -> Dict[str, Any]:
    """
    Executa diariamente coleta de Empregos e Freelance contra o PostgreSQL remoto (Neon)
    sem depender de disco local persistente e protegendo cotas restritas por padrão.
    """
    database_url = _resolve_database_url(ssm_client=ssm_client)

    incluir_adzuna = _env_flag("ENABLE_ADZUNA", default=False)
    incluir_google_jobs = _env_flag("ENABLE_GOOGLE_JOBS", default=False)
    incluir_jooble = _env_flag("ENABLE_JOOBLE", default=True)

    db = db_factory(database_url) if db_factory else DatabaseManager(database_url=database_url)
    run_empregos = pipeline_fn or cli_main.executar_pipeline
    make_freela = freelance_service_factory or (lambda target_db: FreelanceSearchService(db=target_db))
    run_cleanup = cleanup_fn or descartar_vagas_encerradas_no_banco

    erros: Dict[str, str] = {}
    empregos_resumo: Dict[str, Any] = {"ok": False, "total_novas_ativas": 0}
    freelance_resumo: Dict[str, Any] = {"ok": False, "coletadas": 0, "novas_salvas": 0, "duplicadas": 0}

    def _exec_empregos() -> Dict[str, Any]:
        novas = run_empregos(
            db=db,
            incluir_adzuna=incluir_adzuna,
            incluir_google_jobs=incluir_google_jobs,
            incluir_jooble=incluir_jooble,
            gerar_relatorio=False,
        )
        return {"ok": True, "total_novas_ativas": len(novas or [])}

    def _exec_freelance() -> Dict[str, Any]:
        service = make_freela(db)
        res = service.buscar_sob_demanda(termos=list(DEFAULT_FREELANCE_TERMS))
        return {
            "ok": True,
            "coletadas": res.get("coletadas", 0),
            "novas_salvas": res.get("novas_salvas", 0),
            "duplicadas": res.get("duplicadas", 0),
            "expiradas": res.get("expiradas", 0),
            "erros_por_fonte": res.get("erros_por_fonte", {}),
        }

    with ThreadPoolExecutor(max_workers=2) as executor:
        fut_emp = executor.submit(_exec_empregos)
        fut_frl = executor.submit(_exec_freelance)

        try:
            empregos_resumo = fut_emp.result()
        except Exception as exc:
            logger.exception("Falha no pipeline de Empregos na Lambda: %s", exc)
            erros["empregos"] = str(exc)

        try:
            freelance_resumo = fut_frl.result()
        except Exception as exc:
            logger.exception("Falha no pipeline Freelance na Lambda: %s", exc)
            erros["freelance"] = str(exc)

    encerradas_descartadas = 0
    try:
        encerradas_descartadas = run_cleanup(db)
    except Exception as exc:
        logger.exception("Falha no descarte em lote de vagas encerradas: %s", exc)
        erros["cleanup"] = str(exc)

    payload = {
        "statusCode": 200 if not erros or (empregos_resumo["ok"] or freelance_resumo["ok"]) else 500,
        "empregos": empregos_resumo,
        "freelance": freelance_resumo,
        "encerradas_descartadas": encerradas_descartadas,
        "cotas_diarias": {
            "adzuna": incluir_adzuna,
            "google_jobs": incluir_google_jobs,
            "jooble": incluir_jooble,
        },
        "erros": erros,
    }
    logger.info("Execução Lambda finalizada: %s", payload)
    return payload
