#!/usr/bin/env python3
"""Publica no site um folheto APROVADO da Cordel Ei-Ai.

A aprovação é do editor: ele lê o PDF e envia o rascunho da versão pública que a produção deixou no Gmail.
Este script só publica quando recebe o pacote do site (feito por preparar_pacote.py) e o PDF baixado
desse e-mail enviado, e o PDF tem de ser idêntico (sha256) ao que foi para o rascunho.

Uso, da raiz do repositório:
  python3 ferramentas/publicar_edicao.py PACOTE --pdf PDF_DO_EMAIL_ENVIADO [--enviar]
  python3 ferramentas/publicar_edicao.py PACOTE --restaurar-de DIR --pdf PDF [--enviar]

  --restaurar-de DIR  monta PACOTE a partir de arquivos baixados do artefato (procura em DIR, recursivamente,
                      cada arquivo do manifesto.json pelo sha256)
  --enviar            confere o site (conferir_site.py) e, se estiver tudo certo, faz o commit como Bruno
                      Menezes, com o endereço noreply do GitHub, e o push na main
"""
import argparse, hashlib, json, os, pathlib, re, shutil, subprocess, sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "ferramentas"))
import cordel_site as S  # noqa: E402

AUTOR_NOME = "Bruno Menezes"
# endereço noreply que o GitHub dá à conta brunoleomenezes: liga o commit ao perfil sem expor e-mail pessoal
AUTOR_EMAIL = os.environ.get("CORDEL_AUTOR_EMAIL", "").strip() or "85026283+brunoleomenezes@users.noreply.github.com"
MARCAS_PESSOAL = ("<b>Leitor</b>", "<b>Produção</b> pesquisada", "gerada por código", "PDF completo no seu e-mail",
                  "revisão de conformidade automatizada")


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def falha(msg):
    sys.exit(f"ERRO: {msg}")


def enviar_main(mensagem, caminhos=("-A",)):
    """Confere o site e, só se estiver tudo certo, faz o commit como Bruno Menezes e o push na main."""
    if not AUTOR_EMAIL.endswith("@users.noreply.github.com"):
        falha("o e-mail dos commits tem de ser o endereço noreply do GitHub (...@users.noreply.github.com), nunca "
              "um e-mail pessoal: o repositório é público e o e-mail de cada commit fica visível")
    import conferir_site
    problemas, resumo = conferir_site.conferir(RAIZ)
    conferir_site.relatar(problemas, resumo)
    if problemas:
        falha("a conferência do site achou problemas: nada foi enviado para a main")
    git = ["git", "-C", str(RAIZ), "-c", f"user.name={AUTOR_NOME}", "-c", f"user.email={AUTOR_EMAIL}"]
    subprocess.run(git + ["add", *caminhos], check=True)
    if subprocess.run(git + ["diff", "--cached", "--quiet"]).returncode == 0:
        print("nada mudou; sem commit")
        return False
    subprocess.run(git + ["commit", "-m", mensagem], check=True)
    for t in range(4):
        if subprocess.run(git + ["push", "origin", "HEAD:main"]).returncode == 0:
            print("enviado para a main")
            return True
        subprocess.run(git + ["pull", "--rebase", "origin", "main"])
        subprocess.run(["sleep", str(2 ** (t + 1))])
    falha("push para a main falhou depois de 4 tentativas")


def restaurar(pacote, origem):
    """Remonta o pacote a partir de arquivos baixados (nomes podem ter mudado): casa cada um pelo sha256."""
    candidatos = [p for p in pathlib.Path(origem).rglob("*") if p.is_file() and p.stat().st_size < 20_000_000]
    man = next((p for p in candidatos if p.name == "manifesto.json"), None)
    if not man:
        for p in candidatos:
            try:
                j = json.loads(p.read_text())
                if isinstance(j, dict) and any(str(v) == "registro.json" for v in j.values()):
                    man = p
                    break
            except Exception:
                continue
    if not man:
        falha(f"manifesto.json não encontrado em {origem}")
    quer = json.loads(man.read_text())
    por_hash = {}
    for p in candidatos:
        h = sha(p)
        if h in quer:
            por_hash[h] = p
    faltam = [c for h, c in quer.items() if h not in por_hash]
    if faltam:
        falha(f"pacote incompleto; faltam: {faltam}")
    if pacote.exists():
        shutil.rmtree(pacote)
    for h, c in quer.items():
        alvo = pacote / c
        alvo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(por_hash[h], alvo)
    shutil.copy(man, pacote / "manifesto.json")
    print(f"pacote restaurado: {len(quer)} arquivos")


