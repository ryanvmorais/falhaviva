/**
 * @file A decisão do disparo de reserva: lê a idade da coleta no ar e pede a publicação.
 *
 * Não tem efeito colateral nem `import`: o relógio, a rede e o token vêm de quem chama, e os testes
 * os trocam por dublês. Só usa o que existe igual no Node e na plataforma da hospedagem: `fetch`,
 * `AbortSignal`, `Date` e `TextDecoder`. Nada do que é lido entra num pedido: os endereços, os
 * cabeçalhos e o corpo são constantes, e o token só vai ao GitHub.
 */

// @ts-check

// ---------------------------------------------------------------------------
// CONSTANTES
// Quem adapta um fork para publicar troca o site e o repositório; o resto deriva deles.
// ---------------------------------------------------------------------------

const MINUTO = 60 * 1000;
const HORA = 60 * MINUTO;

// As 12 horas entre as janelas do agendamento e 1 de tolerância ao atraso comum dele.
export const LIMITE_DA_COLETA = 13 * HORA;

// Dois pedidos ficam a pelo menos 3 horas um do outro: uma falha que persiste gera no máximo 8 por
// dia, e uma passageira é coberta em 3 horas.
export const INTERVALO_ENTRE_PEDIDOS = 3 * HORA;

// O `<head>` da página termina antes dos 2 KB; 64 KiB é folga sem ler a página inteira.
export const TETO_DO_HEAD = 64 * 1024;

// Uma execução só vem na lista; o JSON dela tem poucos KB.
export const TETO_DA_LISTA = 256 * 1024;

// Cada pedido, com a leitura do corpo, tem 10 segundos.
export const PRAZO = 10 * 1000;

const SITE = "https://falhaviva.ryanmorais.com.br";
const REPOSITORIO = "ryanvmorais/falhaviva";
const WORKFLOW = "publicar.yml";
const API = `https://api.github.com/repos/${REPOSITORIO}/actions/workflows/${WORKFLOW}`;

export const PAGINA = `${SITE}/`;
export const LISTA = `${API}/runs?per_page=1`;
export const PEDIDO = `${API}/dispatches`;

// A versão fixa da API: sem ela, o GitHub usa a padrão, que muda sem aviso a quem chama.
const VERSAO_DA_API = "2026-03-10";

// A API recusa pedido sem `User-Agent`.
const AGENTE = "falhaviva-reserva";

// O corpo do pedido, sem `inputs`: a comparação com o que está no ar nunca é pulada (RF-02).
const CORPO_DO_PEDIDO = '{"ref":"main"}';

// A marca que `moldura.py` escreve no `<head>`, e a forma do momento dentro dela. Um teste do
// pacote aplica as duas a uma página gerada: mudar a marca sem mudar a leitura reprova.
const MARCA = /data-coleta="([^"]*)"/g;
const FORMA_DA_COLETA = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/;

// O `created_at` de uma execução, sem os milissegundos.
const FORMA_DA_EXECUCAO = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/;

/**
 * A função de rede, com a forma do `fetch`.
 *
 * @callback Buscar
 * @param {string} endereco - O endereço.
 * @param {RequestInit} opcoes - O método, os cabeçalhos, o corpo, o redirecionamento e o prazo.
 * @returns {Promise<Response>} A resposta.
 */

/**
 * O que a conferência devolve quando não falha.
 *
 * @typedef {object} Conferencia
 * @property {"em dia" | "pedida" | "dispensada"} resultado - O que ela fez.
 * @property {string} linha - O texto do registro.
 */

/**
 * O que a leitura de um corpo dá.
 *
 * @typedef {object} Corpo
 * @property {string} texto - O que foi lido, até a parada, sem ela.
 * @property {boolean} parou - Se a parada apareceu.
 */

// ---------------------------------------------------------------------------
// FALHA
// A mensagem é sempre um motivo fixo, no máximo com o código da resposta: nunca um trecho de
// página, de resposta ou do token, e nunca a exceção original encadeada.
// ---------------------------------------------------------------------------

export class Falha extends Error {
  /**
   * @param {string} motivo - Um dos motivos fixos.
   */
  constructor(motivo) {
    super(motivo);
    this.name = "Falha";
  }

  /** @returns {string} O texto do registro. */
  get linha() {
    return `falha: ${this.message}`;
  }
}

// ---------------------------------------------------------------------------
// LEITURA
// Todo pedido tem prazo e não segue redirecionamento: um 3xx chega como resposta e cai na regra do
// código diferente do esperado.
// ---------------------------------------------------------------------------

/**
 * Faz um pedido, com o prazo e sem seguir redirecionamento.
 *
 * @param {Buscar} buscar - A função de rede.
 * @param {string} endereco - Um dos três endereços.
 * @param {RequestInit} opcoes - O método, os cabeçalhos e o corpo.
 * @param {string} motivo - O motivo da falha, se o pedido não volta.
 * @returns {Promise<Response>} A resposta.
 * @throws {Falha} Se o pedido não volta.
 */
