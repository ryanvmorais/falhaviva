/**
 * @file Testes do disparo de reserva: a decisão, os pedidos, as recusas e a entrada do Worker.
 *
 * O relógio é um número fixo, e a rede é um dublê que guarda cada pedido e devolve respostas
 * montadas, em ordem; um pedido a mais reprova. Toda resposta traz um texto marcado no corpo e num
 * cabeçalho, e o token é um valor marcado: nenhum dos três pode chegar a uma mensagem. O prazo é
 * uma rejeição imediata. Na entrada, o `fetch`, o `Date.now` e o `console` do global são trocados
 * pelos mesmos dublês, só durante cada teste. Nada usa a rede nem espera.
 */

// @ts-check

import assert from "node:assert/strict";
import { describe, it } from "node:test";

import {
  conferir,
  Falha,
  horasEMinutos,
  INTERVALO_ENTRE_PEDIDOS,
  LIMITE_DA_COLETA,
  LISTA,
  PAGINA,
  PEDIDO,
  PRAZO,
  TETO_DA_LISTA,
  TETO_DO_HEAD,
} from "../../hospedagem/reserva/decisao.js";
import trabalhador from "../../hospedagem/reserva/reserva.js";

const MINUTO = 60 * 1000;
const HORA = 60 * MINUTO;

// O momento da coleta, como a página o traz, e o mesmo em milissegundos.
const COLETADO_EM = "2026-12-03T08:17:05.432Z";
const COLETA = Date.UTC(2026, 11, 3, 8, 17, 5, 432);

// Os valores marcados: nenhum pode aparecer numa mensagem ou numa linha.
const TOKEN = "github_pat_TOKEN-MARCADO";
const NO_CORPO = "CORPO-MARCADO";
const NO_CABECALHO = "CABECALHO-MARCADO";

// Os cabeçalhos que os dois pedidos ao GitHub levam, inteiros.
const AO_GITHUB = {
  Accept: "application/vnd.github+json",
  Authorization: `Bearer ${TOKEN}`,
  "User-Agent": "falhaviva-reserva",
  "X-GitHub-Api-Version": "2026-03-10",
};

const codificador = new TextEncoder();

/** @typedef {import("../../hospedagem/reserva/decisao.js").Conferencia} Conferencia */

/**
 * @typedef {object} Pedido
 * @property {string} endereco - O endereço.
 * @property {RequestInit} opcoes - As opções, como chegaram.
 */

/**
 * Uma resposta montada, ou o que fazer no lugar dela.
 *
 * @typedef {Response | (() => Promise<Response>)} Resposta
 */

// ---------------------------------------------------------------------------
// RESPOSTAS
// Todas com o texto marcado no corpo e num cabeçalho.
// ---------------------------------------------------------------------------

/**
 * Monta uma resposta.
 *
 * @param {BodyInit | null} corpo - O corpo.
 * @param {number} [status=200] - O código.
 * @returns {Response} A resposta.
 */
const responder = (corpo, status = 200) =>
  new Response(corpo, { status, headers: { "X-Marcado": NO_CABECALHO } });

/**
 * Monta a cabeça de uma página.
 *
 * @param {string} [marcas] - O que vai no lugar da marca.
 * @returns {string} Do início ao `</head>`, inclusive.
 */
const cabeca = (marcas = `data-coleta="${COLETADO_EM}"`) =>
  '<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>FalhaViva</title>' +
  `<script src="/estaticos/abc/preparo.js" data-nomes="{}" ${marcas}></script></head>`;

/**
 * Monta a página inicial.
 *
 * @param {string} [marcas] - O que vai no lugar da marca.
 * @param {string} [corpo] - O que vem depois do `</head>`.
 * @returns {Response} A resposta, com 200.
 */
const pagina = (marcas, corpo = "") =>
  responder(`${cabeca(marcas)}<body>${NO_CORPO}${corpo}</body></html>`);

/**
 * Monta um corpo que chega em blocos.
 *
 * @param {Uint8Array} bytes - O conteúdo.
 * @param {number} tamanho - O tamanho de cada bloco.
 * @returns {ReadableStream<Uint8Array>} O corpo.
 */
