"""Módulo gerador de relatórios diários em formato Markdown."""

from datetime import datetime
import os
from typing import List
from src.models import Vaga


class ReportGenerator:
    """Gera arquivos Markdown consolidando as novidades diárias de vagas."""

    def __init__(self, output_dir: str = "relatorios"):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    def gerar_relatorio(self, vagas: List[Vaga], data_ref: datetime = None) -> str:
        """
        Recebe lista de vagas com status NOVA e gera o arquivo relatorios/vagas_YYYY-MM-DD.md.
        Retorna o caminho do arquivo gerado.
        """
        if data_ref is None:
            data_ref = datetime.now()

        data_str = data_ref.strftime("%Y-%m-%d")
        data_formatada = data_ref.strftime("%d/%m/%Y")
        nome_arquivo = f"vagas_{data_str}.md"
        caminho_arquivo = os.path.join(self.output_dir, nome_arquivo)

        # Filtrar apenas vagas ativas/novas
        novas = [v for v in vagas if v.status == "NOVA"]
        ti_vagas = [v for v in novas if v.prioridade == 1]
        geral_vagas = [v for v in novas if v.prioridade == 2]

        linhas = [
            f"# 💼 Relatório Diário de Vagas - {data_formatada}",
            "",
            f"> Gerado automaticamente em {data_ref.strftime('%d/%m/%Y às %H:%M:%S')}.",
            "",
            "### 📊 Resumo de Oportunidades",
            f"- **Total de Vagas Novas:** {len(novas)}",
            f"- **🎯 Prioridade 1 (Banco de Dados / TI):** {len(ti_vagas)}",
            f"- **💼 Prioridade 2 (Geral > Piso Salarial):** {len(geral_vagas)}",
            "",
            "---",
            "",
            "## 🎯 Prioridade 1: Banco de Dados & TI",
            ""
        ]

        if not ti_vagas:
            linhas.append("_Nenhuma nova vaga de TI/Banco de Dados encontrada nesta execução._\n")
        else:
            linhas.append("| Título | Empresa | Localização / Modalidade | Salário | Candidatura |")
            linhas.append("| :--- | :--- | :--- | :--- | :--- |")
            for v in ti_vagas:
                loc = f"{v.localizacao or 'N/I'} ({v.modalidade or 'N/I'})"
                sal = v.salario_texto or "A combinar"
                link_md = f"[Acessar Vaga]({v.link})" if v.link else "Sem link"
                linhas.append(f"| **{v.titulo}** | {v.empresa} | {loc} | {sal} | {link_md} |")
            linhas.append("")

        linhas.extend([
            "---",
            "",
            "## 💼 Prioridade 2: Oportunidades Gerais",
            ""
        ])

        if not geral_vagas:
            linhas.append("_Nenhuma nova vaga geral encontrada nesta execução._\n")
        else:
            linhas.append("| Título | Empresa | Localização / Modalidade | Salário | Candidatura |")
            linhas.append("| :--- | :--- | :--- | :--- | :--- |")
            for v in geral_vagas:
                loc = f"{v.localizacao or 'N/I'} ({v.modalidade or 'N/I'})"
                sal = v.salario_texto or "A combinar"
                link_md = f"[Acessar Vaga]({v.link})" if v.link else "Sem link"
                linhas.append(f"| **{v.titulo}** | {v.empresa} | {loc} | {sal} | {link_md} |")
            linhas.append("")

        linhas.extend([
            "---",
            "_BuscaEmprego Automation - Criado para uso pessoal._"
        ])

        conteudo = "\n".join(linhas) + "\n"
        with open(caminho_arquivo, "w", encoding="utf-8") as f:
            f.write(conteudo)

        return caminho_arquivo

