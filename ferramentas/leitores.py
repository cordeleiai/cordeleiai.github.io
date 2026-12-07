#!/usr/bin/env python3
"""Lista de leitores da Cordel Ei-Ai: inscrição com confirmação, saída da lista e envio de cada edição aprovada.

Como funciona
  1. No site, o leitor deixa o e-mail (seção "Receba por e-mail"). O pedido chega à caixa da redação pelo
     serviço de formulários, com o assunto "Cordel Ei-Ai · leitores · inscrever".
  2. Na rodada da madrugada, a produção lê esses pedidos e roda `processar`: o leitor fica "pendente" e recebe
     o convite "Confirme sua inscrição", com um link pessoal (token) para a página /confirmar/ do site.
  3. Na página, o leitor toca em "Confirmar minha inscrição"; o pedido "confirmar" chega à redação e, na
     madrugada seguinte, `processar` o torna "ativo".
  3b. Quem pede para sair (/sair/) sai da lista na hora. Como o pedido só traz o e-mail, qualquer um poderia tirar
     o endereço de outra pessoa; por isso, quando o endereço estava ativo, ele recebe um aviso de saída com um link
     pessoal (token) para voltar, que leva à mesma página /confirmar/ e vale 30 dias.
  4. Para cada folheto que acabou de entrar no site, `lotes` divide os leitores ativos em lotes de cópia oculta
     e a produção envia o e-mail do leitor (`email`), que é o e-mail público aprovado pelo editor, sem o PDF
     anexado e com o link para o site e para sair da lista.

A lista mora no Google Drive da redação (pasta "Cordel Ei-Ai · Leitores"), NUNCA neste repositório público:
  leitores.csv  um leitor por linha (e-mail, situação, token, datas)
  eventos.csv   cada pedido já tratado (id da mensagem, ação, resultado), para não tratar duas vezes
  envios.csv    cada folheto já enviado aos leitores, para não enviar duas vezes

Uso, da raiz do repositório (DIR é a pasta de trabalho com os três CSVs; os que faltarem começam vazios):
  python3 ferramentas/leitores.py processar DIR --novos pedidos.jsonl [--agora 2026-12-08T03:10:00-03:00]
  python3 ferramentas/leitores.py falhou-convite DIR EMAIL    (vale para convite e para aviso de saída)
  python3 ferramentas/leitores.py email PACOTE_OU_SAIDA [-o PASTA]
  python3 ferramentas/leitores.py lotes DIR --numero N [--tamanho 90]
  python3 ferramentas/leitores.py registrar-envio DIR --numero N --data AAAA-MM-DD --destinatarios K --lotes L
  python3 ferramentas/leitores.py resumo DIR

pedidos.jsonl: uma linha por pedido lido no Gmail, {"msg_id", "recebido_em" (ISO), "acao" (inscrever,
confirmar ou sair), "email" (inscrever e sair), "token" (confirmar)}.
"""
import argparse, csv, datetime as dt, html, json, pathlib, re, secrets, sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
URL = "https://cordeleiai.github.io"
FUSO = dt.timezone(dt.timedelta(hours=-3))  # horário de Brasília

CAMPOS = {
    "leitores.csv": ["email", "situacao", "token", "inscrito_em", "convites", "ultimo_convite_em", "confirmado_em",
                     "saiu_em", "atualizado_em"],
    "eventos.csv": ["msg_id", "recebido_em", "acao", "email", "token", "resultado", "processado_em"],
    "envios.csv": ["numero", "data_edicao", "enviado_em", "destinatarios", "lotes"],
}
RE_EMAIL = re.compile(r"^[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")
RE_TOKEN = re.compile(r"^[A-Za-z0-9_-]{20,64}$")
CONVITES_POR_RODADA = 40   # trava contra abuso do formulário: convites e avisos de saída somados, por rodada
CONVITES_POR_ENDERECO = 3  # no máximo 3 convites por endereço, com pelo menos 3 dias entre eles
INTERVALO_CONVITE = dt.timedelta(days=3)
VALIDADE_CONVITE = dt.timedelta(days=30)
VALIDADE_VOLTA = dt.timedelta(days=30)  # o link "Voltar para a lista" do aviso de saída
LOTE = 90                  # destinatários em cópia oculta por mensagem (o Gmail aceita até 500)


