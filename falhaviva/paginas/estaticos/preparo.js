// ---------------------------------------------------------------------------
// PREPARO DA PÁGINA
// Roda na cabeça, antes da primeira pintura: sem isso, a lista inteira apareceria e encolheria
// depois (ADR-3). Por ser síncrono, não pode carregar escolha.js como módulo: a leitura da escolha
// está nos dois, e tests/js/escolha.test.js confere que respondem igual.
// ---------------------------------------------------------------------------
(() => {
  const raiz = document.documentElement;
  // É o que mostra os controles que dependem de script (RF-06).
  raiz.classList.add("com-script");

  const codigos = Object.keys(JSON.parse(document.currentScript.dataset.nomes));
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
