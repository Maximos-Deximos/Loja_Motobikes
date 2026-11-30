"""Testes de fumaça da loja: catálogo, pedido, estoque e ledger."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("MOTO_DB_PATH", str(tmp_path / "loja_teste.db"))
    with TestClient(app) as test_client:
        yield test_client


def test_catalogo_inicial_e_conciliacao(client):
    resposta = client.get("/")
    assert resposta.status_code == 200
    assert "Rota 2" in resposta.text

    saude = client.get("/api/health")
    assert saude.status_code == 200
    dados = saude.json()
    assert dados["status"] == "ok"
    assert dados["conciliado"] is True
    assert dados["total_produtos"] == 26

    categorias = client.get("/api/categorias").json()
    nomes = {item["categoria"] for item in categorias}
    assert {"Motocicletas", "Freios", "Pneus", "Acessórios"} <= nomes

    produtos = client.get("/api/produtos?limite=48").json()
    assert produtos["total"] == 26
    assert produtos["paginas"] == 1
    assert len(produtos["itens"]) == 26


def test_busca_e_filtro_por_moto(client):
    busca = client.get("/api/produtos?busca=pastilha").json()
    assert busca["total"] >= 1
    assert all(
        "pastilha" in item["nome"].lower() or "pastilha" in item["descricao"].lower()
        for item in busca["itens"]
    )

    motos = client.get("/api/motos").json()
    factor = next(moto for moto in motos if moto["slug"] == "factor-150")
    compativeis = client.get(f"/api/produtos?moto_id={factor['id']}&limite=48").json()
    assert compativeis["total"] >= 1
    assert all(item["tipo"] != "MOTO" for item in compativeis["itens"])
    assert any(item["sku"] == "R2-FR-001" for item in compativeis["itens"])


def test_fluxo_de_pedido_e_devolucao_de_estoque(client):
    produto = client.get("/api/produtos?busca=R2-FR-001").json()["itens"][0]
    estoque_inicial = produto["estoque"]

    payload = {
        "cliente": {
            "nome": "Ana Souza",
            "telefone": "(11) 99999-0000",
            "email": "ana@exemplo.com",
        },
        "itens": [{"produto_id": produto["id"], "quantidade": 2}],
    }
    criacao = client.post("/api/pedidos", json=payload)
    assert criacao.status_code == 201
    pedido = criacao.json()
    assert pedido["status"] == "CONFIRMADO"
    assert pedido["id"].startswith("R2-")
    assert pedido["total_centavos"] == produto["preco_centavos"] * 2
    assert len(pedido["itens"]) == 1

    depois = client.get(f"/api/produtos/{produto['id']}").json()
    assert depois["estoque"] == estoque_inicial - 2

    consulta = client.get(f"/api/pedidos/{pedido['id']}")
    assert consulta.status_code == 200
    assert consulta.json()["cliente_nome"] == "Ana Souza"

    cancelamento = client.post(f"/api/pedidos/{pedido['id']}/cancelar")
    assert cancelamento.status_code == 200
    assert cancelamento.json()["status"] == "CANCELADO"

    restaurado = client.get(f"/api/produtos/{produto['id']}").json()
    assert restaurado["estoque"] == estoque_inicial

    repetido = client.post(f"/api/pedidos/{pedido['id']}/cancelar")
    assert repetido.status_code == 409

    saude = client.get("/api/health").json()
    assert saude["conciliado"] is True
    assert saude["divergencias_estoque"] == 0


def test_estoque_insuficiente_e_produto_inexistente(client):
    produto = client.get("/api/produtos?busca=R2-MT-006").json()["itens"][0]
    payload = {
        "cliente": {
            "nome": "Bruno Lima",
            "telefone": "11988887777",
            "email": "bruno@exemplo.com",
        },
        "itens": [{"produto_id": produto["id"], "quantidade": 99}],
    }
    resposta = client.post("/api/pedidos", json=payload)
    assert resposta.status_code == 400
    assert "Estoque insuficiente" in resposta.json()["detail"]

    payload["itens"] = [{"produto_id": 999999, "quantidade": 1}]
    resposta = client.post("/api/pedidos", json=payload)
    assert resposta.status_code == 404

    saude = client.get("/api/health").json()
    assert saude["conciliado"] is True


def test_ledger_registra_venda_e_devolucao(client):
    produto = client.get("/api/produtos?busca=R2-OL-001").json()["itens"][0]

    with db.connect() as conn:
        movimentos_antes = conn.execute(
            "SELECT COUNT(*) FROM movimentacoes_estoque WHERE produto_id = ?",
            (produto["id"],),
        ).fetchone()[0]

    pedido = client.post(
        "/api/pedidos",
        json={
            "cliente": {
                "nome": "Carla Dias",
                "telefone": "11977776666",
                "email": "carla@exemplo.com",
            },
            "itens": [{"produto_id": produto["id"], "quantidade": 3}],
        },
    ).json()

    with db.connect() as conn:
        vendas = conn.execute(
            """
            SELECT delta_qty, tipo_movimento
            FROM movimentacoes_estoque
            WHERE produto_id = ? AND pedido_id = ?
            """,
            (produto["id"], pedido["id"]),
        ).fetchall()
    assert len(vendas) == 1
    assert vendas[0]["tipo_movimento"] == "VENDA"
    assert vendas[0]["delta_qty"] == -3

    client.post(f"/api/pedidos/{pedido['id']}/cancelar")

    with db.connect() as conn:
        movimentos = conn.execute(
            "SELECT COUNT(*) FROM movimentacoes_estoque WHERE produto_id = ?",
            (produto["id"],),
        ).fetchone()[0]
        devolucao = conn.execute(
            """
            SELECT delta_qty
            FROM movimentacoes_estoque
            WHERE produto_id = ? AND tipo_movimento = 'DEVOLUCAO'
            """,
            (produto["id"],),
        ).fetchone()
    assert movimentos == movimentos_antes + 2
    assert devolucao["delta_qty"] == 3
