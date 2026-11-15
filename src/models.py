"""Modelos de dados para o sistema de busca de vagas."""

from typing import Optional, Dict, Any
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
    atributos_extras: Dict[str, Any] = Field(default_factory=dict)

