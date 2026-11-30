"""Camada de persistência SQLite da loja.

Mantém a mesma lógica de ledger do pacote REV05: o estoque de cada produto é
a soma dos movimentos registrados em ``movimentacoes_estoque`` e toda venda
baixa o estoque na mesma transação em que grava pedido, itens e movimento.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from .seed import seed_database

BASE_DIR = Path(__file__).resolve().parent.parent
BANCO_PADRAO = BASE_DIR / "data" / "loja_motobikes.db"

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS motos (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    marca       TEXT NOT NULL,
    modelo      TEXT NOT NULL,
    ano         INTEGER NOT NULL,
    cilindrada  INTEGER NOT NULL,
    slug        TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS produtos (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    sku               TEXT NOT NULL UNIQUE,
    nome              TEXT NOT NULL,
    descricao         TEXT NOT NULL DEFAULT '',
    categoria         TEXT NOT NULL,
    tipo              TEXT NOT NULL CHECK (tipo IN ('MOTO', 'PECA', 'ACESSORIO')),
    preco_centavos    INTEGER NOT NULL CHECK (preco_centavos >= 0),
    estoque           INTEGER NOT NULL DEFAULT 0
                      CHECK (estoque >= 0 AND estoque <= 99999),
    imagem_url        TEXT NOT NULL DEFAULT '',
    moto_id           INTEGER REFERENCES motos(id) ON DELETE SET NULL,
    ativo             INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1)),
    criado_em         TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS compatibilidade (
    moto_id     INTEGER NOT NULL REFERENCES motos(id) ON DELETE CASCADE,
    produto_id  INTEGER NOT NULL REFERENCES produtos(id) ON DELETE CASCADE,
    PRIMARY KEY (moto_id, produto_id)
);

CREATE TABLE IF NOT EXISTS pedidos (
    id                TEXT PRIMARY KEY,
    cliente_nome      TEXT NOT NULL,
    cliente_telefone  TEXT NOT NULL,
    cliente_email     TEXT NOT NULL,
    total_centavos    INTEGER NOT NULL CHECK (total_centavos >= 0),
    status            TEXT NOT NULL DEFAULT 'CONFIRMADO'
                      CHECK (status IN ('CONFIRMADO', 'CANCELADO')),
    criado_em         TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS pedido_itens (
    id                       INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id                TEXT NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
    produto_id               INTEGER NOT NULL REFERENCES produtos(id) ON DELETE RESTRICT,
    quantidade               INTEGER NOT NULL CHECK (quantidade > 0),
    preco_unitario_centavos  INTEGER NOT NULL CHECK (preco_unitario_centavos >= 0),
    UNIQUE (pedido_id, produto_id)
);

CREATE TABLE IF NOT EXISTS movimentacoes_estoque (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    produto_id       INTEGER NOT NULL REFERENCES produtos(id) ON DELETE RESTRICT,
    delta_qty        INTEGER NOT NULL CHECK (delta_qty <> 0),
    tipo_movimento   TEXT NOT NULL
                     CHECK (tipo_movimento IN ('ABERTURA', 'VENDA', 'AJUSTE', 'DEVOLUCAO')),
    pedido_id        TEXT REFERENCES pedidos(id) ON DELETE RESTRICT,
    motivo           TEXT NOT NULL CHECK (length(trim(motivo)) >= 5),
    criado_em        TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (
        (tipo_movimento = 'VENDA' AND pedido_id IS NOT NULL)
        OR tipo_movimento IN ('ABERTURA', 'AJUSTE', 'DEVOLUCAO')
    )
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_abertura_produto
    ON movimentacoes_estoque(produto_id)
    WHERE tipo_movimento = 'ABERTURA';

CREATE UNIQUE INDEX IF NOT EXISTS ux_venda_pedido_produto
    ON movimentacoes_estoque(pedido_id, produto_id)
    WHERE tipo_movimento = 'VENDA';

CREATE INDEX IF NOT EXISTS ix_compat_moto
    ON compatibilidade(moto_id, produto_id);

CREATE INDEX IF NOT EXISTS ix_produtos_categoria
    ON produtos(categoria, id);

CREATE INDEX IF NOT EXISTS ix_mov_produto
    ON movimentacoes_estoque(produto_id, id);
"""

ORDENACOES = {
    "padrao": "p.id ASC",
    "preco_asc": "p.preco_centavos ASC, p.id ASC",
    "preco_desc": "p.preco_centavos DESC, p.id ASC",
    "nome": "p.nome COLLATE NOCASE ASC",
    "novidades": "p.id DESC",
}

