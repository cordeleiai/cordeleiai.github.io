#!/usr/bin/env python3
"""Registra o DOI (Zenodo) de um folheto e o põe no site.

Uso, da raiz do repositório:
  python3 ferramentas/registrar_doi.py AAAA-MM-DD 10.5281/zenodo.NNNNNNN [--enviar]

Grava edicoes/dois.json, refaz a moldura de citação da página do folheto, se ela já estiver publicada (DOI na
barra do topo e metadados citation_* para Google Acadêmico e Zotero), e regera a página inicial.
--enviar  confere o site (conferir_site.py) e, se estiver tudo certo, faz o commit como Bruno Menezes,
          com o endereço noreply do GitHub, e o push na main
"""
import argparse, json, pathlib, re, sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "ferramentas"))
import cordel_site as S  # noqa: E402
from publicar_edicao import enviar_main, falha, moldura_doi  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("doi")
    ap.add_argument("--enviar", action="store_true")
    a = ap.parse_args()
    S.dt.date.fromisoformat(a.data)
    doi = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", a.doi.strip(), flags=re.I)
    if not re.fullmatch(r"10\.\d{4,9}/\S+", doi):
        falha("DOI inválido; o formato é 10.NNNN/sufixo, por exemplo 10.5281/zenodo.24898248")
    p = RAIZ / "edicoes" / "dois.json"
    d = json.loads(p.read_text()) if p.exists() else {}
    d[a.data] = doi
    p.write_text(json.dumps(dict(sorted(d.items())), ensure_ascii=False, indent=2) + "\n")
    pag = RAIZ / "edicoes" / a.data / "index.html"
    eds = {e["data"]: e for e in S.carregar()}
    if pag.exists() and a.data in eds:
        pag.write_text(moldura_doi(pag.read_text(), eds[a.data]))
        print(f"página do folheto atualizada: edicoes/{a.data}/")
    else:
        print("folheto ainda não publicado; o DOI entra na página quando ele for publicado")
    S.main()
    if a.enviar:
        enviar_main(f"DOI do folheto de {a.data}: {doi}", ("-A", "edicoes", "index.html", "feed.xml", "sitemap.xml"))


if __name__ == "__main__":
    main()
