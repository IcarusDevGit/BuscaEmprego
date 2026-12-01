"""Serviço incremental em lotes e CLI para análise de vagas por perfil via skill de IA."""

import argparse
from datetime import datetime
import json
from pathlib import Path
import sys
from typing import Any, Dict, List, Literal, Optional, Sequence, Union
from pydantic import BaseModel, Field, field_validator

from src.database import DatabaseManager
from src.models import Vaga
from src.profile import (
    DEFAULT_PROFILE_EXAMPLE_PATH,
    DEFAULT_PROFILE_PATH,
    ProfileState,
    load_profile,
)
from src.services.description_enrichment import atualizar_descricoes_pendentes


class ProfileNotConfiguredError(ValueError):
    """Sinaliza que `config/perfil.yaml` ainda não foi salvo pelo usuário."""


class AnaliseVagaInput(BaseModel):
    """Esquema validado de um parecer de compatibilidade produzido pelo agente."""

    hash_uid: str = Field(min_length=1)
    compatibilidade: Literal["ALTA", "MEDIA", "BAIXA"]
    score: int = Field(ge=0, le=100)
    resumo: str = Field(min_length=1)
    pontos_fortes: List[str] = Field(default_factory=list)
    gaps: List[str] = Field(default_factory=list)

    @field_validator("compatibilidade", mode="before")
    @classmethod
    def _norm_comp(cls, value: Any) -> str:
        return str(value or "").strip().upper()

    @field_validator("pontos_fortes", "gaps", mode="before")
    @classmethod
    def _norm_lists(cls, value: Any) -> List[str]:
        if not value:
            return []
        return [str(item).strip() for item in value if str(item).strip()]


def _truncate_text(text: Optional[str], max_chars: int) -> str:
    raw = (text or "").strip()
    if max_chars <= 0 or len(raw) <= max_chars:
        return raw
    return raw[: max_chars - 16].rstrip() + "\n... [truncado]"


def _normalizar_tipo(tipo_oportunidade: Optional[str]) -> Optional[str]:
    if not tipo_oportunidade:
        return None
    norm = tipo_oportunidade.strip().upper()
    if norm in ("", "TODAS", "AMBOS", "ALL"):
        return None
    if norm not in ("EMPREGO", "FREELANCE"):
        raise ValueError(f"Tipo de oportunidade inválido: '{tipo_oportunidade}'")
    return norm


