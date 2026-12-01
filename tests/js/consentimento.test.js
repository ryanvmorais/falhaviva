/**
 * @file Testes do núcleo do consentimento.
 *
 * Os cookies são os de um navegador falso, que segue o domínio e a validade; o armazenamento é um
 * dublê que guarda, que não existe ou que lança erro. O script do Google nunca é buscado: o que se
 * confere são os comandos deixados para ele. Nada usa navegador nem rede.
 */

// @ts-check

import assert from "node:assert/strict";
import { describe, it } from "node:test";

import {
  apagarDaMedicao,
  criarConsentimento,
  criarGuarda,
  criarMedicao,
} from "../../falhaviva/paginas/estaticos/consentimento.js";

const NOME = "cookies-accepted";
const PAI = "ryanmorais.com.br";
const HOST = `falhaviva.${PAI}`;
const ID = "G-A1B2C3D4E5";
const DESLIGADA = `ga-disable-${ID}`;
const AGORA = new Date("2026-12-01T12:00:00Z");

// O texto da gravação, inteiro: é o contrato com o site do domínio-pai.
const ATRIBUTOS = "Domain=.ryanmorais.com.br; Path=/; Max-Age=34560000; SameSite=Lax";

// Cada texto guardado que não é uma resposta.
/** @type {[string, string][]} */
const ADULTERADOS = [
  ["vazio", ""],
  ["outra caixa", "True"],
  ["número", "1"],
  ["espaço no meio", "tr ue"],
  ["texto em volta", "xtruex"],
  ["nome do protótipo", "constructor"],
  ["outra palavra", "sim"],
];

// ---------------------------------------------------------------------------
// DUBLÊS
// ---------------------------------------------------------------------------

/** @typedef {Pick<Storage, "getItem" | "setItem" | "removeItem">} Armazenamento */

const lancar = () => {
  throw new Error("bloqueado");
};

/**
 * Monta os cookies de um navegador.
 *
 * Como no navegador: o domínio que não é o da página, nem o de cima, é recusado sem erro, e um
 * cookie só sai com o mesmo domínio com que entrou.
 *
 * @param {Record<string, string>} [iniciais={}] - Os que já existem, por nome e domínio.
 * @param {string} [host=HOST] - O host da página.
 * @returns {{ documento: { cookie: string }, gravacoes: string[], nomes: () => string[] }} O
 * documento, cada texto gravado e os nomes que sobram.
 */
const comCookies = (iniciais = {}, host = HOST) => {
  const pote = new Map(Object.entries(iniciais));
  /** @type {string[]} */
  const gravacoes = [];
  const documento = {
    get cookie() {
      return [...pote].map(([chave, valor]) => `${chave.split("@")[0]}=${valor}`).join("; ");
    },
    set cookie(texto) {
      gravacoes.push(texto);
      const [par, ...atributos] = texto.split("; ");
      const [nome, valor] = par.split("=");
      const atributo = Object.fromEntries(atributos.map((um) => um.split("=")));
      const dominio = (atributo.Domain ?? "").replace(/^\./, "");
      if (dominio !== "" && host !== dominio && !host.endsWith(`.${dominio}`)) {
        return;
      }
      const chave = `${nome}@${dominio}`;
      if (atributo["Max-Age"] === "0") {
        pote.delete(chave);
      } else {
        pote.set(chave, valor);
      }
    },
  };
  return { documento, gravacoes, nomes: () => [...pote.keys()] };
};

// O documento de quem bloqueia os cookies com erro, e o de quem só os ignora.
const COM_ERRO = {
  get cookie() {
    return lancar();
  },
  set cookie(_texto) {
    lancar();
  },
};
const SURDO = {
  get cookie() {
    return "";
  },
  set cookie(_texto) {},
};

/** @type {[string, { cookie: string }][]} */
const SEM_COOKIE = [
  ["com os cookies ignorados", SURDO],
  ["com os cookies que lançam erro", COM_ERRO],
];

/**
 * Monta um armazenamento em memória.
 *
 * @param {string | null} [guardada=null] - A resposta já guardada.
 * @returns {{ dados: Map<string, string>, obter: () => Armazenamento }} Os dados e o que dá o
 * armazenamento.
 */
