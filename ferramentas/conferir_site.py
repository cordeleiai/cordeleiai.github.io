#!/usr/bin/env python3
"""Confere o site da Cordel Ei-Ai antes de cada publicação: se algo estiver quebrado ou exposto, nada vai para a main.

Os scripts que fazem commit (publicar_edicao.py, ativar_contato.py e registrar_doi.py, com --enviar) rodam esta
conferência depois de regerar o site e antes do commit. Também dá para rodar à mão, da raiz do repositório:

  python3 ferramentas/conferir_site.py [RAIZ] [--sem-chave]

Código de saída 0 quando está tudo certo e 1 quando há problema (a lista sai na tela). --sem-chave aceita o site
com os formulários desligados (contato.json sem chave), o que só faz sentido antes de ativar o formulário.

O que é conferido
  1. Formulários (contato e lista de leitores): endereço do serviço, chave de acesso igual à de contato.json,
     armadilha contra robôs (botcheck), assunto certo (os pedidos dos leitores são achados pelos assuntos
     "Cordel Ei-Ai · leitores · inscrever", "· confirmar" e "· sair"), campos de cada pedido e página de retorno.
  2. Links: todo link interno, âncora (#...), folha de estilo, script, imagem e fonte aponta para algo que existe.
  3. Dados: os .json, .xml e .svg abrem sem erro, e cada folheto de edicoes/edicoes.json tem página, PDF e capa.
  4. Exposição: nenhum endereço de e-mail (fora os de exemplo e o noreply do GitHub; no PDF, procurado no destino
     dos links, nos metadados e no XMP, não nos bytes das imagens), nenhum segredo de verdade
     (token do GitHub, chave privada etc.), nenhum arquivo da lista de leitores, da fonte ou da versão pessoal,
     nenhuma marca da versão pessoal nas páginas e nenhum metadado do gerador nos PDFs.

Sobre a chave do Web3Forms: ela é pública por natureza (o próprio serviço diz isso), só permite mandar mensagens
para a caixa da redação e precisa estar no HTML para o formulário funcionar; o e-mail de destino fica só na conta
do serviço. Por isso a conferência não esconde a chave: garante que todos os formulários usem a de contato.json.
"""
import html.parser, json, pathlib, posixpath, re, subprocess, sys, urllib.parse, zlib
import xml.etree.ElementTree as ET

RAIZ = pathlib.Path(__file__).resolve().parent.parent
URL = "https://cordeleiai.github.io"
ENDPOINT = "https://api.web3forms.com/submit"
ASSUNTO_LEITORES = "Cordel Ei-Ai · leitores · {}"
CAMPOS_EXIGIDOS = {"contato": ("email", "mensagem"), "inscrever": ("email", "consentimento"),
                   "confirmar": ("token",), "sair": ("email",)}