def falha(msg):
    sys.exit(f"ERRO: {msg}")


def agora_de(s=None):
    t = dt.datetime.fromisoformat(s) if s else dt.datetime.now(FUSO)
    return (t if t.tzinfo else t.replace(tzinfo=FUSO)).astimezone(FUSO).replace(microsecond=0)


def iso(t):
    return t.isoformat() if t else ""


def ler(d, nome):
    p = pathlib.Path(d) / nome
    if not p.exists() or not p.read_text().strip():
        return []
    with p.open(newline="", encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))
    if linhas and set(linhas[0]) != set(CAMPOS[nome]):
        falha(f"{nome} não tem as colunas esperadas ({', '.join(CAMPOS[nome])})")
    return linhas


def gravar(d, nome, linhas):
    p = pathlib.Path(d) / nome
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS[nome], extrasaction="ignore")
        w.writeheader()
        w.writerows(linhas)


def norm_email(e):
    e = (e or "").strip().strip("<>").strip().lower()
    return e if RE_EMAIL.match(e) and len(e) <= 200 else ""


# ------------------------------------------------------------------ processar pedidos
def processar(a):
    d = pathlib.Path(a.dir)
    d.mkdir(parents=True, exist_ok=True)
    agora = agora_de(a.agora)
    leitores = ler(d, "leitores.csv")
    eventos = ler(d, "eventos.csv")
    por_email = {l["email"]: l for l in leitores}
    por_token = {l["token"]: l for l in leitores if l["token"]}
    vistos = {e["msg_id"] for e in eventos}
    novos = []
    for i, linha in enumerate(pathlib.Path(a.novos).read_text().splitlines(), 1):
        if linha.strip():
            try:
                novos.append(json.loads(linha))
            except json.JSONDecodeError:
                falha(f"pedidos: linha {i} não é JSON")
    novos.sort(key=lambda p: str(p.get("recebido_em", "")))
    convites, avisos, contagem = [], [], {"inscrever": 0, "confirmar": 0, "sair": 0, "ignorados": 0}

    def convidar(l):
        if len(convites) + len(avisos) >= CONVITES_POR_RODADA:
            return "adiado: limite de convites desta rodada"
        if int(l["convites"] or 0) >= CONVITES_POR_ENDERECO:
            return "sem convite: limite de convites deste endereço"
        if l["ultimo_convite_em"] and agora - dt.datetime.fromisoformat(l["ultimo_convite_em"]) < INTERVALO_CONVITE:
            return "sem convite: convite recente ainda vale"
        l["token"] = l["token"] or secrets.token_urlsafe(24)
        por_token[l["token"]] = l
        l["convites"] = str(int(l["convites"] or 0) + 1)
        l["ultimo_convite_em"] = iso(agora)
        convites.append(l)
        return "convite enviado"

    def avisar_saida(l):
        # o aviso vai ao próprio endereço que saiu, com o link para voltar (caso o pedido não tenha sido dele)
        if len(convites) + len(avisos) >= CONVITES_POR_RODADA:
            return "sem aviso: limite de mensagens desta rodada"
        l["token"] = secrets.token_urlsafe(24)
        por_token[l["token"]] = l
        avisos.append(l)
        return "aviso de saída enviado"

    for p in novos:
        mid = str(p.get("msg_id", "")).strip()
        acao = str(p.get("acao", "")).strip().lower()
        if not mid or mid in vistos:
            continue
        vistos.add(mid)
        email, token = norm_email(p.get("email")), str(p.get("token", "")).strip()
        res = ""
        if acao == "inscrever":
            if not email:
                res = "ignorado: e-mail inválido"
            else:
                l = por_email.get(email)
                if l and l["situacao"] == "ativo":
                    res = "já ativo"
                else:
                    if not l:
                        l = {k: "" for k in CAMPOS["leitores.csv"]}
                        l.update(email=email, convites="0")
                        leitores.append(l)
                        por_email[email] = l
                    if l["situacao"] != "pendente":
                        if l["token"]:
                            por_token.pop(l["token"], None)
                        l.update(situacao="pendente", token="", inscrito_em=iso(agora), convites="0",
                                 ultimo_convite_em="", confirmado_em="", saiu_em="")
                    res = convidar(l)
                    l["atualizado_em"] = iso(agora)
        elif acao == "confirmar":
            l = por_token.get(token) if RE_TOKEN.match(token) else None
            if not l:
                res = "ignorado: token desconhecido"
            elif l["situacao"] == "ativo":
                res = "já ativo"
            elif l["situacao"] == "pendente":
                l.update(situacao="ativo", confirmado_em=iso(agora), atualizado_em=iso(agora))
                res = "ativado"
            elif l["situacao"] == "saiu":  # link "Voltar para a lista" do aviso de saída
                if l["saiu_em"] and agora - dt.datetime.fromisoformat(l["saiu_em"]) <= VALIDADE_VOLTA:
                    por_token.pop(l["token"], None)
                    l.update(situacao="ativo", token="", saiu_em="", confirmado_em=iso(agora), atualizado_em=iso(agora))
                    res = "voltou para a lista"
                else:
                    res = "ignorado: link de volta vencido"
            else:
                res = f"ignorado: situação {l['situacao']}"
            email = l["email"] if l else ""
        elif acao == "sair":
            l = por_email.get(email) if email else None
            if not l:
                res = "ignorado: e-mail não cadastrado" if email else "ignorado: e-mail inválido"
            elif l["situacao"] == "saiu":
                res = "já tinha saído"
            else:
                era_ativo = l["situacao"] == "ativo"
                if l["token"]:
                    por_token.pop(l["token"], None)
                l.update(situacao="saiu", token="", saiu_em=iso(agora), atualizado_em=iso(agora))
                res = f"saiu; {avisar_saida(l)}" if era_ativo else "saiu"
        else:
            res = "ignorado: ação desconhecida"
        contagem[acao if acao in contagem and not res.startswith("ignorado") else "ignorados"] += 1
        eventos.append({"msg_id": mid, "recebido_em": str(p.get("recebido_em", "")), "acao": acao, "email": email,
                        "token": token[:8] + "…" if token else "", "resultado": res, "processado_em": iso(agora)})

    # convites sem resposta por 30 dias vencem; o leitor pode se inscrever de novo
    for l in leitores:
        if l["situacao"] == "pendente" and l["ultimo_convite_em"] and l not in convites and \
                agora - dt.datetime.fromisoformat(l["ultimo_convite_em"]) > VALIDADE_CONVITE:
            por_token.pop(l["token"], None)
            l.update(situacao="expirado", token="", atualizado_em=iso(agora))
        # o link para voltar do aviso de saída vence em 30 dias; depois, só inscrevendo-se de novo
        elif l["situacao"] == "saiu" and l["token"] and l["saiu_em"] and l not in avisos and \
                agora - dt.datetime.fromisoformat(l["saiu_em"]) > VALIDADE_VOLTA:
            por_token.pop(l["token"], None)
            l.update(token="", atualizado_em=iso(agora))

    gravar(d, "leitores.csv", leitores)
    gravar(d, "eventos.csv", eventos)
    pasta = d / "convites"
    pasta.mkdir(exist_ok=True)
    for f in pasta.glob("*"):
        f.unlink()
    lista = []
    mensagens = [("convite", l, email_convite) for l in convites] + [("aviso de saída", l, email_aviso_saida) for l in avisos]
    for k, (tipo, l, fazer) in enumerate(mensagens, 1):
        assunto, txt, htm = fazer(l["token"])
        (pasta / f"{k:03d}.html").write_text(htm)
        (pasta / f"{k:03d}.txt").write_text(txt)
        lista.append({"email": l["email"], "assunto": assunto, "html": str(pasta / f"{k:03d}.html"),
                      "txt": str(pasta / f"{k:03d}.txt"), "tipo": tipo})
    (d / "convites.json").write_text(json.dumps(lista, ensure_ascii=False, indent=2) + "\n")
    print(f"pedidos tratados: {sum(contagem.values())} (inscrever {contagem['inscrever']}, confirmar "
          f"{contagem['confirmar']}, sair {contagem['sair']}, ignorados {contagem['ignorados']})")
    print(f"mensagens a enviar agora: {len(lista)} (convites {len(convites)}, avisos de saída {len(avisos)}; "
          f"lista em {d / 'convites.json'})")
    resumo_txt(leitores)