const emBlocos = (bytes, tamanho) => {
  let lidos = 0;
  return new ReadableStream({
    pull: (controle) => {
      if (lidos >= bytes.byteLength) {
        controle.close();
        return;
      }
      controle.enqueue(bytes.slice(lidos, lidos + tamanho));
      lidos += tamanho;
    },
  });
};

/**
 * Monta uma execução do workflow.
 *
 * @param {string} status - O `status`.
 * @param {number} criada - Quando ela foi criada, em milissegundos.
 * @returns {Record<string, unknown>} A execução, com campos que a decisão não lê.
 */
const execucao = (status, criada) => ({
  id: 47085075545,
  name: NO_CORPO,
  status,
  conclusion: status === "completed" ? "failure" : null,
  // Como o GitHub escreve: sem milissegundos.
  created_at: new Date(Math.floor(criada / 1000) * 1000).toISOString().replace(".000Z", "Z"),
});

/**
 * Monta a lista de execuções.
 *
 * @param {...unknown} execucoes - As execuções.
 * @returns {Response} A resposta, com 200.
 */
const lista = (...execucoes) =>
  responder(JSON.stringify({ total_count: 12, marcado: NO_CORPO, workflow_runs: execucoes }));

/**
 * A resposta do pedido aceito, com a execução criada.
 *
 * @returns {Response} A resposta, com 200.
 */
const aceito = () => responder(JSON.stringify({ workflow_run_id: 1, marcado: NO_CORPO }));

// O pedido que não volta no prazo.
const semResposta = async () => {
  throw new DOMException("O prazo passou.", "TimeoutError");
};

// ---------------------------------------------------------------------------
// AUXILIARES
// ---------------------------------------------------------------------------

/**
 * Monta a rede falsa.
 *
 * @param {...Resposta} respostas - As respostas, na ordem dos pedidos.
 * @returns {{ buscar: (endereco: string, opcoes: RequestInit) => Promise<Response>,
 *   pedidos: Pedido[] }} A função de rede e os pedidos que ela recebeu.
 */
const rede = (...respostas) => {
  /** @type {Pedido[]} */
  const pedidos = [];
  const fila = [...respostas];
  return {
    pedidos,
    buscar: async (endereco, opcoes) => {
      pedidos.push({ endereco, opcoes });
      const proxima = fila.shift();
      assert.ok(proxima !== undefined, `um pedido a mais: ${endereco}`);
      return typeof proxima === "function" ? proxima() : proxima;
    },
  };
};

/**
 * Roda uma conferência.
 *
 * @param {number} agora - O relógio, em milissegundos.
 * @param {Resposta[]} respostas - As respostas, na ordem dos pedidos.
 * @param {{ token: string | undefined }} [segredo] - O token; um objeto, para que um `undefined`
 *   chegue como ausente.
 * @returns {Promise<{ conferencia: Promise<Conferencia>, pedidos: Pedido[] }>} A conferência e
 *   os pedidos.
 */
const rodar = async (agora, respostas, { token } = { token: TOKEN }) => {
  const { buscar, pedidos } = rede(...respostas);
  const conferencia = conferir({ agora: () => agora, buscar, token });
  await conferencia.catch(() => undefined);
  return { conferencia, pedidos };
};

/**
 * Espera a falha de uma conferência e confere o que ela não pode trazer.
 *
 * @param {Promise<unknown>} conferencia - A conferência.
 * @returns {Promise<string>} O motivo.
 */
const motivo = async (conferencia) => {
  try {
    await conferencia;
  } catch (erro) {
    assert.ok(erro instanceof Falha, String(erro));
    assert.equal(erro.cause, undefined);
    assert.equal(erro.linha, `falha: ${erro.message}`);
    for (const marcado of [TOKEN, NO_CORPO, NO_CABECALHO]) {
      assert.ok(!erro.message.includes(marcado), `${marcado} na mensagem`);
    }
    return erro.message;
  }
  return assert.fail("a conferência não falhou");
};

/**
 * Tira o prazo de um pedido, depois de conferir que ele existe e não venceu.
 *
 * @param {Pedido} pedido - O pedido.
 * @returns {Record<string, unknown>} O endereço e as opções, sem o prazo.
 */
