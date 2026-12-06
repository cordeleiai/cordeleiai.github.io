#!/usr/bin/env python3
"""Prepara o PACOTE DO SITE de um folheto, a partir da versão pública gerada pelo kit da revista.

Roda na produção do dia, depois da revisão jurídica aprovada e do rascunho público criado no Gmail. O pacote
fica guardado (num artefato privado) até o editor aprovar a versão pública enviando o rascunho; só então
publicar_edicao.py o põe no site.

Uso, da raiz do repositório:
  python3 ferramentas/preparar_pacote.py /caminho/cordel/AAAA-MM-DD

Gera /caminho/cordel/AAAA-MM-DD/pacote-site/ com:
  index.html      a página pública, com figuras em figs/ e as fontes do site (/fonts/), sem nada embutido
  figs/           figuras da edição
  capa.png        capa (a mesma do e-mail público)
  registro.json   metadados para a página inicial + sha256 do PDF público que foi para o rascunho
  email/          e-mail dos leitores inscritos (leitores.html, leitores.txt, assunto.txt): o e-mail público
                  aprovado, sem o PDF anexado e com o link para sair da lista; não vai para a página do site
  manifesto.json  sha256 -> caminho de cada arquivo, para restaurar o pacote depois de baixado
O PDF não entra no pacote: na publicação ele vem do próprio e-mail que o editor enviou, e o sha256 confere.
"""
import base64, datetime as dt, hashlib, json, mimetypes, pathlib, re, shutil, sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "ferramentas"))
import cordel_site as S  # noqa: E402
import leitores as LT  # noqa: E402

VEREDITOS_OK = ("aprovada", "aprovada com ajustes")
MARCAS_PESSOAL = ("<b>Leitor</b>", "<b>Produção</b> pesquisada", "gerada por código", "PDF completo no seu e-mail",
                  "revisão de conformidade automatizada")
EXT = {"image/png": ".png", "image/jpeg": ".jpg", "image/svg+xml": ".svg", "image/webp": ".webp", "image/gif": ".gif"}


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def limpo(s):
    s = re.sub(r"\s*\[\d+(?:\s*,\s*\d+)*\]", "", s or "")
    s = re.sub(r"\*\*(.+?)\*\*|\*(.+?)\*|`(.+?)`", lambda m: next(g for g in m.groups() if g), s)
    return s.strip()


def falha(msg):
    sys.exit(f"ERRO: {msg}")


def desembutir(h, destino):
    """Troca fontes embutidas pelas do site (/fonts/) e figuras embutidas por arquivos em figs/."""
    fontes_site = {sha(p): p.name for p in (RAIZ / "fonts").glob("*.woff2")}
    (destino / "figs").mkdir(parents=True, exist_ok=True)
    vistos = {}

    def fonte(m):
        dados = base64.b64decode(m.group(1))
        h_ = hashlib.sha256(dados).hexdigest()
        if h_ in fontes_site:
            return f'url("/fonts/{fontes_site[h_]}")'
        nome = f"fonte-{h_[:10]}.woff2"
        (destino / "figs" / nome).write_bytes(dados)
        return f'url("figs/{nome}")'

    def figura(m):
        mime, dados = m.group(1), base64.b64decode(m.group(2))
        h_ = hashlib.sha256(dados).hexdigest()
        if h_ not in vistos:
            vistos[h_] = f"fig-{len(vistos) + 1:02d}{EXT.get(mime, mimetypes.guess_extension(mime) or '.bin')}"
            (destino / "figs" / vistos[h_]).write_bytes(dados)
        return f'src="figs/{vistos[h_]}"'

    h = re.sub(r'url\("data:font/woff2;base64,([A-Za-z0-9+/=]+)"\)', fonte, h)
    h = re.sub(r'src="data:([\w/+.-]+);base64,([A-Za-z0-9+/=]+)"', figura, h)
    h = re.sub(r'url\("fonts/([^"]+\.woff2)"\)', r'url("/fonts/\1")', h)  # caso venha da pasta web, não embutida
    if "base64," in h:
        falha("sobrou conteúdo embutido (base64) no HTML; confira o arquivo da versão pública")
    return h


