"""Dados iniciais da loja (catálogo, compatibilidades e saldo de abertura).

O seed é aplicado apenas quando o banco está vazio. Toda entrada de estoque
gera um movimento ``ABERTURA`` para manter a invariante do ledger:

    produtos.estoque == SUM(movimentacoes_estoque.delta_qty)
"""

from __future__ import annotations

import sqlite3

MOTOS = [
    {
        "marca": "Honda",
        "modelo": "CG 160 Fan",
        "ano": 2025,
        "cilindrada": 160,
        "slug": "cg-160-fan",
    },
    {
        "marca": "Honda",
        "modelo": "Biz 125",
        "ano": 2025,
        "cilindrada": 125,
        "slug": "biz-125",
    },
    {
        "marca": "Honda",
        "modelo": "CB 300F Twister",
        "ano": 2025,
        "cilindrada": 300,
        "slug": "cb-300f-twister",
    },
    {
        "marca": "Yamaha",
        "modelo": "Factor 150",
        "ano": 2025,
        "cilindrada": 150,
        "slug": "factor-150",
    },
    {
        "marca": "Yamaha",
        "modelo": "Fazer 250",
        "ano": 2025,
        "cilindrada": 250,
        "slug": "fazer-250",
    },
    {
        "marca": "Honda",
        "modelo": "XRE 300 Sahara",
        "ano": 2025,
        "cilindrada": 300,
        "slug": "xre-300-sahara",
    },
]