def acabamento(h, reg):
    """Moldura do site na página do folheto, sem mexer no projeto gráfico da revista."""
    icones = ('<link rel="icon" href="/marca/favicon.svg" type="image/svg+xml">'
              '<link rel="icon" href="/marca/favicon-32.png" sizes="32x32" type="image/png">'
              '<link rel="apple-touch-icon" href="/marca/apple-touch-icon.png">'
              f'<meta property="og:title" content="Cordel Ei-Ai · Folheto nº {reg["numero"]}: {S.E(reg["titulo"])}">'
              f'<meta property="og:description" content="{S.E(reg.get("linha_fina", ""))}">'
              f'<meta property="og:image" content="{S.URL}/edicoes/{reg["data"]}/capa.png">'
              f'<meta property="og:url" content="{S.URL}/edicoes/{reg["data"]}/">'
              '<meta name="twitter:card" content="summary_large_image">')
    if "/marca/favicon.svg" not in h:
        h = h.replace("</head>", icones + "\n</head>", 1)
    h = re.sub(r'(<div class="barra-web so-web"><span>)Cordel Ei-Ai',
               r'\1<a href="/" title="Todos os folhetos da Cordel Ei-Ai" style="background:none;color:inherit;padding:0">Cordel Ei-Ai</a>',
               h, count=1)
    h = moldura_desig(h, reg)
    antes = f"<b>Produção e revisão</b> {S.EDITOR}"
    depois = (f'<b>Produção e revisão</b> <a href="{S.EDITOR_URL}" target="_blank" rel="noopener noreferrer" '
              f'title="Conheça {S.EDITOR} (abre em outra aba)" style="text-decoration:underline;text-underline-offset:3px">'
              f'{S.EDITOR}</a>')
    return moldura_doi(h.replace(antes, depois), reg)


def moldura_capa(h, reg, desig):
    """Faixa da capa da página do folheto: Folheto nº N, a designação numérica, a data e o tipo do número. Usa o
    termo número no lugar de edição, que o Centro Brasileiro do ISSN não aceita em recurso contínuo. Idempotente:
    reescreve a faixa que já estiver na página, venha ela do kit antigo (três campos) ou do novo (quatro)."""
    tipo = "Número de fim de semana" if "semana" in reg.get("tipo", "") else "Número diário"

    def refaz(m):
        campos = re.findall(r"<span>(.*?)</span>", m.group(1), flags=re.S)
        data = next((c for c in campos if re.search(r"\d{1,2} de [a-zç]+ de \d{4}", c)), "")
        partes = [f'Folheto nº {reg["numero"]}', desig] + ([data] if data else []) + [tipo]
        return '<div class="capa-linha">' + "".join(f"<span>{p}</span>" for p in partes) + "</div>"

    return re.sub(r'<div class="capa-linha">(.*?)</div>', refaz, h, count=1, flags=re.S)


def moldura_desig(h, reg):
    """Designação numérica e cronológica (Vol., No. e data), mais o ISSN quando houver, na barra do topo e nos
    créditos da página do folheto, como pede o Centro Brasileiro do ISSN. Idempotente: reescreve a designação que
    já estiver na página, para corrigir o padrão ou acrescentar o ISSN depois da publicação."""
    desig = S.designacao(reg["data"], reg["numero"])
    issn = S.expediente_cfg().get("issn", "")
    n = reg["numero"]
    h = re.sub(rf'(<div class="barra-web so-web"><span>(?:(?!</span>).)*?Folheto nº {n}) · [^<]*',
               lambda m: f'{m.group(1)} · {desig}' + (f' · ISSN {issn}' if issn else ''), h, count=1, flags=re.S)
    creditos = (f'<span class="cordel-desig">{desig}. Folheto nº {n}'
                + (f", ISSN {issn} (online)" if issn else "") + '. </span>')
    def troca(padrao):
        return re.subn(padrao, creditos.replace("\\", "\\\\"), h, count=1, flags=re.S)
    for padrao in (r'<span class="cordel-desig">.*?</span>',                       # designação já marcada
                   rf'(?<=artificial\. )[^<]{{0,160}}?\(Folheto nº {n}\)(?:, ISSN [^<.]*)?\. ',  # padrão antigo
                   rf'Folheto nº {n}, '):                                          # página recém-saída do build
        h, trocas = troca(padrao)
        if trocas:
            break
    return moldura_capa(h, reg, desig)


