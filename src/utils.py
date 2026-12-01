"""Utilitários de normalização e hash determinístico."""

from datetime import datetime, timezone
import hashlib
import html
import os
import re
import subprocess
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

from src.models import Vaga, VagaRaw
from src.salary_parser import parse_salary

TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "ref", "referrer", "fbclid", "gclid", "zanpid", "origin"
}


def sanitize_url(url: str) -> str:
    """Remove parâmetros de rastreamento (UTMs, refs) da URL."""
    if not url:
        return ""
    
    parts = urlsplit(url.strip())
    if not parts.query:
        return url.strip()
    
    query_params = parse_qsl(parts.query, keep_blank_values=True)
    filtered_params = [
        (k, v) for k, v in query_params
        if k.lower() not in TRACKING_PARAMS and not k.lower().startswith("utm_")
    ]
    
    new_query = urlencode(filtered_params)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, new_query, parts.fragment))


def normalize_text(text: str) -> str:
    """Normaliza texto para minúsculas e remove espaços excessivos."""
    if not text:
        return ""
    text = text.lower().strip()
    return re.sub(r"\s+", " ", text)


def generate_hash_uid(empresa: str, titulo: str, id_ou_url: str) -> str:
    """Gera um hash SHA-256 determinístico para deduplicação da vaga."""
    norm_empresa = normalize_text(empresa)
    norm_titulo = normalize_text(titulo)
    
    # Se for uma URL, sanitiza primeiro
    if id_ou_url.startswith("http://") or id_ou_url.startswith("https://"):
        norm_id = sanitize_url(id_ou_url).lower()
    else:
        norm_id = normalize_text(id_ou_url)
        
    conteudo = f"{norm_empresa}_{norm_titulo}_{norm_id}"
    return hashlib.sha256(conteudo.encode("utf-8")).hexdigest()


