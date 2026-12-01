"""Script idempotente de migração do histórico SQLite local (`vagas.db`) para PostgreSQL (Neon)."""

import argparse
import logging
import os
from typing import Dict, Optional

from src.database import DatabaseManager, _chunks
from src.utils import load_env

logger = logging.getLogger("MigrateSQLiteToPostgres")


def migrate_sqlite_to_postgres(
    sqlite_path: str = "vagas.db",
    database_url: Optional[str] = None,
    batch_size: int = 200,
    target_db: Optional[DatabaseManager] = None,
) -> Dict[str, int]:
    """
    Migra vagas, status manuais e pareceres IA de um arquivo SQLite local para PostgreSQL remoto.
    Pode ser reexecutado com segurança sem duplicar registros nem sobrescrever status manuais.
    """
    load_env()
    if target_db is None:
        resolved_url = (database_url or os.environ.get("DATABASE_URL") or "").strip()
        if not resolved_url:
            raise ValueError("DATABASE_URL não configurada. Informe --database-url ou defina DATABASE_URL no .env.")
        target_db = DatabaseManager(database_url=resolved_url)

    source_db = DatabaseManager(db_path=sqlite_path, database_url="")
    vagas_origem = source_db.listar_vagas()

    inseridas = 0
    ja_existentes = 0
    for chunk in _chunks(vagas_origem, size=max(1, batch_size)):
        res = target_db.salvar_vagas_lote(chunk)
        inseridas += res["inseridas"]
        ja_existentes += res["duplicadas"]

    return {
        "total_origem": len(vagas_origem),
        "inseridas": inseridas,
        "ja_existentes": ja_existentes,
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    parser = argparse.ArgumentParser(description="Migra vagas de vagas.db (SQLite) para PostgreSQL (Neon).")
    parser.add_argument("--sqlite", default="vagas.db", help="Caminho do banco SQLite de origem")
    parser.add_argument("--database-url", default=None, help="String de conexão PostgreSQL de destino (ou usa DATABASE_URL)")
    parser.add_argument("--batch-size", type=int, default=200, help="Tamanho de lote por transação")
    args = parser.parse_args()

    resumo = migrate_sqlite_to_postgres(
        sqlite_path=args.sqlite,
        database_url=args.database_url,
        batch_size=args.batch_size,
    )
    logger.info(
        "Migração concluída: %d lidas | %d inseridas | %d já existentes.",
        resumo["total_origem"],
        resumo["inseridas"],
        resumo["ja_existentes"],
    )


if __name__ == "__main__":
    main()