const semPrazo = ({ endereco, opcoes }) => {
  const { signal, ...resto } = opcoes;
  assert.ok(signal instanceof AbortSignal);
  assert.equal(signal.aborted, false);
  return { endereco, ...resto };
};

// Os momentos dos dois lados de cada limite.
const NO_LIMITE = COLETA + LIMITE_DA_COLETA;
const VELHA = NO_LIMITE + 1;

// ---------------------------------------------------------------------------
// CONSTANTES
// ---------------------------------------------------------------------------

describe("constantes", () => {
  it("os limites, os tetos e o prazo", () => {
    assert.equal(LIMITE_DA_COLETA, 13 * HORA);
    assert.equal(INTERVALO_ENTRE_PEDIDOS, 3 * HORA);
    assert.equal(TETO_DO_HEAD, 64 * 1024);
    assert.equal(TETO_DA_LISTA, 256 * 1024);
    assert.equal(PRAZO, 10 * 1000);
  });

  it("os três endereços", () => {
    const api = "https://api.github.com/repos/ryanvmorais/falhaviva/actions/workflows/publicar.yml";
    assert.equal(PAGINA, "https://falhaviva.ryanmorais.com.br/");
    assert.equal(LISTA, `${api}/runs?per_page=1`);
    assert.equal(PEDIDO, `${api}/dispatches`);
  });

  it("as horas e os minutos, para baixo", () => {
    assert.equal(horasEMinutos(0), "0 h 0 min");
    assert.equal(horasEMinutos(MINUTO - 1), "0 h 0 min");
    assert.equal(horasEMinutos(13 * HORA + 59 * MINUTO + 59_999), "13 h 59 min");
    assert.equal(horasEMinutos(-1), "0 h 0 min");
  });
});

// ---------------------------------------------------------------------------
// DECISÃO
// ---------------------------------------------------------------------------

describe("decisão: a idade da coleta", () => {
  it("com 13 horas exatas, em dia, e o GitHub não é consultado", async () => {
    const { conferencia, pedidos } = await rodar(NO_LIMITE, [pagina()]);
    assert.deepEqual(await conferencia, {
      resultado: "em dia",
      linha: `em dia: coleta de ${COLETADO_EM}, com 13 h 0 min`,
    });
    assert.deepEqual(
      pedidos.map((pedido) => pedido.endereco),
      [PAGINA],
    );
  });

  it("um milissegundo depois, a lista é pedida", async () => {
    const { conferencia, pedidos } = await rodar(VELHA, [pagina(), lista(), aceito()]);
    assert.equal((await conferencia).resultado, "pedida");
    assert.deepEqual(
      pedidos.map((pedido) => pedido.endereco),
      [PAGINA, LISTA, PEDIDO],
    );
  });

  it("sem token, a coleta em dia não falha", async () => {
    const { conferencia } = await rodar(NO_LIMITE, [pagina()], { token: undefined });
    assert.equal((await conferencia).resultado, "em dia");
  });
});