SELECAO_PRODUTO = """
SELECT
    p.*,
    m.marca      AS moto_marca,
    m.modelo     AS moto_modelo,
    m.ano        AS moto_ano,
    m.cilindrada AS moto_cilindrada,
    m.slug       AS moto_slug,
    (SELECT COUNT(*) FROM compatibilidade c WHERE c.produto_id = p.id)
        AS total_compat
FROM produtos p
LEFT JOIN motos m ON m.id = p.moto_id
"""


class LojaError(Exception):
    """Erro de domínio que a API converte em resposta HTTP."""


class NaoEncontrado(LojaError):
    pass


class EstoqueInsuficiente(LojaError):
    pass


class Conflito(LojaError):
    pass


def get_db_path() -> Path:
    """Resolve ``MOTO_DB_PATH`` ou usa ``data/loja_motobikes.db``."""
    valor = os.environ.get("MOTO_DB_PATH", "").strip()
    if not valor:
        return BANCO_PADRAO
    caminho = Path(valor).expanduser()
    if not caminho.is_absolute():
        caminho = BASE_DIR / caminho
    return caminho


def connect(db_path: Path | str | None = None) -> sqlite3.Connection:
    caminho = Path(db_path) if db_path else get_db_path()
    caminho.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(caminho), timeout=15, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 15000")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def initialize() -> None:
    """Cria o schema e aplica o seed quando o catálogo está vazio."""
    caminho = get_db_path()
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect(caminho)) as conn:
        conn.executescript(SCHEMA)
        seed_database(conn)


# --------------------------------------------------------------------- leitura


def _produto_dict(row: sqlite3.Row) -> dict:
    moto = None
    if row["moto_id"] is not None:
        moto = {
            "id": row["moto_id"],
            "marca": row["moto_marca"],
            "modelo": row["moto_modelo"],
            "ano": row["moto_ano"],
            "cilindrada": row["moto_cilindrada"],
            "slug": row["moto_slug"],
        }
    return {
        "id": row["id"],
        "sku": row["sku"],
        "nome": row["nome"],
        "descricao": row["descricao"],
        "categoria": row["categoria"],
        "tipo": row["tipo"],
        "preco_centavos": row["preco_centavos"],
        "estoque": row["estoque"],
        "imagem_url": row["imagem_url"],
        "ativo": bool(row["ativo"]),
        "moto": moto,
        "total_compat": row["total_compat"],
    }


def listar_categorias() -> list[dict]:
    with closing(connect()) as conn:
        rows = conn.execute(
            """
            SELECT categoria, COUNT(*) AS total
            FROM produtos
            WHERE ativo = 1
            GROUP BY categoria
            ORDER BY MIN(id)
            """
        ).fetchall()
    return [dict(row) for row in rows]


def listar_motos() -> list[dict]:
    with closing(connect()) as conn:
        rows = conn.execute(
            """
            SELECT m.*, COUNT(c.produto_id) AS total_pecas
            FROM motos m
            LEFT JOIN compatibilidade c ON c.moto_id = m.id
            GROUP BY m.id
            ORDER BY m.id
            """
        ).fetchall()
    return [dict(row) for row in rows]


