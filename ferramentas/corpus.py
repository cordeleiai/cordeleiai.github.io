#!/usr/bin/env python3
"""Corpus Cordel Ei-Ai: transforma um folheto APROVADO em JSONL para treino de modelos de linguagem.

A fonte é a página pública aprovada (index.html do pacote do site, o mesmo texto que vai ao ar). Cada registro
do JSONL é uma unidade de texto da redação (capa, editorial, destaque, cada nota do Radar, cada resumo de
artigo, cada verbete do ABC, mirante, sextilha, nota de transparência), com metadados da edição, referências
resolvidas e contagens. Ficam de fora figuras de terceiros, trechos repetidos de uma edição para outra
(como ler, expediente) e o miolo das referências, que entra só como metadado.

Uso, da raiz do repositório:
  python3 ferramentas/corpus.py jsonl PACOTE_OU_INDEX.html --registro registro.json -o SAIDA.jsonl
  python3 ferramentas/corpus.py catalogo --atual catalogo.json --jsonl SAIDA.jsonl --drive-id ID -o novo.json
  python3 ferramentas/corpus.py validar SAIDA.jsonl

O arquivo vai para a pasta do corpus no Google Drive (não para o site): edicoes/AAAA/MM/<nome>.jsonl,
e o catálogo (catalogo.json + catalogo.csv) é regravado na raiz da pasta.
"""
import argparse, csv, datetime as dt, hashlib, html, io, json, pathlib, re, sys, unicodedata
from html.parser import HTMLParser

CORPUS = "Corpus Cordel Ei-Ai"
VERSAO_ESQUEMA = "1.0"
LICENCA = "CC0-1.0"
LICENCA_URL = "https://creativecommons.org/publicdomain/zero/1.0/"
URL_SITE = "https://cordeleiai.github.io"
VAZIOS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
CAMPOS_CATALOGO = ["numero", "data", "tipo", "titulo", "doi", "arquivo", "caminho", "registros", "palavras", "caracteres",
                   "bytes", "sha256", "drive_id", "versao_esquema", "licenca", "gerado_em"]


# ---------------------------------------------------------------- árvore HTML mínima (só biblioteca padrão)
class No:
    def __init__(self, tag, attrs, pai=None):
        self.tag, self.attrs, self.pai, self.filhos = tag, dict(attrs), pai, []

    @property
    def classes(self):
        return set((self.attrs.get("class") or "").split())

    def todos(self, tag=None, classe=None, id=None):
        for f in self.filhos:
            if isinstance(f, No):
                if (tag is None or f.tag == tag) and (classe is None or classe in f.classes) and \
                        (id is None or f.attrs.get("id") == id):
                    yield f
                yield from f.todos(tag, classe, id)

    def um(self, tag=None, classe=None, id=None):
        return next(self.todos(tag, classe, id), None)

    def diretos(self, tag=None):
        return [f for f in self.filhos if isinstance(f, No) and (tag is None or f.tag == tag)]


