/**
 * @file Acabamento do menu do celular.
 *
 * O cabeçalho entrega o menu num `<details data-menu>`, que abre e fecha sem script, e o véu sobre a
 * página, que nasce do `<summary>`, o fecha com um toque. Este script só cobre o que o elemento não
 * faz sozinho: fechar ao tocar numa ligação, com Esc (devolvendo o foco ao ícone), ao tocar fora,
 * quando o foco sai do menu e quando a tela passa a mostrar o menu em linha. Sem ele, o painel ficaria
 * aberto sobre a página nesses casos, e voltaria aberto ao girar o celular de volta. Não tem texto.
 */

// ---------------------------------------------------------------------------
// CONSTANTES
// ---------------------------------------------------------------------------

// A largura em que o menu em linha volta: a mesma do `@media (width < 760px)` de estilo.css.
export const LARGO = "(width >= 760px)";

// ---------------------------------------------------------------------------
// MENU
// ---------------------------------------------------------------------------

/**
 * Liga o fechamento de um menu.
 *
 * @param {HTMLDetailsElement} menu - O `<details>` do menu, com o `<summary>` e o painel.
 * @param {Pick<Document, "addEventListener">} documento - Onde os toques e o foco de fora chegam.
 * @param {Pick<MediaQueryList, "addEventListener">} largo - A consulta da tela que mostra o menu em linha.
 */
export const ligarMenu = (menu, documento, largo) => {
  const botao = menu.querySelector("summary");

  // O foco volta ao ícone: senão, ele se perderia no painel que sumiu.
  menu.addEventListener("keydown", (evento) => {
    if (evento.key === "Escape" && menu.open) {
      menu.open = false;
      botao?.focus();
    }
  });

  // Fecha com o toque fora do menu e com o toque numa ligação do painel, que navega (é a ação
  // padrão) e leva o painel junto; o toque no ícone fica com o `<details>`. O clique é ouvido só no
  // documento: com um ouvinte de clique, o Chrome marca o `<details>` como clicável, e o NVDA lê
  // "clicável" antes do ícone.
  documento.addEventListener("click", (evento) => {
    const fora = !menu.contains(evento.target);
    if (menu.open && (fora || evento.target?.closest?.("a"))) {
      menu.open = false;
    }
  });

  // O Tab depois da última ligação leva o foco à página. O `focusin` só dispara quando algo recebe o
  // foco; um `focusout` dispararia também no Safari, que não foca a ligação no toque, e fecharia o
  // painel antes de o toque chegar a ela.
  documento.addEventListener("focusin", (evento) => {
    if (menu.open && !menu.contains(evento.target)) {
      menu.open = false;
    }
  });

  // Na tela larga, o menu some pela folha de estilo, mas o `<details>` continuaria aberto e voltaria
  // aberto ao estreitar a tela de novo.
  largo.addEventListener("change", (consulta) => {
    if (consulta.matches) {
      menu.open = false;
    }
  });
};

// Na página; nos testes, que importam o módulo sem navegador, não há `document`.
if (typeof document !== "undefined") {
  const largo = matchMedia(LARGO);
  for (const menu of document.querySelectorAll("details[data-menu]")) {
    ligarMenu(menu, document, largo);
  }
}