PRODUTOS = [
    # ------------------------------------------------------------------ motos
    {
        "sku": "R2-MT-001",
        "nome": "Honda CG 160 Fan 2025",
        "categoria": "Motocicletas",
        "tipo": "MOTO",
        "preco_centavos": 1_649_000,
        "estoque": 4,
        "imagem": "/static/img/moto-cg160.svg",
        "moto": "cg-160-fan",
        "compat": [],
        "descricao": (
            "A companheira de todo dia. Motor 160cc flex, partida elétrica, "
            "freios CBS e painel digital. Econômica, resistente e com a maior "
            "rede de assistência do país."
        ),
    },
    {
        "sku": "R2-MT-002",
        "nome": "Honda Biz 125 2025",
        "categoria": "Motocicletas",
        "tipo": "MOTO",
        "preco_centavos": 1_529_000,
        "estoque": 3,
        "imagem": "/static/img/moto-biz125.svg",
        "moto": "biz-125",
        "compat": [],
        "descricao": (
            "Ágil no trânsito e econômica no dia a dia. Motor 125cc, rodas de "
            "liga leve, freio a disco dianteiro e assento confortável para o "
            "passageiro."
        ),
    },
    {
        "sku": "R2-MT-003",
        "nome": "Honda CB 300F Twister 2025",
        "categoria": "Motocicletas",
        "tipo": "MOTO",
        "preco_centavos": 2_799_000,
        "estoque": 2,
        "imagem": "/static/img/moto-cb300f.svg",
        "moto": "cb-300f-twister",
        "compat": [],
        "descricao": (
            "Esportividade de rua com motor 300cc, ABS de dois canais, "
            "iluminação full LED e suspensão invertida. Diversão garantida em "
            "cada acelerada."
        ),
    },
    {
        "sku": "R2-MT-004",
        "nome": "Yamaha Factor 150 2025",
        "categoria": "Motocicletas",
        "tipo": "MOTO",
        "preco_centavos": 1_749_000,
        "estoque": 3,
        "imagem": "/static/img/moto-factor150.svg",
        "moto": "factor-150",
        "compat": [],
        "descricao": (
            "Design moderno, motor 150cc com injeção eletrônica e excelente "
            "consumo. Ideal para quem busca praticidade sem abrir mão do estilo."
        ),
    },
    {
        "sku": "R2-MT-005",
        "nome": "Yamaha Fazer 250 2025",
        "categoria": "Motocicletas",
        "tipo": "MOTO",
        "preco_centavos": 2_499_000,
        "estoque": 2,
        "imagem": "/static/img/moto-fazer250.svg",
        "moto": "fazer-250",
        "compat": [],
        "descricao": (
            "Naked urbana com motor 250cc, freios ABS, para-brisa esportivo e "
            "painel digital. Potência na medida para a cidade e a estrada."
        ),
    },
    {
        "sku": "R2-MT-006",
        "nome": "Honda XRE 300 Sahara 2025",
        "categoria": "Motocicletas",
        "tipo": "MOTO",
        "preco_centavos": 3_299_000,
        "estoque": 1,
        "imagem": "/static/img/moto-xre300.svg",
        "moto": "xre-300-sahara",
        "compat": [],
        "descricao": (
            "Aventureira de verdade: motor 300cc, suspensões de longo curso, "
            "ABS e rodas raiadas. Pronta para encarar qualquer caminho."
        ),
    },
    # ----------------------------------------------------------------- freios
    {
        "sku": "R2-FR-001",
        "nome": "Pastilha de freio dianteira sinterizada",
        "categoria": "Freios",
        "tipo": "PECA",
        "preco_centavos": 8_990,
        "estoque": 25,
        "imagem": "/static/img/peca-freio.svg",
        "moto": None,
        "compat": ["cg-160-fan", "factor-150"],
        "descricao": (
            "Pastilha sinterizada de alta performance, com excelente "
            "resistência ao calor e frenagem constante em uso urbano e rodoviário."
        ),
    },
    {
        "sku": "R2-FR-002",
        "nome": "Disco de freio ventilado 240 mm",
        "categoria": "Freios",
        "tipo": "PECA",
        "preco_centavos": 24_990,
        "estoque": 10,
        "imagem": "/static/img/peca-freio.svg",
        "moto": None,
        "compat": ["cb-300f-twister", "xre-300-sahara"],
        "descricao": (
            "Disco em aço inox com furação de alívio térmico. Menor risco de "
            "fadiga e frenagem mais previsível em trechos longos."
        ),
    },
    {
        "sku": "R2-FR-003",
        "nome": "Lona de freio traseira",
        "categoria": "Freios",
        "tipo": "PECA",
        "preco_centavos": 4_590,
        "estoque": 18,
        "imagem": "/static/img/peca-freio.svg",
        "moto": None,
        "compat": ["biz-125", "cg-160-fan"],
        "descricao": (
            "Lona de freio traseiro com composto de alta durabilidade. "
            "Acabamento preciso e encaixe direto no cubo original."
        ),
    },
    # ------------------------------------------------------ óleos e limpeza
    {
        "sku": "R2-OL-001",
        "nome": "Óleo motor 10W30 semissintético 1 L",
        "categoria": "Óleos e Lubrificantes",
        "tipo": "PECA",
        "preco_centavos": 5_490,
        "estoque": 40,
        "imagem": "/static/img/peca-oleo.svg",
        "moto": None,
        "compat": [],
        "descricao": (
            "Lubrificante semissintético para motores de quatro tempos. "
            "Proteção contra desgaste, partida a frio facilitada e troca "
            "recomendada a cada 3.000 km."
        ),
    },
    {
        "sku": "R2-OL-002",
        "nome": "Óleo motor 20W50 mineral 1 L",
        "categoria": "Óleos e Lubrificantes",
        "tipo": "PECA",
        "preco_centavos": 3_990,
        "estoque": 30,
        "imagem": "/static/img/peca-oleo.svg",
        "moto": None,
        "compat": ["factor-150", "fazer-250", "xre-300-sahara"],
        "descricao": (
            "Óleo mineral indicado para motores com maior quilometragem. "
            "Estabilidade térmica e proteção consistente no trânsito urbano."
        ),
    },
    {
        "sku": "R2-OL-003",
        "nome": "Kit limpeza e lubrificação de corrente",
        "categoria": "Óleos e Lubrificantes",
        "tipo": "ACESSORIO",
        "preco_centavos": 6_990,
        "estoque": 22,
        "imagem": "/static/img/peca-oleo.svg",
        "moto": None,
        "compat": [],
        "descricao": (
            "Kit com desengraxante, escova de três faces e lubrificante "
            "sintético. Mantém a relação limpa, silenciosa e durável."
        ),
    },
    # ------------------------------------------------------------------ pneus
    {
        "sku": "R2-PN-001",
        "nome": "Pneu dianteiro 80/100-18",
        "categoria": "Pneus",
        "tipo": "PECA",
        "preco_centavos": 18_990,
        "estoque": 12,
        "imagem": "/static/img/peca-pneu.svg",
        "moto": None,
        "compat": ["cg-160-fan", "factor-150"],
        "descricao": (
            "Pneu dianteiro com desenho direcional e composto de alta "
            "aderência. Bom escoamento de água e estabilidade em curvas."
        ),
    },
    {
        "sku": "R2-PN-002",
        "nome": "Pneu traseiro 90/90-18",
        "categoria": "Pneus",
        "tipo": "PECA",
        "preco_centavos": 21_990,
        "estoque": 9,
        "imagem": "/static/img/peca-pneu.svg",
        "moto": None,
        "compat": ["cg-160-fan", "biz-125", "factor-150"],
        "descricao": (
            "Pneu traseiro reforçado para uso urbano intenso. Sulcos profundos "
            "e banda de rodagem resistente à abrasão."
        ),
    },
    {
        "sku": "R2-PN-003",
        "nome": "Pneu traseiro 120/80-17",
        "categoria": "Pneus",
        "tipo": "PECA",
        "preco_centavos": 34_990,
        "estoque": 6,
        "imagem": "/static/img/peca-pneu.svg",
        "moto": None,
        "compat": ["cb-300f-twister", "fazer-250"],
        "descricao": (
            "Pneu esportivo de perfil baixo, desenvolvido para motos naked. "
            "Aderência em curvas e conforto em percursos mistos."
        ),
    },
    # --------------------------------------------------------------- capacetes
    {
        "sku": "R2-CP-001",
        "nome": "Capacete aberto New Atomic",
        "categoria": "Capacetes",
        "tipo": "ACESSORIO",
        "preco_centavos": 23_990,
        "estoque": 14,
        "imagem": "/static/img/peca-capacete.svg",
        "moto": None,
        "compat": [],
        "descricao": (
            "Capacete aberto com casco de policarbonato, forração removível e "
            "viseira incolor. Certificado para uso urbano diário."
        ),
    },
    {
        "sku": "R2-CP-002",
        "nome": "Capacete fechado LS2 Rapid",
        "categoria": "Capacetes",
        "tipo": "ACESSORIO",
        "preco_centavos": 54_990,
        "estoque": 7,
        "imagem": "/static/img/peca-capacete.svg",
        "moto": None,
        "compat": [],
        "descricao": (
            "Capacete fechado com viseira antiembaçante, entradas de ar e "
            "fecho de engate rápido. Proteção e conforto para o dia a dia."
        ),
    },
    # -------------------------------------------------------------- acessórios
    {
        "sku": "R2-AC-001",
        "nome": "Baú 34 L com espelho",
        "categoria": "Acessórios",
        "tipo": "ACESSORIO",
        "preco_centavos": 32_990,
        "estoque": 8,
        "imagem": "/static/img/peca-acessorio.svg",
        "moto": None,
        "compat": [],
        "descricao": (
            "Baú rígido de 34 litros com refletores, trava com chave e base "
            "universal. Espaço de sobra para capacete e compras."
        ),
    },
    {
        "sku": "R2-AC-002",
        "nome": "Par de retrovisores esportivos",
        "categoria": "Acessórios",
        "tipo": "ACESSORIO",
        "preco_centavos": 7_990,
        "estoque": 20,
        "imagem": "/static/img/peca-acessorio.svg",
        "moto": None,
        "compat": [],
        "descricao": (
            "Retrovisores com haste em alumínio e espelho convexo. Visual "
            "esportivo e ampla visão traseira."
        ),
    },
    {
        "sku": "R2-AC-003",
        "nome": "Protetor de motor em aço",
        "categoria": "Acessórios",
        "tipo": "ACESSORIO",
        "preco_centavos": 24_990,
        "estoque": 5,
        "imagem": "/static/img/peca-acessorio.svg",
        "moto": None,
        "compat": ["cg-160-fan", "xre-300-sahara"],
        "descricao": (
            "Proteção tubular em aço com pintura eletrostática. Defende o "
            "cárter e as laterais em trilhas leves e vias irregulares."
        ),
    },
    {
        "sku": "R2-AC-004",
        "nome": "Suporte de celular com carregador USB",
        "categoria": "Acessórios",
        "tipo": "ACESSORIO",
        "preco_centavos": 12_990,
        "estoque": 15,
        "imagem": "/static/img/peca-acessorio.svg",
        "moto": None,
        "compat": [],
        "descricao": (
            "Suporte articulado com trava de segurança e saída USB de 2 A. "
            "Ideal para usar GPS e manter o celular carregado."
        ),
    },
    {
        "sku": "R2-AC-005",
        "nome": "Alarme antifurto com controle",
        "categoria": "Acessórios",
        "tipo": "ACESSORIO",
        "preco_centavos": 15_990,
        "estoque": 11,
        "imagem": "/static/img/peca-acessorio.svg",
        "moto": None,
        "compat": [],
        "descricao": (
            "Alarme com sensor de movimento, sirene de 110 dB e dois controles "
            "remotos. Instalação simples e baixo consumo."
        ),
    },
    {
        "sku": "R2-AC-006",
        "nome": "Manopla esportiva em alumínio",
        "categoria": "Acessórios",
        "tipo": "ACESSORIO",
        "preco_centavos": 5_990,
        "estoque": 25,
        "imagem": "/static/img/peca-acessorio.svg",
        "moto": None,
        "compat": [],
        "descricao": (
            "Par de manoplas com núcleo em alumínio e grip emborrachado. "
            "Mais firmeza e conforto no comando do acelerador."
        ),
    },
    # ------------------------------------------------------------------ peças
    {
        "sku": "R2-PC-001",
        "nome": "Kit relação e transmissão",
        "categoria": "Peças",
        "tipo": "PECA",
        "preco_centavos": 18_990,
        "estoque": 10,
        "imagem": "/static/img/peca-transmissao.svg",
        "moto": None,
        "compat": ["cg-160-fan", "factor-150"],
        "descricao": (
            "Kit completo com corrente, coroa e pinhão. Aço temperado e "
            "tratamento anticorrosivo para maior vida útil."
        ),
    },
    {
        "sku": "R2-PC-002",
        "nome": "Filtro de ar esportivo",
        "categoria": "Peças",
        "tipo": "PECA",
        "preco_centavos": 8_990,
        "estoque": 16,
        "imagem": "/static/img/peca-filtro.svg",
        "moto": None,
        "compat": [],
        "descricao": (
            "Elemento filtrante lavável e reutilizável. Melhora o fluxo de ar "
            "sem abrir mão da filtragem das impurezas."
        ),
    },
    {
        "sku": "R2-PC-003",
        "nome": "Vela de ignição iridium",
        "categoria": "Peças",
        "tipo": "PECA",
        "preco_centavos": 4_990,
        "estoque": 35,
        "imagem": "/static/img/peca-vela.svg",
        "moto": None,
        "compat": [],
        "descricao": (
            "Eletrodo central de irídio para centelha mais estável. Partida "
            "fácil, marcha lenta regular e maior durabilidade."
        ),
    },
]


