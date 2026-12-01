"""Modelos de dados para o sistema de busca de vagas."""

from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field


class VagaRaw(BaseModel):
    """Representa uma vaga bruta coletada de uma fonte externa."""
    fonte: str
    id_externo: str
    titulo: str
    empresa: str
    localizacao: Optional[str] = None
    modalidade: Optional[str] = None
    salario_bruto_texto: Optional[str] = None
    salario_min: Optional[float] = None
    salario_max: Optional[float] = None
    link: str
    descricao: Optional[str] = None
    data_publicacao: Optional[str] = None
    tipo_oportunidade: str = "EMPREGO"
    atributos_extras: Dict[str, Any] = Field(default_factory=dict)


class Vaga(BaseModel):
    """Representa uma vaga processada, classificada e pronta para persistência."""
    hash_uid: str
    titulo: str
    empresa: str
    localizacao: Optional[str] = None
    modalidade: Optional[str] = None
    salario_min: Optional[float] = None
    salario_max: Optional[float] = None
    salario_texto: Optional[str] = None
    categoria: str = "GERAL"
    prioridade: int = 2
    link: str
    fonte: str
    descricao: Optional[str] = None
    data_publicacao: Optional[str] = None
    data_coleta: Optional[str] = None
    status: str = "NOVA"
    motivo_descarte: Optional[str] = None
    tipo_oportunidade: str = "EMPREGO"
    atributos_extras: Dict[str, Any] = Field(default_factory=dict)
    ia_compatibilidade: Optional[str] = None
    ia_score: Optional[int] = None
    ia_resumo: Optional[str] = None
    ia_pontos_fortes: List[str] = Field(default_factory=list)
    ia_gaps: List[str] = Field(default_factory=list)
    ia_perfil_hash: Optional[str] = None
    ia_analisada_em: Optional[str] = None

