// ---------------------------------------------------------------------------
// PREPARO DA PÁGINA
// Roda na cabeça, antes da primeira pintura: sem isso, a lista inteira apareceria e encolheria
// depois (ADR-3), e o aviso de dado parado empurraria a página. Por ser síncrono, não pode carregar
// escolha.js como módulo: a leitura da escolha está nos dois, e tests/js/escolha.test.js confere
// que respondem igual.
// ---------------------------------------------------------------------------
(() => {
  const raiz = document.documentElement;
  // É o que mostra os controles que dependem de script (RF-06).
  raiz.classList.add("com-script");

  const { dataset } = document.currentScript;

  // São duas coletas por dia: acima de 48 horas, quatro seguidas falharam (spec 004, RF-11). Data
  // ilegível dá NaN, e relógio anterior à coleta, um negativo: nos dois, não há aviso.
  const limite = 48 * 60 * 60 * 1000;
  if (Date.now() - Date.parse(dataset.coleta) > limite) {
    raiz.classList.add("parado");
  }

  const codigos = Object.keys(JSON.parse(dataset.nomes));
  let guardada = "";
  try {
    guardada = localStorage.getItem("falhaviva-escolha") ?? "";
  } catch {
    // Sem armazenamento, não há escolha guardada (RF-05).
  }
  const partes = guardada.split(" ");
  const escolha = codigos.filter((codigo) => partes.includes(codigo));
  if (escolha.length > 0) {
    raiz.dataset.escolha = escolha.join(" ");
  }
})();
