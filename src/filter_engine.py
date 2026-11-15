"""Motor de filtragem, eliminação e classificação de prioridades."""

import re
from typing import Dict, Any, Optional, Tuple
import yaml

from src.models import VagaRaw, Vaga
from src.salary_parser import parse_salary
from src.utils import clean_job_description, generate_hash_uid, is_vaga_encerrada, sanitize_url


class FilterEngine:
    """Avaliador de regras configuráveis para triagem de vagas."""

    def __init__(self, config_path: str = "config/filtros.yaml", config_dict: Optional[Dict[str, Any]] = None):
        if config_dict is not None:
            self.config = config_dict
        else:
            with open(config_path, "r", encoding="utf-8") as f:
                self.config = yaml.safe_load(f) or {}

        self.piso_salarial = float(self.config.get("piso_salarial_minimo", 1500.0))
        raw_max_dias = self.config.get("dias_maximos_publicacao", 60)
        self.max_dias_publicacao = int(raw_max_dias) if raw_max_dias is not None else None
        self.eliminatorios_titulo = [
            t.lower() for t in self.config.get("eliminatorios_titulo", [])
        ]
        self.eliminatorios_desc_regex = [
            re.compile(p, re.IGNORECASE) for p in self.config.get("eliminatorios_descricao_regex", [])
        ]

        # Configurações de grupos de interesse
        grupos = self.config.get("grupos_interesse", {})
        self.ti_config = grupos.get("ti_banco_dados", {})
        self.termos_ti = [t.lower() for t in self.ti_config.get("termos_chave", [])]
        self.geral_config = grupos.get("geral", {})
        self.termos_geral = [t.lower() for t in self.geral_config.get("termos_chave", [])]

        # Configurações de localização
        loc_config = self.config.get("localizacao", {})
        ti_loc = loc_config.get("ti_computacao", {})
        self.bloquear_internacional = ti_loc.get("bloquear_internacional", True)
        self.termos_internacionais = [
            t.lower() for t in ti_loc.get("termos_internacionais", [])
        ]

        geral_loc = loc_config.get("geral", {})
        self.estado_geral = (geral_loc.get("estado_permitido") or "RJ").lower()
        self.cidades_geral = [
            c.lower() for c in geral_loc.get("cidades_permitidas", [])
        ]

    def validar_localizacao(self, localizacao: Optional[str], modalidade: Optional[str], categoria: str) -> Tuple[bool, Optional[str]]:
        """
        Valida a localização conforme a categoria da vaga.
        - TI/Computação: Permite qualquer região do Brasil / Remoto, descarta exterior.
        - Geral: Restringe estritamente à cidade e região metropolitana do Rio de Janeiro.
        """
        loc_str = (localizacao or "").strip()
        loc_lower = loc_str.lower()

        # 1. Validação para TI / Computação
        if categoria == "TI_BANCO_DADOS":
            if self.bloquear_internacional and loc_lower:
                for termo in self.termos_internacionais:
                    if termo == "porto" and any(br_city in loc_lower for br_city in ["porto alegre", "porto velho", "porto seguro", "porto feliz"]):
                        continue
                    if re.search(r"\b" + re.escape(termo) + r"\b", loc_lower):
                        return False, f"Vaga de TI sediada no exterior: '{localizacao}'"
            return True, None

        # 2. Validação para Vagas Gerais (Prioridade 2)
        # Deve estar localizada no estado/região metropolitana do Rio de Janeiro
        is_rj = (
            re.search(r"\brj\b", loc_lower) is not None or
            "rio de janeiro" in loc_lower or
            any(cidade in loc_lower for cidade in self.cidades_geral)
        )

        if not is_rj:
            return False, f"Vaga geral fora da região do Rio de Janeiro: '{localizacao or 'Não informado'}'"

        return True, None

    def avaliar(self, vaga_raw: VagaRaw) -> Vaga:
        """
        Avalia uma VagaRaw e retorna uma Vaga com status 'NOVA' ou 'DESCARTADA'
        e a devida prioridade e categoria atribuídas.
        """
        clean_url = sanitize_url(vaga_raw.link)
        hash_uid = generate_hash_uid(vaga_raw.empresa, vaga_raw.titulo, clean_url or vaga_raw.id_externo)

        sal_min, sal_max, sal_texto = parse_salary(
            vaga_raw.salario_bruto_texto,
            vaga_raw.salario_min,
            vaga_raw.salario_max
        )

        titulo_lower = vaga_raw.titulo.lower()
        desc = vaga_raw.descricao or ""
        descricao_limpa = clean_job_description(vaga_raw.descricao)

        # 0. Filtro de Vagas Encerradas / Expiradas
        encerrada, motivo_encerrada = is_vaga_encerrada(
            titulo=vaga_raw.titulo,
            descricao=desc,
            data_publicacao=vaga_raw.data_publicacao,
            atributos_extras=vaga_raw.atributos_extras,
            max_dias_publicacao=self.max_dias_publicacao,
        )
        if encerrada:
            return Vaga(
                hash_uid=hash_uid,
                titulo=vaga_raw.titulo,
                empresa=vaga_raw.empresa,
                localizacao=vaga_raw.localizacao,
                modalidade=vaga_raw.modalidade,
                salario_min=sal_min,
                salario_max=sal_max,
                salario_texto=sal_texto,
                categoria="DESCARTADA",
                prioridade=99,
                link=clean_url,
                fonte=vaga_raw.fonte,
                descricao=descricao_limpa,
                data_publicacao=vaga_raw.data_publicacao,
                status="DESCARTADA",
                motivo_descarte=motivo_encerrada,
                atributos_extras=vaga_raw.atributos_extras,
            )

        # 1. Filtro Eliminatório de Título (Rígido)
        for termo in self.eliminatorios_titulo:
            if re.search(r"\b" + re.escape(termo) + r"\b", titulo_lower):
                return Vaga(
                    hash_uid=hash_uid,
                    titulo=vaga_raw.titulo,
                    empresa=vaga_raw.empresa,
                    localizacao=vaga_raw.localizacao,
                    modalidade=vaga_raw.modalidade,
                    salario_min=sal_min,
                    salario_max=sal_max,
                    salario_texto=sal_texto,
                    categoria="DESCARTADA",
                    prioridade=99,
                    link=clean_url,
                    fonte=vaga_raw.fonte,
                    data_publicacao=vaga_raw.data_publicacao,
                    status="DESCARTADA",
                    motivo_descarte=f"Título contém termo eliminatório: '{termo}'",
                    atributos_extras=vaga_raw.atributos_extras
                )

        # 2. Filtro Eliminatório de Descrição (Contextual Regex)
        if desc:
            for pattern in self.eliminatorios_desc_regex:
                match = pattern.search(desc)
                if match:
                    return Vaga(
                        hash_uid=hash_uid,
                        titulo=vaga_raw.titulo,
                        empresa=vaga_raw.empresa,
                        localizacao=vaga_raw.localizacao,
                        modalidade=vaga_raw.modalidade,
                        salario_min=sal_min,
                        salario_max=sal_max,
                        salario_texto=sal_texto,
                        categoria="DESCARTADA",
                        prioridade=99,
                        link=clean_url,
                        fonte=vaga_raw.fonte,
                        data_publicacao=vaga_raw.data_publicacao,
                        status="DESCARTADA",
                        motivo_descarte=f"Descrição contém padrão impeditivo: '{match.group(0)}'",
                        atributos_extras=vaga_raw.atributos_extras
                    )

        # 3. Validação de Piso Salarial (apenas se informado e maior que zero)
        if sal_min is not None and sal_min > 0:
            sal_referencia = sal_max if sal_max is not None else sal_min
            if sal_referencia < self.piso_salarial:
                return Vaga(
                    hash_uid=hash_uid,
                    titulo=vaga_raw.titulo,
                    empresa=vaga_raw.empresa,
                    localizacao=vaga_raw.localizacao,
                    modalidade=vaga_raw.modalidade,
                    salario_min=sal_min,
                    salario_max=sal_max,
                    salario_texto=sal_texto,
                    categoria="DESCARTADA",
                    prioridade=99,
                    link=clean_url,
                    fonte=vaga_raw.fonte,
                    data_publicacao=vaga_raw.data_publicacao,
                    status="DESCARTADA",
                    motivo_descarte=f"Salário informado (R$ {sal_referencia:.2f}) abaixo do piso mínimo de R$ {self.piso_salarial:.2f}",
                    atributos_extras=vaga_raw.atributos_extras
                )

        # 4. Classificação por Prioridade e Categoria
        texto_analise = f"{titulo_lower} {desc.lower()}"

        # Termos operacionais que NUNCA são TI (mesmo se contiverem 'banco de dados' no título)
        cargos_operacionais = [
            "motorista", "caminhão", "caminhao", "entregador", "vigilante",
            "operacional de logística", "operacional de logistica"
        ]
        is_operacional = any(term in titulo_lower for term in cargos_operacionais)

        # Termos administrativos/atendimento que não devem ser classificados como TI por menção genérica a 'dados'/'LGPD'
        cargos_administrativos = [
            "auxiliar administrativo", "assistente administrativo", "secretária", "secretaria",
            "recepcionista", "atendente", "jovem aprendiz", "telemarketing", "operador de telemarketing",
            "operador de atendimento", "sac"
        ]
        is_admin = any(adm in titulo_lower for adm in cargos_administrativos)
        tem_tech_explicito_titulo = any(
            re.search(r"\b" + re.escape(w) + r"\b", titulo_lower)
            for w in ["ti", "t.i", "software", "desenvolvedor", "dev", "programador", "dba", "sql"]
        )

        if is_operacional or (is_admin and not tem_tech_explicito_titulo):
            is_ti_db = False
        else:
            # Termos técnicos específicos (excluindo 'dados' solto)
            termos_tecnicos = [t for t in self.termos_ti if t != "dados"]
            is_ti_db = any(re.search(r"\b" + re.escape(t) + r"\b", texto_analise) for t in termos_tecnicos)
            # O termo 'dados' só classifica se constar no próprio título da vaga
            if not is_ti_db and re.search(r"\bdados\b", titulo_lower):
                is_ti_db = True

        if is_ti_db:
            categoria = "TI_BANCO_DADOS"
            prioridade = self.ti_config.get("prioridade", 1)
        else:
            categoria = "GERAL"
            prioridade = self.config.get("grupos_interesse", {}).get("geral", {}).get("prioridade", 2)

        descricao_limpa = clean_job_description(vaga_raw.descricao)

        # 5. Filtro de Localização Segmentado por Categoria
        loc_valida, motivo_loc = self.validar_localizacao(vaga_raw.localizacao, vaga_raw.modalidade, categoria)
        if not loc_valida:
            return Vaga(
                hash_uid=hash_uid,
                titulo=vaga_raw.titulo,
                empresa=vaga_raw.empresa,
                localizacao=vaga_raw.localizacao,
                modalidade=vaga_raw.modalidade,
                salario_min=sal_min,
                salario_max=sal_max,
                salario_texto=sal_texto,
                categoria="DESCARTADA",
                prioridade=99,
                link=clean_url,
                fonte=vaga_raw.fonte,
                descricao=descricao_limpa,
                data_publicacao=vaga_raw.data_publicacao,
                status="DESCARTADA",
                motivo_descarte=motivo_loc,
                atributos_extras=vaga_raw.atributos_extras
            )

        return Vaga(
            hash_uid=hash_uid,
            titulo=vaga_raw.titulo,
            empresa=vaga_raw.empresa,
            localizacao=vaga_raw.localizacao,
            modalidade=vaga_raw.modalidade,
            salario_min=sal_min,
            salario_max=sal_max,
            salario_texto=sal_texto,
            categoria=categoria,
            prioridade=prioridade,
            link=clean_url,
            fonte=vaga_raw.fonte,
            descricao=descricao_limpa,
            data_publicacao=vaga_raw.data_publicacao,
            status="NOVA",
            motivo_descarte=None,
            atributos_extras=vaga_raw.atributos_extras
        )