def registro_de(c, pdf):
    e = c["edicao"]
    d = dt.date.fromisoformat(e["data"])
    num = e.get("numero") or (d - S.DATA_ZERO).days + 1
    capa = c.get("capa", {})
    return {
        "numero": num, "data": d.isoformat(), "tipo": e.get("tipo", "diária"),
        "cor": e.get("cor") or S.COR_DO_DIA[d.weekday()],
        "chamada": limpo(capa.get("chamada")), "titulo": limpo(capa.get("titulo")),
        "linha_fina": limpo(capa.get("linha_fina")),
        "chamadas": [limpo(x.get("texto")) for x in capa.get("chamadas", [])],
        "destaque": limpo(c.get("destaque", {}).get("titulo")),
        "pdf": pdf.name, "pdf_sha256": sha(pdf),
        "assunto_aprovacao": f"Cordel Ei-Ai · Folheto nº {num}:",
    }


def escrever_manifesto(pacote):
    m = {sha(p): str(p.relative_to(pacote)) for p in sorted(pacote.rglob("*")) if p.is_file() and p.name != "manifesto.json"}
    (pacote / "manifesto.json").write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n")
    return m


def main():
    if len(sys.argv) != 2:
        falha("uso: preparar_pacote.py /caminho/cordel/AAAA-MM-DD")
    pasta = pathlib.Path(sys.argv[1]).resolve()
    c = json.loads((pasta / "conteudo.json").read_text())
    if c.get("revisao_juridica", {}).get("veredito") not in VEREDITOS_OK:
        falha("revisão jurídica não aprovada; não há versão pública para guardar")
    e = c["edicao"]
    d = dt.date.fromisoformat(e["data"])
    num = e.get("numero") or (d - S.DATA_ZERO).days + 1
    base = f"Cordel-Ei-Ai-n{num:03d}-{d.isoformat()}"
    pub = pasta / "saida" / "publica"
    html_pub, pdf_pub, capa = pub / f"{base}.html", pub / f"{base}.pdf", pub / "capa.png"
    for f in (html_pub, pdf_pub, capa):
        if not f.exists():
            falha(f"falta {f}; o site só recebe a versão pública gerada pelo kit")
    h = html_pub.read_text()
    achadas = [m for m in MARCAS_PESSOAL if m in h]
    if achadas:
        falha(f"o HTML tem marcas da versão pessoal ({', '.join(achadas)})")

    pacote = pasta / "pacote-site"
    if pacote.exists():
        shutil.rmtree(pacote)
    pacote.mkdir()
    (pacote / "index.html").write_text(desembutir(h, pacote))
    shutil.copy(capa, pacote / "capa.png")
    reg = registro_de(c, pdf_pub)
    (pacote / "registro.json").write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n")
    saida = pasta / "saida"
    hp, tp, ap = saida / "email-publica.html", saida / "email-publica.txt", saida / "assunto-publica.txt"
    if hp.exists() and tp.exists() and ap.exists():
        try:
            assunto, t_l, h_l = LT.email_leitores(hp.read_text(), tp.read_text(), ap.read_text(), d.isoformat())
            (pacote / "email").mkdir()
            (pacote / "email" / "leitores.html").write_text(h_l)
            (pacote / "email" / "leitores.txt").write_text(t_l)
            (pacote / "email" / "assunto.txt").write_text(assunto + "\n")
        except SystemExit as e:
            print(f"AVISO: e-mail dos leitores não gerado ({e}); o folheto vai ao site, mas não à lista de leitores")
    else:
        print("AVISO: faltam os textos do e-mail público em saida/; o folheto não irá à lista de leitores")
    m = escrever_manifesto(pacote)
    tam = sum(p.stat().st_size for p in pacote.rglob("*") if p.is_file())
    print(f"pacote do site pronto: {pacote} ({len(m)} arquivos, {tam/1e6:.1f} MB)")
    print(f"folheto nº {num} · aprovação esperada: e-mail enviado com assunto \"{reg['assunto_aprovacao']} ...\" "
          f"e anexo {reg['pdf']} (sha256 {reg['pdf_sha256'][:12]}...)")


if __name__ == "__main__":
    main()
