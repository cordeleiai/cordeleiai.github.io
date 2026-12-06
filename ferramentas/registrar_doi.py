#!/usr/bin/env python3
"""Registra o DOI (Zenodo) de um folheto e o põe no site.

Uso, da raiz do repositório:
  python3 ferramentas/registrar_doi.py AAAA-MM-DD 10.5281/zenodo.NNNNNNN [--enviar]

Grava edicoes/dois.json, refaz a moldura de citação da página do folheto, se ela já estiver publicada (DOI na
barra do topo e metadados citation_* para Google Acadêmico e Zotero), e regera a página inicial.
--enviar  commit como Bruno Menezes (e-mail na variável CORDEL_AUTOR_EMAIL) e push na main
"""
import argparse, json, pathlib, re, subprocess, sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "ferramentas"))
import cordel_site as S  # noqa: E402
from publicar_edicao import AUTOR_NOME, AUTOR_EMAIL, falha, moldura_doi  # noqa: E402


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
        if "@" not in AUTOR_EMAIL:
            falha("defina CORDEL_AUTOR_EMAIL com o e-mail de commit do editor antes de usar --enviar")
        git = ["git", "-C", str(RAIZ), "-c", f"user.name={AUTOR_NOME}", "-c", f"user.email={AUTOR_EMAIL}"]
        subprocess.run(git + ["add", "-A", "edicoes", "index.html", "feed.xml", "sitemap.xml"], check=True)
        if subprocess.run(git + ["diff", "--cached", "--quiet"]).returncode == 0:
            print("nada mudou; sem commit")
            return
        subprocess.run(git + ["commit", "-m", f"DOI do folheto de {a.data}: {doi}"], check=True)
        for t in range(4):
            if subprocess.run(git + ["push", "origin", "HEAD:main"]).returncode == 0:
                print("enviado para a main")
                return
            subprocess.run(git + ["pull", "--rebase", "origin", "main"])
            subprocess.run(["sleep", str(2 ** (t + 1))])
        falha("push para a main falhou depois de 4 tentativas")


if __name__ == "__main__":
    main()
