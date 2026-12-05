/**
 * @file Testes do núcleo da escolha e do preparo da página.
 *
 * O armazenamento é um dublê que guarda, que não existe ou que lança erro num dos passos. O
 * preparo, que não é um módulo, roda numa máquina virtual com o documento e o relógio falsos, e
 * responde igual ao núcleo.
 * Nada usa navegador nem rede.
 */

// @ts-check

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { describe, it } from "node:test";
import vm from "node:vm";

import {
  criarEscolha,
  frase,
  gravar,
  ler,
  passa,
  preencher,
  semPalavraSozinha,
  somar,
} from "../../falhaviva/paginas/estaticos/escolha.js";

// Numa ordem que não é a alfabética, para a da página se distinguir.
const CODIGOS = ["php", "js", "ci"];

const CHAVE = "falhaviva-escolha";

// O momento da coleta, na forma que a página traz, e o mesmo em milissegundos.
const COLETADO_EM = "2026-11-30T19:44:22.411Z";
const COLETA = Date.UTC(2026, 10, 30, 19, 44, 22, 411);

const HORA = 60 * 60 * 1000;

const PREPARO = readFileSync(
  new URL("../../falhaviva/paginas/estaticos/preparo.js", import.meta.url),
  "utf8",
);

// Cada valor guardado e o que se lê dele: o que não é um código da página é ignorado.
/** @type {[string, string | null, string[]][]} */
const GUARDADOS = [
  ["nada guardado", null, []],
  ["texto vazio", "", []],
  ["um código", "js", ["js"]],
  ["todos os códigos", "php js ci", ["php", "js", "ci"]],
  ["fora da ordem da página", "ci php", ["php", "ci"]],
  ["código repetido", "js js", ["js"]],
  ["código desconhecido ao lado de um conhecido", "cobol js", ["js"]],
  ["nenhum código válido", "cobol fortran", []],
  ["espaços a mais", "  js   php ", ["php", "js"]],
  ["outra caixa", "JS", []],
  ["pedaço de um código", "ph", []],
  ["código dentro de outro texto", "xjsx", []],
  ["outro separador", "php,js", []],
  ["marca de HTML", "<b>js</b> php", ["php"]],
  ["nome do protótipo", "constructor __proto__ toString", []],
  ["JSON", '["php"]', []],
];

// ---------------------------------------------------------------------------
// DUBLÊS
// ---------------------------------------------------------------------------

/** @typedef {Pick<Storage, "getItem" | "setItem" | "removeItem">} Armazenamento */

/**
 * Monta um armazenamento em memória.
 *
 * @param {string | null} [guardada=null] - A escolha já guardada.
 * @returns {{ dados: Map<string, string>, obter: () => Armazenamento }} Os dados e o que dá o
 * armazenamento.
 */
const emMemoria = (guardada = null) => {
  const dados = new Map();
  if (guardada !== null) {
    dados.set(CHAVE, guardada);
  }
  const armazenamento = {
    getItem: (/** @type {string} */ chave) => dados.get(chave) ?? null,
    setItem: (/** @type {string} */ chave, /** @type {string} */ valor) => {
      dados.set(chave, valor);
    },
    removeItem: (/** @type {string} */ chave) => {
      dados.delete(chave);
    },
  };
  return { dados, obter: () => armazenamento };
};

const lancar = () => {
  throw new Error("bloqueado");
};

// O que dá um armazenamento que falha em todos os passos.
/** @type {[string, any][]} */
const QUEBRADOS = [
  ["que lança erro ao ser citado", lancar],
  ["que não existe", () => undefined],
  ["nulo", () => null],
  [
    "que lança erro ao ser usado",
    () => ({ getItem: lancar, setItem: lancar, removeItem: lancar }),
  ],
];

/**
 * Roda o preparo da página com um documento e um relógio falsos.
 *
 * @param {() => unknown} obter - Dá o armazenamento.
 * @param {number} [agora=COLETA] - O que o relógio diz, em milissegundos.
 * @param {string | null} [coleta=COLETADO_EM] - O momento da coleta, como a página o traz; ``null``
 *   numa página sem ele.
 * @returns {{ classes: string[], dataset: Record<string, string> }} O que ele pôs no ``<html>``.
 */
const preparar = (obter, agora = COLETA, coleta = COLETADO_EM) => {
  /** @type {string[]} */
  const classes = [];
  /** @type {Record<string, string>} */
  const dataset = {};
  const nomes = Object.fromEntries(CODIGOS.map((codigo) => [codigo, `Nome de ${codigo}`]));
  const contexto = {
    document: {
      documentElement: {
        classList: { add: (/** @type {string} */ classe) => classes.push(classe) },
        dataset,
      },
      currentScript: {
        dataset: { nomes: JSON.stringify(nomes), ...(coleta === null ? {} : { coleta }) },
      },
    },
    Date: { now: () => agora, parse: Date.parse },
  };
  // Como no navegador: é só de o citar que o erro pode vir.
  Object.defineProperty(contexto, "localStorage", { get: obter });
  vm.runInNewContext(PREPARO, contexto);
  return { classes, dataset };
};