const pedir = async (buscar, endereco, opcoes, motivo) => {
  try {
    return await buscar(endereco, {
      ...opcoes,
      redirect: "manual",
      signal: AbortSignal.timeout(PRAZO),
    });
  } catch {
    throw new Falha(motivo);
  }
};

/**
 * Lê o corpo em blocos, até o fim, até a parada ou até o teto, e cancela o resto.
 *
 * @param {Response} resposta - A resposta.
 * @param {number} teto - Quantos bytes se lê, no máximo.
 * @param {string} motivo - O motivo da falha, se a leitura não termina.
 * @param {string} [parada] - O texto em que a leitura para.
 * @returns {Promise<Corpo | null>} O que foi lido; `null` se o corpo passa do teto sem a parada.
 * @throws {Falha} Se a leitura não termina, no prazo do pedido.
 */
const lerCorpo = async (resposta, teto, motivo, parada) => {
  if (resposta.body === null) {
    return { texto: "", parou: false };
  }
  const leitor = resposta.body.getReader();
  const decodificador = new TextDecoder();
  let texto = "";
  let lidos = 0;
  try {
    for (;;) {
      const { done, value } = await leitor.read();
      if (done) {
        return { texto: texto + decodificador.decode(), parou: false };
      }
      const resto = teto - lidos;
      const bloco = value.subarray(0, resto);
      lidos += bloco.byteLength;
      texto += decodificador.decode(bloco, { stream: true });
      const onde = parada === undefined ? -1 : texto.indexOf(parada);
      if (onde >= 0) {
        return { texto: texto.slice(0, onde), parou: true };
      }
      if (value.byteLength > resto) {
        return null;
      }
    }
  } catch {
    throw new Falha(motivo);
  } finally {
    await leitor.cancel().catch(() => undefined);
  }
};

/**
 * Lê um momento, que tem de ter a forma e ser uma data que existe.
 *
 * @param {string} texto - O texto lido.
 * @param {RegExp} forma - A forma exata.
 * @returns {number | null} O momento em milissegundos; `null` fora da forma.
 */
const lerMomento = (texto, forma) => {
  if (!forma.test(texto)) {
    return null;
  }
  const momento = Date.parse(texto);
  if (Number.isNaN(momento)) {
    return null;
  }
  // Uma data que não existe, como 31 de fevereiro, vira outra ao ser escrita de volta.
  const escrito = new Date(momento).toISOString();
  return escrito === texto || escrito === texto.replace("Z", ".000Z") ? momento : null;
};

/**
 * Lê o momento da coleta no `<head>` da página inicial.
 *
 * @param {Buscar} buscar - A função de rede.
 * @returns {Promise<{ texto: string, momento: number }>} O momento, como escrito e em ms.
 * @throws {Falha} Se a página não pôde ser lida ou o momento não está nela, na forma.
 */
const lerColeta = async (buscar) => {
  const prazo = "a página não respondeu no prazo";
  const resposta = await pedir(buscar, PAGINA, { method: "GET" }, prazo);
  if (resposta.status !== 200) {
    await resposta.body?.cancel().catch(() => undefined);
    throw new Falha(`a página respondeu ${resposta.status}`);
  }
  const cabeca = await lerCorpo(resposta, TETO_DO_HEAD, prazo, "</head>");
  if (cabeca === null) {
    throw new Falha("o <head> da página passou do limite");
  }
  const marcas = cabeca.parou ? [...cabeca.texto.matchAll(MARCA)] : [];
  if (marcas.length !== 1) {
    throw new Falha("o momento da coleta não está no <head>, ou está mais de uma vez");
  }
  const texto = marcas[0][1];
  const momento = lerMomento(texto, FORMA_DA_COLETA);
  if (momento === null) {
    throw new Falha("o momento da coleta está fora da forma");
  }
  return { texto, momento };
};

// ---------------------------------------------------------------------------
// GITHUB
// Só os dois pedidos ao GitHub levam o token, e com os cabeçalhos fixos.
// ---------------------------------------------------------------------------

/**
 * Monta os cabeçalhos dos pedidos ao GitHub.
 *
 * @param {string} token - O token.
 * @returns {Record<string, string>} Os cabeçalhos.
 */
const cabecalhos = (token) => ({
  Accept: "application/vnd.github+json",
  Authorization: `Bearer ${token}`,
  "User-Agent": AGENTE,
  "X-GitHub-Api-Version": VERSAO_DA_API,
});

/**
 * Lê a execução mais recente do workflow de publicação.
 *
 * Só dois campos são lidos: `status`, um texto, e `created_at`, na forma.
 *
 * @param {Buscar} buscar - A função de rede.
 * @param {string} token - O token.
 * @returns {Promise<{ status: string, criada: number } | null>} A execução; `null` se não há.
 * @throws {Falha} Se a lista não pôde ser lida ou veio fora da forma.
 */
