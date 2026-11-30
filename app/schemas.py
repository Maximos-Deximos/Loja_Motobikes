"""Modelos Pydantic de entrada da API."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ClienteIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    nome: str = Field(min_length=2, max_length=120)
    telefone: str = Field(min_length=8, max_length=30)
    email: str = Field(min_length=5, max_length=160)


class ItemPedidoIn(BaseModel):
    produto_id: int = Field(gt=0)
    quantidade: int = Field(ge=1, le=99)


class PedidoIn(BaseModel):
    cliente: ClienteIn
    itens: list[ItemPedidoIn] = Field(min_length=1, max_length=50)