describe("decisão: a publicação mais recente", () => {
  for (const status of ["queued", "in_progress", "waiting"]) {
    it(`"${status}": dispensada, mesmo criada há um dia`, async () => {
      const ultima = execucao(status, VELHA - 24 * HORA);
      const { conferencia, pedidos } = await rodar(VELHA, [pagina(), lista(ultima)]);
      assert.deepEqual(await conferencia, {
        resultado: "dispensada",
        linha:
          `pedido dispensado: coleta de ${COLETADO_EM}, com 13 h 0 min; ` +
          "publicação na fila ou em andamento",
      });
      assert.equal(pedidos.length, 2);
    });
  }

  it("terminada há 2 h 59 min 59,999 s: dispensada", async () => {
    // O `created_at` não tem milissegundos: o relógio é que anda.
    const criada = COLETA + 11 * HORA - 432;
    const agora = criada + INTERVALO_ENTRE_PEDIDOS - 1;
    assert.ok(agora > NO_LIMITE);
    const { conferencia, pedidos } = await rodar(agora, [
      pagina(),
      lista(execucao("completed", criada)),
    ]);
    assert.deepEqual(await conferencia, {
      resultado: "dispensada",
      linha:
        `pedido dispensado: coleta de ${COLETADO_EM}, com 13 h 59 min; ` +
        "última publicação há 2 h 59 min",
    });
    assert.equal(pedidos.length, 2);
  });

  it("terminada há 3 horas exatas: pedida", async () => {
    const criada = COLETA + 11 * HORA - 432;
    const agora = criada + INTERVALO_ENTRE_PEDIDOS;
    const { conferencia, pedidos } = await rodar(agora, [
      pagina(),
      lista(execucao("completed", criada)),
      aceito(),
    ]);
    assert.deepEqual(await conferencia, {
      resultado: "pedida",
      linha: `publicação pedida: coleta de ${COLETADO_EM}, com 13 h 59 min`,
    });
    assert.equal(pedidos.length, 3);
  });

  it("lista vazia: pedida", async () => {
    const { conferencia } = await rodar(VELHA, [pagina(), lista(), aceito()]);
    assert.deepEqual(await conferencia, {
      resultado: "pedida",
      linha: `publicação pedida: coleta de ${COLETADO_EM}, com 13 h 0 min`,
    });
  });

  it("criada depois do relógio da hospedagem: dispensada, com zero", async () => {
    const ultima = execucao("completed", VELHA + 5 * MINUTO);
    const { conferencia } = await rodar(VELHA, [pagina(), lista(ultima)]);
    assert.match((await conferencia).linha, /; última publicação há 0 h 0 min$/);
  });

  it("o GitHub aceita com 204, a resposta da versão anterior", async () => {
    const { conferencia } = await rodar(VELHA, [pagina(), lista(), responder(null, 204)]);
    assert.equal((await conferencia).resultado, "pedida");
  });
});

// ---------------------------------------------------------------------------
// PEDIDOS
// ---------------------------------------------------------------------------

describe("pedidos", () => {
  it("os três, byte a byte, e o token só nos dois ao GitHub", async () => {
    const { conferencia, pedidos } = await rodar(VELHA, [pagina(), lista(), aceito()]);
    await conferencia;
    assert.deepEqual(pedidos.map(semPrazo), [
      // Controle: o da página não leva cabeçalho nenhum.
      { endereco: PAGINA, method: "GET", redirect: "manual" },
      { endereco: LISTA, method: "GET", headers: AO_GITHUB, redirect: "manual" },
      {
        endereco: PEDIDO,
        method: "POST",
        headers: { ...AO_GITHUB, "Content-Type": "application/json" },
        body: '{"ref":"main"}',
        redirect: "manual",
      },
    ]);
  });

  it("nada do que foi lido entra num pedido", async () => {
    // Um endereço na resposta, com o texto marcado: nem ele nem o momento lido vão a um pedido.
    const endereco = `https://${NO_CORPO.toLowerCase()}.example/`;
    const ultima = { ...execucao("completed", VELHA - 4 * HORA), url: endereco };
    const { conferencia, pedidos } = await rodar(VELHA, [pagina(), lista(ultima), aceito()]);
    await conferencia;
    for (const pedido of pedidos) {
      const texto = JSON.stringify(semPrazo(pedido)).toLowerCase();
      for (const lido of [NO_CORPO, COLETADO_EM]) {
        assert.ok(!texto.includes(lido.toLowerCase()), `${lido} em ${texto}`);
      }
    }
  });
});

// ---------------------------------------------------------------------------
// RECUSAS DA PÁGINA
// Cada recusa tem o controle: o mesmo caso, na forma aceita, chega à decisão.
// ---------------------------------------------------------------------------