def listar_produtos(
    *,
    categoria: str | None = None,
    busca: str | None = None,
    moto_id: int | None = None,
    tipo: str | None = None,
    ordenar: str = "padrao",
    pagina: int = 1,
    limite: int = 12,
) -> dict:
    where = ["p.ativo = 1"]
    params: list[object] = []

    if categoria:
        where.append("p.categoria = ?")
        params.append(categoria)

    if termo := (busca or "").strip():
        where.append("(p.nome LIKE ? OR p.descricao LIKE ? OR p.sku LIKE ?)")
        like = f"%{termo}%"
        params.extend([like, like, like])

    if tipo:
        where.append("p.tipo = ?")
        params.append(tipo)

    if moto_id:
        where.append("p.tipo <> 'MOTO'")
        where.append(
            """(
                EXISTS (
                    SELECT 1 FROM compatibilidade c
                    WHERE c.produto_id = p.id AND c.moto_id = ?
                )
                OR NOT EXISTS (
                    SELECT 1 FROM compatibilidade c2 WHERE c2.produto_id = p.id
                )
            )"""
        )
        params.append(moto_id)

    clausula = " WHERE " + " AND ".join(where)
    ordenacao = ORDENACOES.get(ordenar, ORDENACOES["padrao"])
    offset = (pagina - 1) * limite

    with closing(connect()) as conn:
        total = conn.execute(
            f"SELECT COUNT(*) FROM produtos p{clausula}", params
        ).fetchone()[0]
        rows = conn.execute(
            f"{SELECAO_PRODUTO}{clausula} ORDER BY {ordenacao} LIMIT ? OFFSET ?",
            [*params, limite, offset],
        ).fetchall()

    paginas = max(1, (total + limite - 1) // limite)
    return {
        "itens": [_produto_dict(row) for row in rows],
        "total": total,
        "pagina": pagina,
        "limite": limite,
        "paginas": paginas,
    }


def obter_produto(produto_id: int) -> dict | None:
    with closing(connect()) as conn:
        row = conn.execute(
            f"{SELECAO_PRODUTO} WHERE p.id = ? AND p.ativo = 1", (produto_id,)
        ).fetchone()
        if row is None:
            return None
        compativeis = conn.execute(
            """
            SELECT m.id, m.marca, m.modelo, m.ano, m.cilindrada, m.slug
            FROM motos m
            JOIN compatibilidade c ON c.moto_id = m.id
            WHERE c.produto_id = ?
            ORDER BY m.marca, m.modelo
            """,
            (produto_id,),
        ).fetchall()

    produto = _produto_dict(row)
    produto["motos_compativeis"] = [dict(item) for item in compativeis]
    return produto


# --------------------------------------------------------------------- pedidos


def _pedido_dict(conn: sqlite3.Connection, pedido_id: str) -> dict | None:
    row = conn.execute("SELECT * FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
    if row is None:
        return None

    itens = conn.execute(
        """
        SELECT
            i.produto_id,
            i.quantidade,
            i.preco_unitario_centavos,
            p.sku,
            p.nome,
            p.categoria
        FROM pedido_itens i
        JOIN produtos p ON p.id = i.produto_id
        WHERE i.pedido_id = ?
        ORDER BY i.id
        """,
        (pedido_id,),
    ).fetchall()

    return {
        "id": row["id"],
        "cliente_nome": row["cliente_nome"],
        "cliente_telefone": row["cliente_telefone"],
        "cliente_email": row["cliente_email"],
        "total_centavos": row["total_centavos"],
        "status": row["status"],
        "criado_em": row["criado_em"],
        "itens": [
            {
                "produto_id": item["produto_id"],
                "sku": item["sku"],
                "nome": item["nome"],
                "categoria": item["categoria"],
                "quantidade": item["quantidade"],
                "preco_unitario_centavos": item["preco_unitario_centavos"],
                "subtotal_centavos": (
                    item["quantidade"] * item["preco_unitario_centavos"]
                ),
            }
            for item in itens
        ],
    }


def criar_pedido(cliente: dict, itens: list[dict]) -> dict:
    """Cria pedido e baixa estoque atomicamente, registrando movimentos VENDA."""
    quantidades: dict[int, int] = {}
    for item in itens:
        produto_id = int(item["produto_id"])
        quantidades[produto_id] = quantidades.get(produto_id, 0) + int(
            item["quantidade"]
        )

    if not quantidades:
        raise LojaError("O pedido precisa ter ao menos um item.")

    pedido_id = f"R2-{datetime.now():%Y%m%d%H%M%S}-{uuid4().hex[:4].upper()}"
    horario = datetime.now().isoformat(timespec="seconds")

    with closing(connect()) as conn:
        try:
            conn.execute("BEGIN IMMEDIATE")

            placeholders = ",".join("?" for _ in quantidades)
            rows = conn.execute(
                f"""
                SELECT id, nome, preco_centavos, estoque, ativo
                FROM produtos
                WHERE id IN ({placeholders})
                """,
                list(quantidades),
            ).fetchall()
            produtos = {int(row["id"]): row for row in rows}

            faltando = [pid for pid in quantidades if pid not in produtos]
            if faltando:
                raise NaoEncontrado(
                    "Produto não encontrado: "
                    + ", ".join(str(pid) for pid in faltando)
                )

            for produto_id, quantidade in quantidades.items():
                produto = produtos[produto_id]
                if not produto["ativo"]:
                    raise NaoEncontrado(
                        f"O produto {produto['nome']} está indisponível."
                    )
                if produto["estoque"] < quantidade:
                    raise EstoqueInsuficiente(
                        f"Estoque insuficiente para {produto['nome']}. "
                        f"Disponível: {produto['estoque']} unidade(s)."
                    )

            total = sum(
                int(produtos[pid]["preco_centavos"]) * qtd
                for pid, qtd in quantidades.items()
            )

            conn.execute(
                """
                INSERT INTO pedidos
                    (id, cliente_nome, cliente_telefone, cliente_email,
                     total_centavos, status, criado_em)
                VALUES (?, ?, ?, ?, ?, 'CONFIRMADO', ?)
                """,
                (
                    pedido_id,
                    cliente["nome"],
                    cliente["telefone"],
                    cliente["email"],
                    total,
                    horario,
                ),
            )

            for produto_id, quantidade in quantidades.items():
                produto = produtos[produto_id]
                cur = conn.execute(
                    """
                    UPDATE produtos
                    SET estoque = estoque - ?
                    WHERE id = ? AND estoque >= ?
                    """,
                    (quantidade, produto_id, quantidade),
                )
                if cur.rowcount != 1:
                    raise EstoqueInsuficiente(
                        f"Estoque insuficiente para {produto['nome']}."
                    )

                conn.execute(
                    """
                    INSERT INTO pedido_itens
                        (pedido_id, produto_id, quantidade, preco_unitario_centavos)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        pedido_id,
                        produto_id,
                        quantidade,
                        produto["preco_centavos"],
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO movimentacoes_estoque
                        (produto_id, delta_qty, tipo_movimento, pedido_id, motivo)
                    VALUES (?, ?, 'VENDA', ?, ?)
                    """,
                    (
                        produto_id,
                        -quantidade,
                        pedido_id,
                        f"venda do pedido {pedido_id}",
                    ),
                )

            conn.execute("COMMIT")
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise

        pedido = _pedido_dict(conn, pedido_id)
        if pedido is None:
            raise LojaError("Falha ao consultar o pedido recém-criado.")
        return pedido


def obter_pedido(pedido_id: str) -> dict | None:
    with closing(connect()) as conn:
        return _pedido_dict(conn, pedido_id)


def cancelar_pedido(pedido_id: str) -> dict:
    with closing(connect()) as conn:
        try:
            conn.execute("BEGIN IMMEDIATE")
            pedido = conn.execute(
                "SELECT id, status FROM pedidos WHERE id = ?", (pedido_id,)
            ).fetchone()
            if pedido is None:
                raise NaoEncontrado("Pedido não encontrado.")
            if pedido["status"] == "CANCELADO":
                raise Conflito("Este pedido já foi cancelado.")

            itens = conn.execute(
                "SELECT produto_id, quantidade FROM pedido_itens WHERE pedido_id = ?",
                (pedido_id,),
            ).fetchall()

            for item in itens:
                conn.execute(
                    "UPDATE produtos SET estoque = estoque + ? WHERE id = ?",
                    (item["quantidade"], item["produto_id"]),
                )
                conn.execute(
                    """
                    INSERT INTO movimentacoes_estoque
                        (produto_id, delta_qty, tipo_movimento, pedido_id, motivo)
                    VALUES (?, ?, 'DEVOLUCAO', ?, ?)
                    """,
                    (
                        item["produto_id"],
                        item["quantidade"],
                        pedido_id,
                        f"cancelamento do pedido {pedido_id}",
                    ),
                )

            conn.execute(
                "UPDATE pedidos SET status = 'CANCELADO' WHERE id = ?", (pedido_id,)
            )
            conn.execute("COMMIT")
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise

        pedido_atualizado = _pedido_dict(conn, pedido_id)
        if pedido_atualizado is None:
            raise LojaError("Falha ao consultar o pedido cancelado.")
        return pedido_atualizado


# ---------------------------------------------------------------- diagnóstico


def resumo_conciliacao() -> dict:
    """Confere integridade e a invariante estoque x ledger."""
    with closing(connect()) as conn:
        integridade = conn.execute("PRAGMA integrity_check").fetchone()[0]
        fk = conn.execute("PRAGMA foreign_key_check").fetchall()
        divergencias = conn.execute(
            """
            SELECT p.id, p.sku, p.estoque,
                   COALESCE(SUM(m.delta_qty), 0) AS saldo_ledger
            FROM produtos p
            LEFT JOIN movimentacoes_estoque m ON m.produto_id = p.id
            GROUP BY p.id
            HAVING p.estoque <> COALESCE(SUM(m.delta_qty), 0)
            """
        ).fetchall()
        total_produtos = conn.execute("SELECT COUNT(*) FROM produtos").fetchone()[0]

    return {
        "integridade_sqlite": integridade,
        "fk_violadas": len(fk),
        "divergencias_estoque": len(divergencias),
        "conciliado": integridade == "ok" and not fk and not divergencias,
        "total_produtos": total_produtos,
    }