const lerUltima = async (buscar, token) => {
  const prazo = "o GitHub não respondeu no prazo";
  const opcoes = { method: "GET", headers: cabecalhos(token) };
  const resposta = await pedir(buscar, LISTA, opcoes, prazo);
  if (resposta.status !== 200) {
    await resposta.body?.cancel().catch(() => undefined);
    throw new Falha(`o GitHub respondeu ${resposta.status} à lista de execuções`);
  }
  const foraDaForma = "a lista de execuções veio fora da forma";
  const corpo = await lerCorpo(resposta, TETO_DA_LISTA, prazo);
  if (corpo === null) {
    throw new Falha(foraDaForma);
  }
  /** @type {unknown} */
  let lista;
  try {
    lista = JSON.parse(corpo.texto);
  } catch {
    throw new Falha(foraDaForma);
  }
  // Um número, um texto ou uma lista não têm o campo, e o `null` vira um objeto sem ele.
  const execucoes = /** @type {{ workflow_runs?: unknown }} */ (lista ?? {}).workflow_runs;
  if (!Array.isArray(execucoes)) {
    throw new Falha(foraDaForma);
  }
  if (execucoes.length === 0) {
    return null;
  }
  const { status, created_at } = /** @type {{ status?: unknown, created_at?: unknown }} */ (
    execucoes[0] ?? {}
  );
  const criada = typeof created_at === "string" ? lerMomento(created_at, FORMA_DA_EXECUCAO) : null;
  if (typeof status !== "string" || criada === null) {
    throw new Falha(foraDaForma);
  }
  return { status, criada };
};

/**
 * Pede uma execução do workflow de publicação na `main`, pelo gatilho manual.
 *
 * @param {Buscar} buscar - A função de rede.
 * @param {string} token - O token.
 * @returns {Promise<void>}
 * @throws {Falha} Se o GitHub não aceita o pedido.
 */
const pedirPublicacao = async (buscar, token) => {
  const opcoes = {
    method: "POST",
    headers: { ...cabecalhos(token), "Content-Type": "application/json" },
    body: CORPO_DO_PEDIDO,
  };
  const resposta = await pedir(buscar, PEDIDO, opcoes, "o GitHub não respondeu no prazo");
  await resposta.body?.cancel().catch(() => undefined);
  // A versão fixa responde 200 com a execução criada; a anterior respondia 204.
  if (resposta.status !== 200 && resposta.status !== 204) {
    throw new Falha(`o GitHub respondeu ${resposta.status} ao pedido de publicação`);
  }
};

// ---------------------------------------------------------------------------
// DECISÃO
// ---------------------------------------------------------------------------

/**
 * Escreve uma duração em horas e minutos, para baixo.
 *
 * @param {number} duracao - A duração em milissegundos.
 * @returns {string} O texto, como "13 h 0 min".
 */
export const horasEMinutos = (duracao) => {
  const minutos = Math.floor(Math.max(duracao, 0) / MINUTO);
  return `${Math.floor(minutos / 60)} h ${minutos % 60} min`;
};

/**
 * Confere a idade da coleta no ar e, se passou do limite, pede a publicação.
 *
 * Faz no máximo três pedidos de rede: a página, a lista de execuções e o pedido.
 *
 * @param {object} dependencias - O que vem da plataforma.
 * @param {() => number} dependencias.agora - O relógio, em milissegundos.
 * @param {Buscar} dependencias.buscar - A função de rede.
 * @param {string | undefined} dependencias.token - O token do GitHub; ausente, falta o segredo.
 * @returns {Promise<Conferencia>} O resultado e a linha do registro.
 * @throws {Falha} Se algo não pôde ser lido ou o GitHub recusou o pedido.
 */
export const conferir = async ({ agora, buscar, token }) => {
  // 1. A idade da coleta, contra o relógio da hospedagem.
  const coleta = await lerColeta(buscar);
  const momento = agora();
  const idade = momento - coleta.momento;
  if (idade < 0) {
    throw new Falha("o momento da coleta é posterior ao relógio");
  }
  const descricao = `coleta de ${coleta.texto}, com ${horasEMinutos(idade)}`;
  if (idade <= LIMITE_DA_COLETA) {
    return { resultado: "em dia", linha: `em dia: ${descricao}` };
  }

  // 2. O token, que só existe como segredo na hospedagem.
  if (!token) {
    throw new Falha("falta o segredo TOKEN_DO_DISPARO");
  }

  // 3. A publicação mais recente, por qualquer gatilho e com qualquer resultado.
  const ultima = await lerUltima(buscar, token);
  if (ultima !== null && ultima.status !== "completed") {
    return {
      resultado: "dispensada",
      linha: `pedido dispensado: ${descricao}; publicação na fila ou em andamento`,
    };
  }
  if (ultima !== null && momento - ultima.criada < INTERVALO_ENTRE_PEDIDOS) {
    const desde = horasEMinutos(momento - ultima.criada);
    return {
      resultado: "dispensada",
      linha: `pedido dispensado: ${descricao}; última publicação há ${desde}`,
    };
  }

  // 4. O pedido.
  await pedirPublicacao(buscar, token);
  return { resultado: "pedida", linha: `publicação pedida: ${descricao}` };
};