describe("recusas da página", () => {
  it("503", async () => {
    const { conferencia } = await rodar(NO_LIMITE, [responder(cabeca(), 503)]);
    assert.equal(await motivo(conferencia), "a página respondeu 503");
  });

  it("301, sem segundo pedido e sem seguir o redirecionamento", async () => {
    const redireciona = new Response(cabeca(), {
      status: 301,
      headers: { Location: "https://example.com/", "X-Marcado": NO_CABECALHO },
    });
    const { conferencia, pedidos } = await rodar(NO_LIMITE, [redireciona]);
    assert.equal(await motivo(conferencia), "a página respondeu 301");
    assert.equal(pedidos.length, 1);
    assert.equal(pedidos[0].opcoes.redirect, "manual");
  });

  it("o prazo, no pedido", async () => {
    const { conferencia } = await rodar(NO_LIMITE, [semResposta]);
    assert.equal(await motivo(conferencia), "a página não respondeu no prazo");
  });

  it("o prazo, no meio do corpo", async () => {
    let entregue = false;
    const corpo = new ReadableStream({
      pull: (controle) => {
        if (entregue) {
          controle.error(new DOMException("O prazo passou.", "TimeoutError"));
          return;
        }
        entregue = true;
        controle.enqueue(codificador.encode('<html><head><script data-coleta="'));
      },
    });
    const { conferencia } = await rodar(NO_LIMITE, [responder(corpo)]);
    assert.equal(await motivo(conferencia), "a página não respondeu no prazo");
  });

  it("a leitura para no </head> e cancela o resto", async () => {
    let cancelado = false;
    let entregue = false;
    const corpo = new ReadableStream({
      pull: (controle) => {
        // Um segundo bloco reprovaria: a leitura tem de parar no primeiro.
        assert.ok(!entregue, "a leitura passou do </head>");
        entregue = true;
        controle.enqueue(codificador.encode(`${cabeca()}<body>`));
      },
      cancel: () => {
        cancelado = true;
      },
      // Sem fila: um bloco só é pedido quando a leitura o pede.
    }, { highWaterMark: 0 });
    const { conferencia } = await rodar(NO_LIMITE, [responder(corpo)]);
    assert.equal((await conferencia).resultado, "em dia");
    assert.ok(cancelado);
  });

  // O `</head>` terminando no último byte do teto, ou um depois; inteiro ou em blocos de 7 bytes,
  // que cortam a marca e o `</head>` ao meio.
  for (const tamanho of [Infinity, 7]) {
    const blocos = tamanho === Infinity ? "num bloco só" : "em blocos";

    /**
     * @param {number} sobra - Os bytes entre a marca e o `</head>`.
     * @returns {Response} A página.
     */
    const comSobra = (sobra) => {
      const inicio = cabeca().slice(0, -"</head>".length);
      const texto = `${inicio}${" ".repeat(sobra)}</head><body>${"x".repeat(100)}</body>`;
      const bytes = codificador.encode(texto);
      return responder(tamanho === Infinity ? bytes : emBlocos(bytes, tamanho));
    };
    const cabe = TETO_DO_HEAD - codificador.encode(cabeca()).byteLength;

    it(`o <head> que passa do teto, ${blocos}`, async () => {
      const { conferencia } = await rodar(NO_LIMITE, [comSobra(cabe + 1)]);
      assert.equal(await motivo(conferencia), "o <head> da página passou do limite");
    });

    it(`controle: o <head> que termina no último byte do teto, ${blocos}`, async () => {
      const { conferencia } = await rodar(NO_LIMITE, [comSobra(cabe)]);
      assert.equal((await conferencia).resultado, "em dia");
    });
  }

  it("o <head> que passa do teto por um byte e termina ali", async () => {
    const um = TETO_DO_HEAD - codificador.encode(cabeca()).byteLength + 1;
    const texto = `${cabeca().slice(0, -"</head>".length)}${" ".repeat(um)}</head>`;
    assert.equal(codificador.encode(texto).byteLength, TETO_DO_HEAD + 1);
    const { conferencia } = await rodar(NO_LIMITE, [responder(texto)]);
    assert.equal(await motivo(conferencia), "o <head> da página passou do limite");
  });

  it("a página que termina sem </head>", async () => {
    const corta = responder(cabeca().slice(0, -"</head>".length));
    const { conferencia } = await rodar(NO_LIMITE, [corta]);
    assert.equal(
      await motivo(conferencia),
      "o momento da coleta não está no <head>, ou está mais de uma vez",
    );
  });

  it("sem corpo", async () => {
    const { conferencia } = await rodar(NO_LIMITE, [responder(null)]);
    assert.equal(
      await motivo(conferencia),
      "o momento da coleta não está no <head>, ou está mais de uma vez",
    );
  });

  const marca = `data-coleta="${COLETADO_EM}"`;
  for (const [caso, marcas, depois] of [
    ["ausente", 'data-outra="1"', ""],
    ["duas vezes", `${marca} ${marca}`, ""],
    ["só depois do </head>", 'data-outra="1"', `<p ${marca}></p>`],
  ]) {
    it(`a marca ${caso}`, async () => {
      const { conferencia } = await rodar(NO_LIMITE, [pagina(marcas, depois)]);
      assert.equal(
        await motivo(conferencia),
        "o momento da coleta não está no <head>, ou está mais de uma vez",
      );
    });
  }

  it("controle: uma marca no <head> e outra depois, que é ignorada", async () => {
    const depois = '<p data-coleta="2099-01-01T00:00:00.000Z"></p>';
    const { conferencia } = await rodar(NO_LIMITE, [pagina(undefined, depois)]);
    assert.equal((await conferencia).resultado, "em dia");
  });

  for (const [caso, valor] of [
    ["sem milissegundos", "2026-12-03T08:17:05Z"],
    ["com fuso", "2026-12-03T08:17:05.432+00:00"],
    ["com espaço", " 2026-12-03T08:17:05.432Z"],
    ["com o texto marcado", `2026-12-03T08:17:05.432Z${NO_CORPO}`],
    ["vazia", ""],
    ["31 de fevereiro", "2026-02-31T08:17:05.432Z"],
    ["25 horas", "2026-12-03T25:17:05.432Z"],
  ]) {
    it(`a forma: ${caso}`, async () => {
      const { conferencia } = await rodar(NO_LIMITE, [pagina(`data-coleta="${valor}"`)]);
      assert.equal(await motivo(conferencia), "o momento da coleta está fora da forma");
    });
  }

  it("controle: 28 de fevereiro, na forma", async () => {
    const valor = "2026-02-28T08:17:05.432Z";
    const agora = Date.parse(valor);
    const { conferencia } = await rodar(agora, [pagina(`data-coleta="${valor}"`)]);
    assert.equal((await conferencia).linha, `em dia: coleta de ${valor}, com 0 h 0 min`);
  });

  it("o momento posterior ao relógio", async () => {
    const { conferencia } = await rodar(COLETA - 1, [pagina()]);
    assert.equal(await motivo(conferencia), "o momento da coleta é posterior ao relógio");
  });

  it("controle: o momento igual ao relógio", async () => {
    const { conferencia } = await rodar(COLETA, [pagina()]);
    assert.equal((await conferencia).linha, `em dia: coleta de ${COLETADO_EM}, com 0 h 0 min`);
  });
});