RE_CHAVE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
RE_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
EMAIL_LIVRE = re.compile(r"@(?:exemplo\.com(?:\.br)?|example\.(?:com|org|net)|users\.noreply\.github\.com)$", re.I)
NAO_E_EMAIL = re.compile(r"\.(?:png|jpe?g|gif|svg|webp|avif|pdf|woff2?|css|js|html?)$", re.I)  # capa@2x.png etc.
SEGREDOS = (
    ("token do GitHub", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})")),
    ("chave de API do Google", re.compile(r"\bAIza[0-9A-Za-z_-]{35}")),
    ("segredo OAuth do Google", re.compile(r"\bGOCSPX-[A-Za-z0-9_-]{20,}")),
    ("token do Slack", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("chave da AWS", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("chave de API de serviço de IA", re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{32,}")),
    ("chave privada", re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----")),
)
# lista de leitores, fonte da edição, rascunhos e versão pessoal nunca vão para o repositório público
ARQUIVO_PROIBIDO = re.compile(
    r"(?:^|/)(?:leitores\.csv|eventos\.csv|envios\.csv|convites\.json|lotes\.json|pedidos\.jsonl|fonte\.json|"
    r"fonte\.tar\.gz\.\d+|conteudo\.json|revisao\.json|[^/]*-pessoal\.pdf|RASCUNHO-[^/]*|\.env(?:\.[^/]*)?)$")
METADADOS_GERADOR = (b"HeadlessChrome", b"Skia/PDF")  # o PDF público sai do kit com metadados limpos
RE_URL_CSS = re.compile(r"""url\(\s*(['"]?)([^'")]+?)\1\s*\)|@import\s+(['"])([^'"]+)\3""")
LIMITE_BYTES = 50 * 1024 * 1024  # o GitHub avisa acima de 50 MB e recusa acima de 100 MB


class Pagina(html.parser.HTMLParser):
    """Lê uma página: ids, referências a outros arquivos, formulários e estilos embutidos."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids, self.refs, self.forms, self.estilos = set(), [], [], []
        self._form, self._estilo = None, False

    def handle_starttag(self, tag, attrs):
        a = {k: (v if v is not None else "") for k, v in attrs}
        linha = self.getpos()[0]
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "a" and a.get("name"):
            self.ids.add(a["name"])
        for k in ("href", "src", "poster"):
            if k in a:
                self.refs.append((linha, a[k]))
        for k in ("srcset", "imagesrcset"):
            for parte in a.get(k, "").split(","):
                if parte.strip():
                    self.refs.append((linha, parte.split()[0]))
        if tag == "meta" and (a.get("property") or a.get("name")) in ("og:image", "og:url", "twitter:image"):
            self.refs.append((linha, a.get("content", "")))
        if a.get("style"):
            self.estilos.append((linha, a["style"]))
        if tag == "form":
            self._form = {"linha": linha, "attrs": a, "campos": [], "botoes": []}
            self.forms.append(self._form)
        elif self._form is not None and tag in ("input", "select", "textarea"):
            self._form["campos"].append(a)
        elif self._form is not None and tag == "button":
            self._form["botoes"].append(a)
        if tag == "style":
            self._estilo = True

    def handle_endtag(self, tag):
        if tag == "form":
            self._form = None
        elif tag == "style":
            self._estilo = False

    def handle_data(self, data):
        if self._estilo:
            self.estilos.append((self.getpos()[0], data))


def listar(raiz):
    """Arquivos que entram no commit: os do git (rastreados e novos, fora os ignorados) ou, sem git, a pasta toda."""
    try:
        saida = subprocess.run(["git", "-C", str(raiz), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                               capture_output=True, check=True).stdout.decode()
        lista = {p for p in saida.split("\0") if p}
    except (OSError, subprocess.CalledProcessError):
        lista = {p.relative_to(raiz).as_posix() for p in raiz.rglob("*") if p.is_file() and ".git" not in p.parts}
    return sorted(p for p in lista if (raiz / p).is_file() and "__pycache__" not in p.split("/"))


def alvo(rel, url):
    """(caminho a partir da raiz, âncora) de um link interno; None para link externo, e-mail, telefone etc."""
    u = url.strip()
    if not u or re.match(r"^(?:mailto|tel|javascript|data|blob|about):", u, re.I):
        return None
    if u.startswith("//"):
        u = "https:" + u
    if re.match(r"^[a-z][a-z0-9+.-]*:", u, re.I):
        if not re.match(r"^https?://cordeleiai\.github\.io(?:[/?#]|$)", u, re.I):
            return None
        u = re.sub(r"^https?://cordeleiai\.github\.io", "", u, flags=re.I) or "/"
    partes = urllib.parse.urlsplit(u)
    caminho, ancora = urllib.parse.unquote(partes.path), urllib.parse.unquote(partes.fragment)
    if not caminho:
        return rel, ancora
    base = caminho if caminho.startswith("/") else posixpath.join(posixpath.dirname("/" + rel), caminho)
    norm = posixpath.normpath(base)
    if caminho.endswith("/") and not norm.endswith("/"):
        norm += "/"
    return norm.lstrip("/"), ancora


def arquivo_de(raiz, caminho):
    """O arquivo que o GitHub Pages serve para o caminho (pasta → index.html, /x → x.html), ou None."""
    if caminho == ".." or caminho.startswith("../"):
        return None
    p = raiz / caminho if caminho else raiz
    if not caminho or caminho.endswith("/") or p.is_dir():
        q = p / "index.html"
        return q if q.is_file() else None
    if p.is_file():
        return p
    q = raiz / (caminho + ".html")
    return q if q.is_file() else None


def texto_pdf(dados):
    """Texto cru de um PDF mais o dos fluxos comprimidos (links, metadados), para achar e-mails e rastros."""
    return "\n".join(texto_pdf_partes(dados))


def texto_pdf_partes(dados):
    """O PDF cru mais cada fluxo que descomprime, um bloco por vez."""
    yield dados.decode("latin-1")
    for m in re.finditer(rb"(?<!end)stream\r?\n", dados):
        fim = dados.find(b"endstream", m.end())
        if fim < 0:
            break
        try:
            yield zlib.decompressobj().decompress(dados[m.end():fim]).decode("latin-1")
        except zlib.error:
            pass


RE_URI_PDF = re.compile(r"/URI\s*(?:\((?P<lit>(?:\\.|[^()\\])*)\)|<(?P<hex>[0-9A-Fa-f\s]*)>)")
RE_META_PDF = re.compile(r"/(?:Author|Creator|Producer|Title|Subject|Keywords)\s*\((?P<lit>(?:\\.|[^()\\])*)\)")
RE_MAILTO_PDF = re.compile(r".{0,80}mailto:.{0,120}", re.S)


def texto_pdf_exposto(dados):
    """Só as partes de um PDF onde um e-mail estaria de fato exposto: destino de link, metadados e XMP.

    O texto descomprimido inteiro (texto_pdf) não serve para procurar e-mail: ele inclui os bytes das imagens, e
    qualquer capa pode trazer, por acaso, uma sequência com @ e ponto que passa pela RE_EMAIL (foi o que barrou o
    folheto nº 4 em 9 dez. 2026, com um achado de 6 caracteres no meio de uma imagem). O texto visível do folheto
    não entra aqui porque vem com fonte embutida e codificação própria, ilegível como ASCII: e-mail aposto no
    folheto chega ao leitor como link, e link é destino /URI. Os segredos continuam conferidos no texto inteiro,
    porque os padrões deles são longos e específicos, sem risco de coincidência.
    """
    partes = []
    for bloco in texto_pdf_partes(dados):
        if "<x:xmpmeta" in bloco or "<?xpacket" in bloco:
            partes.append(bloco)
        for m in RE_URI_PDF.finditer(bloco):
            if m.group("lit") is not None:
                partes.append(m.group("lit"))
            else:
                try:
                    partes.append(bytes.fromhex(re.sub(r"\s", "", m.group("hex"))).decode("latin-1"))
                except ValueError:
                    pass
        for m in RE_META_PDF.finditer(bloco):
            partes.append(m.group("lit"))
        for m in RE_MAILTO_PDF.finditer(bloco):
            partes.append(m.group(0))
    return "\n".join(partes)


def mascarar(email):
    nome, dominio = email.split("@", 1)
    return f"{nome[:1]}…@{dominio}"


def conferir(raiz=RAIZ, exigir_chave=True):
    """Devolve (problemas, resumo). Lista vazia de problemas = pode publicar."""
    from publicar_edicao import MARCAS_PESSOAL  # import tardio: publicar_edicao também importa este módulo

    raiz = pathlib.Path(raiz).resolve()
    problemas, conta = [], {"paginas": 0, "links": 0, "ancoras": 0, "formularios": 0, "dados": 0}
    arquivos = listar(raiz)
    servidos = [r for r in arquivos if not r.startswith("ferramentas/")]
    cache = {}

    def prob(onde, linha, msg):
        problemas.append(f"{onde}{f':{linha}' if linha else ''}: {msg}")

    def pagina(rel):
        if rel not in cache:
            p = Pagina()
            try:
                p.feed((raiz / rel).read_text(encoding="utf-8"))
                p.close()
            except (UnicodeDecodeError, OSError) as e:
                prob(rel, 0, f"página ilegível ({e})")
            cache[rel] = p
        return cache[rel]

    def checar_ref(origem, linha, url):
        r = alvo(origem, url)
        if r is None:
            return
        caminho, ancora = r
        conta["links"] += 1
        arq = arquivo_de(raiz, caminho)
        if arq is None:
            prob(origem, linha, f"link quebrado: {url}")
        elif ancora and arq.suffix == ".html":
            conta["ancoras"] += 1
            if ancora not in pagina(arq.relative_to(raiz).as_posix()).ids:
                prob(origem, linha, f"âncora inexistente: {url}")

    def checar_css(origem, linha0, css):
        for m in RE_URL_CSS.finditer(css):
            url = m.group(2) or m.group(4)
            if not url.startswith("data:"):
                checar_ref(origem, linha0 + css.count("\n", 0, m.start()), url)

    # 2. páginas, links, âncoras e estilos
    paginas = {rel: pagina(rel) for rel in servidos if rel.endswith(".html")}
    conta["paginas"] = len(paginas)
    for rel, pag in paginas.items():
        for linha, url in pag.refs:
            checar_ref(rel, linha, url)
        for linha, css in pag.estilos:
            checar_css(rel, linha, css)
    for rel in servidos:
        if rel.endswith(".css"):
            checar_css(rel, 1, (raiz / rel).read_text(encoding="utf-8", errors="replace"))

    # 3. dados
    def textos(x):
        if isinstance(x, str):
            yield x
        elif isinstance(x, dict):
            for v in x.values():
                yield from textos(v)
        elif isinstance(x, list):
            for v in x:
                yield from textos(v)

    dados_json = {}
    for rel in servidos:
        suf = rel.rsplit(".", 1)[-1].lower()
        if suf in ("xml", "svg"):
            try:
                arvore = ET.parse(raiz / rel)
            except ET.ParseError as e:
                prob(rel, 0, f"XML inválido ({e})")
                continue
            conta["dados"] += 1
            if suf == "xml":
                for el in arvore.iter():
                    for v in [el.text or ""] + list(el.attrib.values()):
                        if v.strip().startswith(URL):
                            checar_ref(rel, 0, v.strip())
        elif suf == "json":
            try:
                dados_json[rel] = json.loads((raiz / rel).read_text(encoding="utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError) as e:
                prob(rel, 0, f"JSON inválido ({e})")
                continue
            conta["dados"] += 1
            for v in textos(dados_json[rel]):
                if v.startswith(URL + "/"):
                    checar_ref(rel, 0, v)
    eds = dados_json.get("edicoes/edicoes.json")
    if isinstance(eds, list):
        datas = set()
        for e in eds:
            data, num = str(e.get("data", "")), e.get("numero")
            datas.add(data)
            pdf = e.get("pdf") or (f"Cordel-Ei-Ai-n{int(num):03d}-{data}.pdf" if str(num).isdigit() else "")
            for nome in ("index.html", "capa.png", pdf):
                if not nome or not (raiz / "edicoes" / data / nome).is_file():
                    prob("edicoes/edicoes.json", 0, f"folheto nº {num} ({data}) sem edicoes/{data}/{nome or 'PDF'}")
        for rel in servidos:
            m = re.match(r"^edicoes/(\d{4}-\d{2}-\d{2})/index\.html$", rel)
            if m and m.group(1) not in datas:
                prob(rel, 0, "página de folheto que não está em edicoes/edicoes.json")
    elif "edicoes/edicoes.json" not in dados_json and (raiz / "edicoes").is_dir():
        prob("edicoes/edicoes.json", 0, "lista de folhetos ausente ou ilegível")

    # 1. formulários
    contato = dados_json.get("contato.json")
    legivel = isinstance(contato, dict)
    if not legivel and "contato.json" not in arquivos:
        prob("contato.json", 0, "ausente: os formulários dependem dele")
    elif not legivel and "contato.json" in dados_json:
        prob("contato.json", 0, "não é um objeto JSON com endpoint e chave")
    contato = contato if legivel else {}
    chave, endpoint = str(contato.get("chave", "")), str(contato.get("endpoint", ENDPOINT))
    if legivel and endpoint != ENDPOINT:
        prob("contato.json", 0, f"endpoint diferente de {ENDPOINT}")
    if legivel and not chave:
        if exigir_chave:
            prob("contato.json", 0, "chave vazia: os formulários do site ficariam desligados")
    elif legivel and not RE_CHAVE.match(chave):
        prob("contato.json", 0, "chave fora do formato do Web3Forms (8-4-4-4-12 caracteres hexadecimais)")
    vistos = {k: 0 for k in CAMPOS_EXIGIDOS}
    for rel, pag in paginas.items():
        for f in pag.forms:
            a = f["attrs"]
            if "web3forms" not in a.get("action", "") and "contato" not in a.get("class", "").split():
                continue
            conta["formularios"] += 1
            onde, linha = f"{rel} (formulário {a.get('id') or 'sem id'})", f["linha"]
            campos = {c.get("name"): c for c in f["campos"] if c.get("name")}
            tipo = a.get("data-acao") or "contato"
            if tipo not in CAMPOS_EXIGIDOS:
                prob(onde, linha, f"ação desconhecida: {tipo}")
                continue
            vistos[tipo] += 1
            if a.get("action") != endpoint:
                prob(onde, linha, "não envia para o endereço do serviço de contato.json")
            if a.get("method", "").upper() != "POST":
                prob(onde, linha, "precisa do method POST")
            if chave and campos.get("access_key", {}).get("value") != chave:
                prob(onde, linha, "chave de acesso ausente ou diferente da de contato.json")
            if campos.get("botcheck", {}).get("type") != "checkbox":
                prob(onde, linha, "sem a armadilha contra robôs (botcheck)")
            assunto = campos.get("subject", {}).get("value", "")
            if tipo == "contato":
                if not assunto:
                    prob(onde, linha, "sem assunto")
            else:
                if assunto != ASSUNTO_LEITORES.format(tipo):
                    prob(onde, linha, f"assunto tem de ser “{ASSUNTO_LEITORES.format(tipo)}” (é por ele que a madrugada acha o pedido)")
                if campos.get("acao", {}).get("value") != tipo:
                    prob(onde, linha, f"campo acao tem de valer {tipo}")
            for nome in CAMPOS_EXIGIDOS[tipo]:
                if nome not in campos:
                    prob(onde, linha, f"falta o campo {nome}")
            retorno = campos.get("redirect", {}).get("value", "")
            r = alvo(rel, retorno) if retorno.startswith(URL + "/") else None
            if r is None or arquivo_de(raiz, r[0]) is None:
                prob(onde, linha, f"página de retorno (redirect) ausente ou inexistente: {retorno or 'vazia'}")
            if chave and (a.get("data-ativo") != "1" or any("disabled" in b for b in f["botoes"])):
                prob(onde, linha, "formulário desligado, embora contato.json tenha chave")
    for tipo, n in vistos.items():
        if not n:
            prob("site", 0, f"falta o formulário de {'contato' if tipo == 'contato' else tipo + ' (leitores)'}")

    # 4. exposição
    for rel in arquivos:
        p = raiz / rel
        if p.stat().st_size > LIMITE_BYTES:
            prob(rel, 0, f"arquivo grande demais para o GitHub ({p.stat().st_size / 2 ** 20:.0f} MB; limite seguro 50 MB)")
        if ARQUIVO_PROIBIDO.search(rel):
            prob(rel, 0, "arquivo que não pode ir para o repositório público (lista de leitores, fonte, rascunho ou versão pessoal)")
        bruto = p.read_bytes()
        eh_pdf = rel.lower().endswith(".pdf")
        if eh_pdf:
            texto = texto_pdf(bruto)
        else:
            try:
                texto = bruto.decode("utf-8")
            except UnicodeDecodeError:
                continue  # imagem, fonte etc.

        def linha_de(pos):
            return 0 if eh_pdf else texto.count("\n", 0, pos) + 1

        texto_email = texto_pdf_exposto(bruto) if eh_pdf else texto
        for m in RE_EMAIL.finditer(texto_email):
            e = m.group(0)
            dentro_de_url = m.start() > 0 and texto_email[m.start() - 1] in "@/"  # perfil do Mastodon, /@usuario@...
            if not (EMAIL_LIVRE.search(e) or NAO_E_EMAIL.search(e) or dentro_de_url):
                prob(rel, linha_de(m.start()), f"endereço de e-mail exposto ({mascarar(e)})")
        for nome, rx in SEGREDOS:
            for m in rx.finditer(texto):
                prob(rel, linha_de(m.start()), f"parece {nome} ({m.group(0)[:6]}…): segredo não vai para o repositório")
        if eh_pdf and any(m in bruto for m in METADADOS_GERADOR):
            prob(rel, 0, "PDF com metadados do gerador: use o PDF público que o kit gera")
        elif rel.endswith(".html") and not rel.startswith("ferramentas/"):
            for marca in MARCAS_PESSOAL:
                if marca in texto:
                    prob(rel, linha_de(texto.find(marca)), f"marca da versão pessoal: {marca}")

    resumo = (f"{conta['paginas']} páginas, {conta['links']} links internos, {conta['ancoras']} âncoras, "
              f"{conta['formularios']} formulários ({', '.join(f'{k} {v}' for k, v in vistos.items())}), "
              f"{conta['dados']} arquivos de dados, {len(arquivos)} arquivos no repositório")
    return problemas, resumo


def relatar(problemas, resumo):
    if problemas:
        print(f"CONFERÊNCIA DO SITE: {len(problemas)} problema(s); nada deve ser enviado")
        for p in problemas:
            print(f"  - {p}")
    else:
        print("CONFERÊNCIA DO SITE: OK")
    print(f"  ({resumo})")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    raiz = pathlib.Path(args[0]) if args else RAIZ
    sys.path.insert(0, str(raiz / "ferramentas"))
    problemas, resumo = conferir(raiz, exigir_chave="--sem-chave" not in sys.argv)
    relatar(problemas, resumo)
    sys.exit(1 if problemas else 0)


if __name__ == "__main__":
    main()