def seed_database(conn: sqlite3.Connection) -> None:
    """Popula o catálogo e registra o saldo de abertura no ledger."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        total = conn.execute("SELECT COUNT(*) FROM produtos").fetchone()[0]
        if total:
            conn.execute("COMMIT")
            return

        moto_ids: dict[str, int] = {}
        for moto in MOTOS:
            cur = conn.execute(
                """
                INSERT INTO motos (marca, modelo, ano, cilindrada, slug)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    moto["marca"],
                    moto["modelo"],
                    moto["ano"],
                    moto["cilindrada"],
                    moto["slug"],
                ),
            )
            moto_ids[moto["slug"]] = int(cur.lastrowid)

        for produto in PRODUTOS:
            moto_id = moto_ids.get(produto["moto"]) if produto["moto"] else None
            cur = conn.execute(
                """
                INSERT INTO produtos
                    (sku, nome, descricao, categoria, tipo, preco_centavos,
                     estoque, imagem_url, moto_id, ativo)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    produto["sku"],
                    produto["nome"],
                    produto["descricao"],
                    produto["categoria"],
                    produto["tipo"],
                    produto["preco_centavos"],
                    produto["estoque"],
                    produto["imagem"],
                    moto_id,
                ),
            )
            produto_id = int(cur.lastrowid)

            for slug in produto["compat"]:
                conn.execute(
                    "INSERT INTO compatibilidade (moto_id, produto_id) VALUES (?, ?)",
                    (moto_ids[slug], produto_id),
                )

            if produto["estoque"] > 0:
                conn.execute(
                    """
                    INSERT INTO movimentacoes_estoque
                        (produto_id, delta_qty, tipo_movimento, motivo)
                    VALUES (?, ?, 'ABERTURA', ?)
                    """,
                    (produto_id, produto["estoque"], "saldo de abertura do catálogo"),
                )

        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
