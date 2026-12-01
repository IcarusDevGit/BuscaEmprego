"""Coletor para projetos freelance públicos do 99Freelas."""

from datetime import datetime, timezone
from html.parser import HTMLParser
import logging
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

import httpx

from src.collectors.base import BaseCollector
from src.models import VagaRaw
from src.utils import clean_job_description, sanitize_url

logger = logging.getLogger(__name__)

FREELAS99_BASE_URL = "https://www.99freelas.com.br"
FREELAS99_SEARCH_URL = f"{FREELAS99_BASE_URL}/projects"


class _Freelas99ListParser(HTMLParser):
    """Parser HTML baseado em stdlib para extrair itens `li.result-item` do 99Freelas."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.items: List[Dict[str, Any]] = []
        self._current: Optional[Dict[str, Any]] = None
        self._li_depth = 0
        self._in_title_h1 = False
        self._in_title_link = False
        self._in_info_p = False
        self._in_desc_block = False
        self._desc_tag = ""
        self._desc_depth = 0
        self._in_skill = False
        self._buf: List[str] = []

    @staticmethod
    def _attrs_dict(attrs: List[tuple[str, Optional[str]]]) -> Dict[str, str]:
        return {k.lower(): (v or "") for k, v in attrs}

    @staticmethod
    def _has_class(attr_map: Dict[str, str], target: str) -> bool:
        classes = attr_map.get("class", "").split()
        return target in classes

    def handle_starttag(self, tag: str, attrs: List[tuple[str, Optional[str]]]) -> None:
        attr_map = self._attrs_dict(attrs)

        if tag == "li" and self._has_class(attr_map, "result-item") and self._current is None:
            self._current = {
                "id": attr_map.get("data-id", "").strip(),
                "titulo": attr_map.get("data-nome", "").strip(),
                "href": "",
                "info": "",
                "descricao_html": [],
                "cp_datetime": "",
                "skills": [],
            }
            self._li_depth = 1
            return

        if self._current is None:
            return

        if tag == "li":
            self._li_depth += 1

        if tag == "h1" and self._has_class(attr_map, "title"):
            self._in_title_h1 = True
        elif tag == "a" and self._in_title_h1:
            self._in_title_link = True
            if not self._current["href"]:
                self._current["href"] = attr_map.get("href", "").strip()
            self._buf = []
        elif tag == "p" and self._has_class(attr_map, "information"):
            self._in_info_p = True
            self._buf = []
        elif tag == "b" and self._has_class(attr_map, "datetime") and attr_map.get("cp-datetime"):
            self._current["cp_datetime"] = attr_map.get("cp-datetime", "").strip()
        elif not self._in_desc_block and tag in ("div", "p") and (
            self._has_class(attr_map, "description")
            or self._has_class(attr_map, "formatted-text")
        ):
            self._in_desc_block = True
            self._desc_tag = tag
            self._desc_depth = 1
        elif self._in_desc_block:
            if tag == self._desc_tag:
                self._desc_depth += 1
            self._current["descricao_html"].append(f"<{tag}>")
        elif tag in ("a", "span") and self._has_class(attr_map, "habilidade"):
            self._in_skill = True
            self._buf = []

    def handle_endtag(self, tag: str) -> None:
        if self._current is None:
            return

        if tag == "a" and self._in_title_link:
            text = "".join(self._buf).strip()
            if text and not self._current["titulo"]:
                self._current["titulo"] = text
            self._in_title_link = False
            self._buf = []
        elif tag == "h1" and self._in_title_h1:
            self._in_title_h1 = False
        elif tag == "p" and self._in_info_p:
            self._current["info"] = re.sub(r"\s+", " ", "".join(self._buf)).strip()
            self._in_info_p = False
            self._buf = []
        elif self._in_desc_block:
            if tag == self._desc_tag:
                self._desc_depth -= 1
                if self._desc_depth <= 0:
                    self._in_desc_block = False
                    self._desc_tag = ""
                    return
            self._current["descricao_html"].append(f"</{tag}>")
        elif tag in ("a", "span") and self._in_skill:
            skill = "".join(self._buf).strip()
            if skill:
                self._current["skills"].append(skill)
            self._in_skill = False
            self._buf = []

        if tag == "li":
            self._li_depth -= 1
            if self._li_depth <= 0:
                self.items.append(self._current)
                self._current = None

    def handle_data(self, data: str) -> None:
        if self._current is None:
            return
        if self._in_title_link or self._in_info_p or self._in_skill:
            self._buf.append(data)
        elif self._in_desc_block:
            self._current["descricao_html"].append(data)


def _ms_to_iso(raw_ms: str) -> Optional[str]:
    """Converte timestamp em milissegundos UTC para string ISO-8601."""
    if not raw_ms or not raw_ms.strip().isdigit():
        return None
    try:
        dt = datetime.fromtimestamp(int(raw_ms.strip()) / 1000.0, tz=timezone.utc)
        return dt.isoformat()
    except (ValueError, OSError):
        return None


class Freelas99Collector(BaseCollector):
    """Coletor de projetos públicos do portal 99Freelas."""

    def __init__(self, client: Optional[httpx.Client] = None, max_dias_publicacao: Optional[int] = 14):
        super().__init__(nome_fonte="99freelas", max_dias_publicacao=max_dias_publicacao)
        self.client = client or httpx.Client(
            timeout=15.0,
            follow_redirects=True,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
            },
        )

    def _parse_html(self, html_text: str) -> List[Dict[str, Any]]:
        parser = _Freelas99ListParser()
        parser.feed(html_text)
        parser.close()
        return parser.items

    def coletar(self, termos: List[str], limite_por_termo: int = 15) -> List[VagaRaw]:
        vagas_coletadas: List[VagaRaw] = []
        ids_vistos: set[str] = set()

        for termo in termos:
            termo_limpo = (termo or "").strip()
            if not termo_limpo:
                continue
            try:
                response = self.client.get(FREELAS99_SEARCH_URL, params={"q": termo_limpo})
                if response.status_code != 200:
                    logger.warning("99Freelas: Falha na consulta para '%s': status %d", termo_limpo, response.status_code)
                    continue

                itens = self._parse_html(response.text)
                for item in itens[:limite_por_termo]:
                    href = item.get("href", "")
                    id_externo = item.get("id") or href
                    if not id_externo or id_externo in ids_vistos:
                        continue
                    ids_vistos.add(id_externo)

                    titulo = (item.get("titulo") or "").strip()
                    if not titulo:
                        continue

                    link = sanitize_url(urljoin(FREELAS99_BASE_URL, href)) if href else ""
                    if not link:
                        continue

                    desc_raw = "".join(item.get("descricao_html", []))
                    desc_limpa = clean_job_description(desc_raw)
                    info_text = item.get("info", "")
                    data_pub = _ms_to_iso(item.get("cp_datetime", ""))

                    # Extrai eventual menção a orçamento no bloco de informações ou descrição
                    budget_match = re.search(r"R\$\s*[\d\.,]+(?:\s*-\s*R\$\s*[\d\.,]+)?", info_text)
                    salario_txt = budget_match.group(0) if budget_match else "A combinar (Projeto 99Freelas)"

                    vaga_raw = VagaRaw(
                        fonte=self.nome_fonte,
                        id_externo=str(id_externo),
                        titulo=titulo,
                        empresa="Cliente 99Freelas",
                        localizacao="Brasil (Remoto)",
                        modalidade="REMOTO",
                        salario_bruto_texto=salario_txt,
                        link=link,
                        descricao=desc_limpa,
                        data_publicacao=data_pub,
                        tipo_oportunidade="FREELANCE",
                        atributos_extras={
                            "informacoes": info_text,
                            "skills": item.get("skills", []),
                            "termo_busca": termo_limpo,
                        },
                    )
                    if not self._esta_encerrada(vaga_raw):
                        vagas_coletadas.append(vaga_raw)

            except Exception as e:
                logger.error("99Freelas: Erro ao consultar termo '%s': %s", termo_limpo, e)

        return vagas_coletadas


NinetyNineFreelasCollector = Freelas99Collector