def load_env(env_path: str = None) -> dict:
    """
    Carrega variáveis de ambiente a partir de um arquivo .env para os.environ.
    Retorna um dicionário com as variáveis lidas.
    """
    import os
    from pathlib import Path

    target_path = Path(env_path) if env_path else Path(".env")
    loaded = {}
    if not target_path.is_file():
        return loaded

    try:
        with open(target_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    key, val = line.split("=", 1)
                    key = key.strip()
                    val = val.strip().strip("'\"")
                    if key:
                        if key not in os.environ:
                            os.environ[key] = val
                        loaded[key] = val
    except Exception:
        pass

    return loaded


def copy_to_clipboard(text: str) -> bool:
    """
    Copia um texto para a área de transferência do sistema operacional.
    Suporta Windows via 'clip' com codificação UTF-16-LE para acentos e emojis.
    """
    if not text:
        return False
    try:
        if os.name == "nt":
            subprocess.run(["clip"], input=text.encode("utf-16-le"), check=True)
            return True
    except Exception:
        pass
    return False


def format_batch_jobs(vagas: List[Vaga]) -> str:
    """
    Formata uma lista de vagas em um resumo textual estruturado para compartilhamento em lote.
    """
    if not vagas:
        return ""

    total = len(vagas)
    label_vaga = "vaga" if total == 1 else "vagas"
    linhas = [f"💼 Oportunidades Selecionadas ({total} {label_vaga}):", ""]

    for idx, vaga in enumerate(vagas, start=1):
        local = vaga.localizacao or "Brasil"
        modalidade = vaga.modalidade or "Não informado"
        salario = vaga.salario_texto or "A combinar"
        link_limpo = sanitize_url(vaga.link)

        linhas.append(f"{idx}. {vaga.titulo} — {vaga.empresa}")
        linhas.append(f"   📍 {local} ({modalidade}) | 💰 {salario}")
        linhas.append(f"   🔗 {link_limpo}")
        if idx < total:
            linhas.append("")

    return "\n".join(linhas)


def clean_job_description(raw_html: Optional[str]) -> Optional[str]:
    """
    Higieniza a descrição da vaga removendo tags HTML, decodificando entidades
    e preservando quebras de linha e listas para exibição limpa.
    """
    if not raw_html or not isinstance(raw_html, str):
        return None

    text = raw_html.replace("\r\n", "\n").replace("\r", "\n")
    text = html.unescape(text).replace("\xa0", " ")

    # Preserva estrutura básica de blocos e listas HTML antes de remover tags
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<li[^>]*>", "\n- ", text, flags=re.IGNORECASE)
    text = re.sub(r"</(?:p|div|section|article|h[1-6]|tr|ul|ol)>", "\n\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</li>", "", text, flags=re.IGNORECASE)

    # Remove comentários e tags HTML preservando comparações numéricas isoladas (< 5)
    text = re.sub(r"<!--[\s\S]*?-->", "", text)
    text = re.sub(r"</?[a-zA-Z][^>]*>", "", text)

    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()

    return cleaned or None


_CLOSED_STATUSES = {
    "closed", "expired", "canceled", "cancelled", "archived",
    "inactive", "encerrada", "encerrado", "fechada", "fechado",
    "finalizada", "finalizado", "paused", "pausada", "pausado",
}
_CLOSED_LABEL_KEYWORDS = (
    "encerrad", "fechad", "preenchid", "finalizad", "cancelad",
    "pausad", "expirad", "closed", "expired",
)
_CLOSED_TITLE_RE = re.compile(
    r"(?:\[\s*(?:encerrad[ao]|fechad[ao]|preenchid[ao]|pausad[ao]|closed)\s*\]"
    r"|\(\s*(?:encerrad[ao]|fechad[ao]|preenchid[ao]|pausad[ao]|closed)\s*\)"
    r"|\bvaga\s+(?:encerrada|fechada|preenchida|finalizada|cancelada)\b"
    r"|\b(?:inscrições|inscricoes|candidaturas|processo(?:\s+seletivo)?)\s+encerrad[ao]s?\b)",
    re.IGNORECASE,
)
_CLOSED_DESC_RE = re.compile(
    r"(?:\bvaga\s+(?:(?:já|ja)\s+)?(?:(?:foi|est[áa])\s+)?(?:encerrada|fechada|preenchida|finalizada)\b"
    r"|\b(?:inscrições|inscricoes|candidaturas)\s+(?:(?:já|ja)\s+)?(?:(?:foram|est[ãa]o)\s+)?encerradas\b"
    r"|\bprocesso\s+seletivo\s+(?:(?:já|ja)\s+)?(?:(?:foi|est[áa])\s+)?encerrado\b"
    r"|\bnão\s+(?:estamos\s+mais\s+)?aceitando\s+(?:novas\s+)?candidaturas\b"
    r"|\bno\s+longer\s+accepting\s+applications\b"
    r"|\bthis\s+(?:job|position)\s+(?:is\s+closed|has\s+expired|has\s+been\s+filled)\b)",
    re.IGNORECASE,
)
_DEADLINE_KEYS = ("application_deadline", "applicationDeadline", "expires_at", "expiresAt", "data_limite")


def parse_iso_datetime(value: Optional[str]) -> Optional[datetime]:
    """Converte string ISO/data em `datetime` UTC, retornando `None` se inválida."""
    if not value or not isinstance(value, str):
        return None
    raw = value.strip()
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def is_vaga_encerrada(
    titulo: Optional[str] = None,
    descricao: Optional[str] = None,
    data_publicacao: Optional[str] = None,
    atributos_extras: Optional[Dict[str, Any]] = None,
    max_dias_publicacao: Optional[int] = 60,
    referencia: Optional[datetime] = None,
) -> Tuple[bool, Optional[str]]:
    """
    Identifica se uma vaga já está encerrada ou expirada com base em status,
    labels, texto explícito, prazo de inscrição e idade da publicação.
    """
    extras = atributos_extras or {}
    ref_dt = referencia or datetime.now(timezone.utc)
    if ref_dt.tzinfo is None:
        ref_dt = ref_dt.replace(tzinfo=timezone.utc)

    status_vaga = str(extras.get("status_vaga") or extras.get("status") or "").strip().lower()
    if extras.get("is_closed") is True or (status_vaga and status_vaga in _CLOSED_STATUSES):
        return True, f"Vaga marcada como encerrada (status: '{status_vaga or 'closed'}')"

    labels = extras.get("labels") or []
    if isinstance(labels, list):
        for lbl in labels:
            lbl_l = str(lbl).strip().lower()
            if any(kw in lbl_l for kw in _CLOSED_LABEL_KEYWORDS):
                return True, f"Vaga com label de encerramento: '{lbl}'"

    if titulo and _CLOSED_TITLE_RE.search(titulo):
        return True, "Título indica vaga encerrada"

    if descricao and _CLOSED_DESC_RE.search(descricao):
        return True, "Descrição indica vaga ou inscrições encerradas"

    has_future_deadline = False
    for key in _DEADLINE_KEYS:
        raw_deadline = extras.get(key)
        if not raw_deadline:
            continue
        deadline_str = str(raw_deadline).strip()
        deadline_dt = parse_iso_datetime(deadline_str)
        if deadline_dt is None:
            continue
        is_date_only = len(deadline_str) <= 10
        expired = (
            deadline_dt.date() < ref_dt.date()
            if is_date_only
            else deadline_dt < ref_dt
        )
        if expired:
            return True, f"Prazo de inscrição expirado ({deadline_dt.date().isoformat()})"
        has_future_deadline = True
        break

    if max_dias_publicacao is not None and max_dias_publicacao > 0 and not has_future_deadline:
        pub_dt = parse_iso_datetime(data_publicacao)
        if pub_dt is not None:
            idade_dias = (ref_dt - pub_dt).days
            if idade_dias > max_dias_publicacao:
                return True, f"Vaga expirada (publicada há {idade_dias} dias; limite {max_dias_publicacao})"

    return False, None


def convert_raw_to_vaga(
    raw: VagaRaw,
    *,
    categoria: str = "GERAL",
    prioridade: int = 2,
    status: str = "NOVA",
    motivo_descarte: Optional[str] = None,
    tipo_oportunidade: Optional[str] = None,
    localizacao_default: Optional[str] = None,
    modalidade_default: Optional[str] = None,
    preserve_foreign_salary: bool = False,
    clean_description: bool = True,
) -> Vaga:
    """Converte `VagaRaw` em `Vaga` normalizada compartilhando hash, URL, salário e descrição."""
    clean_url = sanitize_url(raw.link)
    hash_uid = generate_hash_uid(raw.empresa, raw.titulo, clean_url or raw.id_externo)

    if preserve_foreign_salary:
        sal_min = raw.salario_min if (raw.salario_min and raw.salario_min > 0) else None
        sal_max = raw.salario_max if (raw.salario_max and raw.salario_max > 0) else None
        sal_texto = raw.salario_bruto_texto.strip() if raw.salario_bruto_texto else None
        if sal_min is None and sal_max is None and sal_texto:
            if "r$" in sal_texto.lower():
                sal_min, sal_max, _ = parse_salary(sal_texto)
        elif (sal_min is not None or sal_max is not None) and not sal_texto:
            _, _, sal_texto = parse_salary(None, sal_min, sal_max)
    else:
        sal_min, sal_max, sal_texto = parse_salary(
            raw.salario_bruto_texto,
            raw.salario_min,
            raw.salario_max,
        )

    descricao = clean_job_description(raw.descricao) if clean_description else raw.descricao
    tipo_final = (tipo_oportunidade or raw.tipo_oportunidade or "EMPREGO").upper()

    return Vaga(
        hash_uid=hash_uid,
        titulo=raw.titulo,
        empresa=raw.empresa,
        localizacao=raw.localizacao or localizacao_default,
        modalidade=raw.modalidade or modalidade_default,
        salario_min=sal_min,
        salario_max=sal_max,
        salario_texto=sal_texto,
        categoria=categoria,
        prioridade=prioridade,
        link=clean_url or raw.link,
        fonte=raw.fonte,
        descricao=descricao,
        data_publicacao=raw.data_publicacao,
        status=status,
        motivo_descarte=motivo_descarte,
        tipo_oportunidade=tipo_final,
        atributos_extras=raw.atributos_extras,
    )


