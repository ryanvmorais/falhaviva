/**
 * @file Núcleo do consentimento, sem DOM.
 *
 * Guarda a resposta da pessoa e conduz o Consent Mode do Google Analytics 4. O documento, o
 * armazenamento, a janela e o que busca o script do Google vêm de quem chama. A resposta é `true`
 * para quem aceitou, `false` para quem recusou e `null` para quem ainda não respondeu.
 */

// @ts-check

// O nome, os valores e o domínio são os do site do domínio-pai: a resposta dada num vale no outro
// (RF-19).
const NOME = "cookies-accepted";
const DOMINIO = ".ryanmorais.com.br";

// 400 dias, em segundos: o teto que os navegadores aceitam.
const VALIDADE = 400 * 24 * 60 * 60;

// O começo do nome dos cookies da medição: `_ga` e `_ga_<identificador>`.
const DA_MEDICAO = "_ga";

const GTAG = "https://www.googletagmanager.com/gtag/js";

// Antes de qualquer resposta, tudo é negado. O aceite só muda o primeiro.
const NEGADOS = Object.freeze({
  analytics_storage: "denied",
  ad_storage: "denied",
  ad_user_data: "denied",
  ad_personalization: "denied",
});

// As páginas não têm anúncio, e a medição não alimenta nenhum.
const SEM_ANUNCIO = Object.freeze({
  allow_google_signals: false,
  allow_ad_personalization_signals: false,
});

/**
 * Dá o armazenamento. É uma função porque só de o citar o navegador pode lançar um erro.
 *
 * @callback ObterArmazenamento
 * @returns {Pick<Storage, "getItem" | "setItem" | "removeItem">}
 */

/**
 * Um lugar onde a resposta pode ficar, como texto. Qualquer passo pode lançar um erro.
 *
 * @typedef {object} Lugar
 * @property {() => string | null} ler - O texto guardado.
 * @property {(texto: string) => void} gravar - Guarda o texto.
 * @property {() => void} apagar - Tira o que está guardado.
 */

/**
 * Onde a resposta fica.
 *
 * @typedef {object} Guarda
 * @property {() => boolean | null} ler - A resposta guardada.
 * @property {(aceita: boolean) => void} gravar - Guarda a resposta.
 */

/**
 * O que a medição faz fora daqui.
 *
 * @typedef {object} Portas
 * @property {(endereco: string) => void} buscar - Busca o script do Google.
 * @property {() => void} apagarCookies - Apaga os cookies da medição.
 * @property {() => Date} [agora] - Dá a hora. Padrão: a do relógio.
 */

/**
 * O consentimento da página aberta.
 *
 * @typedef {object} Consentimento
 * @property {() => boolean} respondido - Se já há uma resposta.
 * @property {(aceita: boolean) => void} responder - Guarda e aplica uma resposta.
 * @property {() => void} reler - Acompanha a resposta dada em outra página.
 */

// ---------------------------------------------------------------------------
// COOKIES
// O navegador dá todos num texto só e os grava um por vez.
// ---------------------------------------------------------------------------

/**
 * Separa os cookies.
 *
 * @param {string} cookies - Todos, como o navegador os dá.
 * @returns {[string, string][]} O nome e o valor de cada um.
 */
const separar = (cookies) =>
  cookies.split(";").map((parte) => {
    const [nome, ...valor] = parte.trim().split("=");
    return [nome, valor.join("=")];
  });

/**
 * Apaga os cookies da medição.
 *
 * Um cookie só sai com o mesmo domínio com que entrou, e isso não se lê: são tentados o próprio host
 * e o domínio-pai, onde o Google os põe.
 *
 * @param {Pick<Document, "cookie">} documento - O documento.
 * @param {string} host - O nome do host da página.
 * @returns {void}
 */
export const apagarDaMedicao = (documento, host) => {
  try {
    const nomes = separar(documento.cookie).map(([nome]) => nome);
    for (const nome of nomes.filter((um) => um.startsWith(DA_MEDICAO))) {
      for (const dominio of ["", `; Domain=${host}`, `; Domain=${DOMINIO}`]) {
        documento.cookie = `${nome}=; Path=/; Max-Age=0${dominio}`;
      }
    }
  } catch {
    // Com os cookies bloqueados, não há nenhum para apagar.
  }
};

// ---------------------------------------------------------------------------
// LEITURA E GRAVAÇÃO
// O cookie vence o armazenamento. Os dois podem não existir, estar bloqueados ou cheios: nada disso
// pode parar a página.
// ---------------------------------------------------------------------------

/**
 * Dá o lugar da resposta nos cookies.
 *
 * @param {Pick<Document, "cookie">} documento - O documento.
 * @param {boolean} https - Se a página é HTTPS.
 * @returns {Lugar} O lugar.
 */
const noCookie = (documento, https) => {
  /**
   * @param {string} valor - O valor.
   * @param {number} validade - Em segundos; zero o apaga.
   */
  const escrever = (valor, validade) => {
    const atributos = `Domain=${DOMINIO}; Path=/; Max-Age=${validade}; SameSite=Lax`;
    documento.cookie = `${NOME}=${valor}; ${atributos}${https ? "; Secure" : ""}`;
  };
  return {
    ler: () => separar(documento.cookie).find(([nome]) => nome === NOME)?.[1] ?? null,
    gravar: (texto) => escrever(texto, VALIDADE),
    apagar: () => escrever("", 0),
  };
};

