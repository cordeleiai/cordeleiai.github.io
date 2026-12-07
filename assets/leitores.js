/* Cordel Ei-Ai · lista de leitores: inscrição (página inicial), confirmação (/confirmar/) e saída (/sair/).
   Envia sem sair da página; sem JavaScript, o envio comum também funciona (o serviço redireciona). */
document.addEventListener("DOMContentLoaded", function () {
  var q = new URLSearchParams(location.search);

  // /confirmar/?t=TOKEN : o botão só envia com o token do e-mail; o link sozinho não confirma nada
  var fc = document.getElementById("form-confirmar");
  if (fc) {
    var ok = document.querySelector(".confirmado"), inval = document.querySelector(".link-invalido");
    var t = (q.get("t") || "").trim();
    if (q.get("ok")) { fc.hidden = true; ok.hidden = false; return; }
    if (!/^[A-Za-z0-9_-]{20,64}$/.test(t)) { fc.hidden = true; inval.hidden = false; return; }
    fc.token.value = t;
  }
  if (document.getElementById("form-sair") && q.get("ok")) {
    var s = document.querySelector("#form-sair .form-status");
    s.className = "form-status ok";
    s.textContent = "Pedido recebido. Em até 24 horas seu e-mail sai da lista; se ele estava inscrito, chega um aviso confirmando a saída.";
  }

  var MSG = {
    inscrever: '<div class="aviso-enviado" tabindex="-1"><p class="aviso-enviado-titulo">Inscrição recebida! Agora falta confirmar.</p>' +
      '<p><span class="aviso-24h">Em até 24 horas</span> chega no seu e-mail a mensagem <b>“Confirme sua inscrição na Cordel Ei-Ai”</b>. ' +
      'Abra e toque em <b>Confirmar inscrição</b>. Sem confirmar, você não entra na lista.</p>' +
      '<p><b>Não achou?</b> Olhe na pasta <b>Spam</b> (ou Lixo eletrônico) e na aba <b>Promoções</b>.</p></div>',
    confirmar: "",
    sair: "Pedido recebido. Em até 24 horas seu e-mail sai da lista e você não recebe mais nenhuma edição; se ele estava inscrito, chega um aviso confirmando a saída."
  };

  ["form-inscricao", "form-confirmar", "form-sair"].forEach(function (id) {
    var f = document.getElementById(id);
    if (!f || f.dataset.ativo !== "1" || !window.fetch) return;
    var st = f.querySelector(".form-status"), bt = f.querySelector("button[type=submit]"), acao = f.dataset.acao;
    f.addEventListener("submit", function (ev) {
      ev.preventDefault();
      if (f.botcheck && f.botcheck.checked) return;
      var dados = Object.fromEntries(new FormData(f));
      delete dados.redirect; delete dados.botcheck;
      bt.disabled = true; st.className = "form-status"; st.textContent = "Enviando…";
      fetch(f.action, { method: "POST", headers: { "Content-Type": "application/json", Accept: "application/json" }, body: JSON.stringify(dados) })
        .then(function (r) { return r.json().then(function (j) { return { ok: r.ok && j.success, j: j }; }); })
        .then(function (r) {
          if (!r.ok) throw new Error((r.j && r.j.message) || "falha");
          if (acao === "confirmar") {
            f.hidden = true; document.querySelector(".confirmado").hidden = false;
            history.replaceState(null, "", location.pathname + "?ok=1");
            return;
          }
          f.reset();
          if (acao === "inscrever") {
            st.className = "form-status ok-grande"; st.innerHTML = MSG.inscrever;
            var a = st.querySelector(".aviso-enviado"); a.scrollIntoView({ behavior: "smooth", block: "center" }); a.focus({ preventScroll: true });
          } else { st.className = "form-status ok"; st.textContent = MSG[acao]; bt.disabled = true; return; }
          bt.disabled = false;
        })
        .catch(function () { st.className = "form-status erro"; st.textContent = "Não foi possível enviar agora. Tente de novo em alguns minutos."; bt.disabled = false; });
    });
  });
});
