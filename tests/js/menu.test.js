/**
 * @file Testes do acabamento do menu do celular.
 *
 * O menu, o documento e a consulta da largura são dublês sobre o `EventTarget` do Node: o evento
 * chega com o alvo que o teste escolhe. Cada caso que não fecha o menu tem ao lado o que fecha.
 * Nada usa navegador nem rede.
 */

// @ts-check

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { describe, it } from "node:test";

import { LARGO, ligarMenu } from "../../falhaviva/paginas/estaticos/menu.js";

// ---------------------------------------------------------------------------
// Dublês
// ---------------------------------------------------------------------------

/** Um nó com `closest`: dentro de uma ligação ou não. */
class No {
  /** @param {boolean} naLigacao */
  constructor(naLigacao) {
    this.naLigacao = naLigacao;
  }

  /** @param {string} seletor */
  closest(seletor) {
    return seletor === "a" && this.naLigacao ? this : null;
  }
}

/**
 * Monta um menu ligado, com os nós de dentro e de fora.
 *
 * @param {boolean} [aberto=true] - Se o menu começa aberto.
 */
const montar = (aberto = true) => {
  const ligacao = new No(true);
  const botao = Object.assign(new No(false), { focos: 0, focus() { this.focos += 1; } });
  const dentro = new Set([ligacao, botao]);
  /** @type {string[]} */
  const ouvidos = [];
  const menu = Object.assign(new EventTarget(), {
    open: aberto,
    ouvidos,
    /** @param {unknown} no */
    contains: (no) => dentro.has(/** @type {any} */ (no)),
    querySelector: () => botao,
  });
  // Guarda os tipos que o script ouve no próprio menu.
  const ouvir = menu.addEventListener.bind(menu);
  menu.addEventListener = (tipo, ...resto) => {
    ouvidos.push(tipo);
    ouvir(tipo, ...resto);
  };
  const documento = new EventTarget();
  const largo = new EventTarget();
  ligarMenu(/** @type {any} */ (menu), documento, /** @type {any} */ (largo));
  return { menu, documento, largo, ligacao, botao, fora: new No(false) };
};

/**
 * Entrega um evento com o alvo e os campos dados.
 *
 * @param {EventTarget} onde - Quem recebe o evento.
 * @param {string} tipo - O tipo do evento.
 * @param {Record<string, unknown>} campos - O alvo e o resto.
 */
const entregar = (onde, tipo, campos) => {
  const evento = new Event(tipo);
  for (const [nome, valor] of Object.entries(campos)) {
    Object.defineProperty(evento, nome, { value: valor });
  }
  onde.dispatchEvent(evento);
};

// ---------------------------------------------------------------------------
// Testes
// ---------------------------------------------------------------------------

describe("menu do celular", () => {
  it("fecha ao tocar numa ligação do painel, e não ao tocar no ícone", () => {
    const m = montar();
    entregar(m.documento, "click", { target: m.botao });
    assert.equal(m.menu.open, true);
    entregar(m.documento, "click", { target: m.ligacao });
    assert.equal(m.menu.open, false);
  });

  it("não ouve clique no próprio menu, que o NVDA leria como clicável", () => {
    const m = montar();
    // Controle: o registro pega o que o script ouve no menu.
    assert.ok(m.menu.ouvidos.includes("keydown"));
    for (const tipo of ["click", "mousedown", "mouseup"]) {
      assert.ok(!m.menu.ouvidos.includes(tipo), tipo);
    }
  });

  it("fecha com Esc e devolve o foco ao ícone", () => {
    const m = montar();
    entregar(m.menu, "keydown", { key: "Enter" });
    assert.equal(m.menu.open, true);
    entregar(m.menu, "keydown", { key: "Escape" });
    assert.equal(m.menu.open, false);
    assert.equal(m.botao.focos, 1);
  });

  it("com o menu fechado, o Esc não leva o foco ao ícone", () => {
    const m = montar(false);
    entregar(m.menu, "keydown", { key: "Escape" });
    assert.equal(m.botao.focos, 0);
    // Controle: aberto, o mesmo Esc leva.
    m.menu.open = true;
    entregar(m.menu, "keydown", { key: "Escape" });
    assert.equal(m.botao.focos, 1);
  });

  it("fecha ao tocar fora dele, e não ao tocar dentro, fora de uma ligação", () => {
    const m = montar();
    entregar(m.documento, "click", { target: m.botao });
    assert.equal(m.menu.open, true);
    entregar(m.documento, "click", { target: m.fora });
    assert.equal(m.menu.open, false);
  });

  it("fecha quando o foco vai para fora dele, e não quando fica dentro", () => {
    const m = montar();
    entregar(m.documento, "focusin", { target: m.ligacao });
    assert.equal(m.menu.open, true);
    entregar(m.documento, "focusin", { target: m.fora });
    assert.equal(m.menu.open, false);
  });

  it("fecha quando a tela fica larga, e não quando ela estreita", () => {
    const m = montar();
    entregar(m.largo, "change", { matches: false });
    assert.equal(m.menu.open, true);
    entregar(m.largo, "change", { matches: true });
    assert.equal(m.menu.open, false);
  });

  it("nada do que chega com o menu fechado o abre", () => {
    const m = montar(false);
    entregar(m.documento, "click", { target: m.ligacao });
    entregar(m.documento, "click", { target: m.fora });
    entregar(m.documento, "focusin", { target: m.fora });
    entregar(m.largo, "change", { matches: true });
    assert.equal(m.menu.open, false);
  });
});

describe("largura do menu em linha", () => {
  it("é a mesma da folha de estilo", () => {
    const folha = readFileSync(
      new URL("../../falhaviva/paginas/estaticos/estilo.css", import.meta.url),
      "utf8",
    );
    const [, celular] = /@media \(width < (\d+)px\)/.exec(folha) ?? [];
    assert.equal(LARGO, `(width >= ${celular}px)`);
  });
});
