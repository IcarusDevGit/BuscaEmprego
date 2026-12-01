"""Modelo, persistência YAML segura e hash determinístico do perfil de usuário."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Union
import yaml
from pydantic import BaseModel, Field, ValidationError, field_validator

DEFAULT_PROFILE_PATH = Path("config/perfil.yaml")
DEFAULT_PROFILE_EXAMPLE_PATH = Path("config/perfil.example.yaml")

ESCOLARIDADES = [
    "ENSINO_MEDIO_COMPLETO",
    "TECNICO",
    "SUPERIOR_CURSANDO",
    "SUPERIOR_COMPLETO",
    "POS_GRADUACAO",
]
STATUS_CURSO = ["NAO_INICIADO", "CURSANDO", "CONCLUIDO", "TRANCADO"]
TURNOS = ["manha", "tarde", "noite", "madrugada"]
NIVEIS_OFFICE = ["NENHUM", "BASICO", "INTERMEDIARIO", "AVANCADO"]
NIVEIS_IDIOMA = ["NENHUM", "BASICO", "INTERMEDIARIO", "AVANCADO", "FLUENTE"]
TIPOS_OPORTUNIDADE_ALVO = ["EMPREGO", "FREELANCE"]
NIVEIS_EMPREGO = ["ESTAGIO", "JUNIOR", "ASSISTENTE", "OPERACIONAL", "PLENO"]
MODALIDADES_ACEITAS = ["REMOTO", "HIBRIDO", "PRESENCIAL"]
PESOS_PROJETOS = ["ALTO", "MEDIO", "BAIXO"]


def _clean_str(value: Optional[str]) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def _clean_list(values: Any) -> List[str]:
    if not values:
        return []
    if isinstance(values, str):
        values = values.split(",")
    cleaned: List[str] = []
    seen: set[str] = set()
    for item in values:
        txt = _clean_str(item)
        key = txt.lower()
        if txt and key not in seen:
            seen.add(key)
            cleaned.append(txt)
    return cleaned


class ElegibilidadeFormacao(BaseModel):
    """Bloco 1: escolaridade, andamento da graduação, turnos e elegibilidade."""

    escolaridade_atual: str = "SUPERIOR_CURSANDO"
    curso: str = ""
    instituicao: str = ""
    status_curso: str = "CURSANDO"
    semestre_atual: Optional[int] = Field(default=1, ge=0, le=20)
    previsao_conclusao: str = ""
    turno_livre: List[str] = Field(default_factory=lambda: ["manha", "tarde"])
    elegivel_pcd: bool = False
    aceitar_banco_talentos: bool = True

    @field_validator("turno_livre", mode="before")
    @classmethod
    def _norm_turnos(cls, v: Any) -> List[str]:
        return [item.lower() for item in _clean_list(v)]


class ExperienciaPortfolio(BaseModel):
    """Bloco 2: tempo de experiência formal e projetos práticos relevantes."""

    meses_experiencia_ti: int = Field(default=0, ge=0)
    meses_experiencia_geral: int = Field(default=0, ge=0)
    cargos_anteriores: List[str] = Field(default_factory=list)
    projetos_praticos: List[str] = Field(default_factory=list)
    resumo_profissional: str = ""

    @field_validator("cargos_anteriores", "projetos_praticos", mode="before")
    @classmethod
    def _norm_lists(cls, v: Any) -> List[str]:
        return _clean_list(v)

    @field_validator("resumo_profissional", mode="before")
    @classmethod
    def _norm_resumo(cls, v: Any) -> str:
        return _clean_str(v)


class CompetenciasTecnicas(BaseModel):
    """Bloco 3a: competências técnicas segmentadas por nível de domínio."""

    domino: List[str] = Field(default_factory=list)
    intermediario: List[str] = Field(default_factory=list)
    basico_estudando: List[str] = Field(default_factory=list)
    evitar: List[str] = Field(default_factory=list)

    @field_validator("domino", "intermediario", "basico_estudando", "evitar", mode="before")
    @classmethod
    def _norm_stacks(cls, v: Any) -> List[str]:
        return _clean_list(v)


class CompetenciasGerais(BaseModel):
    """Bloco 3b: habilidades para vagas administrativas, atendimento e operacionais."""

    pacote_office_excel: str = "INTERMEDIARIO"
    atendimento_sac_receptivo: bool = True
    rotinas_administrativas: bool = True
    telemarketing_ativo_vendas: bool = False
    outras_habilidades: List[str] = Field(default_factory=list)

    @field_validator("outras_habilidades", mode="before")
    @classmethod
    def _norm_outras(cls, v: Any) -> List[str]:
        return _clean_list(v)


class IdiomasPerfil(BaseModel):
    """Bloco 4: proficiência de inglês por habilidade e espanhol."""

    ingles_leitura: str = "INTERMEDIARIO"
    ingles_escrita: str = "BASICO"
    ingles_conversacao: str = "BASICO"
    espanhol: str = "NENHUM"


class LogisticaPreferencias(BaseModel):
    """Bloco 5: alvos, modalidades, região, disponibilidade e pretensão mínima."""

    tipos_oportunidade_alvo: List[str] = Field(default_factory=lambda: ["EMPREGO", "FREELANCE"])
    niveis_emprego_aceitos: List[str] = Field(default_factory=lambda: ["ESTAGIO", "JUNIOR", "ASSISTENTE"])
    modalidades_aceitas: List[str] = Field(default_factory=lambda: ["REMOTO", "HIBRIDO", "PRESENCIAL"])
    regioes_aceitas: List[str] = Field(default_factory=lambda: ["Rio de Janeiro", "Remoto"])
    turnos_disponiveis: List[str] = Field(default_factory=lambda: ["manha", "tarde"])
    aceita_escala_6x1: bool = False
    possui_cnh: bool = False
    pretensao_minima_clt_brl: float = Field(default=1500.0, ge=0.0)
    ticket_minimo_freela_brl: float = Field(default=250.0, ge=0.0)
    ticket_minimo_freela_usd: float = Field(default=50.0, ge=0.0)
    disponibilidade_semanal_freela_horas: int = Field(default=15, ge=0, le=168)
    escopos_freela_interesse: List[str] = Field(default_factory=list)

    @field_validator("tipos_oportunidade_alvo", "niveis_emprego_aceitos", "modalidades_aceitas", mode="before")
    @classmethod
    def _norm_upper_lists(cls, v: Any) -> List[str]:
        return [item.upper() for item in _clean_list(v)]

    @field_validator("regioes_aceitas", "escopos_freela_interesse", mode="before")
    @classmethod
    def _norm_text_lists(cls, v: Any) -> List[str]:
        return _clean_list(v)

    @field_validator("turnos_disponiveis", mode="before")
    @classmethod
    def _norm_turnos_disp(cls, v: Any) -> List[str]:
        return [item.lower() for item in _clean_list(v)]


class CriteriosToleranciaIA(BaseModel):
    """Bloco 6: parâmetros de tolerância utilizados na avaliação semântica."""

    tolerancia_experiencia_extra_meses: int = Field(default=12, ge=0, le=60)
    peso_projetos_pessoais: str = "ALTO"
    exigir_graduacao_concluida_para_alta: bool = False
    observacoes_extras: str = ""

    @field_validator("observacoes_extras", mode="before")
    @classmethod
    def _norm_obs(cls, v: Any) -> str:
        return _clean_str(v)


class UserProfile(BaseModel):
    """Modelo completo do perfil de referência do candidato."""

    elegibilidade_formacao: ElegibilidadeFormacao = Field(default_factory=ElegibilidadeFormacao)
    experiencia_portfolio: ExperienciaPortfolio = Field(default_factory=ExperienciaPortfolio)
    competencias_tecnicas: CompetenciasTecnicas = Field(default_factory=CompetenciasTecnicas)
    competencias_gerais: CompetenciasGerais = Field(default_factory=CompetenciasGerais)
    idiomas: IdiomasPerfil = Field(default_factory=IdiomasPerfil)
    logistica_preferencias: LogisticaPreferencias = Field(default_factory=LogisticaPreferencias)
    criterios_ia: CriteriosToleranciaIA = Field(default_factory=CriteriosToleranciaIA)


@dataclass
class ProfileState:
    """Resultado do carregamento do perfil com metadados de origem, hash e erros."""

    profile: UserProfile
    perfil_hash: str
    origem: str  # "arquivo" | "template" | "padrao"
    caminho: str
    salvo: bool
    erro: Optional[str] = None


def _normalize_for_hash(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _normalize_for_hash(value[k]) for k in sorted(value.keys())}
    if isinstance(value, list):
        return [_normalize_for_hash(item) for item in value]
    if isinstance(value, str):
        return _clean_str(value)
    return value


def compute_profile_hash(profile: UserProfile) -> str:
    """Calcula hash SHA-256 determinístico sobre o conteúdo normalizado do perfil."""
    normalized = _normalize_for_hash(profile.model_dump(mode="json"))
    canonical = json.dumps(normalized, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _read_yaml_profile(path: Path) -> UserProfile:
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ValueError("O arquivo de perfil YAML deve conter um mapeamento raiz.")
    return UserProfile.model_validate(data)


def load_profile(
    profile_path: Union[str, Path] = DEFAULT_PROFILE_PATH,
    example_path: Union[str, Path] = DEFAULT_PROFILE_EXAMPLE_PATH,
) -> ProfileState:
    """
    Carrega o perfil ativo (`config/perfil.yaml`) ou realiza fallback seguro para o
    template (`config/perfil.example.yaml`) / defaults sem gravar em disco.
    """
    target = Path(profile_path)
    example = Path(example_path)

    if target.is_file():
        try:
            profile = _read_yaml_profile(target)
            return ProfileState(
                profile=profile,
                perfil_hash=compute_profile_hash(profile),
                origem="arquivo",
                caminho=str(target),
                salvo=True,
            )
        except (yaml.YAMLError, ValidationError, ValueError, OSError) as exc:
            fallback = _load_template_or_default(example)
            return ProfileState(
                profile=fallback,
                perfil_hash=compute_profile_hash(fallback),
                origem="template" if example.is_file() else "padrao",
                caminho=str(target),
                salvo=False,
                erro=f"Erro ao ler perfil em '{target}': {exc}",
            )

    fallback = _load_template_or_default(example)
    return ProfileState(
        profile=fallback,
        perfil_hash=compute_profile_hash(fallback),
        origem="template" if example.is_file() else "padrao",
        caminho=str(target),
        salvo=False,
    )


def _load_template_or_default(example_path: Path) -> UserProfile:
    if example_path.is_file():
        try:
            return _read_yaml_profile(example_path)
        except Exception:
            pass
    return UserProfile()


def save_profile(
    profile: UserProfile,
    profile_path: Union[str, Path] = DEFAULT_PROFILE_PATH,
) -> str:
    """Persiste `UserProfile` em YAML UTF-8 e retorna o novo `perfil_hash`."""
    target = Path(profile_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = profile.model_dump(mode="json")
    with open(target, "w", encoding="utf-8") as f:
        yaml.safe_dump(payload, f, allow_unicode=True, sort_keys=False, default_flow_style=False)
    return compute_profile_hash(profile)
