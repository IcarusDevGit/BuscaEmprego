"""Coletor de postagens de contratação freelance via feeds RSS do Reddit."""

import logging
import re
from typing import List, Optional
import xml.etree.ElementTree as ET

import httpx

from src.collectors.base import BaseCollector
from src.models import VagaRaw
from src.utils import clean_job_description, sanitize_url

logger = logging.getLogger(__name__)

ATOM_NS = "{http://www.w3.org/2005/Atom}"
DEFAULT_SUBREDDITS = ["forhire", "freelance_forhire", "brdev"]
DEFAULT_USER_AGENT = "BuscaEmprego-Freelance/1.0"

_HIRING_RE = re.compile(r"\[\s*hiring\b[^\]]*\]", re.IGNORECASE)
_FOR_HIRE_RE = re.compile(r"\[\s*for\s+hire\b[^\]]*\]", re.IGNORECASE)
_BUDGET_HINT_RE = re.compile(
    r"(?:[$£€]\s?\d+(?:[.,]\d+)?(?:\s?[-–]\s?[$£€]?\s?\d+(?:[.,]\d+)?)?(?:\s*/\s*(?:hr|h|hour|hora|mo|month|project))?|\b(?:USD|EUR|GBP|BRL|R\$)\s?\d+(?:[.,]\d+)?)",
    re.IGNORECASE,
)


def _find_text(parent: ET.Element, tag: str) -> str:
    """Busca texto de tag Atom com ou sem namespace."""
    el = parent.find(f"{ATOM_NS}{tag}")
    if el is None:
        el = parent.find(tag)
    return (el.text or "").strip() if el is not None and el.text else ""


def _find_link(entry: ET.Element) -> str:
    """Extrai href do elemento <link> da entrada Atom."""
    for candidate in (entry.find(f"{ATOM_NS}link"), entry.find("link")):
        if candidate is not None:
            href = (candidate.attrib.get("href") or candidate.text or "").strip()
            if href:
                return href
    return ""


def _find_author(entry: ET.Element) -> str:
    """Extrai nome do autor da postagem Atom."""
    author_el = entry.find(f"{ATOM_NS}author")
    if author_el is None:
        author_el = entry.find("author")
    if author_el is None:
        return ""
    name = _find_text(author_el, "name")
    return name.lstrip("/u/").strip() if name else ""


def is_hiring_post(title: str) -> bool:
    """Retorna True exclusivamente para publicações marcadas como `[Hiring]`."""
    if not title:
        return False
    if _FOR_HIRE_RE.search(title):
        return False
    return _HIRING_RE.search(title) is not None


class RedditFreelanceCollector(BaseCollector):
    """Coletor de oportunidades `[Hiring]` nos feeds RSS públicos do Reddit."""

    def __init__(
        self,
        subreddits: Optional[List[str]] = None,
        client: Optional[httpx.Client] = None,
        user_agent: str = DEFAULT_USER_AGENT,
        max_dias_publicacao: Optional[int] = 14,
    ):
        super().__init__(nome_fonte="reddit", max_dias_publicacao=max_dias_publicacao)
        self.subreddits = subreddits or list(DEFAULT_SUBREDDITS)
        self.user_agent = user_agent
        self.client = client or httpx.Client(
            timeout=15.0,
            follow_redirects=True,
            headers={
                "User-Agent": self.user_agent,
                "Accept": "application/atom+xml, application/xml, text/xml",
            },
        )

    def _parse_atom(self, xml_text: str, subreddit: str) -> List[VagaRaw]:
        """Converte XML Atom do Reddit em candidatos VagaRaw filtrando `[Hiring]`."""
        root = ET.fromstring(xml_text)
        entries = root.findall(f"{ATOM_NS}entry")
        if not entries:
            entries = root.findall("entry")

        vagas: List[VagaRaw] = []
        for entry in entries:
            titulo = _find_text(entry, "title")
            if not is_hiring_post(titulo):
                continue

            raw_link = _find_link(entry)
            link = sanitize_url(raw_link)
            if not link:
                continue

            entry_id = _find_text(entry, "id") or link
            updated = _find_text(entry, "updated") or _find_text(entry, "published") or None
            content_raw = _find_text(entry, "content") or _find_text(entry, "summary")
            descricao = clean_job_description(content_raw)
            author = _find_author(entry)
            empresa = f"r/{subreddit} ({author})" if author else f"r/{subreddit}"

            budget_match = _BUDGET_HINT_RE.search(f"{titulo}\n{descricao or ''}")
            salario_txt = budget_match.group(0).strip() if budget_match else None

            vagas.append(
                VagaRaw(
                    fonte=self.nome_fonte,
                    id_externo=entry_id,
                    titulo=titulo,
                    empresa=empresa,
                    localizacao="Remoto",
                    modalidade="REMOTO",
                    salario_bruto_texto=salario_txt,
                    link=link,
                    descricao=descricao,
                    data_publicacao=updated,
                    tipo_oportunidade="FREELANCE",
                    atributos_extras={
                        "subreddit": subreddit,
                        "autor": author,
                    },
                )
            )
        return vagas

    def coletar(self, termos: List[str], limite_por_termo: int = 25) -> List[VagaRaw]:
        termos_norm = [t.strip().lower() for t in termos if t and t.strip()]
        vagas_coletadas: List[VagaRaw] = []
        ids_vistos: set[str] = set()
        rss_limit = max(limite_por_termo, 50)

        for subreddit in self.subreddits:
            sub = subreddit.strip().lstrip("r/").strip()
            if not sub:
                continue
            url = f"https://www.reddit.com/r/{sub}/new.rss"
            try:
                response = self.client.get(
                    url,
                    params={"limit": rss_limit},
                    headers={"User-Agent": self.user_agent},
                )
                if response.status_code != 200:
                    logger.warning("Reddit: Falha no feed r/%s: status %d", sub, response.status_code)
                    continue

                candidatos = self._parse_atom(response.text, sub)
                for vaga_raw in candidatos:
                    if vaga_raw.id_externo in ids_vistos:
                        continue

                    if termos_norm:
                        texto_busca = f"{vaga_raw.titulo}\n{vaga_raw.descricao or ''}".lower()
                        if not any(termo in texto_busca for termo in termos_norm):
                            continue

                    if not self._esta_encerrada(vaga_raw):
                        ids_vistos.add(vaga_raw.id_externo)
                        vagas_coletadas.append(vaga_raw)

            except Exception as e:
                logger.error("Reddit: Erro ao consultar feed r/%s: %s", sub, e)

        return vagas_coletadas