// ---------------------------------------------------------------------------
// LEITURA
// ---------------------------------------------------------------------------

describe("ler: o que está guardado", () => {
  for (const [caso, guardada, esperada] of GUARDADOS) {
    it(caso, () => {
      assert.deepEqual(ler(emMemoria(guardada).obter, CODIGOS), esperada);
    });
  }

  it("só olha a chave da escolha", () => {
    const { dados, obter } = emMemoria();
    dados.set("outra", "php");
    assert.deepEqual(ler(obter, CODIGOS), []);
  });
});

describe("ler: sem armazenamento", () => {
  for (const [caso, obter] of QUEBRADOS) {
    it(`distingue o ${caso} do vazio`, () => {
      assert.equal(ler(obter, CODIGOS), null);
    });
  }
});

describe("preparo: a mesma resposta do núcleo", () => {
  for (const [caso, guardada, esperada] of GUARDADOS) {
    it(caso, () => {
      const { obter } = emMemoria(guardada);
      const { classes, dataset } = preparar(obter);
      assert.deepEqual(classes, ["com-script"]);
      // Sem escolha, o atributo não existe: vazio, ele esconderia tudo.
      assert.deepEqual(dataset, esperada.length > 0 ? { escolha: esperada.join(" ") } : {});
      assert.deepEqual((dataset.escolha ?? "").split(" ").filter(Boolean), ler(obter, CODIGOS));
    });
  }

  for (const [caso, obter] of QUEBRADOS) {
    it(`armazenamento ${caso}`, () => {
      assert.deepEqual(preparar(obter), { classes: ["com-script"], dataset: {} });
    });
  }
});

// ---------------------------------------------------------------------------
// AVISO DE DADO PARADO
// ---------------------------------------------------------------------------

describe("preparo: o aviso de dado parado", () => {
  /** @type {[string, number, boolean][]} */
  const relogios = [
    ["no momento da coleta", COLETA, false],
    ["com 48 horas exatas", COLETA + 48 * HORA, false],
    ["com 48 horas e um milissegundo", COLETA + 48 * HORA + 1, true],
    ["com o relógio um ano adiantado", COLETA + 365 * 24 * HORA, true],
    ["com o relógio um ano atrasado", COLETA - 365 * 24 * HORA, false],
  ];
  for (const [caso, agora, parado] of relogios) {
    it(caso, () => {
      const { classes } = preparar(emMemoria().obter, agora);
      assert.deepEqual(classes, parado ? ["com-script", "parado"] : ["com-script"]);
    });
  }

  /** @type {[string, string | null][]} */
  const datas = [
    ["ausente", null],
    ["vazia", ""],
    ["ilegível", "ontem"],
    ["com um mês que não existe", "2026-13-30T19:44:22.411Z"],
    ["futura", "2126-11-30T19:44:22.411Z"],
  ];
  for (const [caso, coleta] of datas) {
    it(`data ${caso}: sem aviso, e a escolha vale`, () => {
      const adiantado = COLETA + 365 * 24 * HORA;
      const { obter } = emMemoria("js");
      assert.deepEqual(preparar(obter, adiantado, coleta), {
        classes: ["com-script"],
        dataset: { escolha: "js" },
      });
      // Controle: no mesmo relógio, a data legível dá o aviso.
      assert.deepEqual(preparar(obter, adiantado), {
        classes: ["com-script", "parado"],
        dataset: { escolha: "js" },
      });
    });
  }

  it("sem armazenamento, o aviso aparece igual", () => {
    assert.deepEqual(preparar(lancar, COLETA + 49 * HORA).classes, ["com-script", "parado"]);
  });
});

// ---------------------------------------------------------------------------
// GRAVAÇÃO
// ---------------------------------------------------------------------------

describe("gravar", () => {
  it("guarda os códigos separados por espaço, e nada mais", () => {
    const { dados, obter } = emMemoria();
    assert.equal(gravar(obter, ["php", "ci"]), true);
    assert.deepEqual([...dados], [[CHAVE, "php ci"]]);
  });

  it("apaga a guardada quando não há nenhum", () => {
    const { dados, obter } = emMemoria("php");
    assert.equal(gravar(obter, []), true);
    assert.deepEqual([...dados], []);
  });

  for (const [caso, obter] of QUEBRADOS) {
    it(`diz que o armazenamento ${caso} não guardou`, () => {
      assert.equal(gravar(obter, ["php"]), false);
      assert.equal(gravar(obter, []), false);
    });
  }
});