def falhou_convite(a):
    d = pathlib.Path(a.dir)
    leitores = ler(d, "leitores.csv")
    email = norm_email(a.email)
    for l in leitores:
        if l["email"] == email and l["situacao"] == "saiu":
            print(f"aviso de saída para {email} não foi enviado; o endereço continua fora da lista")
            return
        if l["email"] == email and int(l["convites"] or 0) > 0:
            l["convites"] = str(int(l["convites"]) - 1)
            l["ultimo_convite_em"] = ""
            gravar(d, "leitores.csv", leitores)
            print(f"convite de {email} desfeito: vai de novo na próxima rodada")
            return
    falha(f"{email} não tem convite registrado")


# ------------------------------------------------------------------ e-mails
def _moldura(cor, titulo_faixa, miolo):
    tinta, papel = "#17130F", "#FBF7EE"
    texto = tinta if cor == "#F5B700" else papel
    acento = "#E4572E" if cor == "#F5B700" else "#F5B700"
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#F2E8D7" style="background-color:#F2E8D7">'
            f'<tr><td align="center" style="padding:18px 8px">'
            f'<table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" bgcolor="{papel}" '
            f'style="width:100%;max-width:600px;background-color:{papel};border:2px solid {tinta}">'
            f'<tr><td bgcolor="{cor}" style="background-color:{cor};padding:14px 22px">'
            f'<div style="font-family:Arial,Helvetica,sans-serif;font-weight:900;font-size:28px;line-height:32px;letter-spacing:-0.5px">'
            f'<span style="color:{texto}">CORDEL</span> <span style="color:{acento}">EI-AI</span></div>'
            f'<div style="font-family:Arial,Helvetica,sans-serif;font-size:12px;line-height:18px;letter-spacing:1px;text-transform:uppercase;color:{texto}">'
            f'{titulo_faixa}</div></td></tr>'
            f'<tr><td style="padding:20px 22px;font-family:Georgia,\'Times New Roman\',serif;font-size:16px;line-height:24px;color:{tinta}">'
            f'{miolo}</td></tr></table></td></tr></table>')