class Arvore(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.raiz = No("#doc", {})
        self.atual = self.raiz

    def handle_starttag(self, tag, attrs):
        n = No(tag, attrs, self.atual)
        self.atual.filhos.append(n)
        if tag not in VAZIOS:
            self.atual = n

    def handle_startendtag(self, tag, attrs):
        self.atual.filhos.append(No(tag, attrs, self.atual))

    def handle_endtag(self, tag):
        n = self.atual
        while n is not self.raiz and n.tag != tag:
            n = n.pai
        if n is not self.raiz:
            self.atual = n.pai

    def handle_data(self, d):
        self.atual.filhos.append(d)


def arvore(h):
    p = Arvore()
    p.feed(h)
    return p.raiz


# ---------------------------------------------------------------- texto
def texto(n, cit=True, refs=None):
    """Texto corrido de um nó. cit=True mantém marcas [n]; refs coleta os números citados."""
    if n is None:
        return ""
    if isinstance(n, str):
        return n
    if n.tag in ("svg", "style", "script", "img", "figure"):
        return ""
    if n.tag == "sup" and "cite" in n.classes:
        nums = re.findall(r"\d+", texto_bruto(n))
        if refs is not None:
            refs.extend(int(x) for x in nums)
        return f" [{', '.join(nums)}]" if cit and nums else ""
    if n.tag == "br":
        return "\n"
    return "".join(texto(f, cit, refs) for f in n.filhos)


def texto_bruto(n):
    return n if isinstance(n, str) else "".join(texto_bruto(f) for f in n.filhos)


def limpa(s):
    s = unicodedata.normalize("NFC", s.replace("\u00a0", " "))
    s = re.sub(r"[ \t\r\f\v]+", " ", s)
    s = re.sub(r" *\n *", "\n", s)
    s = re.sub(r" +([,.;:!?)])", r"\1", s)
    s = re.sub(r"\[ *(\d[\d, ]*) *\]", lambda m: "[" + ", ".join(re.findall(r"\d+", m.group(1))) + "]", s)
    return s.strip()


class Bloco:
    """Acumula parágrafos de uma unidade em duas versões: limpa (sem [n]) e com marcas de citação."""

    def __init__(self):
        self.limpo, self.marcado, self.refs = [], [], []

    def add(self, no_ou_texto, prefixo=""):
        if no_ou_texto is None:
            return
        if isinstance(no_ou_texto, str):
            a = b = no_ou_texto
        else:
            a = texto(no_ou_texto, cit=False)
            b = texto(no_ou_texto, cit=True, refs=self.refs)
        a, b = limpa(prefixo + a), limpa(prefixo + b)
        if a:
            self.limpo.append(a)
            self.marcado.append(b)

    def vazio(self):
        return not self.limpo


# ---------------------------------------------------------------- extração por seção
def edicao_de(raiz, reg):
    linha = [limpa(texto_bruto(s)) for s in (raiz.um(classe="capa-linha") or No("x", {})).diretos("span")]
    rodape = limpa(texto_bruto(raiz.um(classe="capa-rodape") or No("x", {})))
    janela = re.search(r"Janela:\s*(.+)$", rodape)
    d = dt.date.fromisoformat(reg["data"])
    return {
        "numero": int(reg["numero"]), "data": reg["data"], "tipo": reg.get("tipo") or (linha[2] if len(linha) > 2 else ""),
        "rotulo_tipo": linha[2] if len(linha) > 2 else "", "dia_da_semana": linha[1].split(",")[0] if len(linha) > 1 else "",
        "janela": janela.group(1).strip() if janela else "", "cor": reg.get("cor", ""),
        "titulo": reg.get("titulo", ""), "url": f"{URL_SITE}/edicoes/{d.isoformat()}/",
        **({"doi": doi_de(reg["data"])} if doi_de(reg["data"]) else {}),
    }


def unidades(raiz):
    """Gera (secao, ancora, rotulo, titulo, subtitulo, Bloco, extra) na ordem de leitura."""
    capa = raiz.um("section", "capa")
    if capa:
        b = Bloco()
        b.add(capa.um(classe="capa-chamada"), "Chamada: ")
        b.add(capa.um(classe="capa-titulo"))
        b.add(capa.um(classe="capa-fina"))
        sumario = capa.um(classe="capa-sumario")
        for li in (sumario.diretos("li") if sumario else []):
            b.add(limpa(re.sub(r"^\s*\d+", "", texto(li, cit=False))), "• ")
        yield ("capa", "", "Capa", limpa(texto(capa.um(classe="capa-titulo"), False)),
               limpa(texto(capa.um(classe="capa-chamada"), False)), b, {})

    ab = raiz.um("section", id="abre-alas")
    if ab:
        ed = ab.um(classe="editorial")
        if ed:
            b = Bloco()
            for p in ed.diretos("p"):
                b.add(p)
            yield ("editorial", "abre-alas", "Editorial", limpa(texto(ed.um("h2"), False)), "", b, {})
        nums = ab.um(classe="numeros")
        if nums:
            b = Bloco()
            for n in nums.todos(classe="numero"):
                v, r = n.um(classe="valor"), n.um(classe="rotulo")
                b.marcado.append(limpa(f"{texto(v, False)}: {texto(r, True, b.refs)}"))
                b.limpo.append(limpa(f"{texto(v, False)}: {texto(r, False)}"))
            yield ("numeros", "abre-alas", "O dia em números", "O dia em números", "", b, {})

    de = raiz.um("section", id="destaque")
    if de:
        b = Bloco()
        b.add(de.um(classe="materia-fina"))
        corpo = de.um(classe="materia-corpo")
        for n in (corpo.diretos() if corpo else []):
            if n.tag == "p":
                b.add(n)
            elif n.tag == "h3":
                b.add(n, "## ")
            elif n.tag == "aside":
                h4 = n.um("h4")
                if h4:
                    b.add(h4, "### ")
                for p in n.diretos("p"):
                    b.add(p)
            # div.olho repete uma frase do texto (olho gráfico): fica de fora para não duplicar
        for lim in de.todos("aside", "limites"):
            if lim.um("h4"):
                b.add(lim.um("h4"), "## ")
            for p in lim.diretos("p"):
                b.add(p)
        for leg in de.todos(classe="legenda"):
            b.add(limpa(re.sub(r"^\s*Fig\.\s*", "", texto(leg, False))), "Legenda: ")
        yield ("destaque", "destaque", "Destaque", limpa(texto(de.um(classe="materia-titulo"), False)),
               limpa(texto(de.um(classe="sec-sub"), False)), b, {})

    ra = raiz.um("section", id="radar")
    for i, art in enumerate(ra.todos("article", "item") if ra else [], 1):
        b = Bloco()
        corpo = art.um(classe="item-texto")
        for p in (corpo.diretos("p") if corpo else []):
            if "porque" in p.classes:
                b.add(re.sub(r"^\s*Por que importa[.:]?\s*", "", texto(p, False)), "Por que importa: ")
                b.marcado[-1] = limpa("Por que importa: " + re.sub(r"^\s*Por que importa[.:]?\s*", "",
                                                                      texto(p, True, b.refs)))
            else:
                b.add(p)
        for leg in art.todos(classe="legenda"):
            b.add(limpa(re.sub(r"^\s*Fig\.\s*", "", texto(leg, False))), "Legenda: ")
        for gt in art.todos(classe="grafico-titulo"):
            b.add(gt, "Gráfico: ")
        yield ("radar", art.attrs.get("id", f"radar-{i}"), f"Radar {i:02d}",
               limpa(texto(art.um(classe="item-titulo"), False)), limpa(texto(art.um(classe="cartola"), False)), b,
               {"item": i})

    pa = raiz.um("section", id="papers")
    for i, art in enumerate(pa.todos("article", "paper") if pa else [], 1):
        b = Bloco()
        for p in art.diretos("p"):
            if not ({"quem", "link"} & p.classes):
                b.add(p)
        aid = art.um(classe="aid")
        spans = [limpa(texto_bruto(s)) for s in (aid.diretos("span") if aid else [])]
        link = art.um(classe="link")
        extra = {"item": i, "artigo": {
            "titulo_original": limpa(texto(art.um("h4"), False)),
            "autores": limpa(texto(art.um(classe="quem"), False)),
            "identificador": spans[0] if spans else "", "licenca_do_artigo": spans[1] if len(spans) > 1 else "",
            "url": limpa(texto_bruto(link)) if link else ""}}
        yield ("papers", "papers", f"Para ler na rede {i:02d}", extra["artigo"]["titulo_original"], "", b, extra)

    mi = raiz.um("section", id="mirante")
    if mi:
        for i, t in enumerate(mi.todos(classe="termo"), 1):
            b = Bloco()
            for p in t.diretos("p"):
                b.add(p)
            h4 = t.um("h4")
            termo = limpa("".join(texto(f, False) for f in (h4.filhos if h4 else [])
                                  if not (isinstance(f, No) and "letra" in f.classes)))
            yield ("abc", "mirante", f"ABC do dia {i:02d}", termo, "", b, {"item": i})
        mt = mi.um(classe="mirante-texto")
        if mt:
            b = Bloco()
            for p in mt.diretos("p"):
                b.add(p)
            yield ("mirante", "mirante", "Mirante", limpa(texto(mt.um("h3"), False)), "", b, {})
        mote = mi.um(classe="mote")
        if mote:
            b = Bloco()
            versos = [limpa(texto_bruto(s)) for s in (mote.um(classe="versos") or No("x", {})).diretos("span")]
            b.limpo.append("\n".join(versos))
            b.marcado.append("\n".join(versos))
            yield ("sextilha", "mirante", "Mote do folheto", "Mote do folheto", "", b,
                   {"forma": "sextilha em redondilha maior", "versos": len(versos)})

    tr = raiz.um(classe="transp")
    if tr:
        b = Bloco()
        for p in tr.diretos("p"):
            b.add(p)
        if b.vazio():
            b.add(tr)
        yield ("transparencia", "referencias", "Nota de transparência", "Nota de transparência", "", b, {})


def referencias(raiz):
    out = {}
    for li in raiz.todos("li"):
        m = re.fullmatch(r"ref-(\d+)", li.attrs.get("id", ""))
        if not m:
            continue
        corpo = next((s for s in li.diretos("span") if "n" not in s.classes), None)
        if corpo is None:
            continue
        u = corpo.um("a", "u")
        t = corpo.um("span", "t")
        url = limpa(texto_bruto(u)) if u else ""
        abnt = limpa("".join(texto_bruto(f) for f in corpo.filhos if f is not u))
        autoria = limpa(texto_bruto(corpo.filhos[0])) if corpo.filhos and isinstance(corpo.filhos[0], str) else ""
        out[int(m.group(1))] = {"n": int(m.group(1)), "autoria": autoria.rstrip(),
                                "titulo": limpa(texto_bruto(t)) if t else "",
                                "referencia_abnt": (abnt + (f" Disponível em: {url}." if url else "")).strip(),
                                "url": url}
    return out


def doi_de(data):
    """DOI do folheto (Zenodo), registrado no site em edicoes/dois.json."""
    p = pathlib.Path(__file__).resolve().parent.parent / "edicoes" / "dois.json"
    return (json.loads(p.read_text()) if p.exists() else {}).get(data, "")


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


def palavras(s):
    return len(re.findall(r"\w+(?:[-'’]\w+)*", s))


def registros(h, reg):
    raiz = arvore(h)
    ed = edicao_de(raiz, reg)
    refs = referencias(raiz)
    base = f"cordel-ei-ai/n{ed['numero']:03d}"
    vistos, out = set(), []
    for ordem, (secao, ancora, rotulo, titulo, sub, b, extra) in enumerate(unidades(raiz), 1):
        if b.vazio():
            continue
        corpo = "\n\n".join(b.limpo)
        txt = (f"{titulo}\n\n{corpo}" if titulo and secao not in ("capa", "numeros", "sextilha", "transparencia")
               else corpo)
        txt_cit = (f"{titulo}\n\n" if titulo and secao not in ("capa", "numeros", "sextilha", "transparencia")
                   else "") + "\n\n".join(b.marcado)
        h_txt = sha(txt)
        if h_txt in vistos:
            continue
        vistos.add(h_txt)
        sufixo = {"radar": f"radar-{extra.get('item', 0):02d}", "papers": f"artigo-{extra.get('item', 0):02d}",
                  "abc": f"abc-{extra.get('item', 0):02d}"}.get(secao, secao)
        citadas = sorted(set(b.refs))
        r = {
            "id": f"{base}/{sufixo}", "versao_esquema": VERSAO_ESQUEMA, "corpus": CORPUS, "idioma": "pt-BR",
            "edicao": ed, "secao": secao, "rotulo": rotulo, "ordem": ordem, "titulo": titulo, "subtitulo": sub,
            "texto": txt, "texto_com_citacoes": txt_cit,
            "referencias": [refs[n] for n in citadas if n in refs],
            "url": ed["url"] + (f"#{ancora}" if ancora else ""),
            "licenca": LICENCA, "licenca_url": LICENCA_URL,
            "estatisticas": {"caracteres": len(txt), "palavras": palavras(txt), "paragrafos": txt.count("\n\n") + 1},
            "sha256_texto": h_txt,
        }
        r.update({k: v for k, v in extra.items() if k != "item"})
        out.append(r)
    if not out:
        sys.exit("ERRO: nenhum texto extraído; a página não parece uma edição da Cordel Ei-Ai")
    return out


def nome_arquivo(reg):
    return f"cordel-ei-ai-n{int(reg['numero']):03d}-{reg['data']}.jsonl"


# ---------------------------------------------------------------- validação e catálogo
OBRIGATORIOS = {"id": str, "versao_esquema": str, "corpus": str, "idioma": str, "edicao": dict, "secao": str,
                "rotulo": str, "ordem": int, "titulo": str, "texto": str, "texto_com_citacoes": str,
                "referencias": list, "url": str, "licenca": str, "estatisticas": dict, "sha256_texto": str}
SECOES = {"capa", "editorial", "numeros", "destaque", "radar", "papers", "abc", "mirante", "sextilha", "transparencia"}
PROIBIDO = ("base64,", "<b>Leitor</b>", "gerada por código", "revisão de conformidade automatizada")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def validar(caminho):
    erros, ids, n = [], set(), 0
    try:
        import jsonschema
        esquema = json.loads((pathlib.Path(__file__).with_name("corpus-esquema.json")).read_text())
    except Exception:
        jsonschema = esquema = None
    for i, linha in enumerate(pathlib.Path(caminho).read_text(encoding="utf-8").splitlines(), 1):
        n += 1
        try:
            r = json.loads(linha)
        except Exception as e:
            erros.append(f"linha {i}: JSON inválido ({e})")
            continue
        if esquema:
            try:
                jsonschema.validate(r, esquema)
            except jsonschema.ValidationError as e:
                erros.append(f"linha {i}: fora do esquema ({e.message[:120]})")
        for k, t in OBRIGATORIOS.items():
            if not isinstance(r.get(k), t):
                erros.append(f"linha {i}: campo {k} ausente ou do tipo errado")
        if r.get("secao") not in SECOES:
            erros.append(f"linha {i}: seção desconhecida {r.get('secao')}")
        if r.get("id") in ids:
            erros.append(f"linha {i}: id repetido {r.get('id')}")
        ids.add(r.get("id"))
        if r.get("sha256_texto") != sha(r.get("texto", "")):
            erros.append(f"linha {i}: sha256_texto não confere")
        if "<" in r.get("texto", "") and re.search(r"</?[a-z]+[ >]", r["texto"]):
            erros.append(f"linha {i}: sobrou marcação HTML no texto")
        if EMAIL.search(r.get("texto", "") + r.get("texto_com_citacoes", "")):
            erros.append(f"linha {i}: o texto contém um endereço de e-mail")
        for p in PROIBIDO:
            if p in linha:
                erros.append(f"linha {i}: contém trecho proibido ({p})")
    if n == 0:
        erros.append("arquivo vazio")
    return erros, n


def resumo_arquivo(caminho, drive_id=""):
    dados = pathlib.Path(caminho).read_bytes()
    regs = [json.loads(l) for l in dados.decode("utf-8").splitlines()]
    ed = regs[0]["edicao"]
    d = dt.date.fromisoformat(ed["data"])
    return {"numero": ed["numero"], "data": ed["data"], "tipo": ed["tipo"], "titulo": ed["titulo"],
            "doi": ed.get("doi") or doi_de(ed["data"]),
            "arquivo": pathlib.Path(caminho).name, "caminho": f"edicoes/{d:%Y}/{d:%m}/{pathlib.Path(caminho).name}",
            "registros": len(regs), "palavras": sum(r["estatisticas"]["palavras"] for r in regs),
            "caracteres": sum(r["estatisticas"]["caracteres"] for r in regs), "bytes": len(dados),
            "sha256": sha(dados), "drive_id": drive_id, "versao_esquema": regs[0]["versao_esquema"],
            "licenca": LICENCA, "gerado_em": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}


def catalogo(atual, novo):
    cat = json.loads(pathlib.Path(atual).read_text()) if atual and pathlib.Path(atual).exists() else {}
    eds = [e for e in cat.get("edicoes", []) if e["data"] != novo["data"]] + [novo]
    for e in eds:  # DOIs registrados depois que a edição entrou no corpus
        e["doi"] = e.get("doi") or doi_de(e["data"])
    eds.sort(key=lambda e: e["data"])
    return {
        "corpus": CORPUS, "descricao": "Textos da revista Cordel Ei-Ai, um registro JSON por unidade de texto, "
                                       "em português do Brasil, a partir das edições públicas aprovadas.",
        "idioma": "pt-BR", "licenca": LICENCA, "licenca_url": LICENCA_URL, "versao_esquema": VERSAO_ESQUEMA,
        "formato": "JSON Lines (UTF-8, um objeto por linha, LF)", "esquema": "esquema.json",
        "atualizado_em": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "totais": {"edicoes": len(eds), "registros": sum(e["registros"] for e in eds),
                   "palavras": sum(e["palavras"] for e in eds), "caracteres": sum(e["caracteres"] for e in eds),
                   "bytes": sum(e["bytes"] for e in eds)},
        "edicoes": eds,
    }


def catalogo_csv(cat):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CAMPOS_CATALOGO, lineterminator="\n")
    w.writeheader()
    for e in cat["edicoes"]:
        w.writerow({k: e.get(k, "") for k in CAMPOS_CATALOGO})
    return buf.getvalue()


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    j = sub.add_parser("jsonl")
    j.add_argument("fonte", help="pasta do pacote do site ou o index.html da edição pública")
    j.add_argument("--registro", help="registro.json (padrão: o do pacote)")
    j.add_argument("-o", "--saida", help="arquivo .jsonl (padrão: nome canônico na pasta atual)")
    c = sub.add_parser("catalogo")
    c.add_argument("--atual", help="catalogo.json baixado do Drive (pode não existir)")
    c.add_argument("--jsonl", required=True)
    c.add_argument("--drive-id", default="")
    c.add_argument("-o", "--saida", required=True, help="novo catalogo.json (o .csv sai ao lado)")
    v = sub.add_parser("validar")
    v.add_argument("arquivo")
    a = ap.parse_args()

    if a.cmd == "jsonl":
        f = pathlib.Path(a.fonte)
        idx = f / "index.html" if f.is_dir() else f
        reg_p = pathlib.Path(a.registro) if a.registro else idx.parent / "registro.json"
        reg = json.loads(reg_p.read_text())
        regs = registros(idx.read_text(encoding="utf-8"), reg)
        saida = pathlib.Path(a.saida or nome_arquivo(reg))
        saida.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=False) + "\n" for r in regs),
                         encoding="utf-8")
        erros, n = validar(saida)
        if erros:
            sys.exit("ERRO na validação:\n" + "\n".join(erros))
        r = resumo_arquivo(saida)
        print(f"{saida} · {n} registros · {r['palavras']} palavras · {r['bytes']} bytes · sha256 {r['sha256'][:12]}…")
    elif a.cmd == "catalogo":
        erros, _ = validar(a.jsonl)
        if erros:
            sys.exit("ERRO: o JSONL não passa na validação:\n" + "\n".join(erros))
        cat = catalogo(a.atual, resumo_arquivo(a.jsonl, a.drive_id))
        s = pathlib.Path(a.saida)
        s.parent.mkdir(parents=True, exist_ok=True)
        s.write_text(json.dumps(cat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        s.with_suffix(".csv").write_text(catalogo_csv(cat), encoding="utf-8")
        print(f"catálogo: {cat['totais']['edicoes']} edições, {cat['totais']['registros']} registros → {s}")
    else:
        erros, n = validar(a.arquivo)
        print("\n".join(erros) if erros else f"ok: {n} registros")
        sys.exit(1 if erros else 0)


if __name__ == "__main__":
    main()