class AIMatchingService:
    """Orquestra seleção incremental de lotes e persistência de pareceres IA."""

    def __init__(
        self,
        db: Optional[DatabaseManager] = None,
        profile_path: Union[str, Path] = DEFAULT_PROFILE_PATH,
        example_path: Union[str, Path] = DEFAULT_PROFILE_EXAMPLE_PATH,
        report_dir: Union[str, Path] = "relatorios",
    ):
        self.db = db or DatabaseManager("vagas.db")
        self.profile_path = Path(profile_path)
        self.example_path = Path(example_path)
        self.report_dir = Path(report_dir)

    def carregar_perfil_ativo(self, usar_template: bool = False) -> ProfileState:
        """Carrega o perfil e valida que o arquivo pessoal existe salvo (salvo override)."""
        state = load_profile(profile_path=self.profile_path, example_path=self.example_path)
        if state.erro:
            raise ValueError(state.erro)
        if not state.salvo and not usar_template:
            raise ProfileNotConfiguredError(
                f"Perfil pessoal não encontrado em '{self.profile_path}'. "
                "Preencha na aba '👤 Meu Perfil' no Streamlit ou salve 'config/perfil.yaml' "
                "(ou informe --usar-template para pré-visualizar com o modelo)."
            )
        return state

    def resumo(
        self,
        tipo_oportunidade: Optional[str] = None,
        usar_template: bool = False,
    ) -> Dict[str, Any]:
        """Retorna estatísticas das vagas ativas, descrições disponíveis e pendências por perfil_hash."""
        tipo_norm = _normalizar_tipo(tipo_oportunidade)
        state = load_profile(profile_path=self.profile_path, example_path=self.example_path)
        if state.erro:
            raise ValueError(state.erro)

        vagas = self.db.listar_vagas(tipo_oportunidade=tipo_norm)
        ativas = [v for v in vagas if v.status != "DESCARTADA"]
        com_desc = [v for v in ativas if v.descricao and v.descricao.strip()]
        sem_desc = len(ativas) - len(com_desc)

        analisadas_atual = sum(1 for v in com_desc if v.ia_perfil_hash == state.perfil_hash)
        analisadas_antigo = sum(
            1 for v in com_desc if v.ia_perfil_hash and v.ia_perfil_hash != state.perfil_hash
        )
        pendentes = sum(1 for v in com_desc if v.ia_perfil_hash != state.perfil_hash)

        por_compat = {"ALTA": 0, "MEDIA": 0, "BAIXA": 0, "NAO_ANALISADA": 0}
        for v in ativas:
            comp = (v.ia_compatibilidade or "").upper()
            if comp in ("ALTA", "MEDIA", "BAIXA"):
                por_compat[comp] += 1
            else:
                por_compat["NAO_ANALISADA"] += 1

        aviso = None
        if not state.salvo and not usar_template:
            aviso = (
                f"Perfil pessoal '{self.profile_path}' ainda não salvo; "
                "preencha na aba '👤 Meu Perfil' antes de extrair lotes."
            )

        return {
            "perfil_salvo": state.salvo,
            "origem_perfil": state.origem,
            "perfil_hash": state.perfil_hash,
            "tipo_filtro": tipo_norm or "AMBOS",
            "ativas_total": len(ativas),
            "com_descricao": len(com_desc),
            "sem_descricao": sem_desc,
            "pendentes_analise": pendentes,
            "analisadas_hash_atual": analisadas_atual,
            "analisadas_hash_antigo": analisadas_antigo,
            "por_compatibilidade": por_compat,
            "aviso": aviso,
        }

    def extrair_lote(
        self,
        tipo_oportunidade: Optional[str] = None,
        limite: int = 15,
        enriquecer: bool = False,
        enriquecer_limite: int = 25,
        usar_template: bool = False,
        max_desc_chars: int = 2800,
    ) -> Dict[str, Any]:
        """Extrai lote enxuto de vagas ativas com descrição ainda não avaliadas para o perfil atual."""
        state = self.carregar_perfil_ativo(usar_template=usar_template)
        tipo_norm = _normalizar_tipo(tipo_oportunidade)

        enriquecimento_resumo = None
        if enriquecer:
            enriquecimento_resumo = atualizar_descricoes_pendentes(self.db, limite=enriquecer_limite)

        vagas = self.db.listar_vagas(tipo_oportunidade=tipo_norm)
        ativas = [v for v in vagas if v.status != "DESCARTADA"]
        sem_desc = sum(1 for v in ativas if not (v.descricao and v.descricao.strip()))

        pendentes = [
            v
            for v in ativas
            if v.descricao and v.descricao.strip() and v.ia_perfil_hash != state.perfil_hash
        ]
        # Prioriza favoritas/P1/mais recentes dentro do lote
        pendentes.sort(key=lambda v: (0 if v.status == "FAVORITA" else 1, v.prioridade, -(len(v.descricao or ""))))

        selecionadas = pendentes[: max(1, limite)]
        lote_serializado = [
            {
                "hash_uid": v.hash_uid,
                "tipo_oportunidade": v.tipo_oportunidade,
                "titulo": v.titulo,
                "empresa": v.empresa,
                "localizacao": v.localizacao,
                "modalidade": v.modalidade,
                "salario_texto": v.salario_texto,
                "categoria": v.categoria,
                "fonte": v.fonte,
                "status": v.status,
                "link": v.link,
                "data_publicacao": v.data_publicacao,
                "descricao": _truncate_text(v.descricao, max_desc_chars),
            }
            for v in selecionadas
        ]

        return {
            "perfil_hash": state.perfil_hash,
            "perfil_salvo": state.salvo,
            "origem_perfil": state.origem,
            "perfil": state.profile.model_dump(mode="json"),
            "tipo_filtro": tipo_norm or "AMBOS",
            "total_pendentes": len(pendentes),
            "sem_descricao": sem_desc,
            "retornadas_no_lote": len(lote_serializado),
            "enriquecimento": enriquecimento_resumo,
            "lote": lote_serializado,
        }

    def salvar_pareceres(
        self,
        itens: Sequence[Union[AnaliseVagaInput, Dict[str, Any]]],
        perfil_hash: Optional[str] = None,
        usar_template: bool = False,
        gerar_relatorio: bool = False,
    ) -> Dict[str, Any]:
        """Valida e grava um lote de pareceres IA no SQLite preservando o status manual."""
        if perfil_hash:
            hash_alvo = perfil_hash.strip()
        else:
            hash_alvo = self.carregar_perfil_ativo(usar_template=usar_template).perfil_hash

        validados = [
            item if isinstance(item, AnaliseVagaInput) else AnaliseVagaInput.model_validate(item)
            for item in itens
        ]

        res_lote = self.db.salvar_analises_lote(
            [p.model_dump() for p in validados],
            perfil_hash=hash_alvo,
        )
        salvos = res_lote["salvos"]
        nao_encontrados = res_lote["nao_encontrados"]

        relatorio_path = None
        if gerar_relatorio:
            relatorio_path = self.gerar_relatorio_compatibilidade(usar_template=True)

        return {
            "perfil_hash": hash_alvo,
            "recebidos": len(validados),
            "salvos": salvos,
            "nao_encontrados": nao_encontrados,
            "relatorio_path": relatorio_path,
        }

    def gerar_relatorio_compatibilidade(
        self,
        tipo_oportunidade: Optional[str] = None,
        usar_template: bool = True,
    ) -> str:
        """Gera arquivo Markdown em `relatorios/` ranqueando vagas compatíveis (ALTA e MEDIA)."""
        state = load_profile(profile_path=self.profile_path, example_path=self.example_path)
        if state.erro:
            raise ValueError(state.erro)
        if not state.salvo and not usar_template:
            raise ProfileNotConfiguredError("Perfil pessoal não configurado.")

        tipo_norm = _normalizar_tipo(tipo_oportunidade)
        vagas = self.db.listar_vagas(tipo_oportunidade=tipo_norm)
        ranqueadas: List[Vaga] = [
            v
            for v in vagas
            if v.status != "DESCARTADA" and (v.ia_compatibilidade or "") in ("ALTA", "MEDIA")
        ]
        ranqueadas.sort(key=lambda v: (0 if v.ia_compatibilidade == "ALTA" else 1, -(v.ia_score or 0)))

        self.report_dir.mkdir(parents=True, exist_ok=True)
        hoje = datetime.now().strftime("%Y-%m-%d")
        caminho = self.report_dir / f"match_{hoje}.md"

        linhas = [
            f"# 🎯 Curadoria de Vagas por Perfil IA ({hoje})",
            "",
            f"- **Perfil Hash:** `{state.perfil_hash[:12]}...` (`{state.origem}`)",
            f"- **Oportunidades compatíveis (ALTA/MÉDIA):** {len(ranqueadas)}",
            "",
        ]
        for idx, vaga in enumerate(ranqueadas, start=1):
            icone = "🟢 ALTA" if vaga.ia_compatibilidade == "ALTA" else "🟡 MÉDIA"
            desatualizada = " *(perfil anterior)*" if vaga.ia_perfil_hash != state.perfil_hash else ""
            linhas.append(
                f"### {idx}. {icone} ({vaga.ia_score or 0}/100){desatualizada} — {vaga.titulo} ({vaga.empresa})"
            )
            linhas.append(
                f"- **Tipo:** `{vaga.tipo_oportunidade}` | **Fonte:** `{vaga.fonte}` | "
                f"**Local:** {vaga.localizacao or 'Brasil'} ({vaga.modalidade or 'N/A'})"
            )
            if vaga.ia_resumo:
                linhas.append(f"- **Resumo:** {vaga.ia_resumo}")
            if vaga.ia_pontos_fortes:
                linhas.append(f"- **Pontos fortes:** {', '.join(vaga.ia_pontos_fortes)}")
            if vaga.ia_gaps:
                linhas.append(f"- **Gaps / Atenção:** {', '.join(vaga.ia_gaps)}")
            linhas.append(f"- **Link:** {vaga.link}")
            linhas.append("")

        caminho.write_text("\n".join(linhas), encoding="utf-8")
        return str(caminho)