def moldura_doi(h, reg):
    """DOI e metadados de citação (Google Acadêmico/Zotero) na página do folheto. Idempotente: refaz o bloco
    entre os marcadores sempre que chamado, para acrescentar um DOI ou o ISSN depois da publicação."""
    doi = S.dois().get(reg["data"], "")
    issn = S.expediente_cfg().get("issn", "")
    d = S.dt.date.fromisoformat(reg["data"])
    url = f"{S.URL}/edicoes/{reg['data']}/"
    nv = S.numero_volume(d, reg["numero"])
    metas = [("citation_title", f"Cordel Ei-Ai, Vol. {S.volume(d)}, No. {nv}: {reg['titulo']}"),
             ("citation_author", "Menezes, Bruno"), ("citation_publication_date", d.strftime("%Y/%m/%d")),
             ("citation_journal_title", "Cordel Ei-Ai"), ("citation_volume", str(S.volume(d))),
             ("citation_issue", str(nv)), ("citation_language", "pt"),
             ("citation_pdf_url", url + reg["pdf"]), ("citation_abstract_html_url", url),
             ("dc.rights", "https://creativecommons.org/licenses/by/4.0/")]
    if doi:
        metas += [("citation_doi", doi), ("dc.identifier", f"doi:{doi}")]
    if issn:
        metas.append(("citation_issn", issn))
    bloco = ("<!--cordel-citacao-->" + "".join(f'<meta name="{k}" content="{S.E(v)}">' for k, v in metas)
             + (f'<link rel="cite-as" href="https://doi.org/{doi}">' if doi else "") + "<!--/cordel-citacao-->")
    h = re.sub(r"<!--cordel-citacao-->.*?<!--/cordel-citacao-->\n?", "", h, flags=re.S)
    h = h.replace("</head>", bloco + "\n</head>", 1)
    h = re.sub(r'<span class="cordel-doi">.*?</span>', "", h, flags=re.S)
    if doi:
        selo = (f'<span class="cordel-doi"> · DOI <a href="https://doi.org/{doi}" style="background:none;color:inherit;'
                f'padding:0;text-decoration:underline">{doi}</a></span>')
        h = re.sub(r'(<div class="barra-web so-web"><span>(?:(?!</span>).)*?)(</span>)', lambda m: m.group(1) + selo + m.group(2),
                   h, count=1, flags=re.S)
    return h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pacote")
    ap.add_argument("--pdf", required=True, help="PDF anexado ao e-mail que o editor ENVIOU (a aprovação)")
    ap.add_argument("--restaurar-de")
    ap.add_argument("--enviar", action="store_true")
    a = ap.parse_args()

    pacote = pathlib.Path(a.pacote).resolve()
    if a.restaurar_de:
        restaurar(pacote, a.restaurar_de)
    reg = json.loads((pacote / "registro.json").read_text())
    pdf = pathlib.Path(a.pdf)
    # pdf_sha256_aceitos: PDFs aprovados do mesmo número (por exemplo, uma correção do expediente reenviada pelo editor)
    if sha(pdf) not in set([reg["pdf_sha256"]] + reg.get("pdf_sha256_aceitos", [])):
        falha("o PDF do e-mail enviado não é idêntico ao da versão pública guardada; nada foi publicado")
    h = (pacote / "index.html").read_text()
    achadas = [m for m in MARCAS_PESSOAL if m in h]
    if achadas:
        falha(f"o HTML tem marcas da versão pessoal ({', '.join(achadas)}); nada foi publicado")
    if "base64," in h:
        falha("o HTML ainda tem conteúdo embutido; gere o pacote com preparar_pacote.py")

    destino = RAIZ / "edicoes" / reg["data"]
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)
    (destino / "index.html").write_text(acabamento(h, reg))
    if (pacote / "figs").exists():
        shutil.copytree(pacote / "figs", destino / "figs")
    shutil.copy(pdf, destino / reg["pdf"])
    if (pacote / "capa.png").exists():
        shutil.copy(pacote / "capa.png", destino / "capa.png")
    else:
        subprocess.run(["pdftoppm", "-png", "-r", "115", "-f", "1", "-l", "1", "-singlefile", str(pdf),
                        str(destino / "capa")], check=True)

    registro = {k: v for k, v in reg.items() if k not in ("pdf_sha256", "pdf_sha256_aceitos", "assunto_aprovacao")}
    idx = RAIZ / "edicoes" / "edicoes.json"
    eds = json.loads(idx.read_text()) if idx.exists() else []
    eds = [x for x in eds if x["data"] != registro["data"]] + [registro]
    eds.sort(key=lambda x: x["data"], reverse=True)
    idx.write_text(json.dumps(eds, ensure_ascii=False, indent=2) + "\n")
    S.main()
    print(f"folheto nº {reg['numero']} ({reg['data']}) publicado em edicoes/{reg['data']}/")

    if a.enviar and enviar_main(f"Folheto nº {reg['numero']} · {reg['titulo']} ({reg['data']})"):
        print(f"no site em instantes: {S.URL}/edicoes/{reg['data']}/")


if __name__ == "__main__":
    main()
