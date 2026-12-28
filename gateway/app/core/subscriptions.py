# Inscrição de eventos: o CONSUMIDOR diz para onde vão os eventos do tenant dele.
#
# A API não guarda destino de nenhum consumidor na própria configuração. Até
# 12/2026 guardava: `EVENT_WEBHOOK_URL/SECRET` (um destino para todo tenant) e
# `SUB__<tenant>__URL/SECRET` (por tenant), variáveis de ambiente do serviço.
# Ligar, trocar ou rotacionar o destino de um sistema exigia editar a API e
# reiniciá-la, e o destino global recebia os eventos de qualquer tenant sem
# destino próprio — inclusive os de outro consumidor.
#
# Agora o consumidor se inscreve por `PUT /config/webhook-eventos`, provando a
# posse do tenant com o token `bapi_` dele. Sem inscrição, o evento não vai para
# ninguém. As variáveis antigas são ignoradas.
#
# O segredo fica em claro no banco, como já ficava no outbox (que precisa dele
# para reassinar a reentrega): quem lê este banco já lia os segredos de lá. Ele
# é gerado aqui, devolvido UMA vez, e só volta mascarado.
#
# Backend igual ao do outbox e ao da idempotência: Postgres/Supabase se houver
# DSN no ambiente; senão SQLite no mesmo arquivo do outbox.
from __future__ import annotations

import os
import secrets
import sqlite3
import threading
from datetime import UTC, datetime
from typing import Any

PREFIXO_SEGREDO = "whsec_"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS webhook_inscricao (
    tenant_id TEXT PRIMARY KEY,
    url TEXT NOT NULL,
    secret TEXT NOT NULL,
    criado_em TEXT NOT NULL,
    atualizado_em TEXT NOT NULL
)
"""


def agora() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def novo_segredo() -> str:
    return PREFIXO_SEGREDO + secrets.token_urlsafe(32)


def mascarar(segredo: str) -> str:
    """`whsec_AbCd…` — o bastante para o consumidor saber QUAL segredo está em
    uso (e conferir com o que guardou), sem que a resposta o entregue."""
    return segredo[: len(PREFIXO_SEGREDO) + 4] + "…"


class InscricaoStore:
    """Interface mínima; implementações SQLite e Postgres abaixo."""

    def buscar(self, tenant_id: str) -> dict[str, Any] | None: ...
    def gravar(self, tenant_id: str, url: str, secret: str) -> None: ...
    def remover(self, tenant_id: str) -> bool: ...


class SqliteInscricaoStore(InscricaoStore):
    def __init__(self, path: str) -> None:
        self.path = path
        with self._conn() as c:
            c.execute(_SCHEMA)

    def _conn(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.path, timeout=15)
        con.row_factory = sqlite3.Row
        return con

    def buscar(self, tenant_id):
        with self._conn() as c:
            row = c.execute("SELECT * FROM webhook_inscricao WHERE tenant_id = ?",
                            (tenant_id,)).fetchone()
        return dict(row) if row else None

    def gravar(self, tenant_id, url, secret) -> None:
        momento = agora()
        with self._conn() as c:
            c.execute(
                "INSERT INTO webhook_inscricao (tenant_id, url, secret, criado_em, atualizado_em)"
                " VALUES (?, ?, ?, ?, ?) ON CONFLICT (tenant_id) DO UPDATE SET"
                " url = excluded.url, secret = excluded.secret, atualizado_em = excluded.atualizado_em",
                (tenant_id, url, secret, momento, momento))

    def remover(self, tenant_id) -> bool:
        with self._conn() as c:
            return c.execute("DELETE FROM webhook_inscricao WHERE tenant_id = ?",
                             (tenant_id,)).rowcount > 0


class PostgresInscricaoStore(InscricaoStore):
    def __init__(self, dsn: str, schema: str | None = None) -> None:
        self.dsn = dsn
        self.schema = schema or os.environ.get("DB_SCHEMA", "boleto_api")
        self.tabela = f"{self.schema}.webhook_inscricao"
        with self._conn() as c:
            c.execute(f"CREATE SCHEMA IF NOT EXISTS {self.schema}")
            c.execute(_SCHEMA.replace("webhook_inscricao", self.tabela, 1))

    def _conn(self):
        import psycopg

        return psycopg.connect(self.dsn, autocommit=True)

    def buscar(self, tenant_id):
        with self._conn() as c:
            row = c.execute(
                f"SELECT tenant_id, url, secret, criado_em, atualizado_em FROM {self.tabela}"
                " WHERE tenant_id = %s", (tenant_id,)).fetchone()
        if not row:
            return None
        return dict(zip(("tenant_id", "url", "secret", "criado_em", "atualizado_em"), row))

    def gravar(self, tenant_id, url, secret) -> None:
        momento = agora()
        with self._conn() as c:
            c.execute(
                f"INSERT INTO {self.tabela} (tenant_id, url, secret, criado_em, atualizado_em)"
                " VALUES (%s, %s, %s, %s, %s) ON CONFLICT (tenant_id) DO UPDATE SET"
                " url = EXCLUDED.url, secret = EXCLUDED.secret, atualizado_em = EXCLUDED.atualizado_em",
                (tenant_id, url, secret, momento, momento))

    def remover(self, tenant_id) -> bool:
        with self._conn() as c:
            return c.execute(f"DELETE FROM {self.tabela} WHERE tenant_id = %s",
                             (tenant_id,)).rowcount > 0


_instancia: InscricaoStore | None = None
_lock = threading.Lock()


def get_inscricoes() -> InscricaoStore:
    global _instancia
    with _lock:
        if _instancia is None:
            dsn = os.environ.get("SUPABASE_DB_URL") or os.environ.get("DATABASE_URL")
            _instancia = PostgresInscricaoStore(dsn) if dsn else SqliteInscricaoStore(
                os.environ.get("OUTBOX_DB_PATH")
                or os.environ.get("CREDENTIAL_DB_PATH", "credentials.db"))
        return _instancia


def reset_inscricoes() -> None:
    """Descarta o singleton — para os testes trocarem de banco entre casos."""
    global _instancia
    with _lock:
        _instancia = None


def resolve_callback(tenant_id: str | None) -> tuple[str, str] | None:
    """(url, secret) inscritos pelo consumidor do tenant, ou None.

    Sem inscrição não há destino: o evento não vai para ninguém, em vez de ir
    para o consumidor de outro tenant."""
    if not tenant_id:
        return None
    inscricao = get_inscricoes().buscar(tenant_id)
    return (inscricao["url"], inscricao["secret"]) if inscricao else None