def email_convite(token):
    link = f"{URL}/confirmar/?t={token}"
    assunto = "Confirme sua inscrição na Cordel Ei-Ai"
    passos = ["Toque no botão abaixo, <b>Confirmar inscrição</b>.",
              "A página da revista vai abrir. Lá, toque no botão <b>Confirmar minha inscrição</b>.",
              "Pronto. A partir da madrugada seguinte, cada edição nova chega neste e-mail."]
    itens = "".join(f'<li style="margin:0 0 8px">{p}</li>' for p in passos)
    miolo = (f'<h1 style="font-family:Georgia,serif;font-size:24px;line-height:29px;margin:0 0 10px">Falta só um toque</h1>'
             f'<p style="margin:0 0 14px">Recebemos um pedido para enviar a <b>Cordel Ei-Ai</b>, revista diária de pesquisa em '
             f'inteligência artificial, para este e-mail. Para entrar na lista, confirme:</p>'
             f'<ol style="padding-left:22px;margin:0 0 16px">{itens}</ol>'
             f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 16px"><tr>'
             f'<td bgcolor="#E4572E" style="background-color:#E4572E;border:2px solid #17130F;padding:13px 20px">'
             f'<a href="{link}" style="font-family:Arial,Helvetica,sans-serif;font-size:16px;font-weight:bold;color:#FBF7EE;text-decoration:none">'
             f'Confirmar inscrição</a></td></tr></table>'
             f'<p style="font-size:14px;line-height:21px;color:#463D33;margin:0 0 14px">Se o botão não funcionar, copie e cole no navegador:<br>'
             f'<a href="{link}" style="color:#0E6FBF;word-break:break-all">{link}</a></p>'
             f'<p style="font-size:14px;line-height:21px;color:#463D33;margin:0 0 14px"><b>Dica:</b> para a revista não cair no spam, '
             f'adicione este remetente aos seus contatos.</p>'
             f'<p style="font-size:13px;line-height:19px;color:#776B5D;border-top:1px solid #DCCFBA;padding-top:10px;margin:0">'
             f'Mensagem automática da lista de leitores. Não pediu? Ignore esta mensagem: sem a confirmação, seu e-mail '
             f'não entra na lista e você não recebe mais nada. '
             f'O convite vale por 30 dias. Site: <a href="{URL}/" style="color:#463D33">cordeleiai.github.io</a></p>')
    txt = "\n".join([
        "CORDEL EI-AI · Confirme sua inscrição", "",
        "Recebemos um pedido para enviar a Cordel Ei-Ai, revista diária de pesquisa em inteligência artificial, para este e-mail.",
        "Para entrar na lista:",
        "1. Abra o link abaixo.",
        "2. Na página da revista, toque no botão Confirmar minha inscrição.",
        "3. Pronto. A partir da madrugada seguinte, cada edição nova chega neste e-mail.", "",
        link, "",
        "Dica: para a revista não cair no spam, adicione este remetente aos seus contatos.",
        "Mensagem automática da lista de leitores. Não pediu? Ignore esta mensagem: sem a confirmação, seu e-mail não "
        "entra na lista. O convite vale por 30 dias.",
        f"Site: {URL}/"])
    return assunto, txt, _moldura("#E4572E", "Confirmação de inscrição", miolo)


