/**
 * @file Liga o núcleo da escolha à inicial e à lista completa, e abre o bloco que a âncora aponta.
 *
 * O que esconde as falhas é a folha de estilo, pelo `data-escolha` do <html>; aqui só mudam os
 * botões, as contagens, as frases e os estados vazios. Tudo vem em atributos da página, com os
 * mesmos nomes nos dois idiomas.
 */

import { criarEscolha, frase, passa, preencher, somar } from "./escolha.js";

// ---------------------------------------------------------------------------
// ESTADO DA PÁGINA
// ---------------------------------------------------------------------------

// O nome de cada tecnologia, pelo código e na ordem do registro: os mesmos que preparo.js usou.
const NOMES = JSON.parse(document.querySelector("[data-nomes]").dataset.nomes);
const CODIGOS = Object.keys(NOMES);

const escolha = criarEscolha(() => localStorage, CODIGOS);

// Como cada texto veio na página: é o de quem não marcou nada.
const originais = new Map();

// ---------------------------------------------------------------------------
// AUXILIARES
// ---------------------------------------------------------------------------

/**
 * Escreve um texto, ou devolve o que veio na página.
 *
 * O texto igual não é escrito de novo, para o leitor de tela não anunciar o que não mudou.
 *
 * @param {Element} elemento - O elemento.
 * @param {string | null} texto - O texto; ``null`` devolve o original.
 * @returns {void}
 */
const escrever = (elemento, texto) => {
  if (!originais.has(elemento)) {
    originais.set(elemento, elemento.textContent);
  }
  const novo = texto ?? originais.get(elemento);
  if (elemento.textContent !== novo) {
    elemento.textContent = novo;
  }
};

/**
 * Faz na hora: ao abrir a página, antes da primeira pintura.
 *
 * @param {() => void} fazer - O que fazer.
 * @returns {void}
 */
const agora = (fazer) => fazer();

/**
 * Faz depois de a página ser pintada com o filtro novo.
 *
 * O leitor de tela perde a frase que muda no mesmo quadro em que boa parte da lista some ou volta.
 *
 * @param {() => void} fazer - O que fazer.
 * @returns {void}
 */
const depoisDeFiltrar = (fazer) => {
  requestAnimationFrame(() => requestAnimationFrame(fazer));
};

/**
 * Diz à folha de estilo o que mostrar.
 *
 * @param {string[]} codigos - Os códigos à vista; nenhum tira o filtro.
 * @returns {void}
 */
const mostrarSo = (codigos) => {
  const raiz = document.documentElement;
  if (codigos.length > 0) {
    raiz.dataset.escolha = codigos.join(" ");
  } else {
    delete raiz.dataset.escolha;
  }
};

/**
 * Conta as falhas de um trecho da página que aparecem e acerta o estado vazio dele.
 *
 * @param {Element} trecho - A semana, ou o mês.
 * @param {string[]} codigos - Os códigos à vista; nenhum vale por todos.
 * @returns {number} Quantas aparecem.
 */
const contar = (trecho, codigos) => {
  const falhas = [...trecho.querySelectorAll("[data-tec]")];
  const quantas = falhas.filter((falha) => passa(falha.dataset.tec.split(" "), codigos)).length;
  for (const vazia of trecho.querySelectorAll("[data-vazia]")) {
    vazia.hidden = quantas > 0;
  }
  return quantas;
};

/**
 * Junta os nomes das tecnologias marcadas.
 *
 * @returns {string} Os nomes, separados por vírgula.
 */
const nomesDasMarcadas = () =>
  escolha
    .atual()
    .map((codigo) => NOMES[codigo])
    .join(", ");

// ---------------------------------------------------------------------------
// INICIAL
// O registro é o seletor: cada linha tem um botão, que só existe com script (RF-04).
// ---------------------------------------------------------------------------

/**
 * Prepara a inicial.
 *
 * @param {HTMLElement} lista - A lista das semanas.
 * @returns {(quando?: (fazer: () => void) => void) => void} O que aplica a escolha à página;
 *   `quando` diz em que momento muda a frase que o leitor de tela anuncia.
 */
