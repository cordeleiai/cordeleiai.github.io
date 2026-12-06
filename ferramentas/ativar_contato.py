#!/usr/bin/env python3
"""Liga o formulário de contato do site com a chave de acesso do Web3Forms.

A chave é pública por natureza (vai no HTML) e não revela o e-mail de destino, que fica só na conta do serviço.

Uso, da raiz do repositório:
  python3 ferramentas/ativar_contato.py CHAVE [--enviar]
  --enviar  commit como Bruno Menezes (e-mail na variável CORDEL_AUTOR_EMAIL) e push na main
"""
import argparse, json, pathlib, re, subprocess, sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "ferramentas"))
import cordel_site as S  # noqa: E402
from publicar_edicao import AUTOR_NOME, AUTOR_EMAIL, falha  # noqa: E402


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
        if "@" not in AUTOR_EMAIL:
            falha("defina CORDEL_AUTOR_EMAIL com o e-mail de commit do editor antes de usar --enviar")
        git = ["git", "-C", str(RAIZ), "-c", f"user.name={AUTOR_NOME}", "-c", f"user.email={AUTOR_EMAIL}"]
        subprocess.run(git + ["add", "contato.json", "index.html", "feed.xml", "sitemap.xml", "obrigado"], check=True)
        if subprocess.run(git + ["diff", "--cached", "--quiet"]).returncode == 0:
            print("nada mudou; sem commit")
            return
        subprocess.run(git + ["commit", "-m", "Formulário de contato ativado"], check=True)
        for t in range(4):
            if subprocess.run(git + ["push", "origin", "HEAD:main"]).returncode == 0:
                print("enviado para a main")
                return
            subprocess.run(git + ["pull", "--rebase", "origin", "main"])
            subprocess.run(["sleep", str(2 ** (t + 1))])
        falha("push para a main falhou depois de 4 tentativas")


if __name__ == "__main__":
    main()