def email_aviso_saida(token):
    link = f"{URL}/confirmar/?t={token}"
    assunto = "Seu e-mail saiu da lista da Cordel Ei-Ai"
    miolo = (f'<h1 style="font-family:Georgia,serif;font-size:24px;line-height:29px;margin:0 0 10px">Você saiu da lista</h1>'
             f'<p style="margin:0 0 14px">Recebemos pelo site um pedido para tirar este e-mail da lista de leitores da '
             f'<b>Cordel Ei-Ai</b>, revista diária de pesquisa em inteligência artificial, e ele já saiu: as próximas '
             f'edições não chegam mais aqui.</p>'
             f'<p style="margin:0 0 14px"><b>Foi você?</b> Então está tudo certo: não precisa fazer nada.</p>'
             f'<p style="margin:0 0 16px"><b>Não foi você?</b> Toque no botão abaixo e, na página da revista, em '
             f'<b>Confirmar minha inscrição</b>. Você volta para a lista a partir da madrugada seguinte.</p>'
             f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 16px"><tr>'
             f'<td bgcolor="#5A2A72" style="background-color:#5A2A72;border:2px solid #17130F;padding:13px 20px">'
             f'<a href="{link}" style="font-family:Arial,Helvetica,sans-serif;font-size:16px;font-weight:bold;color:#FBF7EE;text-decoration:none">'
             f'Voltar para a lista</a></td></tr></table>'
             f'<p style="font-size:14px;line-height:21px;color:#463D33;margin:0 0 14px">Se o botão não funcionar, copie e cole no navegador:<br>'
             f'<a href="{link}" style="color:#0E6FBF;word-break:break-all">{link}</a></p>'
             f'<p style="font-size:13px;line-height:19px;color:#776B5D;border-top:1px solid #DCCFBA;padding-top:10px;margin:0">'
             f'Mensagem automática da lista de leitores. Ela vai a todo endereço que sai, para que ninguém tire da lista o '
             f'e-mail de outra pessoa sem ela saber. O link para voltar vale por 30 dias; depois, basta se inscrever de novo '
             f'no site. Site: <a href="{URL}/" style="color:#463D33">cordeleiai.github.io</a></p>')
    txt = "\n".join([
        "CORDEL EI-AI · Saída da lista", "",
        "Recebemos pelo site um pedido para tirar este e-mail da lista de leitores da Cordel Ei-Ai, revista diária de "
        "pesquisa em inteligência artificial, e ele já saiu: as próximas edições não chegam mais aqui.", "",
        "Foi você? Então está tudo certo: não precisa fazer nada.", "",
        "Não foi você? Abra o link abaixo e, na página da revista, toque em Confirmar minha inscrição. Você volta para "
        "a lista a partir da madrugada seguinte.", "",
        link, "",
        "Mensagem automática da lista de leitores. Ela vai a todo endereço que sai, para que ninguém tire da lista o "
        "e-mail de outra pessoa sem ela saber. O link para voltar vale por 30 dias; depois, basta se inscrever de novo no site.",
        f"Site: {URL}/"])
    return assunto, txt, _moldura("#5A2A72", "Saída da lista", miolo)