const prepararInicial = (lista) => {
  const botoes = [...document.querySelectorAll("[data-tecnologia]")];
  const resposta = lista.querySelector("[data-resposta]");
  const apoio = lista.querySelector("[data-apoio]");
  // Sem falha anterior às semanas da lista, a ligação não existe.
  const anteriores = lista.querySelector("[data-anteriores]");

  const aplicar = (quando = depoisDeFiltrar) => {
    const marcadas = escolha.atual();
    const ha = marcadas.length > 0;
    const soma = somar(lista.dataset.contagens, marcadas);
    const tecnologias = nomesDasMarcadas();
    mostrarSo(marcadas);
    for (const botao of botoes) {
      botao.setAttribute("aria-pressed", String(marcadas.includes(botao.dataset.tecnologia)));
    }
    quando(() => escrever(resposta, ha ? frase(resposta.dataset, soma.semana) : null));
    escrever(apoio, ha ? frase(apoio.dataset, soma.periodo, { tecnologias }) : null);
    for (const semana of lista.querySelectorAll(".da-semana")) {
      contar(semana, marcadas);
    }
    if (anteriores) {
      anteriores.hidden = soma.anteriores === 0;
      escrever(anteriores.querySelector("a"), frase(anteriores.dataset, soma.anteriores));
    }
  };

  for (const botao of botoes) {
    botao.addEventListener("click", () => {
      escolha.alternar(botao.dataset.tecnologia);
      aplicar();
    });
  }
  document.querySelector("[data-limpar]").addEventListener("click", () => {
    escolha.limpar();
    aplicar();
  });
  return aplicar;
};

// ---------------------------------------------------------------------------
// LISTA COMPLETA
// A faixa da escolha, que a folha de estilo só mostra quando há uma (RF-11).
// ---------------------------------------------------------------------------

/**
 * Prepara a lista completa.
 *
 * @param {HTMLElement} faixa - A faixa da escolha.
 * @returns {(quando?: (fazer: () => void) => void) => void} O que aplica a escolha à página;
 *   `quando` diz em que momento muda a frase que o leitor de tela anuncia.
 */
const prepararLista = (faixa) => {
  const meses = [...document.querySelectorAll(".dobra")];
  const tracos = document.querySelector("[data-tracos]").dataset.tracos.split("|");
  const botao = faixa.querySelector("[data-trocar]");
  const anunciados = [faixa.querySelector("[data-estado]"), faixa.querySelector("[data-apoio]")];
  // "Ver todas" vale só para a página aberta: a escolha continua guardada.
  let todas = false;

  const aplicar = (quando = depoisDeFiltrar) => {
    const marcadas = escolha.atual();
    const filtra = marcadas.length > 0 && !todas;
    const aVista = filtra ? marcadas : [];
    // Com todos os códigos, e não sem nenhum: a faixa continua lá, para a pessoa voltar à escolha.
    mostrarSo(marcadas.length > 0 && todas ? CODIGOS : marcadas);

    let total = 0;
    for (const mes of meses) {
      const n = contar(mes, aVista);
      total += n;
      mes.querySelector(".tremor path").setAttribute("d", tracos[n]);
      for (const texto of mes.querySelectorAll("[data-quantidade], [data-atingem]")) {
        escrever(texto, filtra ? preencher(texto.dataset.marcadas, { n }) : null);
      }
    }
    const campos = { n: total, tecnologias: nomesDasMarcadas() };
    const trocar = (texto) => {
      escrever(texto, preencher(todas ? texto.dataset.todas : texto.dataset.marcadas, campos));
    };
    trocar(botao);
    quando(() => anunciados.forEach(trocar));
  };

  botao.addEventListener("click", () => {
    todas = !todas;
    aplicar();
  });
  return aplicar;
};

// ---------------------------------------------------------------------------
// ÂNCORA
// O navegador abre o bloco quando a âncora está dentro dele, e não quando é o próprio bloco.
// ---------------------------------------------------------------------------

/**
 * Abre o verbete, ou o mês, que o endereço aponta (RF-10).
 *
 * @returns {void}
 */
const abrirPelaAncora = () => {
  const bloco = document.getElementById(location.hash.slice(1));
  if (bloco instanceof HTMLDetailsElement && !bloco.open) {
    bloco.open = true;
    // Fechado no fim da página, o bloco não chegava ao topo da tela.
    bloco.scrollIntoView();
  }
};

// ---------------------------------------------------------------------------
// PONTO DE ENTRADA ÚNICO
// ---------------------------------------------------------------------------

/**
 * Prepara a página e aplica a ela a escolha guardada.
 *
 * @returns {void}
 */
const iniciar = () => {
  const lista = document.querySelector("[data-contagens]");
  const faixa = document.querySelector(".faixa");
  const aplicacoes = [];
  if (lista) {
    aplicacoes.push(prepararInicial(lista));
  }
  if (faixa) {
    aplicacoes.push(prepararLista(faixa));
  }
  const aplicar = (quando) => {
    for (const aplicacao of aplicacoes) {
      aplicacao(quando);
    }
  };

  // Outra página do site pode ter trocado a escolha: noutra aba, ou antes de um "voltar" que
  // devolve esta como ela estava.
  const reaplicar = () => {
    escolha.reler();
    aplicar();
  };
  addEventListener("storage", reaplicar);
  addEventListener("pageshow", (evento) => {
    if (evento.persisted) {
      reaplicar();
    }
  });
  addEventListener("hashchange", abrirPelaAncora);

  aplicar(agora);
  abrirPelaAncora();
};

iniciar();
