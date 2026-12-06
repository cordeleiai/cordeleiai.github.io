#!/usr/bin/env python3
"""Publica um folheto da Cordel Ei-Ai no site, a partir da VERSÃO PÚBLICA gerada pelo kit da revista.

Uso, da raiz do repositório:
  python3 ferramentas/publicar_edicao.py /caminho/cordel/AAAA-MM-DD            copia e regrava o site
  python3 ferramentas/publicar_edicao.py /caminho/cordel/AAAA-MM-DD --enviar   idem, e faz commit e push na main

A pasta da edição precisa ter conteudo.json (com a revisão jurídica aprovada) e saida/publica/ com:
  Cordel-Ei-Ai-nNNN-AAAA-MM-DD.html   (página num arquivo só)
  Cordel-Ei-Ai-nNNN-AAAA-MM-DD.pdf
  capa.png
Só a versão pública vai para o site: a pessoal (com linha de leitor e expediente de produção) é recusada.
"""
import argparse, datetime as dt, json, pathlib, re, shutil, subprocess, sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "ferramentas"))
import cordel_site as S  # noqa: E402

AUTOR_NOME, AUTOR_EMAIL = "Bruno Menezes", "professor.menezesbruno@gmail.com"
MARCAS_PESSOAL = ("<b>Leitor</b>", "automaticamente por Claude", "gerada por código", "PDF completo no seu e-mail")
VEREDITOS_OK = ("aprovada", "aprovada com ajustes")


def limpo(s):
    s = re.sub(r"\s*\[\d+(?:\s*,\s*\d+)*\]", "", s or "")
    s = re.sub(r"\*\*(.+?)\*\*|\*(.+?)\*|`(.+?)`", lambda m: next(g for g in m.groups() if g), s)
    return s.strip()


def link_editor(h):
    """Põe o link do site pessoal do editor (abre em outra aba) no expediente do folheto."""
    antes = f"<b>Produção e revisão</b> {S.EDITOR}"
    depois = (f'<b>Produção e revisão</b> <a href="{S.EDITOR_URL}" target="_blank" rel="noopener noreferrer" '
              f'title="Conheça {S.EDITOR} (abre em outra aba)" style="text-decoration:underline;text-underline-offset:3px">'
              f'{S.EDITOR}</a>')
    return h.replace(antes, depois)


def falha(msg):
    sys.exit(f"ERRO: {msg}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("edicao", help="pasta da edição (onde estão conteudo.json e saida/)")
    ap.add_argument("--enviar", action="store_true", help="commit e push na main como Bruno Menezes")
    a = ap.parse_args()

    pasta = pathlib.Path(a.edicao).resolve()
    c = json.loads((pasta / "conteudo.json").read_text())
    rj = c.get("revisao_juridica", {})
    if rj.get("veredito") not in VEREDITOS_OK:
        falha(f"revisão jurídica não aprovada (veredito: {rj.get('veredito')!r}); nada foi publicado")

    e = c["edicao"]
    d = dt.date.fromisoformat(e["data"])
    num = e.get("numero") or (d - S.DATA_ZERO).days + 1
    base = f"Cordel-Ei-Ai-n{num:03d}-{d.isoformat()}"
    pub = pasta / "saida" / "publica"
    html_pub, pdf_pub, capa = pub / f"{base}.html", pub / f"{base}.pdf", pub / "capa.png"
    for f in (html_pub, pdf_pub, capa):
        if not f.exists():
            falha(f"falta {f}; o site só recebe a versão pública gerada pelo kit")
    texto = html_pub.read_text(errors="ignore")
    achadas = [m for m in MARCAS_PESSOAL if m in texto]
    if achadas:
        falha(f"o HTML tem marcas da versão pessoal ({', '.join(achadas)}); publique só a versão pública")

    destino = RAIZ / "edicoes" / d.isoformat()
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)
    (destino / "index.html").write_text(link_editor(texto))
    shutil.copy(pdf_pub, destino / pdf_pub.name)
    shutil.copy(capa, destino / "capa.png")

    capa_c = c.get("capa", {})
    registro = {
        "numero": num, "data": d.isoformat(), "tipo": e.get("tipo", "diária"),
        "cor": e.get("cor") or S.COR_DO_DIA[d.weekday()],
        "chamada": limpo(capa_c.get("chamada")), "titulo": limpo(capa_c.get("titulo")),
        "linha_fina": limpo(capa_c.get("linha_fina")),
        "chamadas": [limpo(x.get("texto")) for x in capa_c.get("chamadas", [])],
        "destaque": limpo(c.get("destaque", {}).get("titulo")),
        "pdf": pdf_pub.name,
    }
    idx = RAIZ / "edicoes" / "edicoes.json"
    eds = json.loads(idx.read_text()) if idx.exists() else []
    eds = [x for x in eds if x["data"] != registro["data"]] + [registro]
    eds.sort(key=lambda x: x["data"], reverse=True)
    idx.write_text(json.dumps(eds, ensure_ascii=False, indent=2) + "\n")
    S.main()
    print(f"folheto nº {num} ({d.isoformat()}) publicado em edicoes/{d.isoformat()}/")

    if a.enviar:
        git = ["git", "-C", str(RAIZ), "-c", f"user.name={AUTOR_NOME}", "-c", f"user.email={AUTOR_EMAIL}"]
        subprocess.run(git + ["add", "-A"], check=True)
        if subprocess.run(git + ["diff", "--cached", "--quiet"]).returncode == 0:
            print("nada mudou; sem commit")
            return
        subprocess.run(git + ["commit", "-m", f"Folheto nº {num} · {registro['titulo']} ({d.isoformat()})"], check=True)
        for tentativa in range(4):
            if subprocess.run(git + ["push", "origin", "HEAD:main"]).returncode == 0:
                print("enviado para a main")
                return
            subprocess.run(["sleep", str(2 ** (tentativa + 1))])
        falha("push para a main falhou depois de 4 tentativas")


if __name__ == "__main__":
    main()