def _configure_stdio_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except Exception:
                pass


def build_cli_parser() -> argparse.ArgumentParser:
    """Constrói parser CLI para uso pela skill `.agents/skills/analisar-vagas/`."""
    parser = argparse.ArgumentParser(
        prog="python -m src.services.ai_matching_service",
        description="Auxiliar incremental em lotes para análise de compatibilidade por perfil IA.",
    )
    subparsers = parser.add_subparsers(dest="comando", required=True)

    def _add_common_args(sub: argparse.ArgumentParser) -> None:
        sub.add_argument("--db", default="vagas.db", help="Caminho para o banco SQLite")
        sub.add_argument("--perfil", default=str(DEFAULT_PROFILE_PATH), help="Caminho de config/perfil.yaml")
        sub.add_argument("--usar-template", action="store_true", help="Permite usar config/perfil.example.yaml se o perfil pessoal não existir")

    p_resumo = subparsers.add_parser("resumo", help="Exibe contagem de vagas ativas, com descrição e pendentes de análise")
    _add_common_args(p_resumo)
    p_resumo.add_argument("--tipo", default=None, choices=["EMPREGO", "FREELANCE"], help="Filtrar tipo de oportunidade")

    p_lote = subparsers.add_parser("extrair-lote", help="Extrai lote JSON de vagas pendentes junto ao perfil ativo")
    _add_common_args(p_lote)
    p_lote.add_argument("--tipo", default=None, choices=["EMPREGO", "FREELANCE"], help="Filtrar tipo de oportunidade")
    p_lote.add_argument("--limite", type=int, default=15, help="Tamanho máximo do lote")
    p_lote.add_argument("--enriquecer", action="store_true", help="Enriquece descrições pendentes antes de montar o lote")
    p_lote.add_argument("--enriquecer-limite", type=int, default=25, help="Máximo de vagas a enriquecer quando --enriquecer estiver ativo")
    p_lote.add_argument("--max-desc-chars", type=int, default=2800, help="Limite de caracteres por descrição no lote")

    p_salvar = subparsers.add_parser("salvar-pareceres", help="Persiste pareceres IA validados a partir de JSON ou stdin")
    _add_common_args(p_salvar)
    p_salvar.add_argument("--input", required=True, help="Caminho do arquivo JSON com a lista de pareceres (ou '-' para stdin)")
    p_salvar.add_argument("--perfil-hash", default=None, help="Override opcional do perfil_hash associado")
    p_salvar.add_argument("--relatorio", action="store_true", help="Gera relatório Markdown de curadoria após salvar")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """Ponto de entrada CLI executável via `python -m src.services.ai_matching_service`."""
    _configure_stdio_utf8()
    parser = build_cli_parser()
    args = parser.parse_args(argv)

    db = DatabaseManager(args.db)
    service = AIMatchingService(db=db, profile_path=args.perfil)

    try:
        if args.comando == "resumo":
            payload = service.resumo(tipo_oportunidade=args.tipo, usar_template=args.usar_template)
        elif args.comando == "extrair-lote":
            payload = service.extrair_lote(
                tipo_oportunidade=args.tipo,
                limite=args.limite,
                enriquecer=args.enriquecer,
                enriquecer_limite=args.enriquecer_limite,
                usar_template=args.usar_template,
                max_desc_chars=args.max_desc_chars,
            )
        elif args.comando == "salvar-pareceres":
            raw_text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
            parsed = json.loads(raw_text)
            if isinstance(parsed, dict) and "pareceres" in parsed:
                parsed = parsed["pareceres"]
            if not isinstance(parsed, list):
                raise ValueError("O JSON de entrada deve ser uma lista de pareceres (ou objeto com chave 'pareceres').")
            payload = service.salvar_pareceres(
                itens=parsed,
                perfil_hash=args.perfil_hash,
                usar_template=args.usar_template,
                gerar_relatorio=args.relatorio,
            )
        else:
            parser.error(f"Comando desconhecido: {args.comando}")
            return 2

        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    except ProfileNotConfiguredError as exc:
        print(json.dumps({"erro": str(exc), "codigo": "PERFIL_NAO_CONFIGURADO"}, ensure_ascii=False), file=sys.stderr)
        return 1
    except Exception as exc:
        print(json.dumps({"erro": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
