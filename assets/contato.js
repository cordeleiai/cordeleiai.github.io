/* Cordel Ei-Ai · formulário de contato: envia sem sair da página; sem JavaScript, o envio comum também funciona. */
document.addEventListener("DOMContentLoaded", function () {
  var f = document.getElementById("form-contato");
  if (!f || f.dataset.ativo !== "1" || !window.fetch) return;
  var st = f.querySelector(".form-status"), bt = f.querySelector("button[type=submit]");
  f.addEventListener("submit", function (ev) {
    ev.preventDefault();
    if (f.botcheck && f.botcheck.checked) return;
    var dados = Object.fromEntries(new FormData(f));
    delete dados.redirect;
    dados.replyto = dados.email;
    dados.subject = "Cordel Ei-Ai · " + (dados.assunto || "mensagem pelo site") + " · " + dados.nome;
    bt.disabled = true; st.className = "form-status"; st.textContent = "Enviando…";
    fetch(f.action, { method: "POST", headers: { "Content-Type": "application/json", Accept: "application/json" }, body: JSON.stringify(dados) })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok && j.success, j: j }; }); })
      .then(function (r) {
        if (!r.ok) throw new Error((r.j && r.j.message) || "falha");
        f.reset(); st.className = "form-status ok"; st.textContent = "Mensagem enviada. Obrigado! A resposta chega no e-mail que você informou.";
      })
      .catch(function () { st.className = "form-status erro"; st.textContent = "Não foi possível enviar agora. Tente de novo em alguns minutos."; })
      .finally(function () { bt.disabled = false; });
  });
});