// ---------------------------------------------------------------------------
// RECUSAS DO GITHUB
// Nenhuma mensagem traz o token nem um trecho de resposta; o código aparece.
// ---------------------------------------------------------------------------

describe("recusas do GitHub", () => {
  for (const token of [undefined, ""]) {
    it(`sem token (${JSON.stringify(token)}), e o GitHub não é consultado`, async () => {
      const { conferencia, pedidos } = await rodar(VELHA, [pagina()], { token });
      assert.equal(await motivo(conferencia), "falta o segredo TOKEN_DO_DISPARO");
      assert.equal(pedidos.length, 1);
    });
  }

  for (const codigo of [401, 403, 404]) {
    it(`${codigo} na lista`, async () => {
      const { conferencia, pedidos } = await rodar(VELHA, [pagina(), responder(NO_CORPO, codigo)]);
      assert.equal(
        await motivo(conferencia),
        `o GitHub respondeu ${codigo} à lista de execuções`,
      );
      assert.equal(pedidos.length, 2);
    });

    it(`${codigo} no pedido`, async () => {
      const recusa = responder(NO_CORPO, codigo);
      const { conferencia } = await rodar(VELHA, [pagina(), lista(), recusa]);
      assert.equal(
        await motivo(conferencia),
        `o GitHub respondeu ${codigo} ao pedido de publicação`,
      );
    });
  }

  it("o prazo, na lista e no pedido", async () => {
    const naLista = await rodar(VELHA, [pagina(), semResposta]);
    assert.equal(await motivo(naLista.conferencia), "o GitHub não respondeu no prazo");
    const noPedido = await rodar(VELHA, [pagina(), lista(), semResposta]);
    assert.equal(await motivo(noPedido.conferencia), "o GitHub não respondeu no prazo");
  });

  const foraDaForma = "a lista de execuções veio fora da forma";
  const criada = VELHA - 4 * HORA;

  /**
   * Monta a lista com uma execução que tem campos trocados.
   *
   * @param {Record<string, unknown>} campos - Os campos trocados.
   * @returns {string} O corpo.
   */
  const comCampos = (campos) =>
    JSON.stringify({ workflow_runs: [{ ...execucao("completed", criada), ...campos }] });

  for (const [caso, corpo] of [
    ["JSON quebrado", `{"workflow_runs": [${NO_CORPO}`],
    ["sem a lista", JSON.stringify({ marcado: NO_CORPO })],
    ["nulo", "null"],
    ["uma lista solta", JSON.stringify([execucao("completed", criada)])],
    ["execução nula", JSON.stringify({ workflow_runs: [null] })],
    // Um objeto que imita uma lista: só uma lista de verdade é lida.
    [
      "lista imitada",
      JSON.stringify({ workflow_runs: { length: 1, 0: execucao("completed", criada) } }),
    ],
    ["status nulo", comCampos({ status: null })],
    ["status número", comCampos({ status: 1 })],
    ["sem status", comCampos({ status: undefined })],
    ["created_at com milissegundos", comCampos({ created_at: "2026-12-03T17:00:00.000Z" })],
    ["created_at marcado", comCampos({ created_at: NO_CORPO })],
    ["created_at número", comCampos({ created_at: criada })],
    ["31 de fevereiro", comCampos({ created_at: "2026-02-31T17:00:00Z" })],
  ]) {
    it(`a lista: ${caso}`, async () => {
      const { conferencia, pedidos } = await rodar(VELHA, [pagina(), responder(corpo)]);
      assert.equal(await motivo(conferencia), foraDaForma);
      assert.equal(pedidos.length, 2);
    });
  }

  it("a lista acima do teto", async () => {
    const enorme = JSON.stringify({ workflow_runs: [], marcado: "x".repeat(TETO_DA_LISTA) });
    const { conferencia } = await rodar(VELHA, [pagina(), responder(enorme)]);
    assert.equal(await motivo(conferencia), foraDaForma);
  });

  it("controle: a lista no teto exato, em blocos", async () => {
    const base = JSON.stringify({ workflow_runs: [], marcado: "" });
    const cheia = JSON.stringify({
      workflow_runs: [],
      marcado: "x".repeat(TETO_DA_LISTA - base.length),
    });
    assert.equal(cheia.length, TETO_DA_LISTA);
    const corpo = emBlocos(codificador.encode(cheia), 4096);
    const { conferencia } = await rodar(VELHA, [pagina(), responder(corpo), aceito()]);
    assert.equal((await conferencia).resultado, "pedida");
  });

  it("controle: a execução com campos a mais, na forma", async () => {
    const ultima = execucao("completed", criada);
    const { conferencia } = await rodar(VELHA, [pagina(), lista(ultima), aceito()]);
    assert.equal((await conferencia).resultado, "pedida");
  });
});

