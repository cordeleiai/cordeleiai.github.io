#!/usr/bin/env python3
"""Liga o formulário de contato do site com a chave de acesso do Web3Forms.

A chave é pública por natureza (vai no HTML) e não revela o e-mail de destino, que fica só na conta do serviço.

Uso, da raiz do repositório:
  python3 ferramentas/ativar_contato.py CHAVE [--enviar]
  --enviar  confere o site (conferir_site.py) e, se estiver tudo certo, faz o commit como Bruno Menezes,
          com o endereço noreply do GitHub, e o push na main
"""
import argparse, json, pathlib, re, sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "ferramentas"))
import cordel_site as S  # noqa: E402
from publicar_edicao import enviar_main, falha  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("chave")
    ap.add_argument("--enviar", action="store_true")
    a = ap.parse_args()
    chave = a.chave.strip().lower()
    if not re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", chave):
        falha("a chave do Web3Forms tem o formato de um UUID (8-4-4-4-12 caracteres hexadecimais)")
    p = RAIZ / "contato.json"
    c = json.loads(p.read_text())
    c["chave"] = chave
    p.write_text(json.dumps(c, ensure_ascii=False, indent=2) + "\n")
    S.main()
    print("formulário de contato ativado")
    if a.enviar:
        enviar_main("Formulário de contato ativado", ("contato.json", "index.html", "feed.xml", "sitemap.xml", "obrigado",
                                                      "inscricao", "confirmar", "sair"))


if __name__ == "__main__":
    main()