SAIR_ANTIGO = "Para deixar de receber a Cordel Ei-Ai, responda a este e-mail."


def email_leitores(html_pub, txt_pub, assunto, data):
    """E-mail do leitor a partir do e-mail público aprovado: mesmo conteúdo, sem o PDF anexado (o PDF fica no
    site), a capa como única imagem anexada e o link para sair da lista."""
    url_ed = f"{URL}/edicoes/{data}/"
    sair_htm = (f'Você recebe a Cordel Ei-Ai porque se inscreveu em cordeleiai.github.io. Para sair da lista, '
                f'<a href="{URL}/sair/" style="color:#463D33">toque aqui</a>.')
    sair_txt = f"Você recebe a Cordel Ei-Ai porque se inscreveu em cordeleiai.github.io. Para sair da lista: {URL}/sair/"

    def troca(s, velho, novo, n=1, regex=False):
        r = re.subn(velho, novo, s) if regex else (s.replace(velho, novo), s.count(velho))
        if r[1] != n:
            falha(f"o e-mail público não tem o trecho esperado ({velho!r} aparece {r[1]} vez(es)); "
                  "nada foi gerado para os leitores")
        return r[0]

    m = re.search(r"Em anexo: <b>([^<]+\.pdf)</b>", html_pub)
    if not m:
        falha("o e-mail público não aponta o PDF anexado; nada foi gerado para os leitores")
    pdf = html.unescape(m.group(1))
    cor = re.search(r'No site: <a href="[^"]+" style="color:(#[0-9A-Fa-f]{6})"', html_pub)
    cor = cor.group(1) if cor else "#F5B700"
    h = troca(html_pub, "<b>Edição completa em PDF</b>", "<b>Edição completa no site</b>")
    h = troca(h, r"Em anexo: <b>[^<]+\.pdf</b>, com referências, figuras e créditos\.",
              f'PDF: <a href="{url_ed}{html.escape(pdf)}" style="color:{cor}">{html.escape(pdf)}</a>, com referências, '
              f'figuras e créditos.', regex=True)
    h = troca(h, 'src="cid:att1"', 'src="cid:att0"')  # sem o PDF, a capa passa a ser o primeiro anexo
    h = troca(h, SAIR_ANTIGO, sair_htm)
    t = troca(txt_pub, "EDIÇÃO COMPLETA EM PDF", "EDIÇÃO COMPLETA NO SITE")
    t = troca(t, f"Em anexo: {pdf}, com referências, figuras e créditos.",
              f"PDF: {url_ed}{pdf} (com referências, figuras e créditos)")
    t = troca(t, SAIR_ANTIGO, sair_txt)
    for marca in ("anexo", "Claude", "gerada por código", "<b>Leitor</b>"):
        if marca in h or marca in t:
            falha(f"o e-mail dos leitores ainda tem {marca!r}; nada foi gerado")
    return assunto.strip(), t, h


