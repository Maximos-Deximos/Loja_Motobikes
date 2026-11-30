# Rota 2 Motopeças

Loja online de demonstração para uma revenda de motocicletas, peças e acessórios. O projeto é uma prova de conceito sem autenticação: o foco está no catálogo, no carrinho e no controle de estoque por ledger em SQLite.

Construído com **FastAPI + SQLite** no backend e **HTML, CSS e JavaScript puro** no frontend, sem frameworks ou etapa de build.

## Funcionalidades

- Catálogo unificado de motos, peças e acessórios.
- Busca por nome, descrição ou SKU.
- Filtros por categoria, compatibilidade com a moto do cliente e ordenação.
- Paginação com "carregar mais".
- Detalhes do produto em modal, com ficha técnica e motos compatíveis.
- Carrinho persistido em `localStorage`, com controle de quantidade.
- Checkout simples (nome, telefone e e-mail) e confirmação com código do pedido.
- Baixa de estoque atômica na criação do pedido.
- Cancelamento de pedido com devolução do estoque.
- Ledger de movimentações (`ABERTURA`, `VENDA`, `AJUSTE`, `DEVOLUCAO`) e endpoint de diagnóstico que confere a conciliação.


## Como rodar

Requer Python 3.11 ou superior.

```bash
cd Loja_Motobikes
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Abra <http://127.0.0.1:8000>. O banco `data/loja_motobikes.db` é criado e populado automaticamente na primeira execução.

Para usar outro arquivo de banco:

```bash
MOTO_DB_PATH=data/outro_banco.db uvicorn app.main:app --reload
```

A documentação interativa da API fica em <http://127.0.0.1:8000/docs>.

## API

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/api/health` | Status do banco, integridade e conciliação do estoque |
| `GET` | `/api/categorias` | Categorias com contagem de produtos |
| `GET` | `/api/motos` | Motos disponíveis para o filtro de compatibilidade |
| `GET` | `/api/produtos` | Lista paginada com filtros |
| `GET` | `/api/produtos/{id}` | Detalhe do produto e motos compatíveis |
| `POST` | `/api/pedidos` | Cria pedido e baixa o estoque |
| `GET` | `/api/pedidos/{id}` | Consulta um pedido |
| `POST` | `/api/pedidos/{id}/cancelar` | Cancela o pedido e devolve o estoque |

Parâmetros de `GET /api/produtos`: `categoria`, `busca`, `moto_id`, `tipo` (`MOTO`, `PECA`, `ACESSORIO`), `ordenar` (`padrao`, `preco_asc`, `preco_desc`, `nome`, `novidades`), `pagina` e `limite` (1–48).

Exemplo de pedido:

```bash
curl -X POST http://127.0.0.1:8000/api/pedidos \
  -H "Content-Type: application/json" \
  -d '{
    "cliente": {
      "nome": "Ana Souza",
      "telefone": "(11) 99999-0000",
      "email": "ana@exemplo.com"
    },
    "itens": [
      { "produto_id": 1, "quantidade": 1 },
      { "produto_id": 7, "quantidade": 2 }
    ]
  }'
```

## Modelo de dados

```text
motos               → marcas e modelos usados na compatibilidade
produtos            → itens vendáveis (MOTO, PECA, ACESSORIO)
compatibilidade     → relação N:N entre motos e peças/acessórios
pedidos             → cabeçalho do pedido
pedido_itens        → itens, quantidade e preço congelado no momento da compra
movimentacoes_estoque → ledger de entradas e saídas
```

Invariante principal, herdada do pacote REV05:

```text
produtos.estoque == SUM(movimentacoes_estoque.delta_qty) por produto
```

Toda criação de pedido roda em uma única transação `BEGIN IMMEDIATE`: valida o estoque, grava o pedido e os itens, decrementa `produtos.estoque` e insere um movimento `VENDA`. O cancelamento insere um movimento `DEVOLUCAO` e recompõe o estoque. O endpoint `/api/health` retorna `conciliado: true` quando integridade, chaves estrangeiras e saldo do ledger estão corretos.

## Catálogo inicial

O seed inclui 6 motos (Honda CG 160 Fan, Biz 125, CB 300F Twister, XRE 300 Sahara; Yamaha Factor 150 e Fazer 250) e 20 itens entre freios, lubrificantes, pneus, capacetes, acessórios e peças, totalizando 26 produtos. As imagens são SVGs locais, sem dependência de serviços externos.

## Testes

```bash
pytest -q
```

Os testes cobrem catálogo, busca, filtro por moto, criação de pedido, baixa e devolução de estoque, cancelamento idempotente, erros de estoque/produto e registros no ledger.

## Limites desta prova de conceito

- Sem autenticação, autorização ou painel administrativo.
- Sem integração real de pagamento, frete ou emissão fiscal.
- Validações de segurança são mínimas, apenas o suficiente para a demonstração.
- Um único estabelecimento, sem multiusuário ou concorrência distribuída.

## Licença

MIT — consulte [LICENSE](LICENSE).

## Membros de equipe:
```text
+-----------------+
|      Nome       |
+-----------------+
| Manoel Henrique |
|  Ana Gabriela   |
| Wilton Ferreita |
| Miguel Marques  |
| Clara Beatriz   |
+-----------------+
```