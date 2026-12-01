"""Serviço de busca sob demanda e CLI para oportunidades freelance."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import logging
from typing import Any, Dict, List, Optional

from src.collectors.base import BaseCollector
from src.collectors.freelas99 import Freelas99Collector
from src.collectors.freelancer import FreelancerCollector
from src.collectors.himalayas import HimalayasCollector
from src.collectors.reddit_freelance import RedditFreelanceCollector
from src.database import DatabaseManager
from src.models import Vaga, VagaRaw
from src.utils import convert_raw_to_vaga, is_vaga_encerrada

logger = logging.getLogger(__name__)

DEFAULT_FREELANCE_TERMS = ["python", "sql", "automação", "scraping", "api", "dados"]


class FreelanceSearchService:
    """Orquestrador de coleta paralela, triagem rápida (14 dias, sem piso CLT) e persistência em lote."""

    def __init__(
        self,
        db: Optional[DatabaseManager] = None,
        freelas99_collector: Optional[BaseCollector] = None,
        freelancer_collector: Optional[BaseCollector] = None,
        reddit_collector: Optional[BaseCollector] = None,
        himalayas_collector: Optional[BaseCollector] = None,
        max_dias_publicacao: Optional[int] = 14,
        max_workers: int = 4,
    ):
        self.db = db or DatabaseManager("vagas.db")
        self.max_dias_publicacao = max_dias_publicacao
        self.max_workers = max_workers
        self.freelas99 = freelas99_collector
        self.freelancer = freelancer_collector
        self.reddit = reddit_collector
        self.himalayas = himalayas_collector

    def _converter_raw_para_vaga(self, raw: VagaRaw, categoria: str = "FREELANCE") -> Vaga:
        """Converte VagaRaw freelance em Vaga preservando moeda/orçamento e tipo FREELANCE."""
        return convert_raw_to_vaga(
            raw,
            categoria=categoria,
            prioridade=1,
            status="NOVA",
            motivo_descarte=None,
            tipo_oportunidade="FREELANCE",
            localizacao_default="Remoto",
            modalidade_default="REMOTO",
            preserve_foreign_salary=True,
            clean_description=True,
        )

    def _obter_coletores(
        self,
        use_99freelas: bool,
        use_freelancer: bool,
        use_reddit: bool,
        use_himalayas: bool,
    ) -> List[tuple[str, BaseCollector]]:
        selecionados: List[tuple[str, BaseCollector]] = []
        if use_99freelas:
            if self.freelas99 is None:
                self.freelas99 = Freelas99Collector(max_dias_publicacao=self.max_dias_publicacao)
            selecionados.append(("99freelas", self.freelas99))
        if use_freelancer:
            if self.freelancer is None:
                self.freelancer = FreelancerCollector(max_dias_publicacao=self.max_dias_publicacao)
            selecionados.append(("freelancer", self.freelancer))
        if use_reddit:
            if self.reddit is None:
                self.reddit = RedditFreelanceCollector(max_dias_publicacao=self.max_dias_publicacao)
            selecionados.append(("reddit", self.reddit))
        if use_himalayas:
            if self.himalayas is None:
                self.himalayas = HimalayasCollector(max_dias_publicacao=self.max_dias_publicacao)
            selecionados.append(("himalayas", self.himalayas))
        return selecionados

    def buscar_sob_demanda(
        self,
        termos: List[str],
        use_99freelas: bool = True,
        use_freelancer: bool = True,
        use_reddit: bool = True,
        use_himalayas: bool = True,
        limite_por_termo: int = 20,
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        """Executa busca freelance em paralelo nas fontes selecionadas, deduplica e persiste em lote."""
        termos_limpos = list(dict.fromkeys(t.strip() for t in termos if t and t.strip()))
        if not termos_limpos:
            return {
                "coletadas": 0,
                "novas_salvas": 0,
                "duplicadas": 0,
                "expiradas": 0,
                "fontes_consultadas": [],
                "erros_por_fonte": {},
                "vagas": [],
            }

        coletores = self._obter_coletores(
            use_99freelas=use_99freelas,
            use_freelancer=use_freelancer,
            use_reddit=use_reddit,
            use_himalayas=use_himalayas,
        )

        fontes_consultadas = [nome for nome, _ in coletores]
        erros_por_fonte: Dict[str, str] = {}
        resultados_por_fonte: Dict[str, List[VagaRaw]] = {nome: [] for nome in fontes_consultadas}

        if len(coletores) <= 1 or self.max_workers <= 1:
            for nome_fonte, coletor in coletores:
                try:
                    resultados_por_fonte[nome_fonte] = coletor.coletar(
                        termos=termos_limpos,
                        limite_por_termo=limite_por_termo,
                    )
                except Exception as exc:
                    logger.error("FreelanceSearchService: Falha ao consultar '%s': %s", nome_fonte, exc)
                    erros_por_fonte[nome_fonte] = str(exc)
        else:
            workers = min(self.max_workers, len(coletores))
            with ThreadPoolExecutor(max_workers=workers) as executor:
                future_map = {
                    executor.submit(coletor.coletar, termos=termos_limpos, limite_por_termo=limite_por_termo): nome_fonte
                    for nome_fonte, coletor in coletores
                }
                for future in as_completed(future_map):
                    nome_fonte = future_map[future]
                    try:
                        resultados_por_fonte[nome_fonte] = future.result()
                    except Exception as exc:
                        logger.error("FreelanceSearchService: Falha ao consultar '%s': %s", nome_fonte, exc)
                        erros_por_fonte[nome_fonte] = str(exc)

        vagas_brutas: List[VagaRaw] = []
        for nome_fonte in fontes_consultadas:
            vagas_brutas.extend(resultados_por_fonte[nome_fonte])

        vagas_convertidas: List[Vaga] = []
        hashes_lote: set[str] = set()
        duplicadas_intra = 0
        expiradas = 0

        for raw in vagas_brutas:
            encerrada, _ = is_vaga_encerrada(
                titulo=raw.titulo,
                descricao=raw.descricao,
                data_publicacao=raw.data_publicacao,
                atributos_extras=raw.atributos_extras,
                max_dias_publicacao=self.max_dias_publicacao,
            )
            if encerrada:
                expiradas += 1
                continue

            vaga = self._converter_raw_para_vaga(raw)
            if vaga.hash_uid in hashes_lote:
                duplicadas_intra += 1
                continue
            hashes_lote.add(vaga.hash_uid)
            vagas_convertidas.append(vaga)

        if dry_run:
            novas_salvas = len(vagas_convertidas)
            duplicadas = duplicadas_intra
        else:
            res_lote = self.db.salvar_vagas_lote(vagas_convertidas)
            novas_salvas = res_lote["inseridas"]
            duplicadas = res_lote["duplicadas"] + duplicadas_intra

        return {
            "coletadas": len(vagas_convertidas),
            "novas_salvas": novas_salvas,
            "duplicadas": duplicadas,
            "expiradas": expiradas,
            "fontes_consultadas": fontes_consultadas,
            "erros_por_fonte": erros_por_fonte,
            "vagas": vagas_convertidas,
        }