// ---------------------------------------------------------------------------
// ESCOLHA
// ---------------------------------------------------------------------------

describe("criarEscolha: com armazenamento", () => {
  it("começa pela guardada", () => {
    assert.deepEqual(criarEscolha(emMemoria("ci js").obter, CODIGOS).atual(), ["js", "ci"]);
  });

  it("marca na ordem da página e guarda cada troca", () => {
    const { dados, obter } = emMemoria();
    const escolha = criarEscolha(obter, CODIGOS);
    escolha.alternar("ci");
    assert.equal(dados.get(CHAVE), "ci");
    escolha.alternar("php");
    assert.deepEqual(escolha.atual(), ["php", "ci"]);
    assert.equal(dados.get(CHAVE), "php ci");
  });

  it("desmarca só o código pedido", () => {
    const { dados, obter } = emMemoria("php js ci");
    const escolha = criarEscolha(obter, CODIGOS);
    escolha.alternar("js");
    assert.deepEqual(escolha.atual(), ["php", "ci"]);
    assert.equal(dados.get(CHAVE), "php ci");
  });

  it("desmarcar o último apaga a guardada", () => {
    const { dados, obter } = emMemoria("js");
    const escolha = criarEscolha(obter, CODIGOS);
    escolha.alternar("js");
    assert.deepEqual(escolha.atual(), []);
    assert.equal(dados.has(CHAVE), false);
  });

  it("ignora um código que a página não tem", () => {
    const { dados, obter } = emMemoria("js");
    const escolha = criarEscolha(obter, CODIGOS);
    escolha.alternar("cobol");
    assert.deepEqual(escolha.atual(), ["js"]);
    assert.equal(dados.get(CHAVE), "js");
  });

  it("limpar desmarca todos e apaga a guardada", () => {
    const { dados, obter } = emMemoria("php js");
    const escolha = criarEscolha(obter, CODIGOS);
    escolha.limpar();
    assert.deepEqual(escolha.atual(), []);
    assert.equal(dados.has(CHAVE), false);
  });

  it("reler acompanha o que outra página guardou, ou apagou", () => {
    const { dados, obter } = emMemoria("php");
    const escolha = criarEscolha(obter, CODIGOS);
    dados.set(CHAVE, "js cobol");
    assert.deepEqual(escolha.atual(), ["php"]);
    escolha.reler();
    assert.deepEqual(escolha.atual(), ["js"]);
    dados.delete(CHAVE);
    escolha.reler();
    assert.deepEqual(escolha.atual(), []);
  });
});

describe("criarEscolha: sem armazenamento", () => {
  for (const [caso, obter] of QUEBRADOS) {
    it(`${caso}: a escolha vale para a página aberta`, () => {
      const escolha = criarEscolha(obter, CODIGOS);
      assert.deepEqual(escolha.atual(), []);
      escolha.alternar("js");
      assert.deepEqual(escolha.atual(), ["js"]);
      escolha.reler();
      assert.deepEqual(escolha.atual(), ["js"]);
      escolha.limpar();
      assert.deepEqual(escolha.atual(), []);
    });
  }

  it("cheio: reler não volta à escolha antiga, que ficou guardada", () => {
    const { dados, obter } = emMemoria("php");
    const cheio = () => ({ ...obter(), setItem: lancar });
    const escolha = criarEscolha(cheio, CODIGOS);
    escolha.alternar("js");
    escolha.reler();
    assert.deepEqual(escolha.atual(), ["php", "js"]);
    assert.equal(dados.get(CHAVE), "php");
  });

  it("bloqueado depois de guardar: reler mantém a da página", () => {
    const { obter } = emMemoria("php");
    let bloqueado = false;
    const escolha = criarEscolha(() => (bloqueado ? lancar() : obter()), CODIGOS);
    escolha.alternar("js");
    bloqueado = true;
    escolha.reler();
    assert.deepEqual(escolha.atual(), ["php", "js"]);
  });

  it("volta a guardar quando o armazenamento volta", () => {
    const { dados, obter } = emMemoria();
    let bloqueado = true;
    const escolha = criarEscolha(() => (bloqueado ? lancar() : obter()), CODIGOS);
    escolha.alternar("js");
    bloqueado = false;
    escolha.alternar("php");
    assert.equal(dados.get(CHAVE), "php js");
    dados.set(CHAVE, "ci");
    escolha.reler();
    assert.deepEqual(escolha.atual(), ["ci"]);
  });
});

