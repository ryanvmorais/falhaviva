/**
 * @file Liga o núcleo do consentimento ao banner e ao "Gerenciar Cookies" do rodapé.
 *
 * Só as páginas com medição o carregam. O banner vem escondido e só aparece para quem ainda não
 * respondeu; o script do Google só é buscado depois do aceite (RF-18, RF-19).
 */

import { apagarDaMedicao, criarConsentimento, criarGuarda, criarMedicao } from "./consentimento.js";

// ---------------------------------------------------------------------------
// AUXILIARES
// ---------------------------------------------------------------------------

/**
 * Põe na página o script do Google.
 *
 * @param {string} endereco - O endereço dele.
 * @returns {void}
 */
const buscar = (endereco) => {
  const script = document.createElement("script");
  script.src = endereco;
  document.head.append(script);
};

// ---------------------------------------------------------------------------
// PONTO DE ENTRADA ÚNICO
// ---------------------------------------------------------------------------

/**
 * Aplica a resposta guardada e prepara o banner.
 *
 * @returns {void}
 */
const iniciar = () => {
  const banner = document.querySelector("[data-medicao]");
  const gerenciar = document.querySelector("[data-abre-banner]");
  // Para onde o foco vai quando o banner fecha: o primeiro controle depois dele ou, se foi
  // reaberto, o botão que o reabriu.
  let destino = document.querySelector("header a");

  const consentimento = criarConsentimento(
    criarGuarda(document, location.protocol === "https:", () => localStorage),
    criarMedicao(banner.dataset.medicao, window, {
      buscar,
      apagarCookies: () => apagarDaMedicao(document, location.hostname),
    }),
  );

  const fechar = () => {
    // Quem está com o foco em outro lugar continua nele.
    const tinhaFoco = banner.contains(document.activeElement);
    banner.hidden = true;
    if (tinhaFoco) {
      destino.focus({ preventScroll: true });
    }
  };

  for (const botao of banner.querySelectorAll("[data-resposta]")) {
    botao.addEventListener("click", () => {
      consentimento.responder(botao.dataset.resposta === "aceitar");
      fechar();
    });
  }
  banner.addEventListener("keydown", (evento) => {
    // Sem resposta, Esc não fecha: ele não vale como uma.
    if (evento.key === "Escape" && consentimento.respondido()) {
      fechar();
    }
  });
  gerenciar.addEventListener("click", () => {
    destino = gerenciar;
    banner.hidden = false;
    banner.querySelector("h2").focus({ preventScroll: true });
  });

  // Outra página pode ter mudado a resposta: noutra aba, no outro site, ou antes de um "voltar" que
  // devolve esta como ela estava.
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") {
      consentimento.reler();
      // O que foi reaberto para mudar a resposta continua aberto.
      if (consentimento.respondido() && destino !== gerenciar) {
        fechar();
      }
    }
  });

  banner.hidden = consentimento.respondido();
};

iniciar();
