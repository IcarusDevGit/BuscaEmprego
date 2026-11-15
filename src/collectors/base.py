"""Classe base abstrata para coletores de vagas."""

from abc import ABC, abstractmethod
import logging
from typing import List, Optional
from src.models import VagaRaw
from src.utils import is_vaga_encerrada

logger = logging.getLogger(__name__)


class BaseCollector(ABC):
    """Contrato base para implementação de coletores de portais e APIs."""

    def __init__(self, nome_fonte: str, max_dias_publicacao: Optional[int] = 60):
        self.nome_fonte = nome_fonte
        self.max_dias_publicacao = max_dias_publicacao

    def _esta_encerrada(self, vaga_raw: VagaRaw) -> bool:
        """Verifica se a vaga coletada está encerrada/expirada para evitar ingestão."""
        encerrada, motivo = is_vaga_encerrada(
            titulo=vaga_raw.titulo,
            descricao=vaga_raw.descricao,
            data_publicacao=vaga_raw.data_publicacao,
            atributos_extras=vaga_raw.atributos_extras,
            max_dias_publicacao=self.max_dias_publicacao,
        )
        if encerrada:
            logger.debug("%s: Ignorando vaga encerrada '%s' (%s)", self.nome_fonte, vaga_raw.titulo, motivo)
        return encerrada

    @abstractmethod
    def coletar(self, termos: List[str], limite_por_termo: int = 15) -> List[VagaRaw]:
        """
        Executa a coleta de vagas para uma lista de termos de pesquisa.
        Retorna uma lista de instâncias VagaRaw.
        """
        pass

