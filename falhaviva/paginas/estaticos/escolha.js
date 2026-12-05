/**
 * @file Núcleo da escolha de tecnologias, sem DOM.
 *
 * Lê, guarda e troca a escolha, e calcula o que ela muda. O armazenamento e os códigos vêm de quem
 * chama, e nenhum texto mora aqui: os da página chegam prontos, no idioma dela. A leitura se repete
 * em preparo.js, que não pode carregar este módulo.
 */

// @ts-check

// Onde a escolha fica no navegador: os códigos separados por espaço. Ela não vai a mais nenhum
// lugar (RF-05).
const CHAVE = "falhaviva-escolha";

/**
 * Dá o armazenamento. É uma função porque só de o citar o navegador pode lançar um erro.
 *
 * @callback ObterArmazenamento
 * @returns {Pick<Storage, "getItem" | "setItem" | "removeItem">}
 */

/**
 * A escolha da página aberta.
 *
 * @typedef {object} Escolha
 * @property {() => string[]} atual - Os marcados, na ordem da página; nenhum vale por todos.
 * @property {(codigo: string) => void} alternar - Marca ou desmarca um código.
 * @property {() => void} limpar - Desmarca todos.
 * @property {() => void} reler - Acompanha o que outra página do site guardou.
 */

/**
 * As quantidades que a inicial mostra.
 *
 * @typedef {object} Soma
 * @property {number} semana - As falhas da semana de referência.
 * @property {number} periodo - As das semanas do registro.
 * @property {number} anteriores - As de antes da lista.
 */

// ---------------------------------------------------------------------------
// LEITURA E GRAVAÇÃO
// O armazenamento pode não existir, estar bloqueado ou cheio: nada disso pode parar a página.
// ---------------------------------------------------------------------------

/**
 * Lê a escolha guardada.
 *
 * @param {ObterArmazenamento} obter - Dá o armazenamento.
 * @param {string[]} codigos - Os códigos que existem, na ordem da página.
 * @returns {string[] | null} Os reconhecidos, nessa ordem; ``null`` se não dá para ler.
 */
export const ler = (obter, codigos) => {
  try {
    const partes = (obter().getItem(CHAVE) ?? "").split(" ");
    return codigos.filter((codigo) => partes.includes(codigo));
  } catch {
    return null;
  }
};

/**
 * Guarda a escolha, ou apaga a guardada quando não há nenhuma.
 *
 * @param {ObterArmazenamento} obter - Dá o armazenamento.
 * @param {string[]} escolha - Os códigos marcados.
 * @returns {boolean} Se ficou guardada.
 */
export const gravar = (obter, escolha) => {
  try {
    if (escolha.length > 0) {
      obter().setItem(CHAVE, escolha.join(" "));
    } else {
      obter().removeItem(CHAVE);
    }
    return true;
  } catch {
    return false;
  }
};

/**
 * Lê a escolha guardada e passa a cuidar dela.
 *
 * @param {ObterArmazenamento} obter - Dá o armazenamento.
 * @param {string[]} codigos - Os códigos que existem, na ordem da página.
 * @returns {Escolha} A escolha.
 */
export const criarEscolha = (obter, codigos) => {
  let atual = ler(obter, codigos) ?? [];
  let guardada = true;

  /** @param {string[]} nova - Os códigos marcados. */
  const trocar = (nova) => {
    atual = nova;
    guardada = gravar(obter, nova);
  };

  return {
    atual: () => atual,
    alternar: (codigo) =>
      trocar(codigos.filter((outro) => atual.includes(outro) !== (outro === codigo))),
    limpar: () => trocar([]),
    reler: () => {
      // A que não pôde ser guardada vale até a página fechar (RF-05): reler a apagaria.
      if (guardada) {
        atual = ler(obter, codigos) ?? atual;
      }
    },
  };
};

// ---------------------------------------------------------------------------
// O QUE A ESCOLHA MUDA
// ---------------------------------------------------------------------------

/**
 * Diz se uma falha aparece com a escolha.
 *
 * @param {string[]} tecnologias - Os códigos da falha.
 * @param {string[]} escolha - Os códigos marcados; nenhum vale por todos.
 * @returns {boolean} Se aparece.
 */
export const passa = (tecnologias, escolha) =>
  escolha.length === 0 || tecnologias.some((codigo) => escolha.includes(codigo));

/**
 * Soma as falhas que aparecem com a escolha.
 *
 * As contagens vêm por conjunto de tecnologias: por tecnologia, uma falha que atinge duas delas
 * seria somada duas vezes.
 *
 * @param {string} contagens - ``"js+php:1:4:9"`` por conjunto, separados por espaço.
 * @param {string[]} escolha - Os códigos marcados; nenhum vale por todos.
 * @returns {Soma} As quantidades.
 */
export const somar = (contagens, escolha) => {
  const soma = { semana: 0, periodo: 0, anteriores: 0 };
  // Sem nenhuma falha, o atributo vem vazio.
  for (const doConjunto of contagens.split(" ").filter(Boolean)) {
    const [conjunto, semana, periodo, anteriores] = doConjunto.split(":");
    if (passa(conjunto.split("+"), escolha)) {
      soma.semana += Number(semana);
      soma.periodo += Number(periodo);
      soma.anteriores += Number(anteriores);
    }
  }
  return soma;
};

// ---------------------------------------------------------------------------
// FRASES
// ---------------------------------------------------------------------------

// Com menos palavras, o texto é um rótulo, e as duas últimas juntas o deixariam sem lugar para
// quebrar. A regra é a de `sem_palavra_sozinha`, em interface.py, que monta os textos da página.
const PALAVRAS_DE_UMA_FRASE = 5;

/**
 * Junta as duas últimas palavras de uma frase, para a última nunca descer sozinha de linha.
 *
 * @param {string} texto - O texto.
 * @returns {string} O texto com um espaço que não quebra antes da última palavra; com menos de
 *   cinco palavras, ou com elas já juntas, como veio.
 */
export const semPalavraSozinha = (texto) =>
  texto.trim().split(/\s+/).length < PALAVRAS_DE_UMA_FRASE
    ? texto
    : texto.replace(/ (?=\S+\s*$)/, " ");

/**
 * Preenche os campos de um texto da página.
 *
 * @param {string} texto - O texto, com os campos entre chaves.
 * @param {Record<string, string | number>} campos - O valor de cada campo.
 * @returns {string} O texto preenchido, sem palavra sozinha no fim; um campo sem valor fica como
 *   está.
 */
export const preencher = (texto, campos) =>
  semPalavraSozinha(
    texto.replace(/\{([a-z]+)\}/g, (inteiro, nome) => String(campos[nome] ?? inteiro)),
  );

/**
 * Escolhe a forma de um texto pela quantidade e a preenche.
 *
 * @param {DOMStringMap} formas - ``um`` e ``varios``, e ``nenhuma``, se o zero tem texto próprio.
 * @param {number} n - A quantidade.
 * @param {Record<string, string | number>} [campos={}] - O valor dos outros campos.
 * @returns {string} A frase.
 */
export const frase = (formas, n, campos = {}) => {
  const forma = n === 1 ? formas.um : formas.varios;
  const texto = n === 0 ? (formas.nenhuma ?? forma) : forma;
  return preencher(texto ?? "", { ...campos, n });
};
