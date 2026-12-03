/**
 * @file A entrada do disparo de reserva: liga o relógio, a rede e o segredo do Worker à decisão.
 *
 * Só o gatilho de relógio roda a conferência: não há tratador de pedido, e um endereço dado ao
 * Worker por engano não a alcança. Cada conferência escreve uma linha no registro; a que falha é
 * escrita como erro e lançada de novo, para a invocação aparecer como falha na hospedagem.
 */

// @ts-check

import { conferir, Falha } from "./decisao.js";

/**
 * O que a hospedagem entrega ao Worker.
 *
 * @typedef {object} Ambiente
 * @property {string} [TOKEN_DO_DISPARO] - O token do GitHub, gravado como segredo.
 */

export default {
  /**
   * Roda uma conferência, a cada disparo do relógio.
   *
   * @param {unknown} _controle - O disparo do relógio; a hora vem de `Date.now`.
   * @param {Ambiente} ambiente - Os segredos do Worker.
   * @returns {Promise<void>}
   * @throws {Falha} Se a conferência falhou; outra exceção vira a `Falha` "erro inesperado".
   */
  scheduled: async (_controle, ambiente) => {
    /** @type {import("./decisao.js").Conferencia} */
    let conferencia;
    try {
      conferencia = await conferir({
        agora: () => Date.now(),
        // O `fetch` do global, lido a cada pedido e chamado sem `this` emprestado.
        buscar: (endereco, opcoes) => fetch(endereco, opcoes),
        token: ambiente.TOKEN_DO_DISPARO,
      });
    } catch (erro) {
      // A mensagem de uma exceção qualquer pode trazer um trecho de resposta: fica fora do
      // registro, e a original não é encadeada.
      const falha = erro instanceof Falha ? erro : new Falha("erro inesperado");
      console.error(falha.linha);
      throw falha;
    }
    console.log(conferencia.linha);
  },
};