// ---------------------------------------------------------------------------
// ENTRADA
// O tratador do relógio, com o global trocado: cada resultado escreve uma linha, e uma falha é
// escrita como erro e lançada de novo.
// ---------------------------------------------------------------------------

/**
 * Roda o tratador do relógio com a rede, o relógio e o registro trocados.
 *
 * @param {import("node:test").TestContext} t - O contexto do teste, que desfaz as trocas no fim.
 * @param {number | (() => number)} agora - O relógio, ou o que o `Date.now` faz no lugar dele.
 * @param {Resposta[]} respostas - As respostas, na ordem dos pedidos.
 * @param {Record<string, unknown>} [ambiente] - Os segredos do Worker.
 * @returns {Promise<{ invocacao: Promise<void>, pedidos: Pedido[], registro: unknown[][],
 *   erros: unknown[][] }>} A invocação, os pedidos e as linhas escritas, por saída.
 */
const disparar = async (t, agora, respostas, ambiente = { TOKEN_DO_DISPARO: TOKEN }) => {
  const { buscar, pedidos } = rede(...respostas);
  t.mock.method(globalThis, "fetch", buscar);
  t.mock.method(Date, "now", typeof agora === "function" ? agora : () => agora);
  const log = t.mock.method(console, "log", () => undefined);
  const error = t.mock.method(console, "error", () => undefined);
  const invocacao = trabalhador.scheduled({ cron: "47 * * * *" }, ambiente);
  await invocacao.catch(() => undefined);
  return {
    invocacao,
    pedidos,
    registro: log.mock.calls.map((chamada) => chamada.arguments),
    erros: error.mock.calls.map((chamada) => chamada.arguments),
  };
};

