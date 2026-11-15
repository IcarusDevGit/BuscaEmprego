"""Módulo de persistência compatível com SQLite local e Turso (libSQL)."""

import json
import os
import sqlite3
from typing import List, Optional
from src.models import Vaga

DDL_VAGAS = """
CREATE TABLE IF NOT EXISTS vagas (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    hash_uid         TEXT UNIQUE NOT NULL,
    titulo           TEXT NOT NULL,
    empresa          TEXT NOT NULL,
    localizacao      TEXT,
    modalidade       TEXT,
    salario_min      REAL,
    salario_max      REAL,
    salario_texto    TEXT,
    categoria        TEXT NOT NULL,
    prioridade       INTEGER NOT NULL,
    link             TEXT NOT NULL,
    fonte            TEXT NOT NULL,
    descricao        TEXT,
    data_publicacao  TEXT,
    data_coleta      TEXT DEFAULT CURRENT_TIMESTAMP,
    status           TEXT DEFAULT 'NOVA',
    motivo_descarte  TEXT,
    atributos_extras TEXT
);

CREATE INDEX IF NOT EXISTS idx_vagas_prioridade_status ON vagas(prioridade, status);
CREATE INDEX IF NOT EXISTS idx_vagas_hash ON vagas(hash_uid);
"""


class DatabaseManager:
    """Gerenciador de banco de dados híbrido (SQLite / Turso)."""

    def __init__(self, db_path: str = "vagas.db", turso_url: Optional[str] = None, turso_token: Optional[str] = None):
        self.db_path = db_path
        self.turso_url = turso_url or os.environ.get("TURSO_DATABASE_URL")
        self.turso_token = turso_token or os.environ.get("TURSO_AUTH_TOKEN")
        self._init_db()

    def _get_connection(self):
        """Retorna conexão SQLite local."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        """Executa DDL inicial idempotente e garante migração de colunas novas."""
        with self._get_connection() as conn:
            conn.executescript(DDL_VAGAS)
            colunas = {row["name"] for row in conn.execute("PRAGMA table_info(vagas)").fetchall()}
            if "descricao" not in colunas:
                conn.execute("ALTER TABLE vagas ADD COLUMN descricao TEXT")

    def salvar_vaga(self, vaga: Vaga) -> bool:
        """
        Salva uma vaga no banco ou sincroniza seu status de triagem caso já exista.
        Retorna True se foi inserida uma nova vaga, ou False se já existia (duplicata).
        """
        extras_json = json.dumps(vaga.atributos_extras, ensure_ascii=False)
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            existing = cursor.execute(
                "SELECT status, descricao FROM vagas WHERE hash_uid = ?",
                (vaga.hash_uid,)
            ).fetchone()
            if existing is None:
                sql_insert = """
                INSERT INTO vagas (
                    hash_uid, titulo, empresa, localizacao, modalidade,
                    salario_min, salario_max, salario_texto, categoria,
                    prioridade, link, fonte, descricao, data_publicacao, status,
                    motivo_descarte, atributos_extras
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """
                params = (
                    vaga.hash_uid, vaga.titulo, vaga.empresa, vaga.localizacao, vaga.modalidade,
                    vaga.salario_min, vaga.salario_max, vaga.salario_texto, vaga.categoria,
                    vaga.prioridade, vaga.link, vaga.fonte, vaga.descricao, vaga.data_publicacao,
                    vaga.status, vaga.motivo_descarte, extras_json
                )
                cursor.execute(sql_insert, params)
                return True
            else:
                # Sincroniza status/classificação caso o usuário não tenha interagido manualmente
                current_status = existing["status"]
                nova_descricao = vaga.descricao or existing["descricao"]
                if current_status not in ("CANDIDATADO", "VISTA", "FAVORITA", "DESCARTADA"):
                    cursor.execute("""
                        UPDATE vagas SET
                            categoria = ?,
                            prioridade = ?,
                            status = ?,
                            motivo_descarte = ?,
                            localizacao = ?,
                            modalidade = ?,
                            descricao = ?,
                            atributos_extras = ?
                        WHERE hash_uid = ?
                    """, (
                        vaga.categoria, vaga.prioridade, vaga.status,
                        vaga.motivo_descarte, vaga.localizacao, vaga.modalidade,
                        nova_descricao, extras_json, vaga.hash_uid
                    ))
                elif not existing["descricao"] and vaga.descricao:
                    cursor.execute(
                        "UPDATE vagas SET descricao = ? WHERE hash_uid = ?",
                        (vaga.descricao, vaga.hash_uid)
                    )
                return False

    def listar_vagas(self, status: Optional[str] = None, categoria: Optional[str] = None) -> List[Vaga]:
        """Consulta vagas com filtros opcionais de status e categoria."""
        query = "SELECT * FROM vagas WHERE 1=1"
        params = []
        if status:
            query += " AND status = ?"
            params.append(status)
        if categoria:
            query += " AND categoria = ?"
            params.append(categoria)
            
        query += " ORDER BY prioridade ASC, data_coleta DESC"

        with self._get_connection() as conn:
            cursor = conn.cursor()
            rows = cursor.execute(query, params).fetchall()
            vagas = []
            for row in rows:
                extras = json.loads(row["atributos_extras"]) if row["atributos_extras"] else {}
                vagas.append(Vaga(
                    hash_uid=row["hash_uid"],
                    titulo=row["titulo"],
                    empresa=row["empresa"],
                    localizacao=row["localizacao"],
                    modalidade=row["modalidade"],
                    salario_min=row["salario_min"],
                    salario_max=row["salario_max"],
                    salario_texto=row["salario_texto"],
                    categoria=row["categoria"],
                    prioridade=row["prioridade"],
                    link=row["link"],
                    fonte=row["fonte"],
                    descricao=row["descricao"],
                    data_publicacao=row["data_publicacao"],
                    data_coleta=row["data_coleta"],
                    status=row["status"],
                    motivo_descarte=row["motivo_descarte"],
                    atributos_extras=extras
                ))
            return vagas

    def atualizar_status(self, hash_uid: str, novo_status: str, motivo_descarte: Optional[str] = None) -> bool:
        """Atualiza o status de uma vaga (ex: NOVA, FAVORITA, CANDIDATADO, DESCARTADA)."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if motivo_descarte is not None or novo_status == "NOVA":
                cursor.execute(
                    "UPDATE vagas SET status = ?, motivo_descarte = ? WHERE hash_uid = ?",
                    (novo_status, motivo_descarte, hash_uid)
                )
            else:
                cursor.execute("UPDATE vagas SET status = ? WHERE hash_uid = ?", (novo_status, hash_uid))
            return cursor.rowcount > 0

    def atualizar_descricao(self, hash_uid: str, descricao: str) -> bool:
        """Atualiza apenas a descrição/requisitos da vaga sem alterar seu status."""
        if not descricao:
            return False
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE vagas SET descricao = ? WHERE hash_uid = ?",
                (descricao, hash_uid),
            )
            return cursor.rowcount > 0

