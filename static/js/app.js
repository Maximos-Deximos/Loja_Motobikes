/* ==========================================================================
   Rota 2 Motopeças — frontend (JavaScript puro)
   ========================================================================== */

(() => {
  "use strict";

  const API = "/api";
  const CHAVE_CARRINHO = "rota2_carrinho_v1";
  const LIMITE = 12;
  const FALLBACK_IMG = "/static/img/peca-acessorio.svg";

  const estado = {
    categoria: "",
    busca: "",
    motoId: "",
    ordenar: "padrao",
    pagina: 1,
    paginas: 1,
    produtos: [],
    carregando: false,
  };

  const moeda = new Intl.NumberFormat("pt-BR", {
    style: "currency",
    currency: "BRL",
  });

  const el = {
    grid: document.getElementById("grid-produtos"),
    chips: document.getElementById("chips-categorias"),
    nav: document.getElementById("categorias-nav"),
    titulo: document.getElementById("titulo-catalogo"),
    info: document.getElementById("resultado-info"),
    busca: document.getElementById("busca"),
    formBusca: document.getElementById("form-busca"),
    filtroMoto: document.getElementById("filtro-moto"),
    ordenar: document.getElementById("ordenar"),
    carregarMais: document.getElementById("carregar-mais"),
    cartBtn: document.getElementById("abrir-carrinho"),
    cart: document.getElementById("carrinho"),
    overlay: document.getElementById("overlay"),
    fecharCart: document.getElementById("fechar-carrinho"),
    cartItens: document.getElementById("carrinho-itens"),
    cartTotal: document.getElementById("carrinho-total"),
    badge: document.getElementById("carrinho-badge"),
    formCheckout: document.getElementById("form-checkout"),
    finalizar: document.getElementById("finalizar-pedido"),
    finalizarLabel: document.getElementById("finalizar-label"),
    modal: document.getElementById("modal-produto"),
    modalConteudo: document.getElementById("modal-produto-conteudo"),
    confirmacao: document.getElementById("modal-confirmacao"),
    confirmacaoConteudo: document.getElementById("modal-confirmacao-conteudo"),
    toast: document.getElementById("toast"),
  };

  let carrinho = carregarCarrinho();
  let timerBusca = null;
  let timerToast = null;
  let requisicaoAtual = 0;
  let enviandoPedido = false;

  /* --------------------------------------------------------------- utilidades */

  function escaparHtml(valor) {
    return String(valor ?? "").replace(/[&<>"']/g, (caractere) => {
      const mapa = {
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;",
      };
      return mapa[caractere];
    });
  }

  function brl(centavos) {
    return moeda.format(Number(centavos || 0) / 100);
  }

  function textoParcelas(centavos, tipo) {
    const parcelas = tipo === "MOTO" ? 12 : 6;
    return `${parcelas}x de ${brl(centavos / parcelas)} sem juros`;
  }

  function rotuloTipo(tipo) {
    return { MOTO: "Moto", PECA: "Peça", ACESSORIO: "Acessório" }[tipo] || "Produto";
  }

  function classeTipo(tipo) {
    return { MOTO: "moto", PECA: "peca", ACESSORIO: "acessorio" }[tipo] || "peca";
  }

  async function api(caminho, opcoes = {}) {
    const resposta = await fetch(API + caminho, {
      headers: { "Content-Type": "application/json", ...(opcoes.headers || {}) },
      ...opcoes,
    });

    let dados = null;
    try {
      dados = await resposta.json();
    } catch {
      dados = null;
    }

    if (!resposta.ok) {
      const detalhe = dados && dados.detail;
      const mensagem = Array.isArray(detalhe)
        ? detalhe.map((item) => item.msg).join(" ")
        : detalhe;
      throw new Error(mensagem || "Não foi possível concluir a operação.");
    }

    return dados;
  }

  function mostrarToast(mensagem, erro = false) {
    window.clearTimeout(timerToast);
    el.toast.textContent = mensagem;
    el.toast.classList.toggle("erro", erro);
    el.toast.classList.add("visivel");
    timerToast = window.setTimeout(() => {
      el.toast.classList.remove("visivel");
    }, 3400);
  }

  function imgFallback() {
    return `onerror="this.onerror=null;this.src='${FALLBACK_IMG}'"`;
  }

  function resumoProduto(produto) {
    return {
      id: produto.id,
      nome: produto.nome,
      preco_centavos: produto.preco_centavos,
      imagem_url: produto.imagem_url,
      estoque: produto.estoque,
      tipo: produto.tipo,
      categoria: produto.categoria,
    };
  }

  /* -------------------------------------------------------------- persistência */

  function carregarCarrinho() {
    try {
      const bruto = JSON.parse(window.localStorage.getItem(CHAVE_CARRINHO) || "{}");
      if (!bruto || typeof bruto !== "object") return {};
      const limpo = {};
      for (const [id, item] of Object.entries(bruto)) {
        const produto = item && item.produto;
        const quantidade = Number(item && item.quantidade);
        if (
          produto &&
          Number.isInteger(produto.id) &&
          Number.isFinite(produto.preco_centavos) &&
          Number.isInteger(quantidade) &&
          quantidade > 0
        ) {
          limpo[id] = { produto, quantidade };
        }
      }
      return limpo;
    } catch {
      return {};
    }
  }

  function salvarCarrinho() {
    try {
      window.localStorage.setItem(CHAVE_CARRINHO, JSON.stringify(carrinho));
    } catch {
      /* Armazenamento indisponível: o carrinho continua válido na sessão. */
    }
  }

  /* ------------------------------------------------------------------- catálogo */

  async function carregarCategorias() {
    const categorias = await api("/categorias");
    const todas = categorias.reduce((soma, item) => soma + item.total, 0);
    const itens = [{ categoria: "", total: todas }, ...categorias];

    el.nav.innerHTML = itens
      .map(
        (item) => `
          <button class="nav-link ${estado.categoria === item.categoria ? "ativo" : ""}"
                  type="button" data-categoria="${escaparHtml(item.categoria)}">
            ${item.categoria ? escaparHtml(item.categoria) : "Início"}
          </button>`,
      )
      .join("");

    el.chips.innerHTML = itens
      .map(
        (item) => `
          <button class="chip ${estado.categoria === item.categoria ? "ativo" : ""}"
                  type="button" data-categoria="${escaparHtml(item.categoria)}">
            ${item.categoria ? escaparHtml(item.categoria) : "Tudo"}
            <span class="chip__qtd">${item.total}</span>
          </button>`,
      )
      .join("");
  }

  async function carregarMotos() {
    const motos = await api("/motos");
    el.filtroMoto.innerHTML = [
      '<option value="">Todas as motos</option>',
      ...motos.map(
        (moto) =>
          `<option value="${moto.id}">${escaparHtml(moto.marca)} ${escaparHtml(moto.modelo)} · ${moto.ano}</option>`,
      ),
    ].join("");
  }

  function atualizarTitulo() {
    if (estado.busca) {
      el.titulo.textContent = `Resultados para “${estado.busca}”`;
    } else if (estado.categoria) {
      el.titulo.textContent = estado.categoria;
    } else {
      el.titulo.textContent = "Todos os produtos";
    }
  }

  function atualizarAtivos() {
    document.querySelectorAll("#categorias-nav [data-categoria]").forEach((botao) => {
      botao.classList.toggle("ativo", botao.dataset.categoria === estado.categoria);
    });
    document.querySelectorAll("#chips-categorias [data-categoria]").forEach((botao) => {
      botao.classList.toggle("ativo", botao.dataset.categoria === estado.categoria);
    });
  }

  function esqueletos() {
    return Array.from({ length: 8 })
      .map(
        () => `
        <div class="esqueleto" aria-hidden="true">
          <div class="esqueleto__img"></div>
          <div class="esqueleto__linha"></div>
          <div class="esqueleto__linha esqueleto__linha--curta"></div>
        </div>`,
      )
      .join("");
  }

  function cardProduto(produto) {
    const semEstoque = produto.estoque <= 0;
    const stockClasse = semEstoque
      ? "stock-pill--out"
      : produto.estoque <= 3
        ? "stock-pill--low"
        : "";
    const stockTexto = semEstoque
      ? "Esgotado"
      : produto.estoque <= 3
        ? `Últimas ${produto.estoque} un.`
        : "Em estoque";

    let meta = "Compatível com diversos modelos";
    if (produto.moto) {
      meta = `${produto.moto.marca} ${produto.moto.modelo} · ${produto.moto.cilindrada} cc`;
    } else if (produto.total_compat) {
      meta = `Compatível com ${produto.total_compat} moto(s)`;
    }

    return `
      <article class="produto" data-id="${produto.id}">
        <button class="produto__media" type="button" data-abrir="${produto.id}"
                aria-label="Ver detalhes de ${escaparHtml(produto.nome)}">
          <img src="${escaparHtml(produto.imagem_url)}" alt="${escaparHtml(produto.nome)}"
               loading="lazy" ${imgFallback()}>
          <span class="tag tag--${classeTipo(produto.tipo)}">${rotuloTipo(produto.tipo)}</span>
          <span class="stock-pill ${stockClasse}">${stockTexto}</span>
        </button>
        <div class="produto__body">
          <p class="produto__cat">${escaparHtml(produto.categoria)}</p>
          <h3 class="produto__nome">${escaparHtml(produto.nome)}</h3>
          <p class="produto__meta">${escaparHtml(meta)}</p>
          <div class="produto__price">
            <strong>${brl(produto.preco_centavos)}</strong>
            <span>${textoParcelas(produto.preco_centavos, produto.tipo)}</span>
          </div>
          <div class="produto__actions">
            <button class="btn btn--primary btn--sm" type="button"
                    data-adicionar="${produto.id}" ${semEstoque ? "disabled" : ""}>
              Adicionar
            </button>
            <button class="btn btn--ghost btn--sm" type="button" data-abrir="${produto.id}">
              Detalhes
            </button>
          </div>
        </div>
      </article>`;
  }

  async function carregarProdutos(reset = true) {
    if (estado.carregando && !reset) return;

    const token = ++requisicaoAtual;
    estado.carregando = true;
    if (reset) {
      el.grid.innerHTML = esqueletos();
      el.carregarMais.hidden = true;
    }

    const pagina = reset ? 1 : estado.pagina + 1;
    const params = new URLSearchParams();
    if (estado.categoria) params.set("categoria", estado.categoria);
    if (estado.busca) params.set("busca", estado.busca);
    if (estado.motoId) params.set("moto_id", estado.motoId);
    params.set("ordenar", estado.ordenar);
    params.set("pagina", String(pagina));
    params.set("limite", String(LIMITE));

    try {
      const dados = await api(`/produtos?${params.toString()}`);
      if (token !== requisicaoAtual) return;

      if (reset) {
        estado.produtos = dados.itens;
        el.grid.innerHTML = dados.itens.length
          ? dados.itens.map(cardProduto).join("")
          : `<div class="vazio">
               <strong>Nenhum produto encontrado</strong>
               <p>Tente outro termo ou remova os filtros aplicados.</p>
               <p style="margin-top:14px">
                 <button class="btn btn--ghost btn--sm" type="button" data-limpar>Limpar filtros</button>
               </p>
             </div>`;
      } else {
        estado.produtos.push(...dados.itens);
        el.grid.insertAdjacentHTML("beforeend", dados.itens.map(cardProduto).join(""));
      }

      estado.pagina = dados.pagina;
      estado.paginas = dados.paginas;

      el.info.textContent = `${dados.total} ${
        dados.total === 1 ? "produto encontrado" : "produtos encontrados"
      }`;
      el.carregarMais.hidden = dados.pagina >= dados.paginas;
      atualizarTitulo();
      atualizarAtivos();
    } catch (erro) {
      if (token !== requisicaoAtual) return;
      el.grid.innerHTML = `<div class="vazio">
        <strong>Ops, algo deu errado</strong>
        <p>${escaparHtml(erro.message)}</p>
      </div>`;
      el.info.textContent = "";
      el.carregarMais.hidden = true;
      mostrarToast(erro.message, true);
    } finally {
      if (token === requisicaoAtual) estado.carregando = false;
    }
  }

  function definirCategoria(categoria, rolar = false) {
    estado.categoria = categoria;
    estado.busca = "";
    el.busca.value = "";
    atualizarAtivos();
    if (rolar) {
      document.getElementById("catalogo").scrollIntoView({ behavior: "smooth", block: "start" });
    }
    carregarProdutos(true);
  }

  function limparFiltros() {
    estado.categoria = "";
    estado.busca = "";
    estado.motoId = "";
    estado.ordenar = "padrao";
    el.busca.value = "";
    el.filtroMoto.value = "";
    el.ordenar.value = "padrao";
    atualizarAtivos();
    carregarProdutos(true);
  }

  /* -------------------------------------------------------------------- carrinho */

  function totalCarrinho() {
    return Object.values(carrinho).reduce(
      (soma, item) => soma + item.produto.preco_centavos * item.quantidade,
      0,
    );
  }

  function atualizarBadge() {
    const total = Object.values(carrinho).reduce((soma, item) => soma + item.quantidade, 0);
    el.badge.textContent = String(total);
    el.badge.setAttribute("aria-label", `${total} item(ns) no carrinho`);
  }

  function renderCarrinho() {
    const itens = Object.values(carrinho);
    atualizarBadge();
    el.cartTotal.textContent = brl(totalCarrinho());

    if (!itens.length) {
      el.cartItens.innerHTML = `
        <div class="carrinho-vazio">
          <span>🛒</span>
          <strong>Seu carrinho está vazio</strong>
          <p>Adicione motos, peças ou acessórios para começar.</p>
        </div>`;
      el.formCheckout.classList.add("escondido");
      return;
    }

    el.formCheckout.classList.remove("escondido");
    el.cartItens.innerHTML = itens
      .map(
        ({ produto, quantidade }) => `
        <div class="item-carrinho">
          <img src="${escaparHtml(produto.imagem_url)}" alt="${escaparHtml(produto.nome)}" ${imgFallback()}>
          <div class="item-carrinho__info">
            <strong>${escaparHtml(produto.nome)}</strong>
            <span>${brl(produto.preco_centavos)} cada</span>
            <small>${brl(produto.preco_centavos * quantidade)}</small>
          </div>
          <div class="item-carrinho__acoes">
            <div class="qtd" aria-label="Quantidade de ${escaparHtml(produto.nome)}">
              <button type="button" data-qtd-menos="${produto.id}" aria-label="Diminuir quantidade">−</button>
              <span>${quantidade}</span>
              <button type="button" data-qtd-mais="${produto.id}" aria-label="Aumentar quantidade">+</button>
            </div>
            <button class="remover" type="button" data-remover="${produto.id}">Remover</button>
          </div>
        </div>`,
      )
      .join("");
  }

  async function adicionarAoCarrinho(produtoId, quantidade = 1) {
    let produto = estado.produtos.find((item) => item.id === produtoId);
    if (!produto) {
      try {
        produto = await api(`/produtos/${produtoId}`);
      } catch (erro) {
        mostrarToast(erro.message, true);
        return;
      }
    }

    if (produto.estoque <= 0) {
      mostrarToast("Este produto está esgotado.", true);
      return;
    }

    const atual = carrinho[produto.id]?.quantidade || 0;
    const novaQuantidade = atual + quantidade;
    if (novaQuantidade > produto.estoque) {
      mostrarToast(
        `Só temos ${produto.estoque} unidade(s) de ${produto.nome} em estoque.`,
        true,
      );
      return;
    }

    carrinho[produto.id] = {
      produto: resumoProduto(produto),
      quantidade: novaQuantidade,
    };
    salvarCarrinho();
    renderCarrinho();
    mostrarToast(`${produto.nome} adicionado ao carrinho.`);
  }

  function alterarQuantidade(produtoId, delta) {
    const item = carrinho[produtoId];
    if (!item) return;

    const nova = item.quantidade + delta;
    if (nova <= 0) {
      delete carrinho[produtoId];
    } else if (nova > item.produto.estoque) {
      mostrarToast(`Estoque máximo disponível: ${item.produto.estoque}.`, true);
      return;
    } else {
      item.quantidade = nova;
    }

    salvarCarrinho();
    renderCarrinho();
  }

  function removerItem(produtoId) {
    delete carrinho[produtoId];
    salvarCarrinho();
    renderCarrinho();
    mostrarToast("Item removido do carrinho.");
  }

  function abrirCarrinho() {
    el.cart.classList.add("aberto");
    el.cart.setAttribute("aria-hidden", "false");
    el.overlay.hidden = false;
    document.body.classList.add("no-scroll");
    el.fecharCart.focus({ preventScroll: true });
  }

  function fecharCarrinho() {
    el.cart.classList.remove("aberto");
    el.cart.setAttribute("aria-hidden", "true");
    el.overlay.hidden = true;
    document.body.classList.remove("no-scroll");
  }

  /* ---------------------------------------------------------------------- modal */

  async function abrirModalProduto(produtoId) {
    try {
      const produto = await api(`/produtos/${produtoId}`);
      const semEstoque = produto.estoque <= 0;

      const specs = produto.moto
        ? `<div class="detalhe__specs">
             <span>${escaparHtml(produto.moto.marca)}</span>
             <span>${escaparHtml(produto.moto.modelo)}</span>
             <span>${produto.moto.ano}</span>
             <span>${produto.moto.cilindrada} cc</span>
           </div>`
        : "";

      const compativeis = produto.motos_compativeis || [];
      const compat = produto.tipo === "MOTO"
        ? ""
        : `<div class="detalhe__compat">
             <strong>Motos compatíveis</strong>
             ${
               compativeis.length
                 ? `<div class="compat-list">${compativeis
                     .map(
                       (moto) =>
                         `<span>${escaparHtml(moto.marca)} ${escaparHtml(moto.modelo)}</span>`,
                     )
                     .join("")}</div>`
                 : `<p class="muted">Produto universal: compatível com a maioria dos modelos.</p>`
             }
           </div>`;

      el.modalConteudo.innerHTML = `
        <div class="detalhe">
          <div class="detalhe__img">
            <img src="${escaparHtml(produto.imagem_url)}" alt="${escaparHtml(produto.nome)}" ${imgFallback()}>
          </div>
          <div class="detalhe__info">
            <p class="eyebrow">${escaparHtml(produto.categoria)}</p>
            <h2 id="modal-produto-titulo">${escaparHtml(produto.nome)}</h2>
            <p class="detalhe__sku">
              SKU ${escaparHtml(produto.sku)} ·
              ${semEstoque ? "esgotado" : `${produto.estoque} em estoque`}
            </p>
            <p class="detalhe__desc">${escaparHtml(produto.descricao)}</p>
            ${specs}
            <div class="detalhe__price">
              <strong>${brl(produto.preco_centavos)}</strong>
              <span>${textoParcelas(produto.preco_centavos, produto.tipo)}</span>
            </div>
            ${compat}
            <div class="detalhe__actions">
              <button class="btn btn--primary" type="button"
                      data-adicionar="${produto.id}" ${semEstoque ? "disabled" : ""}>
                ${semEstoque ? "Produto esgotado" : "Adicionar ao carrinho"}
              </button>
              <button class="btn btn--ghost" type="button" data-fechar>Continuar navegando</button>
            </div>
          </div>
        </div>`;

      el.modal.showModal();
    } catch (erro) {
      mostrarToast(erro.message, true);
    }
  }

  /* ------------------------------------------------------------------- checkout */

  function validarCheckout() {
    const nome = document.getElementById("cliente-nome");
    const telefone = document.getElementById("cliente-telefone");
    const email = document.getElementById("cliente-email");
    const campos = [nome, telefone, email];
    let valido = true;

    campos.forEach((campo) => campo.classList.remove("invalido"));

    if (nome.value.trim().length < 2) {
      nome.classList.add("invalido");
      valido = false;
    }
    if (telefone.value.replace(/\D/g, "").length < 8) {
      telefone.classList.add("invalido");
      valido = false;
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.value.trim())) {
      email.classList.add("invalido");
      valido = false;
    }

    if (!valido) {
      const primeiro = campos.find((campo) => campo.classList.contains("invalido"));
      if (primeiro) primeiro.focus();
      mostrarToast("Confira os dados de contato para finalizar.", true);
    }

    return valido;
  }

  async function finalizarPedido(evento) {
    evento.preventDefault();

    if (enviandoPedido) return;
    if (!Object.keys(carrinho).length) {
      mostrarToast("Seu carrinho está vazio.", true);
      return;
    }
    if (!validarCheckout()) return;

    enviandoPedido = true;
    el.finalizar.disabled = true;
    el.finalizarLabel.textContent = "Processando...";

    const payload = {
      cliente: {
        nome: document.getElementById("cliente-nome").value.trim(),
        telefone: document.getElementById("cliente-telefone").value.trim(),
        email: document.getElementById("cliente-email").value.trim(),
      },
      itens: Object.values(carrinho).map((item) => ({
        produto_id: item.produto.id,
        quantidade: item.quantidade,
      })),
    };

    try {
      const pedido = await api("/pedidos", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      carrinho = {};
      salvarCarrinho();
      renderCarrinho();
      el.formCheckout.reset();
      fecharCarrinho();
      mostrarConfirmacao(pedido);
      carregarProdutos(true);
    } catch (erro) {
      mostrarToast(erro.message, true);
      carregarProdutos(true);
    } finally {
      enviandoPedido = false;
      el.finalizar.disabled = false;
      el.finalizarLabel.textContent = "Finalizar pedido";
    }
  }

  function mostrarConfirmacao(pedido) {
    const totalItens = pedido.itens.reduce((soma, item) => soma + item.quantidade, 0);
    el.confirmacaoConteudo.innerHTML = `
      <div class="confirmacao">
        <div class="confirmacao__icone" aria-hidden="true">✓</div>
        <h2>Pedido confirmado!</h2>
        <p>Obrigado, ${escaparHtml(pedido.cliente_nome)}. Recebemos seu pedido.</p>
        <div class="confirmacao__codigo">${escaparHtml(pedido.id)}</div>
        <p class="confirmacao__total">${brl(pedido.total_centavos)}</p>
        <p class="confirmacao__itens">${totalItens} item(ns) · ${pedido.itens.length} produto(s)</p>
        <p>Nossa equipe entrará em contato pelo WhatsApp para combinar pagamento e entrega.</p>
        <button class="btn btn--primary" type="button" data-fechar>Continuar comprando</button>
      </div>`;
    el.confirmacao.showModal();
  }

  /* -------------------------------------------------------------------- eventos */

  el.formBusca.addEventListener("submit", (evento) => {
    evento.preventDefault();
    estado.busca = el.busca.value.trim();
    carregarProdutos(true);
  });

  el.busca.addEventListener("input", () => {
    window.clearTimeout(timerBusca);
    timerBusca = window.setTimeout(() => {
      estado.busca = el.busca.value.trim();
      carregarProdutos(true);
    }, 420);
  });

  el.filtroMoto.addEventListener("change", () => {
    estado.motoId = el.filtroMoto.value;
    if (estado.motoId && estado.categoria === "Motocicletas") {
      estado.categoria = "";
      atualizarAtivos();
    }
    carregarProdutos(true);
  });

  el.ordenar.addEventListener("change", () => {
    estado.ordenar = el.ordenar.value;
    carregarProdutos(true);
  });

  el.carregarMais.addEventListener("click", () => carregarProdutos(false));

  el.cartBtn.addEventListener("click", abrirCarrinho);
  el.fecharCart.addEventListener("click", fecharCarrinho);
  el.overlay.addEventListener("click", fecharCarrinho);

  el.formCheckout.addEventListener("submit", finalizarPedido);

  el.cartItens.addEventListener("click", (evento) => {
    const menos = evento.target.closest("[data-qtd-menos]");
    if (menos) {
      alterarQuantidade(Number(menos.dataset.qtdMenos), -1);
      return;
    }

    const mais = evento.target.closest("[data-qtd-mais]");
    if (mais) {
      alterarQuantidade(Number(mais.dataset.qtdMais), 1);
      return;
    }

    const remover = evento.target.closest("[data-remover]");
    if (remover) removerItem(Number(remover.dataset.remover));
  });

  el.grid.addEventListener("click", (evento) => {
    const abrir = evento.target.closest("[data-abrir]");
    if (abrir) abrirModalProduto(Number(abrir.dataset.abrir));
  });

  el.grid.addEventListener("click", (evento) => {
    if (evento.target.closest("[data-limpar]")) limparFiltros();
  });

  document.addEventListener("click", async (evento) => {
    const adicionar = evento.target.closest("[data-adicionar]");
    if (adicionar) {
      evento.preventDefault();
      const estavaNoModal = Boolean(adicionar.closest("dialog"));
      await adicionarAoCarrinho(Number(adicionar.dataset.adicionar));
      if (estavaNoModal && carrinho[Number(adicionar.dataset.adicionar)]) {
        el.modal.close();
      }
      return;
    }

    const fechar = evento.target.closest("[data-fechar]");
    if (fechar) {
      const dialogo = fechar.closest("dialog");
      if (dialogo) dialogo.close();
      return;
    }

    const categoria = evento.target.closest("[data-categoria]");
    if (categoria) {
      const rolar = Boolean(categoria.closest(".hero"));
      definirCategoria(categoria.dataset.categoria, rolar);
    }
  });

  [el.modal, el.confirmacao].forEach((dialogo) => {
    dialogo.addEventListener("click", (evento) => {
      if (evento.target === dialogo) dialogo.close();
    });
  });

  document.addEventListener("keydown", (evento) => {
    if (evento.key === "Escape" && el.cart.classList.contains("aberto")) {
      fecharCarrinho();
    }
  });

  document.querySelectorAll("#form-checkout input").forEach((campo) => {
    campo.addEventListener("input", () => campo.classList.remove("invalido"));
  });

  /* -------------------------------------------------------------------- inicial */

  async function iniciar() {
    renderCarrinho();
    try {
      await Promise.all([carregarCategorias(), carregarMotos()]);
    } catch (erro) {
      mostrarToast(`Falha ao carregar a loja: ${erro.message}`, true);
    }
    await carregarProdutos(true);
  }

  iniciar();
})();