const emMemoria = (guardada = null) => {
  const dados = new Map();
  if (guardada !== null) {
    dados.set(NOME, guardada);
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

// O que dá um armazenamento que falha em todos os passos.
/** @type {[string, any][]} */
const QUEBRADOS = [
  ["que lança erro ao ser citado", lancar],
  ["que não existe", () => undefined],
  [
    "que lança erro ao ser usado",
    () => ({ getItem: lancar, setItem: lancar, removeItem: lancar }),
  ],
  ["que não guarda", () => ({ getItem: () => null, setItem: () => {}, removeItem: () => {} })],
];

/**
 * Monta a medição com tudo falso.
 *
 * @param {Record<string, any>} [janela={}] - A janela.
 * @returns {{ aplicar: (aceita: boolean) => void, janela: Record<string, any>, passos: string[],
 * comandos: () => unknown[][] }} O que aplica uma resposta, a janela, o que foi feito fora e os
 * comandos para o script do Google.
 */
const medir = (janela = {}) => {
  /** @type {string[]} */
  const passos = [];
  const aplicar = criarMedicao(ID, janela, {
    // O que a janela tem na hora diz a ordem dos passos.
    buscar: (endereco) => passos.push(`busca ${endereco} com ${janela.dataLayer.length} comandos`),
    apagarCookies: () => passos.push(`apaga com a chave em ${janela[DESLIGADA]}`),
    agora: () => AGORA,
  });
  return {
    aplicar,
    janela,
    passos,
    comandos: () => janela.dataLayer.map((/** @type {any} */ um) => Array.from(um)),
  };
};

const PADRAO = [
  "consent",
  "default",
  {
    analytics_storage: "denied",
    ad_storage: "denied",
    ad_user_data: "denied",
    ad_personalization: "denied",
  },
];
const CONCEDE = ["consent", "update", { analytics_storage: "granted" }];
const NEGA = ["consent", "update", { analytics_storage: "denied" }];
const CARGA = [
  ["js", AGORA],
  ["config", ID, { allow_google_signals: false, allow_ad_personalization_signals: false }],
];
const BUSCA = `busca https://www.googletagmanager.com/gtag/js?id=${ID} com 4 comandos`;

// ---------------------------------------------------------------------------
// GUARDA: LEITURA
// ---------------------------------------------------------------------------

describe("guarda: o que se lê", () => {
  it("nada guardado", () => {
    assert.equal(criarGuarda(comCookies().documento, true, emMemoria().obter).ler(), null);
  });

  for (const [texto, aceita] of /** @type {[string, boolean][]} */ ([
    ["true", true],
    ["false", false],
  ])) {
    it(`"${texto}" no cookie`, () => {
      const { documento } = comCookies({ [`${NOME}@${PAI}`]: texto });
      assert.equal(criarGuarda(documento, true, emMemoria().obter).ler(), aceita);
    });

    it(`"${texto}" no armazenamento`, () => {
      const guarda = criarGuarda(comCookies().documento, true, emMemoria(texto).obter);
      assert.equal(guarda.ler(), aceita);
    });

    it(`"${texto}" no cookie vence o contrário no armazenamento`, () => {
      const { documento } = comCookies({ [`${NOME}@${PAI}`]: texto });
      assert.equal(criarGuarda(documento, true, emMemoria(String(!aceita)).obter).ler(), aceita);
    });
  }

  for (const [caso, texto] of ADULTERADOS) {
    it(`valor adulterado: ${caso}`, () => {
      const { documento } = comCookies({ [`${NOME}@${PAI}`]: texto });
      assert.equal(criarGuarda(documento, true, emMemoria(texto).obter).ler(), null);
      // Controle: o do cookie não impede a leitura do armazenamento.
      assert.equal(criarGuarda(documento, true, emMemoria("true").obter).ler(), true);
    });
  }

  it("o cookie entre outros, com o nome exato", () => {
    const outros = { [`x${NOME}@`]: "false", [`${NOME}x@`]: "false", "b@": "1=2" };
    const { documento } = comCookies({ ...outros, [`${NOME}@${PAI}`]: "true", "c@": "3" });
    assert.equal(criarGuarda(documento, true, emMemoria().obter).ler(), true);
    // Controle: sem o dele, os parecidos não valem.
    assert.equal(criarGuarda(comCookies(outros).documento, true, emMemoria().obter).ler(), null);
  });

  it("o valor inteiro, até com um sinal de igual", () => {
    const { documento } = comCookies({ [`${NOME}@${PAI}`]: "true=false" });
    assert.equal(criarGuarda(documento, true, emMemoria().obter).ler(), null);
  });

  for (const [caso, documento] of SEM_COOKIE) {
    it(`${caso}, o armazenamento ainda é lido`, () => {
      assert.equal(criarGuarda(documento, true, emMemoria("false").obter).ler(), false);
    });
  }

  for (const [caso, obter] of QUEBRADOS) {
    it(`com um armazenamento ${caso}, o cookie ainda é lido`, () => {
      const { documento } = comCookies({ [`${NOME}@${PAI}`]: "true" });
      assert.equal(criarGuarda(documento, true, obter).ler(), true);
      assert.equal(criarGuarda(comCookies().documento, true, obter).ler(), null);
    });
  }
});

// ---------------------------------------------------------------------------
// GUARDA: GRAVAÇÃO
// ---------------------------------------------------------------------------

describe("guarda: onde a resposta fica", () => {
  for (const aceita of [true, false]) {
    it(`no cookie do domínio-pai: ${aceita}`, () => {
      const { documento, gravacoes, nomes } = comCookies();
      const { dados, obter } = emMemoria();
      const guarda = criarGuarda(documento, true, obter);
      guarda.gravar(aceita);
      assert.deepEqual(gravacoes, [`${NOME}=${aceita}; ${ATRIBUTOS}; Secure`]);
      assert.deepEqual(nomes(), [`${NOME}@${PAI}`]);
      assert.equal(dados.size, 0);
      assert.equal(guarda.ler(), aceita);
      // Vale em outra página, e não só nesta.
      assert.equal(criarGuarda(documento, true, emMemoria().obter).ler(), aceita);
    });
  }

  it("sem HTTPS, o cookie não leva Secure", () => {
    const { documento, gravacoes } = comCookies();
    criarGuarda(documento, false, emMemoria().obter).gravar(true);
    assert.deepEqual(gravacoes, [`${NOME}=true; ${ATRIBUTOS}`]);
  });

  it("no cookie, apaga a antiga do armazenamento", () => {
    const { documento } = comCookies();
    const { dados, obter } = emMemoria("true");
    criarGuarda(documento, true, obter).gravar(false);
    assert.equal(dados.size, 0);
  });

  it("troca a do cookie", () => {
    const { documento, nomes } = comCookies({ [`${NOME}@${PAI}`]: "true" });
    const guarda = criarGuarda(documento, true, emMemoria().obter);
    guarda.gravar(false);
    assert.equal(guarda.ler(), false);
    assert.deepEqual(nomes(), [`${NOME}@${PAI}`]);
  });

  it("no armazenamento, quando o domínio da página é outro", () => {
    const { documento, gravacoes, nomes } = comCookies({}, "127.0.0.1");
    const { dados, obter } = emMemoria();
    const guarda = criarGuarda(documento, false, obter);
    guarda.gravar(true);
    // Controle: o cookie foi tentado.
    assert.equal(gravacoes[0], `${NOME}=true; ${ATRIBUTOS}`);
    assert.deepEqual(nomes(), []);
    assert.deepEqual([...dados], [[NOME, "true"]]);
    assert.equal(guarda.ler(), true);
    // A troca também fica lá.
    guarda.gravar(false);
    assert.deepEqual([...dados], [[NOME, "false"]]);
    assert.equal(guarda.ler(), false);
  });

  for (const [caso, documento] of SEM_COOKIE) {
    it(`${caso}, fica no armazenamento`, () => {
      const { dados, obter } = emMemoria();
      criarGuarda(documento, true, obter).gravar(false);
      assert.deepEqual([...dados], [[NOME, "false"]]);
    });

    for (const [quebrado, obter] of QUEBRADOS) {
      it(`${caso} e um armazenamento ${quebrado}, vale só na página aberta`, () => {
        const guarda = criarGuarda(documento, true, obter);
        assert.equal(guarda.ler(), null);
        guarda.gravar(true);
        assert.equal(guarda.ler(), true);
        guarda.gravar(false);
        assert.equal(guarda.ler(), false);
        // Controle: em outra página, ela não está em lugar nenhum.
        assert.equal(criarGuarda(documento, true, obter).ler(), null);
      });
    }
  }

  it("a antiga que não sai do cookie não vence a nova", () => {
    // Um cookie do próprio host, que a gravação no domínio-pai não alcança.
    const { documento, nomes } = comCookies({ [`${NOME}@`]: "true" });
    const { dados, obter } = emMemoria();
    const guarda = criarGuarda(documento, true, obter);
    guarda.gravar(false);
    assert.deepEqual(nomes(), [`${NOME}@`]);
    assert.deepEqual([...dados], [[NOME, "false"]]);
    assert.equal(guarda.ler(), false);
  });

  it("a antiga que não sai do armazenamento não vence a nova", () => {
    const cheio = () => ({ getItem: () => "true", setItem: lancar, removeItem: lancar });
    const guarda = criarGuarda(SURDO, true, cheio);
    // Controle: a antiga é lida.
    assert.equal(guarda.ler(), true);
    guarda.gravar(false);
    assert.equal(guarda.ler(), false);
  });

  it("a que voltou a poder ser guardada deixa a memória", () => {
    let bloqueado = true;
    const { dados, obter } = emMemoria();
    const guarda = criarGuarda(SURDO, true, () => (bloqueado ? lancar() : obter()));
    guarda.gravar(true);
    bloqueado = false;
    guarda.gravar(true);
    dados.set(NOME, "false");
    assert.equal(guarda.ler(), false);
  });
});

// ---------------------------------------------------------------------------
// COOKIES DA MEDIÇÃO
// ---------------------------------------------------------------------------

describe("apagarDaMedicao", () => {
  it("apaga os do domínio-pai, os do domínio do host e os do próprio host, e só eles", () => {
    const { documento, nomes } = comCookies({
      [`_ga@${PAI}`]: "GA1.1.1.2",
      [`_ga_A1B2C3D4E5@${PAI}`]: "GS2.1=x",
      [`_ga@${HOST}`]: "a",
      "_ga@": "b",
      "x_ga@": "fica",
      "ga@": "fica",
      [`${NOME}@${PAI}`]: "false",
    });
    apagarDaMedicao(documento, HOST);
    assert.deepEqual(nomes(), ["x_ga@", "ga@", `${NOME}@${PAI}`]);
  });

  it("não grava nada quando não há nenhum", () => {
    const { documento, gravacoes } = comCookies({ [`${NOME}@${PAI}`]: "false" });
    apagarDaMedicao(documento, HOST);
    assert.deepEqual(gravacoes, []);
    // Controle: com um, grava uma remoção por domínio.
    documento.cookie = "_ga=1; Path=/";
    apagarDaMedicao(documento, HOST);
    assert.deepEqual(gravacoes.slice(1), [
      "_ga=; Path=/; Max-Age=0",
      `_ga=; Path=/; Max-Age=0; Domain=${HOST}`,
      "_ga=; Path=/; Max-Age=0; Domain=.ryanmorais.com.br",
    ]);
  });

  it("com os cookies que lançam erro, não para a página", () => {
    assert.throws(() => COM_ERRO.cookie);
    assert.doesNotThrow(() => apagarDaMedicao(COM_ERRO, HOST));
  });
});

// ---------------------------------------------------------------------------
// MEDIÇÃO
// ---------------------------------------------------------------------------

describe("medição", () => {
  it("começa com tudo negado e não busca nada", () => {
    const { comandos, passos, janela } = medir();
    assert.deepEqual(comandos(), [PADRAO]);
    assert.deepEqual(passos, []);
    assert.equal(DESLIGADA in janela, false);
  });

  it("acrescenta à lista que já existe, sem a trocar", () => {
    const dataLayer = [["de outro"]];
    const { comandos, janela } = medir({ dataLayer });
    assert.equal(janela.dataLayer, dataLayer);
    assert.deepEqual(comandos(), [["de outro"], PADRAO]);
  });

  it("deixa cada comando na forma que o script do Google reconhece", () => {
    const { aplicar, janela } = medir();
    aplicar(true);
    assert.equal(janela.dataLayer.length, 4);
    for (const comando of janela.dataLayer) {
      assert.equal(Object.prototype.toString.call(comando), "[object Arguments]");
    }
  });

  it("o aceite concede só um campo e busca o script por último", () => {
    const { aplicar, comandos, passos, janela } = medir();
    aplicar(true);
    assert.deepEqual(comandos(), [PADRAO, CONCEDE, ...CARGA]);
    assert.deepEqual(passos, [BUSCA]);
    assert.equal(janela[DESLIGADA], false);
  });

  it("a recusa não busca nada e apaga os cookies", () => {
    const { aplicar, comandos, passos, janela } = medir();
    aplicar(false);
    assert.deepEqual(comandos(), [PADRAO, NEGA]);
    assert.deepEqual(passos, ["apaga com a chave em true"]);
    assert.equal(janela[DESLIGADA], true);
  });

  it("a recusa depois do aceite nega, cala o script e então apaga os cookies", () => {
    const { aplicar, comandos, passos, janela } = medir();
    aplicar(true);
    aplicar(false);
    assert.deepEqual(comandos(), [PADRAO, CONCEDE, ...CARGA, NEGA]);
    assert.deepEqual(passos, [BUSCA, "apaga com a chave em true"]);
    assert.equal(janela[DESLIGADA], true);
  });

  it("uma visualização por página, por mais que a resposta mude", () => {
    const { aplicar, comandos, passos, janela } = medir();
    for (const aceita of [true, false, true, true]) {
      aplicar(aceita);
    }
    assert.deepEqual(comandos(), [PADRAO, CONCEDE, ...CARGA, NEGA, CONCEDE, CONCEDE]);
    assert.deepEqual(passos, [BUSCA, "apaga com a chave em true"]);
    assert.equal(janela[DESLIGADA], false);
  });

  it("a publicidade nunca é concedida", () => {
    const { aplicar, comandos } = medir();
    aplicar(true);
    aplicar(false);
    aplicar(true);
    const deConsentimento = comandos().filter(([nome]) => nome === "consent");
    // Controle: são o padrão e as três respostas.
    assert.equal(deConsentimento.length, 4);
    for (const [, , campos] of deConsentimento) {
      for (const [campo, valor] of Object.entries(/** @type {object} */ (campos))) {
        assert.ok(campo === "analytics_storage" || valor === "denied", campo);
      }
    }
  });

  it("sem relógio injetado, usa o da máquina", () => {
    /** @type {Record<string, any>} */
    const janela = {};
    criarMedicao(ID, janela, { buscar: () => {}, apagarCookies: () => {} })(true);
    const [nome, hora] = janela.dataLayer[2];
    assert.equal(nome, "js");
    assert.ok(hora instanceof Date);
  });
});

// ---------------------------------------------------------------------------
// CONSENTIMENTO
// ---------------------------------------------------------------------------

/**
 * Monta o consentimento de uma página, com a guarda em memória.
 *
 * @param {boolean | null} guardada - A resposta já guardada.
 * @returns {{ consentimento: import("../../falhaviva/paginas/estaticos/consentimento.js").Consentimento,
 * aplicadas: boolean[], outra: (aceita: boolean | null) => void, passos: string[] }} O
 * consentimento, as respostas aplicadas, o que responde em outra página e a ordem dos passos.
 */
const consentir = (guardada) => {
  let atual = guardada;
  /** @type {boolean[]} */
  const aplicadas = [];
  /** @type {string[]} */
  const passos = [];
  const guarda = {
    ler: () => atual,
    gravar: (/** @type {boolean} */ aceita) => {
      passos.push("grava");
      atual = aceita;
    },
  };
  const consentimento = criarConsentimento(guarda, (aceita) => {
    passos.push("aplica");
    aplicadas.push(aceita);
  });
  return {
    consentimento,
    aplicadas,
    passos,
    outra: (aceita) => {
      atual = aceita;
    },
  };
};

describe("consentimento", () => {
  it("sem resposta, não aplica nada", () => {
    const { consentimento, aplicadas } = consentir(null);
    assert.equal(consentimento.respondido(), false);
    assert.deepEqual(aplicadas, []);
  });

  for (const aceita of [true, false]) {
    it(`aplica a resposta guardada, sem a gravar de novo: ${aceita}`, () => {
      const { consentimento, aplicadas, passos } = consentir(aceita);
      assert.equal(consentimento.respondido(), true);
      assert.deepEqual(aplicadas, [aceita]);
      assert.deepEqual(passos, ["aplica"]);
    });

    it(`grava a resposta e então a aplica: ${aceita}`, () => {
      const { consentimento, aplicadas, passos } = consentir(null);
      consentimento.responder(aceita);
      assert.equal(consentimento.respondido(), true);
      assert.deepEqual(aplicadas, [aceita]);
      assert.deepEqual(passos, ["grava", "aplica"]);
    });

    it(`acompanha a resposta de outra página, uma vez: ${aceita}`, () => {
      const { consentimento, aplicadas, outra } = consentir(!aceita);
      outra(aceita);
      consentimento.reler();
      consentimento.reler();
      assert.deepEqual(aplicadas, [!aceita, aceita]);
    });
  }

  it("acompanha a primeira resposta, dada em outra página", () => {
    const { consentimento, aplicadas, outra } = consentir(null);
    consentimento.reler();
    assert.deepEqual(aplicadas, []);
    outra(true);
    consentimento.reler();
    assert.equal(consentimento.respondido(), true);
    assert.deepEqual(aplicadas, [true]);
  });

  it("a resposta que sumiu não muda a da página aberta", () => {
    const { consentimento, aplicadas, outra } = consentir(false);
    outra(null);
    consentimento.reler();
    assert.equal(consentimento.respondido(), true);
    assert.deepEqual(aplicadas, [false]);
  });

  it("a mesma resposta, dada de novo, é aplicada de novo", () => {
    const { consentimento, aplicadas } = consentir(false);
    consentimento.responder(false);
    assert.deepEqual(aplicadas, [false, false]);
    // Controle: reler logo depois não a repete.
    consentimento.reler();
    assert.equal(aplicadas.length, 2);
  });
});

// ---------------------------------------------------------------------------
// DO COMEÇO AO FIM
// ---------------------------------------------------------------------------

describe("do aceite à recusa, em duas páginas do mesmo navegador", () => {
  /**
   * @param {{ cookie: string }} documento - O documento, com os cookies do navegador.
   * @returns {{ consentimento: import("../../falhaviva/paginas/estaticos/consentimento.js").Consentimento,
   * janela: Record<string, any>, buscas: string[] }} A página.
   */
  const abrir = (documento) => {
    /** @type {Record<string, any>} */
    const janela = {};
    /** @type {string[]} */
    const buscas = [];
    const aplicar = criarMedicao(ID, janela, {
      buscar: (endereco) => buscas.push(endereco),
      apagarCookies: () => apagarDaMedicao(documento, HOST),
    });
    const guarda = criarGuarda(documento, true, emMemoria().obter);
    return { consentimento: criarConsentimento(guarda, aplicar), janela, buscas };
  };

  it("a recusa numa cala a outra e apaga os cookies da medição", () => {
    const { documento, nomes } = comCookies();
    const uma = abrir(documento);
    assert.equal(uma.consentimento.respondido(), false);
    uma.consentimento.responder(true);
    documento.cookie = "_ga=GA1; Domain=.ryanmorais.com.br; Path=/";

    const outra = abrir(documento);
    // Controle: o aceite vale na segunda, que também mede.
    assert.equal(outra.buscas.length, 1);
    outra.consentimento.responder(false);
    assert.deepEqual(nomes(), [`${NOME}@${PAI}`]);

    assert.equal(uma.janela[DESLIGADA], false);
    uma.consentimento.reler();
    assert.equal(uma.janela[DESLIGADA], true);
    assert.equal(uma.buscas.length, 1);
    // Uma página aberta depois não mede.
    assert.deepEqual(abrir(documento).buscas, []);
  });
});