/**
 * Dá o lugar da resposta no armazenamento do navegador.
 *
 * @param {ObterArmazenamento} obter - Dá o armazenamento.
 * @returns {Lugar} O lugar.
 */
const noArmazenamento = (obter) => ({
  ler: () => obter().getItem(NOME),
  gravar: (texto) => obter().setItem(NOME, texto),
  apagar: () => obter().removeItem(NOME),
});

/**
 * Lê a resposta de um lugar.
 *
 * @param {Lugar} lugar - O lugar.
 * @returns {boolean | null} A resposta; `null` se não há nenhuma ou se não dá para ler.
 */
const lerDe = (lugar) => {
  try {
    const texto = lugar.ler();
    return texto === "true" || texto === "false" ? texto === "true" : null;
  } catch {
    return null;
  }
};

/**
 * Apaga a resposta de um lugar, se der.
 *
 * @param {Lugar} lugar - O lugar.
 * @returns {void}
 */
const apagarDe = (lugar) => {
  try {
    lugar.apagar();
  } catch {
    // Um lugar que não se usa não tem o que apagar.
  }
};

/**
 * Guarda a resposta num lugar e confere, lendo de volta.
 *
 * O cookie de um domínio que não é o da página some sem erro.
 *
 * @param {Lugar} lugar - O lugar.
 * @param {boolean} aceita - A resposta.
 * @returns {boolean} Se ficou.
 */
const gravarEm = (lugar, aceita) => {
  try {
    lugar.gravar(String(aceita));
  } catch {
    return false;
  }
  return lerDe(lugar) === aceita;
};

/**
 * Cria a guarda da resposta.
 *
 * @param {Pick<Document, "cookie">} documento - O documento.
 * @param {boolean} https - Se a página é HTTPS.
 * @param {ObterArmazenamento} obter - Dá o armazenamento.
 * @returns {Guarda} A guarda.
 */
export const criarGuarda = (documento, https, obter) => {
  const lugares = [noCookie(documento, https), noArmazenamento(obter)];
  const lerDosLugares = () => lerDe(lugares[0]) ?? lerDe(lugares[1]);
  /** @type {boolean | null} */
  let naMemoria = null;

  return {
    ler: () => naMemoria ?? lerDosLugares(),
    gravar: (aceita) => {
      let guardada = false;
      for (const lugar of lugares) {
        // Só o primeiro que a guarda fica com ela: nos outros, uma antiga a contradiria.
        if (!guardada && gravarEm(lugar, aceita)) {
          guardada = true;
        } else {
          apagarDe(lugar);
        }
      }
      // A que não pôde ser guardada vale até a página fechar, e mais que uma antiga que não pôde
      // ser apagada.
      naMemoria = lerDosLugares() === aceita ? null : aceita;
    },
  };
};

// ---------------------------------------------------------------------------
// MEDIÇÃO
// ---------------------------------------------------------------------------

/**
 * Prepara a medição, com tudo negado.
 *
 * @param {string} id - O identificador da medição.
 * @param {Record<string, any>} janela - A janela, onde o script do Google lê os comandos.
 * @param {Portas} portas - O que a medição faz fora daqui.
 * @returns {(aceita: boolean) => void} O que aplica uma resposta.
 */
export const criarMedicao = (id, janela, { buscar, apagarCookies, agora = () => new Date() }) => {
  janela.dataLayer ??= [];
  // Uma `function`, porque o script do Google só reconhece o comando que chega como `arguments`.
  /** @type {(...comando: unknown[]) => void} */
  const gtag = function () {
    janela.dataLayer.push(arguments);
  };
  let buscada = false;

  gtag("consent", "default", NEGADOS);

  return (aceita) => {
    // Com o consentimento negado, o script já carregado ainda mandaria sinais sem cookie. O que o
    // cala é esta chave, que ele confere antes de cada envio (RF-19).
    janela[`ga-disable-${id}`] = !aceita;
    gtag("consent", "update", { analytics_storage: aceita ? "granted" : "denied" });
    if (!aceita) {
      // Mesmo sem aceite nesta página: a recusa pode ter vindo do outro site.
      apagarCookies();
    } else if (!buscada) {
      // Uma vez por página: é o "config" que envia a visualização.
      buscada = true;
      gtag("js", agora());
      gtag("config", id, SEM_ANUNCIO);
      buscar(`${GTAG}?id=${id}`);
    }
  };
};

// ---------------------------------------------------------------------------
// CONSENTIMENTO
// ---------------------------------------------------------------------------

/**
 * Aplica a resposta guardada e passa a cuidar dela.
 *
 * @param {Guarda} guarda - Onde a resposta fica.
 * @param {(aceita: boolean) => void} aplicar - Aplica uma resposta.
 * @returns {Consentimento} O consentimento.
 */
export const criarConsentimento = (guarda, aplicar) => {
  /** @type {boolean | null} */
  let aplicada = null;

  const reler = () => {
    const guardada = guarda.ler();
    if (guardada !== null && guardada !== aplicada) {
      aplicada = guardada;
      aplicar(guardada);
    }
  };

  reler();
  return {
    respondido: () => aplicada !== null,
    responder: (aceita) => {
      guarda.gravar(aceita);
      aplicada = aceita;
      aplicar(aceita);
    },
    reler,
  };
};