describe("entrada", () => {
  it("só o tratador do relógio: nenhum pedido roda a conferência", () => {
    assert.deepEqual(Object.keys(trabalhador), ["scheduled"]);
  });

  it("em dia: a linha no registro, sem consultar o GitHub", async (t) => {
    const { invocacao, pedidos, registro, erros } = await disparar(t, NO_LIMITE, [pagina()]);
    assert.equal(await invocacao, undefined);
    assert.deepEqual(registro, [[`em dia: coleta de ${COLETADO_EM}, com 13 h 0 min`]]);
    assert.deepEqual(erros, []);
    assert.deepEqual(
      pedidos.map((pedido) => pedido.endereco),
      [PAGINA],
    );
  });

  it("pedida: o segredo do Worker vai nos pedidos ao GitHub", async (t) => {
    const respostas = [pagina(), lista(), aceito()];
    const { invocacao, pedidos, registro, erros } = await disparar(t, VELHA, respostas);
    assert.equal(await invocacao, undefined);
    assert.deepEqual(registro, [[`publicação pedida: coleta de ${COLETADO_EM}, com 13 h 0 min`]]);
    assert.deepEqual(erros, []);
    assert.deepEqual(
      pedidos.map((pedido) => pedido.opcoes.headers),
      [undefined, AO_GITHUB, { ...AO_GITHUB, "Content-Type": "application/json" }],
    );
  });

  it("dispensada, com a publicação em andamento", async (t) => {
    const respostas = [pagina(), lista(execucao("in_progress", VELHA - HORA))];
    const { invocacao, registro, erros } = await disparar(t, VELHA, respostas);
    assert.equal(await invocacao, undefined);
    assert.deepEqual(registro, [
      [
        `pedido dispensado: coleta de ${COLETADO_EM}, com 13 h 0 min; ` +
          "publicação na fila ou em andamento",
      ],
    ]);
    assert.deepEqual(erros, []);
  });

  it("dispensada, com a publicação recente", async (t) => {
    const respostas = [pagina(), lista(execucao("completed", VELHA - HORA))];
    const { invocacao, registro, erros } = await disparar(t, VELHA, respostas);
    assert.equal(await invocacao, undefined);
    assert.deepEqual(registro, [
      [
        `pedido dispensado: coleta de ${COLETADO_EM}, com 13 h 0 min; ` +
          "última publicação há 1 h 0 min",
      ],
    ]);
    assert.deepEqual(erros, []);
  });

  it("a falha é escrita como erro e lançada de novo", async (t) => {
    const { invocacao, registro, erros } = await disparar(t, VELHA, [responder(NO_CORPO, 503)]);
    assert.equal(await motivo(invocacao), "a página respondeu 503");
    assert.deepEqual(erros, [["falha: a página respondeu 503"]]);
    assert.deepEqual(registro, []);
  });

  it("sem o segredo, a coleta velha falha", async (t) => {
    const { invocacao, pedidos, erros } = await disparar(t, VELHA, [pagina()], {});
    assert.equal(await motivo(invocacao), "falta o segredo TOKEN_DO_DISPARO");
    assert.deepEqual(erros, [["falha: falta o segredo TOKEN_DO_DISPARO"]]);
    assert.equal(pedidos.length, 1);
  });

  it("uma exceção qualquer vira erro inesperado, sem a mensagem original", async (t) => {
    const original = new TypeError(`${NO_CORPO} ${NO_CABECALHO} ${TOKEN}`);
    const quebrado = () => {
      throw original;
    };
    const { invocacao, pedidos, registro, erros } = await disparar(t, quebrado, [pagina()]);
    assert.equal(await motivo(invocacao), "erro inesperado");
    assert.deepEqual(erros, [["falha: erro inesperado"]]);
    assert.deepEqual(registro, []);
    // A exceção nasceu depois da página, dentro da conferência.
    assert.equal(pedidos.length, 1);
  });
});
