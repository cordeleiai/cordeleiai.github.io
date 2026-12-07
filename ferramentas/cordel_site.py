#!/usr/bin/env python3
"""Gera o site da Cordel Ei-Ai (https://cordeleiai.github.io/) a partir de edicoes/edicoes.json.

Uso, da raiz do repositório:
  python3 ferramentas/cordel_site.py            regrava index.html, feed.xml, sitemap.xml e a marca (SVG)

Não edite index.html à mão: ele é gerado. A identidade visual (cores de pigmentos brasileiros,
tipografia Tomorrow, Fraunces, Newsreader e IBM Plex Mono, cordão de folhetos) é a mesma da revista.
"""
import datetime as dt, html, json, math, pathlib, random, re

RAIZ = pathlib.Path(__file__).resolve().parent.parent
URL = "https://cordeleiai.github.io"
DATA_ZERO = dt.date(2026, 12, 6)  # Folheto nº 1
DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
CORES = {"urucum": "#E4572E", "ipe": "#F5B700", "mata": "#0F7B5C", "arara": "#0E6FBF",
         "pitanga": "#E23E6B", "acai": "#5A2A72", "jenipapo": "#1D2B53"}
NOME_COR = {"urucum": "Urucum", "ipe": "Ipê", "mata": "Mata", "arara": "Arara", "pitanga": "Pitanga", "acai": "Açaí", "jenipapo": "Jenipapo"}
COR_DO_DIA = ["ipe", "mata", "arara", "pitanga", "acai", "jenipapo", "urucum"]  # seg..dom
TINTA, PAPEL, BRANCO, PRENDEDOR = "#17130F", "#FBF7EE", "#FFFDF8", "#C9A16B"
EDITOR = "Bruno Menezes"
EDITOR_URL = "https://brunoleomenezes.github.io/"
NATUREZA = ("Publicação gratuita, educacional e não comercial; conteúdo informativo, que não é recomendação de "
            "investimento nem orientação médica, jurídica ou profissional. Erros factuais são corrigidos em errata "
            "na edição seguinte.")
E = html.escape