def cmd_email(a):
    """Aceita a pasta saida/ do kit (email-publica.*, assunto-publica.txt) ou um pacote do site (email/)."""
    base = pathlib.Path(a.origem)
    if (base / "email" / "leitores.html").exists():
        print(f"já pronto em {base / 'email'}")
        return
    hp, tp, ap = base / "email-publica.html", base / "email-publica.txt", base / "assunto-publica.txt"
    if not (hp.exists() and tp.exists() and ap.exists()):
        falha(f"faltam email-publica.html, email-publica.txt ou assunto-publica.txt em {base}")
    m = re.search(r"(\d{4}-\d{2}-\d{2})\.pdf", hp.read_text())
    if not m:
        falha("data da edição não encontrada no e-mail público")
    assunto, t, h = email_leitores(hp.read_text(), tp.read_text(), ap.read_text(), m.group(1))
    out = pathlib.Path(a.o) if a.o else base / "email-leitores"
    out.mkdir(parents=True, exist_ok=True)
    (out / "leitores.html").write_text(h)
    (out / "leitores.txt").write_text(t)
    (out / "assunto.txt").write_text(assunto + "\n")
    print(f"e-mail dos leitores pronto em {out}")


# ------------------------------------------------------------------ envio da edição
def lotes(a):
    d = pathlib.Path(a.dir)
    envios = ler(d, "envios.csv")
    if any(e["numero"] == str(a.numero) for e in envios):
        print(f"o Folheto nº {a.numero} já foi enviado aos leitores; nada a fazer")
        (d / "lotes.json").write_text("[]\n")
        return
    ativos = sorted(l["email"] for l in ler(d, "leitores.csv") if l["situacao"] == "ativo")
    grupos = [ativos[i:i + a.tamanho] for i in range(0, len(ativos), a.tamanho)]
    (d / "lotes.json").write_text(json.dumps(grupos, ensure_ascii=False, indent=1) + "\n")
    print(f"Folheto nº {a.numero}: {len(ativos)} leitor(es) ativo(s) em {len(grupos)} lote(s) (lista em {d / 'lotes.json'})")


def registrar_envio(a):
    d = pathlib.Path(a.dir)
    envios = ler(d, "envios.csv")
    envios.append({"numero": str(a.numero), "data_edicao": a.data, "enviado_em": iso(agora_de()),
                   "destinatarios": str(a.destinatarios), "lotes": str(a.lotes)})
    gravar(d, "envios.csv", envios)
    print(f"registrado: Folheto nº {a.numero} enviado a {a.destinatarios} leitor(es) em {a.lotes} lote(s)")


def resumo_txt(leitores):
    c = {}
    for l in leitores:
        c[l["situacao"]] = c.get(l["situacao"], 0) + 1
    print("leitores: " + ", ".join(f"{k} {c.get(k, 0)}" for k in ("ativo", "pendente", "saiu", "expirado")))


def resumo(a):
    resumo_txt(ler(a.dir, "leitores.csv"))
    env = ler(a.dir, "envios.csv")
    if env:
        u = env[-1]
        print(f"último envio: Folheto nº {u['numero']} a {u['destinatarios']} leitor(es) em {u['enviado_em']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("processar"); p.add_argument("dir"); p.add_argument("--novos", required=True); p.add_argument("--agora")
    p.set_defaults(f=processar)
    p = sub.add_parser("falhou-convite"); p.add_argument("dir"); p.add_argument("email"); p.set_defaults(f=falhou_convite)
    p = sub.add_parser("email"); p.add_argument("origem"); p.add_argument("-o"); p.set_defaults(f=cmd_email)
    p = sub.add_parser("lotes"); p.add_argument("dir"); p.add_argument("--numero", type=int, required=True)
    p.add_argument("--tamanho", type=int, default=LOTE); p.set_defaults(f=lotes)
    p = sub.add_parser("registrar-envio"); p.add_argument("dir"); p.add_argument("--numero", type=int, required=True)
    p.add_argument("--data", required=True); p.add_argument("--destinatarios", type=int, required=True)
    p.add_argument("--lotes", type=int, required=True); p.set_defaults(f=registrar_envio)
    p = sub.add_parser("resumo"); p.add_argument("dir"); p.set_defaults(f=resumo)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
