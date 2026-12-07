#!/usr/bin/env python3
"""Reaplica a designação numérica e cronológica nas páginas dos folhetos já publicados.

Uso, da raiz do repositório:
  python3 ferramentas/redesignar.py [--enviar]

Serve quando o padrão da designação muda (por exemplo, a pedido do Centro Brasileiro do ISSN) ou quando o ISSN
é atribuído: reescreve a designação na barra do topo e nos créditos de cada folheto publicado, refaz os
metadados de citação e regera a página inicial, o feed e o sitemap. Não mexe no conteúdo da edição nem no PDF.
--enviar  confere o site (conferir_site.py) e, se estiver tudo certo, faz o commit como Bruno Menezes,
          com o endereço noreply do GitHub, e o push na main
"""
import argparse, pathlib, sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "ferramentas"))
import cordel_site as S  # noqa: E402
from publicar_edicao import enviar_main, moldura_desig, moldura_doi  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--enviar", action="store_true")
    a = ap.parse_args()
    feitos = []
    for e in S.carregar():
        pag = RAIZ / "edicoes" / e["data"] / "index.html"
        if not pag.exists():
            print(f"folheto nº {e['numero']} ({e['data']}): página não encontrada, nada a fazer")
            continue
        antes = pag.read_text()
        depois = moldura_doi(moldura_desig(antes, e), e)
        if depois != antes:
            pag.write_text(depois)
            feitos.append(e)
        print(f"folheto nº {e['numero']} ({e['data']}): {S.designacao(e['data'], e['numero'])}"
              f"{'' if depois != antes else ' (já estava assim)'}")
    S.main()
    print(f"{len(feitos)} página(s) de folheto reescrita(s); página inicial, feed e sitemap regerados")
    if a.enviar:
        enviar_main("Designação numérica dos números no padrão do Centro Brasileiro do ISSN")


if __name__ == "__main__":
    main()