# ------------------------------------------------------------------ arte (mesmo motivo da capa da revista)
def svg_cordel(seed=6, n=9, W=2100, H=310):
    """Cordão com folhetos pendurados, o motivo de identidade da revista."""
    rnd = random.Random(seed)
    paleta = list(CORES.values())
    o = [f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="xMidYMin slice" aria-hidden="true">']
    y0, sag = 46, 70
    o.append(f'<path d="M-10 {y0} Q {W/2} {y0+2*sag} {W+10} {y0}" fill="none" stroke="{TINTA}" stroke-width="5"/>')
    for i in range(n):
        t = (i + 0.5) / n
        x = (1 - t) ** 2 * -10 + 2 * (1 - t) * t * (W / 2) + t ** 2 * (W + 10)
        y = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * (y0 + 2 * sag) + t ** 2 * y0
        w, h = rnd.randint(118, 142), rnd.randint(150, 178)
        ang = rnd.uniform(-5, 5)
        o.append(f'<g class="folheto-pend" transform="translate({x:.0f},{y:.0f}) rotate({ang:.1f})">')
        o.append(folheto(w, h, paleta[i % len(paleta)], i % 3))
        o.append('</g>')
    o.append('</svg>')
    return "".join(o)


def folheto(w, h, cor, motivo=0, traco=4):
    """Um folheto pendurado no prendedor; origem no prendedor."""
    o = [f'<rect x="{-w/2:.0f}" y="14" width="{w}" height="{h}" fill="{cor}" stroke="{TINTA}" stroke-width="{traco}"/>',
         f'<rect x="{-w/2+14:.0f}" y="30" width="{w-28}" height="{h*0.46:.0f}" fill="{BRANCO}" stroke="{TINTA}" stroke-width="{traco-1}"/>']
    cx, cy, r = 0, 30 + h * 0.23, h * 0.13
    if motivo == 0:
        o.append(f'<circle cx="{cx}" cy="{cy:.0f}" r="{r:.0f}" fill="{TINTA}"/>')
        for k in range(10):
            a = 2 * math.pi * k / 10
            o.append(f'<line x1="{cx+math.cos(a)*r*1.25:.0f}" y1="{cy+math.sin(a)*r*1.25:.0f}" x2="{cx+math.cos(a)*r*1.75:.0f}" '
                     f'y2="{cy+math.sin(a)*r*1.75:.0f}" stroke="{TINTA}" stroke-width="{traco}"/>')
    elif motivo == 1:
        pts = " ".join(f"{-w/2+14+k*(w-28)/6:.0f},{30+h*0.46 - (h*0.30 if k % 2 else 4):.0f}" for k in range(7))
        o.append(f'<polyline points="{pts}" fill="none" stroke="{TINTA}" stroke-width="{traco}" stroke-linejoin="miter"/>')
    else:
        for k in range(3):
            for j in range(2):
                o.append(f'<circle cx="{-w/4+j*w/2:.0f}" cy="{44+k*h*0.13:.0f}" r="6" fill="{TINTA}"/>')
        o.append(f'<path d="M{-w/4:.0f} 44 L{w/4:.0f} {44+h*0.13:.0f} M{-w/4:.0f} {44+h*0.26:.0f} L{w/4:.0f} 44" stroke="{TINTA}" stroke-width="3"/>')
    for k in range(3):
        yy = 30 + h * 0.46 + 16 + k * 15
        o.append(f'<rect x="{-w/2+14:.0f}" y="{yy:.0f}" width="{(w-28)*(1 if k < 2 else 0.6):.0f}" height="6" fill="{TINTA}"/>')
    o.append(f'<rect x="-9" y="-6" width="18" height="34" rx="3" fill="{PRENDEDOR}" stroke="{TINTA}" stroke-width="3"/>')
    return "".join(o)


def simbolo_sol(cy, r, traco):
    """Gravura do sol, versão ampliada do motivo 0, para o símbolo."""
    cx = 0
    o = [f'<circle cx="{cx}" cy="{cy:.1f}" r="{r:.1f}" fill="{TINTA}"/>']
    for k in range(12):
        a = 2 * math.pi * k / 12
        o.append(f'<line x1="{cx+math.cos(a)*r*1.3:.1f}" y1="{cy+math.sin(a)*r*1.3:.1f}" x2="{cx+math.cos(a)*r*1.85:.1f}" '
                 f'y2="{cy+math.sin(a)*r*1.85:.1f}" stroke="{TINTA}" stroke-width="{traco}" stroke-linecap="square"/>')
    return "".join(o)


def svg_simbolo(fundo=None, cor=CORES["ipe"], tamanho=512, com_cordao=True):
    """O símbolo: um folheto de cordel pendurado no cordão, com a gravura do sol. Sem texto, legível em 16 px."""
    w, h = 300, 360
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="{tamanho}" height="{tamanho}">']
    if fundo:
        o.append(f'<rect width="512" height="512" fill="{fundo}"/>')
    if com_cordao:
        o.append(f'<path d="M-10 40 Q 256 150 522 40" fill="none" stroke="{TINTA}" stroke-width="12"/>')
    o.append(f'<g transform="translate(256,92) rotate(-3)">')
    o.append(f'<rect x="{-w/2+12}" y="26" width="{w}" height="{h}" fill="{TINTA}"/>')  # sombra de tinta
    o.append(f'<rect x="{-w/2}" y="14" width="{w}" height="{h}" fill="{cor}" stroke="{TINTA}" stroke-width="12"/>')
    o.append(f'<rect x="{-w/2+30}" y="70" width="{w-60}" height="{h*0.46:.0f}" fill="{BRANCO}" stroke="{TINTA}" stroke-width="10"/>')
    o.append(simbolo_sol(70 + h * 0.23, 40, 12))
    for k in range(2):
        yy = 70 + h * 0.46 + 34 + k * 40
        o.append(f'<rect x="{-w/2+30}" y="{yy:.0f}" width="{(w-60)*(1 if k == 0 else 0.62):.0f}" height="18" fill="{TINTA}"/>')
    o.append(f'<rect x="-22" y="-26" width="44" height="66" rx="7" fill="{PRENDEDOR}" stroke="{TINTA}" stroke-width="9"/>')
    o.append('</g></svg>')
    return "".join(o)


def svg_arte_vazia():
    """Gravura de espera (sol sobre a rede neural e a serra), usada enquanto não há folheto publicado."""
    rnd = random.Random(2026)
    W, H = 1800, 860
    cor, ac = CORES["urucum"], CORES["ipe"]
    o = [f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Gravura: sol nascendo sobre uma rede neural e a serra">'
         f'<rect width="{W}" height="{H}" fill="{BRANCO}"/>']
    for k in range(34):
        y = 30 + k * 17
        o.append(f'<line x1="{rnd.randint(0,300)}" y1="{y}" x2="{rnd.randint(1450,1800)}" y2="{y}" stroke="{TINTA}" stroke-width="{1.2+(k%3)*0.5}" opacity=".18"/>')
    sx, sy, sr = 1340, 300, 150
    for k in range(32):
        a = 2 * math.pi * k / 32
        r1, r2 = sr + 24, sr + (150 if k % 2 == 0 else 95)
        o.append(f'<polygon points="{sx+math.cos(a-.045)*r1:.0f},{sy+math.sin(a-.045)*r1:.0f} {sx+math.cos(a)*r2:.0f},{sy+math.sin(a)*r2:.0f} '
                 f'{sx+math.cos(a+.045)*r1:.0f},{sy+math.sin(a+.045)*r1:.0f}" fill="{TINTA}"/>')
    o.append(f'<circle cx="{sx}" cy="{sy}" r="{sr}" fill="{ac}" stroke="{TINTA}" stroke-width="10"/>')
    for k in range(5):
        o.append(f'<circle cx="{sx}" cy="{sy}" r="{sr-28-k*24}" fill="none" stroke="{TINTA}" stroke-width="5" opacity=".55"/>')
    xs, nos = [180, 470, 760, 1050], []
    for i, nn in enumerate([4, 6, 6, 3]):
        nos.append([(xs[i] + rnd.randint(-15, 15), 170 + (520 / (nn + 1)) * (j + 1) + rnd.randint(-18, 18)) for j in range(nn)])
    for i in range(len(nos) - 1):
        for a in nos[i]:
            for b in nos[i + 1]:
                if rnd.random() < 0.62:
                    o.append(f'<line x1="{a[0]}" y1="{a[1]:.0f}" x2="{b[0]}" y2="{b[1]:.0f}" stroke="{TINTA}" stroke-width="{rnd.choice([3,4,6])}"/>')
    for cam in nos:
        for (x, y) in cam:
            o.append(f'<circle cx="{x}" cy="{y:.0f}" r="{rnd.randint(22,32)}" fill="{cor if rnd.random() < .4 else BRANCO}" stroke="{TINTA}" stroke-width="8"/>')
    pts, x = [(0, H)], 0
    while x < W:
        pts.append((x, 700 + rnd.randint(-20, 40))); x += rnd.randint(70, 140)
        pts.append((x, 600 + rnd.randint(-60, 40))); x += rnd.randint(70, 140)
    pts += [(W, 700), (W, H)]
    o.append('<polygon points="' + " ".join(f"{a:.0f},{b:.0f}" for a, b in pts) + f'" fill="{TINTA}"/>')
    for k in range(9):
        o.append(f'<line x1="0" y1="{760+k*11}" x2="{W}" y2="{760+k*11}" stroke="{cor}" stroke-width="3" opacity=".55"/>')
    o.append('</svg>')
    return "".join(o)


# ------------------------------------------------------------------ dados
MESES_ABNT = ["jan.", "fev.", "mar.", "abr.", "maio", "jun.", "jul.", "ago.", "set.", "out.", "nov.", "dez."]


def volume(d):
    """Um volume por ano civil: Vol. 1 = 2026 (ano do nº 1)."""
    return d.year - DATA_ZERO.year + 1


def numero_volume(data, numero):
    """No. dentro do volume: a contagem recomeça em 1 em cada ano civil, como pede o Centro Brasileiro do ISSN.
    O folheto guarda sua numeração contínua (Folheto nº N); só o No. da designação é recontado por volume."""
    d = data if isinstance(data, dt.date) else dt.date.fromisoformat(data)
    nums = {e["numero"] for e in carregar() if dt.date.fromisoformat(e["data"]).year == d.year}
    nums.add(numero)
    return sorted(nums).index(numero) + 1


def designacao(data, numero):
    """Designação numérica e cronológica do número, no padrão do Centro Brasileiro do ISSN para recurso contínuo
    diário: Vol. 1, No. 1 (6 dez. 2026). O termo edição não entra aqui: ele se aplica a livros."""
    d = data if isinstance(data, dt.date) else dt.date.fromisoformat(data)
    return f"Vol. {volume(d)}, No. {numero_volume(d, numero)} ({d.day} {MESES_ABNT[d.month-1]} {d.year})"


def expediente_cfg():
    p = RAIZ / "expediente.json"
    return json.loads(p.read_text()) if p.exists() else {}


def dois():
    """DOIs dos folhetos (Zenodo), por data: edicoes/dois.json."""
    p = RAIZ / "edicoes" / "dois.json"
    return json.loads(p.read_text()) if p.exists() else {}


def carregar():
    p = RAIZ / "edicoes" / "edicoes.json"
    eds = json.loads(p.read_text()) if p.exists() else []
    return sorted(eds, key=lambda e: e["data"], reverse=True)


def info(e):
    d = dt.date.fromisoformat(e["data"])
    cor = e.get("cor") or COR_DO_DIA[d.weekday()]
    return {**e, "d": d, "cor": cor, "hex": CORES[cor], "texto": TINTA if cor == "ipe" else PAPEL,
            "acento": CORES["urucum"] if cor == "ipe" else CORES["ipe"],
            "extenso": f"{DIAS[d.weekday()].capitalize()}, {d.day} de {MESES[d.month-1]} de {d.year}",
            "curta": f"{d.day} {MESES[d.month-1][:3]} {d.year}",
            "tipo_rotulo": "Número de fim de semana" if "semana" in e.get("tipo", "") else "Número diário",
            "desig": designacao(d, e["numero"]),
            "doi": e.get("doi") or dois().get(e["data"], ""),
            "url": f"edicoes/{e['data']}/"}


# ------------------------------------------------------------------ páginas
def fontes_css():
    LAT = "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+25C6,U+FEFF,U+FFFD"
    EXT = "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF"
    r = []

    def ff(fam, arq, peso, estilo="normal"):
        for sub, rng in (("latin", LAT), ("latin-ext", EXT)):
            r.append(f'@font-face{{font-family:"{fam}";font-style:{estilo};font-display:swap;font-weight:{peso};'
                     f'src:url("/fonts/{arq.format(s=sub)}") format("woff2");unicode-range:{rng};}}')
    for p in (500, 600, 700, 800, 900):
        ff("Tomorrow", "tomorrow-{s}-%d-normal.woff2" % p, p)
    ff("Fraunces", "fraunces-{s}-full-normal.woff2", "100 900")
    ff("Fraunces", "fraunces-{s}-full-italic.woff2", "100 900", "italic")
    ff("Newsreader", "newsreader-{s}-opsz-normal.woff2", "200 800")
    ff("Newsreader", "newsreader-{s}-opsz-italic.woff2", "200 800", "italic")
    ff("IBM Plex Mono", "ibm-plex-mono-{s}-500-normal.woff2", 500)
    return "\n".join(r)


def cartao(e):
    chamadas = "".join(f"<li>{E(c)}</li>" for c in e.get("chamadas", [])[:3])
    return f'''
    <li class="folheto" style="--f-cor:{e["hex"]};--f-texto:{e["texto"]};--f-acento:{e["acento"]};">
      <a href="{e["url"]}" aria-label="Folheto nº {e["numero"]}: {E(e["titulo"])}">
        <span class="prendedor" aria-hidden="true"></span>
        <span class="folheto-topo"><span class="folheto-num">Nº {e["numero"]}</span><span class="folheto-data">{E(e["curta"])}</span></span>
        <span class="folheto-capa"><img src="{e["url"]}capa.png" alt="" loading="lazy" width="420" height="594"></span>
        <span class="folheto-desig">{E(e["desig"])}{f"<br>DOI {E(e['doi'])}" if e.get("doi") else ""}</span>
        <span class="folheto-chamada">{E(e.get("chamada",""))}</span>
        <span class="folheto-titulo">{E(e["titulo"])}</span>
        <ul class="folheto-lista">{chamadas}</ul>
      </a>
    </li>'''


def pagina(eds):
    ult = eds[0] if eds else None
    cor = ult or {"hex": CORES["urucum"], "texto": PAPEL, "acento": CORES["ipe"]}
    if ult:
        pdf = f'{ult["url"]}{E(ult["pdf"])}' if ult.get("pdf") else ""
        destaque_itens = "".join(f"<li>{E(c)}</li>" for c in ult.get("chamadas", [])[:4])
        vitrine = f'''
      <div class="vitrine">
        <a class="cartaz" href="{ult["url"]}"><img src="{ult["url"]}capa.png" alt="Capa do Folheto nº {ult["numero"]}: {E(ult["titulo"])}" width="840" height="1188"></a>
        <div class="vitrine-texto">
          <div class="capa-linha"><span>Folheto nº {ult["numero"]}</span><span>{E(ult["desig"])}</span><span>{E(ult["extenso"])}</span></div>
          {f'<p class="doi">DOI <a href="https://doi.org/{E(ult["doi"])}">{E(ult["doi"])}</a></p>' if ult.get("doi") else ""}
          <div class="capa-chamada">{E(ult.get("chamada",""))}</div>
          <h2 class="capa-titulo"><a href="{ult["url"]}">{E(ult["titulo"])}</a></h2>
          <p class="capa-fina">{E(ult.get("linha_fina",""))}</p>
          <ul class="capa-sumario">{destaque_itens}</ul>
          <div class="botoes">
            <a class="botao" href="{ult["url"]}">Ler o folheto</a>
            {f'<a class="botao vazado" href="{pdf}" download>Baixar em PDF</a>' if pdf else ""}
          </div>
        </div>
      </div>'''
    else:
        vitrine = f'''
      <div class="vitrine vazia">
        <figure class="cartaz arte">{svg_arte_vazia()}</figure>
        <div class="vitrine-texto">
          <div class="capa-chamada">Em breve</div>
          <h2 class="capa-titulo">O primeiro folheto já está no cordão</h2>
          <p class="capa-fina">Toda manhã, um folheto novo com o que a pesquisa em inteligência artificial publicou, explicado com rigor e com fonte em tudo.</p>
        </div>
      </div>'''
    arquivo = ""
    if eds:
        arquivo = f'''
  <section class="secao" id="folhetos" style="--sec: var(--arara);">
    <header class="sec-cabeca"><div class="sec-faixa"><span class="sec-rotulo">Todos os folhetos</span><span class="sec-sub">{len(eds)} no cordão · do mais novo ao primeiro</span></div><div class="serra"></div></header>
    <ul class="cordao-arquivo">{"".join(cartao(e) for e in eds)}</ul>
  </section>'''
    semana = "".join(f'<li style="--c:{CORES[c]};--t:{TINTA if c == "ipe" else PAPEL}"><span class="tinta"></span><b>{NOME_COR[c]}</b><span>{DIAS[i].split("-")[0]}</span></li>'
                     for i, c in enumerate(COR_DO_DIA))
    hoje = dt.date.today().isoformat()
    X = expediente_cfg()
    return f'''<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Cordel Ei-Ai · revista diária de pesquisa em inteligência artificial</title>
<meta name="description" content="Cordel Ei-Ai: revista diária de pesquisa em inteligência artificial, em português do Brasil. Cada número com referência, cada imagem com licença.">
<meta name="theme-color" content="{cor["hex"]}">
<link rel="icon" href="/marca/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/marca/favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="/marca/apple-touch-icon.png">
<link rel="alternate" type="application/atom+xml" title="Cordel Ei-Ai" href="/feed.xml">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Cordel Ei-Ai">
<meta property="og:title" content="{E("Cordel Ei-Ai" + (f" · Folheto nº {ult['numero']}: {ult['titulo']}" if ult else ""))}">
<meta property="og:description" content="Revista diária de pesquisa em inteligência artificial. Cada número com referência, cada imagem com licença.">
<meta property="og:url" content="{URL}/">
<meta property="og:image" content="{URL}/marca/cartao-social.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="preload" href="/fonts/tomorrow-latin-900-normal.woff2" as="font" type="font/woff2" crossorigin>
<style>
{fontes_css()}
</style>
<link rel="stylesheet" href="/assets/site.css">
<link rel="stylesheet" href="/assets/navegacao.css">
<script src="/assets/contato.js" defer></script>
<script src="/assets/leitores.js" defer></script>
<script src="/assets/navegacao.js" defer></script>
</head>
<body>
<a class="pular" href="#conteudo">Pular para o conteúdo</a>

<header class="capa" id="topo" data-capa style="--capa-fundo:{cor["hex"]};--capa-texto:{cor["texto"]};--capa-acento:{cor["acento"]};">
  <div class="capa-cordel">{svg_cordel()}</div>
  <div class="capa-corpo">
    <div class="capa-sobre">Revista diária de pesquisa em inteligência artificial</div>
    <h1 class="masthead" aria-label="Cordel Ei-Ai"><span class="m1">Cordel</span><span class="m2">Ei-Ai</span></h1>
    <nav class="capa-nav" aria-label="Seções">{links_secoes()}</nav>
  </div>
</header>
{barra_fixa(cor["hex"])}
<main id="conteudo">
  <section class="secao" id="do-dia" style="--sec: var(--urucum);">
    <header class="sec-cabeca"><div class="sec-faixa"><span class="sec-rotulo">Número atual</span><span class="sec-sub">{E(ult["desig"]) if ult else "Primeiro número a caminho"}</span></div><div class="serra"></div></header>
    {vitrine}
  </section>
{secao_receber()}
{arquivo}
  <section class="secao" id="sobre" style="--sec: var(--mata);">
    <header class="sec-cabeca"><div class="sec-faixa"><span class="sec-rotulo">Sobre a revista</span><span class="sec-sub">Com fonte em tudo</span></div><div class="serra"></div></header>
    <div class="sobre-grade">
      <div class="sobre-texto">
        <p class="olho">Um folheto por dia, pendurado no cordão, com o que a pesquisa em inteligência artificial trouxe de novo.</p>
        <p>A <b>Cordel Ei-Ai</b> é uma revista diária de pesquisa em inteligência artificial, escrita em português do Brasil para quem pesquisa, ensina e trabalha com IA. Cada folheto traz um destaque aprofundado, o radar do dia, artigos para ler com calma, um pequeno glossário e uma sextilha de cordel que resume a edição.</p>
        <p><b>O nome</b> junta a literatura de cordel, reconhecida pelo Iphan como Patrimônio Cultural Imaterial Brasileiro em 2018, e <b>Ei-Ai</b>, a sigla AI (de <i>artificial intelligence</i>) escrita do jeito que se pronuncia no Brasil.</p>
        <ul class="principios">
          <li><b>Cada número com referência.</b> Toda afirmação factual aponta para a fonte, de preferência primária: o artigo, o cartão do modelo, a documentação.</li>
          <li><b>Cada imagem com licença.</b> Figuras só de artigos sob licença Creative Commons, sem alteração e com crédito completo.</li>
          <li><b>Rigor antes de pressa.</b> Alegação de empresa é atribuída a ela; o que não foi confirmado fica de fora e é dito na nota de transparência.</li>
        </ul>
      </div>
      <aside class="semana" aria-label="Cores dos dias da semana">
        <h3>Uma cor por dia</h3>
        <p>A capa de cada folheto ganha a cor de um pigmento brasileiro, conforme o dia da semana.</p>
        <ul>{semana}</ul>
      </aside>
    </div>
  </section>
{secao_corpus()}
{secao_contato()}
</main>

<footer class="expediente" id="expediente">
  <div class="exp-marca"><span class="m1">Cordel</span><span class="m2">Ei-Ai</span></div>
  <div class="exp-texto">
    <h2 class="exp-titulo">Expediente</h2>
    <p><b>Título</b> Cordel Ei-Ai: revista diária de pesquisa em inteligência artificial.{f" <b>ISSN</b> {E(X['issn'])} (online)." if X.get("issn") else ""}</p>
    <p><b>Periodicidade</b> {E(X.get("periodicidade", "Diária"))}. Primeiro número: {E(X.get("inicio", "Vol. 1, No. 1 (6 dez. 2026)"))}. Designação numérica: um volume por ano civil, com o No. recontado a partir de 1 em cada volume; o folheto guarda, em paralelo, sua numeração contínua (Folheto nº N).</p>
    <p><b>Corpo editorial</b> {E(X.get("funcao_editor", "Editor responsável"))}: <a class="autor" href="{EDITOR_URL}" target="_blank" rel="noopener noreferrer" title="Conheça Bruno Menezes (abre em outra aba)">{EDITOR}<span class="sr"> (abre em outra aba)</span></a>.</p>
    <p><b>Editora</b> {E(X.get("editora", EDITOR))}.{f" {E(X['endereco'])}." if X.get("endereco") else ""} {E(X.get("local", "Brasil"))}. Contato pelo <a href="#contato">formulário da revista</a>.</p>
    <p><b>Natureza</b> {NATUREZA}</p>
    <p><b>Tipografia</b> Tomorrow, de Tony de Marco e Monica Rizzolli (Just in Type); Fraunces, da Undercase Type; Newsreader, da Production Type; IBM Plex Mono, da IBM. Todas sob a SIL Open Font License. Arte do cordão de folhetos e símbolo: originais da Cordel Ei-Ai.</p>
    <p class="atualizado">Atualizado em {hoje} · <a href="/feed.xml">Feed Atom</a></p>
  </div>
</footer>
{botao_topo(cor["hex"], cor["texto"], "#")}
</body>
</html>
'''


# ------------------------------------------------------------------ corpus e contato
def contato_cfg():
    p = RAIZ / "contato.json"
    return json.loads(p.read_text()) if p.exists() else {"endpoint": "", "chave": ""}


def secao_corpus():
    passos = [
        ("Só edição aprovada", "Um folheto entra no corpus no dia em que o editor aprova a versão pública, depois da revisão jurídica e de conformidade. Nada de rascunho."),
        ("Texto da página publicada", "O texto sai da mesma página que vai ao ar, sem HTML e sem figuras, com as citações resolvidas para a referência completa."),
        ("Uma linha por unidade de texto", "Capa, editorial, números do dia, destaque, cada nota do Radar, cada resumo de artigo, cada verbete do ABC, mirante, sextilha e nota de transparência viram registros separados, na ordem de leitura."),
        ("Metadados em tudo", "Cada registro traz identificador estável, edição, seção, título, texto limpo e texto com as marcas de citação, referências citadas, endereço da página, contagens e sha256 para deduplicação."),
        ("Conferido antes de guardar", "Cada arquivo passa por um esquema JSON e por checagens de integridade (identificadores únicos, resumos criptográficos, ausência de marcação e de dados pessoais) e entra num catálogo com o sha256 do arquivo."),
    ]
    itens = "".join(f"<li><b>{E(t)}.</b> {E(d)}</li>" for t, d in passos)
    ficha = [("Idioma", "português do Brasil"), ("Formato", "JSON Lines, UTF-8, um arquivo por edição"),
             ("Esquema", "JSON Schema, versão 1.0"), ("Catálogo", "JSON e CSV, com contagens e sha256"),
             ("Licença", "CC0 1.0, domínio público"), ("Atualização", "a cada folheto aprovado")]
    linhas = "".join(f"<div><dt>{E(k)}</dt><dd>{E(v)}</dd></div>" for k, v in ficha)
    return f'''
  <section class="secao" id="corpus" style="--sec: var(--acai);">
    <header class="sec-cabeca"><div class="sec-faixa"><span class="sec-rotulo">Corpus Cordel <span style="white-space:nowrap">Ei-Ai</span></span><span class="sec-sub">Texto aberto para treinar modelos de linguagem</span></div><div class="serra"></div></header>
    <div class="sobre-grade">
      <div class="sobre-texto">
        <p class="olho" style="border-color: var(--acai);">Cada folheto vira também um conjunto de dados em português, organizado para treinar modelos de linguagem desde o início.</p>
        <p>O corpus reúne o texto de todas as edições publicadas, com metadados e referências, sob licença <b>CC0 1.0</b>: domínio público, sem restrição de uso, inclusive comercial e para treino de modelos. A ideia é contribuir com texto técnico de qualidade, revisado e com fonte, num idioma que ainda tem pouco material aberto desse tipo.</p>
        <h3 class="sub-h">Como o corpus é construído</h3>
        <ol class="etapas">{itens}</ol>
      </div>
      <aside class="semana ficha" aria-label="Ficha técnica do corpus">
        <h3>Ficha técnica</h3>
        <dl>{linhas}</dl>
        <p class="ficha-acesso"><b>Acesso.</b> Por enquanto o corpus não é distribuído diretamente. Para pedir acesso, escreva pelo <a href="#contato">formulário de contato</a> contando quem você é e como pretende usar os dados.</p>
      </aside>
    </div>
  </section>'''


def secao_contato():
    c = contato_cfg()
    ativo = bool(c.get("chave"))
    aviso = "" if ativo else '<p class="form-aviso" role="status">O formulário está sendo ativado e começa a receber mensagens em breve.</p>'
    dis = "" if ativo else " disabled"
    return f'''
  <section class="secao" id="contato" style="--sec: var(--arara);">
    <header class="sec-cabeca"><div class="sec-faixa"><span class="sec-rotulo">Fale com a revista</span><span class="sec-sub">Pedidos de acesso ao corpus, correções e sugestões</span></div><div class="serra"></div></header>
    <div class="sobre-grade">
      <div class="sobre-texto">
        <p class="olho" style="border-color: var(--arara);">Achou um erro, tem uma pauta ou quer usar o corpus? Mande um recado.</p>
        <p>As mensagens chegam direto à redação. Correções factuais entram em errata na edição seguinte. Pedidos de acesso ao corpus são respondidos por e-mail, com as instruções.</p>
        <p class="form-privacidade">Usamos seu nome e e-mail só para responder a esta mensagem; nada é publicado nem compartilhado. O envio passa pelo serviço de formulários {E(c.get("servico", "Web3Forms"))}.</p>
      </div>
      <form class="contato" id="form-contato" action="{E(c.get("endpoint", ""))}" method="POST" data-ativo="{"1" if ativo else "0"}">
        <input type="hidden" name="access_key" value="{E(c.get("chave", ""))}">
        <input type="hidden" name="subject" value="Cordel Ei-Ai · mensagem pelo site">
        <input type="hidden" name="from_name" value="Site Cordel Ei-Ai">
        <input type="hidden" name="redirect" value="{URL}/obrigado/">
        <input type="checkbox" name="botcheck" class="sr" tabindex="-1" autocomplete="off" aria-hidden="true">
        <label>Nome<input name="nome" required maxlength="120" autocomplete="name"></label>
        <label>E-mail para resposta<input type="email" name="email" required maxlength="200" autocomplete="email"></label>
        <label><span>Instituição <span class="opc">(opcional)</span></span><input name="instituicao" maxlength="200" autocomplete="organization"></label>
        <label>Assunto<select name="assunto" required>
          <option value="Acesso ao corpus">Pedido de acesso ao corpus</option>
          <option value="Correção">Correção de uma edição</option>
          <option value="Sugestão de pauta">Sugestão de pauta</option>
          <option value="Outro">Outro assunto</option>
        </select></label>
        <label>Mensagem<textarea name="mensagem" required rows="6" maxlength="5000" placeholder="Para pedir o corpus, conte quem você é e como pretende usar os dados."></textarea></label>
        <label class="consente"><input type="checkbox" name="consentimento" value="sim" required> Concordo que meus dados sejam usados só para responder a esta mensagem.</label>
        {aviso}
        <button class="botao" type="submit"{dis}>Enviar mensagem</button>
        <p class="form-status" role="status" aria-live="polite"></p>
      </form>
    </div>
  </section>'''


# ------------------------------------------------------------------ leitores: inscrição por e-mail
def _ico(corpo, vb="0 0 120 96"):
    return f'<svg viewBox="{vb}" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" class="etapa-arte">{corpo}</svg>'


def ilustracoes_passos():
    t, b = TINTA, BRANCO
    inscrever = _ico(
        f'<rect x="8" y="22" width="104" height="30" fill="{b}" stroke="{t}" stroke-width="4"/>'
        f'<text x="18" y="44" font-family="Tomorrow,Arial,sans-serif" font-weight="800" font-size="17" fill="{t}">voce@</text>'
        f'<line x1="80" y1="28" x2="80" y2="46" stroke="{CORES["urucum"]}" stroke-width="4"/>'
        f'<rect x="30" y="60" width="72" height="24" fill="{CORES["ipe"]}" stroke="{t}" stroke-width="4"/>'
        f'<rect x="36" y="66" width="60" height="4" fill="{t}"/><rect x="36" y="74" width="40" height="4" fill="{t}"/>'
        f'<path d="M96 70 l16 8 -7 3 5 9 -5 2 -4 -9 -6 5z" fill="{b}" stroke="{t}" stroke-width="3" stroke-linejoin="round"/>')
    prazo = _ico(
        f'<rect x="6" y="24" width="78" height="56" fill="{b}" stroke="{t}" stroke-width="4"/>'
        f'<path d="M6 24 L45 56 L84 24" fill="none" stroke="{t}" stroke-width="4" stroke-linejoin="round"/>'
        f'<circle cx="90" cy="30" r="26" fill="{CORES["urucum"]}" stroke="{t}" stroke-width="4"/>'
        f'<text x="90" y="36" text-anchor="middle" font-family="Tomorrow,Arial,sans-serif" font-weight="900" font-size="17" fill="{PAPEL}">24h</text>')
    confirmar = _ico(
        f'<rect x="28" y="4" width="64" height="88" rx="8" fill="{b}" stroke="{t}" stroke-width="4"/>'
        f'<rect x="36" y="16" width="48" height="5" fill="{t}"/><rect x="36" y="26" width="36" height="5" fill="{t}"/>'
        f'<rect x="36" y="44" width="48" height="22" fill="{CORES["mata"]}" stroke="{t}" stroke-width="3.5"/>'
        f'<path d="M50 55 l6 6 12 -12" fill="none" stroke="{PAPEL}" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/>'
        f'<path d="M70 60 l20 10 -9 4 6 11 -6 3 -5 -11 -8 6z" fill="{b}" stroke="{t}" stroke-width="3" stroke-linejoin="round"/>')
    pronto = _ico(
        f'<path d="M0 14 Q60 34 120 14" fill="none" stroke="{t}" stroke-width="4"/>'
        f'<g transform="translate(60,24) scale(.4)">{folheto(118, 150, CORES["arara"], 0, 8)}</g>')
    return inscrever, prazo, confirmar, pronto


AVISO_24H = ('<div class="prazo-24h" role="note">'
             '<span class="prazo-selo" aria-hidden="true">24h</span>'
             '<div><p class="prazo-titulo">Atenção ao prazo: em até 24 horas</p>'
             '<p>Depois de se inscrever, fique de olho no seu e-mail. <b>Em até 24 horas</b> chega a mensagem '
             '<b>“Confirme sua inscrição na Cordel Ei-Ai”</b>. Sem confirmar, você não entra na lista.</p>'
             '<p class="prazo-spam"><b>Não achou?</b> Procure na pasta <b>Spam</b> (ou Lixo eletrônico) e na aba '
             '<b>Promoções</b>. Se estiver lá, marque como “Não é spam” para receber as próximas edições na caixa de entrada.</p>'
             '</div></div>')


def secao_receber():
    c = contato_cfg()
    ativo = bool(c.get("chave"))
    dis = "" if ativo else " disabled"
    aviso = "" if ativo else '<p class="form-aviso" role="status">A inscrição por e-mail começa a funcionar em breve.</p>'
    a1, a2, a3, a4 = ilustracoes_passos()
    passos = [
        ("ipe", a1, "Inscreva-se", "Digite seu e-mail no formulário desta seção e toque em <b>Quero receber</b>."),
        ("urucum", a2, "Em até 24 horas", "Chega no seu e-mail a mensagem <b>“Confirme sua inscrição na Cordel Ei-Ai”</b>. "
                                          "Não achou? Olhe no <b>spam</b> e na aba <b>Promoções</b>."),
        ("mata", a3, "Confirme", "Abra a mensagem e toque em <b>Confirmar inscrição</b>. Na página da revista que abrir, "
                                 "toque no botão <b>Confirmar minha inscrição</b>."),
        ("arara", a4, "Pronto", "A partir da madrugada seguinte, cada edição nova chega no seu e-mail, com o link para ler "
                                "no site e baixar o PDF."),
    ]
    itens = "".join(
        f'<li class="etapa" style="--p:{CORES[cor]};--pt:{TINTA if cor == "ipe" else PAPEL}">'
        f'<span class="etapa-num">{k}</span><div class="etapa-quadro">{arte}</div>'
        f'<h4>{tit}</h4><p>{txt}</p></li>' for k, (cor, arte, tit, txt) in enumerate(passos, 1))
    return f'''
  <section class="secao" id="receber" style="--sec: var(--ipe);">
    <header class="sec-cabeca"><div class="sec-faixa"><span class="sec-rotulo">Receba por e-mail</span><span class="sec-sub">De graça · cada edição nova, toda madrugada</span></div><div class="serra"></div></header>
    <div class="receber-grade">
      <div class="sobre-texto">
        <p class="olho" style="border-color: var(--ipe);">Acorde com o folheto do dia no seu e-mail.</p>
        <p>Inscreva-se e receba cada edição nova da <b>Cordel Ei-Ai</b> assim que ela entra no site: o destaque, o radar, os artigos para ler na rede e o mote do folheto, com o link para a edição completa em PDF.</p>
        {AVISO_24H}
      </div>
      <form class="contato inscricao" id="form-inscricao" action="{E(c.get("endpoint", ""))}" method="POST" data-ativo="{"1" if ativo else "0"}" data-acao="inscrever">
        <input type="hidden" name="access_key" value="{E(c.get("chave", ""))}">
        <input type="hidden" name="subject" value="Cordel Ei-Ai · leitores · inscrever">
        <input type="hidden" name="from_name" value="Site Cordel Ei-Ai · leitores">
        <input type="hidden" name="acao" value="inscrever">
        <input type="hidden" name="redirect" value="{URL}/inscricao/">
        <input type="checkbox" name="botcheck" class="sr" tabindex="-1" autocomplete="off" aria-hidden="true">
        <label>Seu e-mail<input type="email" name="email" required maxlength="200" autocomplete="email" placeholder="voce@exemplo.com"></label>
        <label class="consente"><input type="checkbox" name="consentimento" value="sim" required> Quero receber a Cordel Ei-Ai por e-mail e concordo que meu endereço seja usado só para isso.</label>
        {aviso}
        <button class="botao" type="submit"{dis}>Quero receber</button>
        <div class="form-status" role="status" aria-live="polite"></div>
        <p class="form-privacidade">Seu e-mail não é publicado nem compartilhado. Você sai da lista quando quiser, pelo link no fim de cada e-mail ou na página <a href="/sair/">Sair da lista</a>. O pedido passa pelo serviço de formulários {E(c.get("servico", "Web3Forms"))}.</p>
      </form>
    </div>
    <h3 class="etapas-titulo">Como funciona, passo a passo</h3>
    <ol class="etapas">{itens}</ol>
  </section>'''


def pagina_leitores(tipo):
    """Páginas /inscricao/ (pedido recebido, sem JavaScript), /confirmar/ e /sair/."""
    c = contato_cfg()
    ativo = bool(c.get("chave"))
    dis = "" if ativo else " disabled"
    comum = (f'<input type="hidden" name="access_key" value="{E(c.get("chave", ""))}">'
             '<input type="hidden" name="from_name" value="Site Cordel Ei-Ai · leitores">'
             '<input type="checkbox" name="botcheck" class="sr" tabindex="-1" autocomplete="off" aria-hidden="true">')
    if tipo == "inscricao":
        titulo, rotulo, cor = "Inscrição recebida", "Inscrição recebida", "ipe"
        corpo = ('<p class="olho" style="border-color: var(--ipe);">Obrigado! Agora falta você confirmar.</p>' + AVISO_24H +
                 '<div class="botoes"><a class="botao" href="/#receber">Ver o passo a passo</a>'
                 '<a class="botao vazado" href="/">Voltar aos folhetos</a></div>')
    elif tipo == "confirmar":
        titulo, rotulo, cor = "Confirme sua inscrição", "Confirmar inscrição", "mata"
        corpo = (f'<p class="olho" style="border-color: var(--mata);">Último passo: toque no botão para entrar na lista de leitores.</p>'
                 f'<form class="contato confirmacao" id="form-confirmar" action="{E(c.get("endpoint", ""))}" method="POST" data-ativo="{"1" if ativo else "0"}" data-acao="confirmar">'
                 f'{comum}<input type="hidden" name="subject" value="Cordel Ei-Ai · leitores · confirmar">'
                 '<input type="hidden" name="acao" value="confirmar"><input type="hidden" name="token" value="">'
                 f'<input type="hidden" name="redirect" value="{URL}/confirmar/?ok=1">'
                 f'<button class="botao grande" type="submit"{dis}>Confirmar minha inscrição</button>'
                 '<div class="form-status" role="status" aria-live="polite"></div></form>'
                 '<div class="confirmado" hidden><p class="olho" style="border-color: var(--mata);">Inscrição confirmada. Bem-vindo à Cordel Ei-Ai!</p>'
                 '<p>A partir da <b>próxima madrugada</b>, cada edição nova chega no seu e-mail. Para ela não cair no spam, '
                 'adicione o remetente da revista aos seus contatos.</p>'
                 '<div class="botoes"><a class="botao" href="/">Ler os folhetos</a></div></div>'
                 '<p class="link-invalido" hidden>Este link de confirmação está incompleto. Abra de novo o e-mail '
                 '<b>“Confirme sua inscrição na Cordel Ei-Ai”</b> e toque no botão <b>Confirmar inscrição</b>. '
                 'Se não achar o e-mail, olhe no spam ou <a href="/#receber">inscreva-se de novo</a>.</p>')
    else:
        titulo, rotulo, cor = "Sair da lista", "Sair da lista", "acai"
        corpo = (f'<p class="olho" style="border-color: var(--acai);">Quer parar de receber a Cordel Ei-Ai por e-mail?</p>'
                 '<p>Informe o e-mail inscrito. <b>Em até 24 horas</b> ele sai da lista e você não recebe mais nenhuma edição. '
                 'Os folhetos continuam no site, para ler quando quiser.</p>'
                 '<p>Para ninguém tirar da lista o e-mail de outra pessoa, o endereço que sai recebe um aviso, com um link '
                 'para voltar caso o pedido não tenha sido dele.</p>'
                 f'<form class="contato" id="form-sair" action="{E(c.get("endpoint", ""))}" method="POST" data-ativo="{"1" if ativo else "0"}" data-acao="sair">'
                 f'{comum}<input type="hidden" name="subject" value="Cordel Ei-Ai · leitores · sair">'
                 '<input type="hidden" name="acao" value="sair">'
                 f'<input type="hidden" name="redirect" value="{URL}/sair/?ok=1">'
                 '<label>E-mail inscrito<input type="email" name="email" required maxlength="200" autocomplete="email"></label>'
                 f'<button class="botao" type="submit"{dis}>Sair da lista</button>'
                 '<div class="form-status" role="status" aria-live="polite"></div></form>')
    return f'''<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{titulo} · Cordel Ei-Ai</title>
<meta name="robots" content="noindex">
<link rel="icon" href="/marca/favicon.svg" type="image/svg+xml">
<style>
{fontes_css()}
</style>
<link rel="stylesheet" href="/assets/site.css">
<script src="/assets/leitores.js" defer></script>
</head>
<body>
<main class="pagina-leitores">
  <section class="secao" style="--sec: var(--{cor}); margin-top: 40px;">
    <header class="sec-cabeca"><div class="sec-faixa"><span class="sec-rotulo">{rotulo}</span><span class="sec-sub"><a href="/">Cordel Ei-Ai</a></span></div><div class="serra"></div></header>
    {corpo}
  </section>
</main>
</body>
</html>
'''


def pagina_obrigado():
    return f'''<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mensagem enviada · Cordel Ei-Ai</title>
<meta name="robots" content="noindex">
<link rel="icon" href="/marca/favicon.svg" type="image/svg+xml">
<style>
{fontes_css()}
</style>
<link rel="stylesheet" href="/assets/site.css">
</head>
<body>
<main>
  <section class="secao" style="--sec: var(--arara); margin-top: 40px;">
    <header class="sec-cabeca"><div class="sec-faixa"><span class="sec-rotulo">Recado recebido</span><span class="sec-sub">Cordel Ei-Ai</span></div><div class="serra"></div></header>
    <p class="olho" style="border-color: var(--arara);">Obrigado. Sua mensagem chegou à redação e será respondida por e-mail.</p>
    <div class="botoes"><a class="botao" href="/">Voltar aos folhetos</a></div>
  </section>
</main>
</body>
</html>
'''


def feed(eds):
    agora = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    itens = []
    for e in eds[:30]:
        itens.append(f'''  <entry>
    <title>{E(f"Folheto nº {e['numero']}: {e['titulo']}")}</title>
    <link href="{URL}/{e["url"]}"/>
    <id>{URL}/{e["url"]}</id>
    <updated>{e["data"]}T09:00:00Z</updated>
    <summary>{E(e.get("linha_fina",""))}</summary>
  </entry>''')
    return f'''<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="pt-BR">
  <title>Cordel Ei-Ai</title>
  <subtitle>Revista diária de pesquisa em inteligência artificial</subtitle>
  <link href="{URL}/"/>
  <link rel="self" href="{URL}/feed.xml"/>
  <id>{URL}/</id>
  <updated>{agora}</updated>
  <author><name>{EDITOR}</name><uri>{EDITOR_URL}</uri></author>
  <icon>{URL}/marca/favicon-32.png</icon>
{chr(10).join(itens)}
</feed>
'''


def sitemap(eds):
    urls = [f"{URL}/"] + [f"{URL}/{e['url']}" for e in eds]
    corpo = "".join(f"<url><loc>{u}</loc></url>" for u in urls)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{corpo}</urlset>\n'


# ------------------------------------------------------------------ navegação
# Menu fixo ao rolar (página inicial), botão de voltar ao topo (página inicial e folhetos) e "voltar ao texto" nas
# referências dos folhetos. Estilo em assets/navegacao.css e comportamento em assets/navegacao.js; sem JavaScript,
# os links continuam funcionando e o botão aparece sempre.
SECOES_NAV = [("receber", "Receber por e-mail", "nav-destaque"), ("sobre", "Apresentação", ""),
              ("conteudo", "Número atual", ""), ("folhetos", "Números anteriores", ""), ("expediente", "Expediente", ""),
              ("corpus", "Corpus", ""), ("contato", "Contato", "")]
SETA = ('<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12 20V5M5 11.5 12 4.5l7 7" fill="none" '
        'stroke="currentColor" stroke-width="3" stroke-linecap="square"/></svg>')
SEM_JS = ('<noscript><style>.topo-botao.oculto{opacity:1;visibility:visible;transform:none;pointer-events:auto}'
          '</style></noscript>')


def links_secoes():
    return "".join(f'<a href="#{i}"' + (f' class="{c}"' if c else "") + f">{t}</a>" for i, t, c in SECOES_NAV)


def barra_fixa(cor_hex):
    return (f'<nav class="barra-fixa" aria-label="Atalhos das seções" style="--nav-cor:{cor_hex}">'
            f'<a class="marca" href="#">Cordel <b>Ei-Ai</b></a><div class="links">{links_secoes()}</div></nav>\n')


def botao_topo(cor_hex, cor_texto, destino):
    return (f'<a class="topo-botao oculto" href="{destino}" aria-label="Voltar ao topo" title="Voltar ao topo" '
            f'style="--topo-cor:{cor_hex};--topo-texto:{cor_texto}">{SETA}</a>{SEM_JS}')


def navegacao_folheto(h, cor):
    """Botão de voltar ao topo e "voltar ao texto" na página do folheto. É moldura do site: não mexe no conteúdo da
    revista. Idempotente: refaz o bloco entre os marcadores sempre que chamado."""
    h = re.sub(r"<!--cordel-navegacao-->.*?<!--/cordel-navegacao-->\n?", "", h, flags=re.S)
    bloco = ('<!--cordel-navegacao--><link rel="stylesheet" href="/assets/navegacao.css">'
             + botao_topo(CORES[cor], TINTA if cor == "ipe" else PAPEL, "#")
             + '<script src="/assets/navegacao.js" defer></script><!--/cordel-navegacao-->\n')
    return h.replace("</body>", bloco + "</body>", 1)


def main():
    eds = [info(e) for e in carregar()]
    for e in eds:  # moldura de navegação nas páginas dos folhetos já publicados
        p = RAIZ / "edicoes" / e["data"] / "index.html"
        if p.exists():
            h = p.read_text()
            novo = navegacao_folheto(h, e["cor"])
            if novo != h:
                p.write_text(novo)
    (RAIZ / "index.html").write_text(pagina(eds))
    (RAIZ / "feed.xml").write_text(feed(eds))
    (RAIZ / "sitemap.xml").write_text(sitemap(eds))
    (RAIZ / "obrigado").mkdir(exist_ok=True)
    (RAIZ / "obrigado" / "index.html").write_text(pagina_obrigado())
    for tipo in ("inscricao", "confirmar", "sair"):
        (RAIZ / tipo).mkdir(exist_ok=True)
        (RAIZ / tipo / "index.html").write_text(pagina_leitores(tipo))
    (RAIZ / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {URL}/sitemap.xml\n")
    m = RAIZ / "marca"; m.mkdir(exist_ok=True)
    (m / "simbolo.svg").write_text(svg_simbolo())
    (m / "favicon.svg").write_text(svg_simbolo(com_cordao=False))
    (m / "avatar.svg").write_text(svg_simbolo(fundo=CORES["urucum"], cor=CORES["ipe"]))
    print(f"site gerado: {len(eds)} folheto(s)")


if __name__ == "__main__":
    main()
