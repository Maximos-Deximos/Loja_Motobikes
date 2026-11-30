"""API FastAPI e servidor do frontend estático da loja."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import db
from .schemas import PedidoIn

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
INDEX_HTML = STATIC_DIR / "index.html"


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.initialize()
    yield


app = FastAPI(
    title="Loja Rota 2 Motopeças",
    description=(
        "Prova de conceito de loja online de motocicletas, peças e acessórios. "
        "Sem autenticação: o foco é o catálogo, o carrinho e o controle de "
        "estoque por ledger em SQLite."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


@app.exception_handler(db.NaoEncontrado)
async def handler_nao_encontrado(_: Request, exc: db.NaoEncontrado) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(db.EstoqueInsuficiente)
async def handler_estoque(_: Request, exc: db.EstoqueInsuficiente) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(db.Conflito)
async def handler_conflito(_: Request, exc: db.Conflito) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.exception_handler(db.LojaError)
async def handler_loja(_: Request, exc: db.LojaError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.get("/", include_in_schema=False)
def pagina_inicial() -> FileResponse:
    return FileResponse(INDEX_HTML)


@app.get("/api/health", tags=["diagnóstico"])
def health() -> dict:
    resumo = db.resumo_conciliacao()
    return {
        "status": "ok",
        "banco": db.get_db_path().name,
        **resumo,
    }


@app.get("/api/categorias", tags=["catálogo"])
def categorias() -> list[dict]:
    return db.listar_categorias()


@app.get("/api/motos", tags=["catálogo"])
def motos() -> list[dict]:
    return db.listar_motos()


@app.get("/api/produtos", tags=["catálogo"])
def produtos(
    categoria: str | None = None,
    busca: str | None = None,
    moto_id: int | None = Query(default=None, gt=0),
    tipo: Literal["MOTO", "PECA", "ACESSORIO"] | None = None,
    ordenar: Literal[
        "padrao", "preco_asc", "preco_desc", "nome", "novidades"
    ] = "padrao",
    pagina: int = Query(default=1, ge=1),
    limite: int = Query(default=12, ge=1, le=48),
) -> dict:
    return db.listar_produtos(
        categoria=categoria,
        busca=busca,
        moto_id=moto_id,
        tipo=tipo,
        ordenar=ordenar,
        pagina=pagina,
        limite=limite,
    )


@app.get("/api/produtos/{produto_id}", tags=["catálogo"])
def produto(produto_id: int) -> dict:
    encontrado = db.obter_produto(produto_id)
    if encontrado is None:
        raise db.NaoEncontrado("Produto não encontrado.")
    return encontrado


@app.post("/api/pedidos", tags=["pedidos"], status_code=201)
def criar_pedido(payload: PedidoIn) -> dict:
    dados = payload.model_dump()
    return db.criar_pedido(dados["cliente"], dados["itens"])


@app.get("/api/pedidos/{pedido_id}", tags=["pedidos"])
def pedido(pedido_id: str) -> dict:
    encontrado = db.obter_pedido(pedido_id)
    if encontrado is None:
        raise db.NaoEncontrado("Pedido não encontrado.")
    return encontrado


@app.post("/api/pedidos/{pedido_id}/cancelar", tags=["pedidos"])
def cancelar_pedido(pedido_id: str) -> dict:
    return db.cancelar_pedido(pedido_id)


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