// ---------------------------------------------------------------------------
// O QUE A ESCOLHA MUDA
// ---------------------------------------------------------------------------

describe("passa", () => {
  it("sem escolha, tudo aparece", () => {
    assert.equal(passa(["php"], []), true);
  });

  it("com escolha, aparece o que tem ao menos uma das marcadas", () => {
    assert.equal(passa(["php"], ["js", "php"]), true);
    assert.equal(passa(["ci", "php"], ["php"]), true);
    assert.equal(passa(["php"], ["js", "ci"]), false);
  });

  it("compara o código inteiro", () => {
    assert.equal(passa(["js"], ["jsx"]), false);
    assert.equal(passa(["jsx"], ["js"]), false);
  });
});

describe("somar", () => {
  const contagens = "ci:1:20:300 js:2:30:400 js+php:4:50:600";

  it("sem escolha, soma todos os conjuntos", () => {
    assert.deepEqual(somar(contagens, []), { semana: 7, periodo: 100, anteriores: 1300 });
  });

  it("soma os conjuntos que têm uma das marcadas", () => {
    assert.deepEqual(somar(contagens, ["js"]), { semana: 6, periodo: 80, anteriores: 1000 });
    assert.deepEqual(somar(contagens, ["ci"]), { semana: 1, periodo: 20, anteriores: 300 });
  });

  it("não conta duas vezes a falha de duas marcadas", () => {
    assert.deepEqual(somar(contagens, ["php", "js"]), { semana: 6, periodo: 80, anteriores: 1000 });
  });

  it("dá zero para o que não tem falha e para a página sem nenhuma", () => {
    const zero = { semana: 0, periodo: 0, anteriores: 0 };
    assert.deepEqual(somar(contagens, ["java"]), zero);
    assert.deepEqual(somar("", []), zero);
  });
});

// ---------------------------------------------------------------------------
// FRASES
// ---------------------------------------------------------------------------

describe("preencher", () => {
  it("preenche cada campo, todas as vezes, com o número zero também", () => {
    const texto = "{n} de {n} em {tecnologias}";
    assert.equal(preencher(texto, { n: 0, tecnologias: "JS" }), "0 de 0 em JS");
  });

  it("não interpreta o valor", () => {
    assert.equal(preencher("{a} e {b}", { a: "{b}", b: "$&$1" }), "{b} e $&$1");
  });

  it("deixa como está o campo sem valor", () => {
    assert.equal(preencher("{n} {outro}", { n: 1 }), "1 {outro}");
  });
});

describe("semPalavraSozinha: a mesma regra de interface.py", () => {
  for (const [texto, esperado] of /** @type {[string, string][]} */ ([
    [
      "Marque o que você usa para ver só o que interessa.",
      "Marque o que você usa para ver só o que interessa.",
    ],
    ["Veja no aviso se há versão corrigida", "Veja no aviso se há versão corrigida"],
    ["um dois três quatro cinco ", "um dois três quatro cinco "],
  ])) {
    it(`junta o fim de "${texto}"`, () => {
      assert.equal(semPalavraSozinha(texto), esperado);
    });
  }

  for (const texto of [
    "Outras linguagens",
    "Ver as 89 anteriores",
    "",
    "um dois três quatro cinco",
  ]) {
    it(`deixa "${texto}" como veio`, () => {
      assert.equal(semPalavraSozinha(texto), texto);
    });
  }

  it("o texto preenchido também sai junto", () => {
    const texto = "{n} falhas na semana em {tecnologias}";
    assert.equal(preencher(texto, { n: 3, tecnologias: "JS" }), "3 falhas na semana em JS");
    // Controle: com menos de cinco palavras, nada muda.
    assert.equal(preencher("{n} em {tecnologias}", { n: 3, tecnologias: "JS" }), "3 em JS");
  });
});

describe("frase", () => {
  const formas = { um: "{n} falha", varios: "{n} falhas", nenhuma: "Nenhuma falha" };

  for (const [n, esperada] of /** @type {[number, string][]} */ ([
    [0, "Nenhuma falha"],
    [1, "1 falha"],
    [2, "2 falhas"],
  ])) {
    it(`escolhe a forma de ${n}`, () => {
      assert.equal(frase(formas, n), esperada);
    });
  }

  it("sem texto próprio, o zero usa a forma de vários", () => {
    assert.equal(frase({ um: "{n} falha", varios: "{n} falhas" }, 0), "0 falhas");
  });

  it("preenche os outros campos", () => {
    const comNome = { um: "{tecnologias}: {n} falha", varios: "{tecnologias}: {n} falhas" };
    assert.equal(frase(comNome, 3, { tecnologias: "Java" }), "Java: 3 falhas");
  });
});
