<p align="center">
  <a href="https://cordeleiai.github.io/"><img src="marca/cartao-social.png" alt="Cordel Ei-Ai: revista diária de pesquisa em inteligência artificial" width="100%"></a>
</p>

<p align="center">
  <a href="https://cordeleiai.github.io/"><b>cordeleiai.github.io</b></a> ·
  <a href="https://cordeleiai.github.io/feed.xml">Feed</a> ·
  <a href="PUBLICAR.md">Como publicar um folheto</a>
</p>

Site da **Cordel Ei-Ai**, revista diária de pesquisa em inteligência artificial, em português do Brasil. Cada número com referência, cada imagem com licença.

## Identidade visual

O site segue o projeto gráfico da revista e não deve ser alterado no dia a dia.

<p align="center"><img src="marca/cores.svg" alt="Cores dos dias: Ipê, Mata, Arara, Pitanga, Açaí, Jenipapo e Urucum" width="100%"></p>

| Elemento | Valor |
|---|---|
| Papel e tinta | `#FBF7EE` e `#17130F` |
| Cores dos dias | Ipê `#F5B700` (seg) · Mata `#0F7B5C` (ter) · Arara `#0E6FBF` (qua) · Pitanga `#E23E6B` (qui) · Açaí `#5A2A72` (sex) · Jenipapo `#1D2B53` (sáb) · Urucum `#E4572E` (dom) |
| Marca | CORDEL em Tomorrow 900; EI-AI logo abaixo, à direita, em amarelo ipê com sombra de tinta |
| Títulos | Fraunces |
| Texto | Newsreader |
| Rótulos | Tomorrow |
| Códigos e IDs | IBM Plex Mono |
| Motivo | Cordão de folhetos pendurados (`marca/cordao.svg`) |

<table><tr>
<td width="160" align="center"><img src="marca/avatar.png" width="140" alt="Símbolo da Cordel Ei-Ai"></td>
<td><b>Símbolo.</b> Um folheto de cordel pendurado no cordão, com a gravura do sol. Arquivos em <code>marca/</code>: <code>simbolo.svg</code> (vetorial, fundo transparente), <code>avatar.png</code> (fundo urucum, para avatar), <code>favicon.svg</code>, <code>favicon-32.png</code>, <code>apple-touch-icon.png</code> e <code>cartao-social.png</code> (1200×630, para compartilhamento).</td>
</tr></table>

As fontes ficam em `fonts/`, com as licenças SIL Open Font License.

## Estrutura

```
index.html                 página inicial (GERADA, não edite à mão)
feed.xml, sitemap.xml      gerados
assets/site.css            estilo do site
fonts/                     fontes da revista + licenças OFL
marca/                     símbolo, favicon, avatar, cordão, cores e cartão de compartilhamento
edicoes/edicoes.json       lista de folhetos publicados
edicoes/AAAA-MM-DD/        cada folheto: index.html (versão pública), PDF e capa.png
ferramentas/cordel_site.py       regrava index.html, feed e sitemap a partir de edicoes.json
ferramentas/preparar_pacote.py   guarda a versão pública do dia (pacote) até a aprovação
ferramentas/publicar_edicao.py   publica um folheto APROVADO (pacote + PDF do e-mail enviado)
ferramentas/corpus.py            gera o JSONL do corpus a partir da página aprovada, valida e monta o catálogo
ferramentas/corpus-esquema.json  esquema (JSON Schema) de cada registro do corpus
contato.json, assets/contato.js  formulário de contato (chave pública do serviço; nenhum e-mail no site)
ferramentas/ativar_contato.py    grava a chave do Web3Forms em contato.json e regera o site
ferramentas/registrar_doi.py     registra o DOI (Zenodo) de um folheto: edicoes/dois.json, página e metadados de citação
expediente.json                  ISSN, periodicidade, editor e endereço do expediente
obrigado/                        página de confirmação do formulário (GERADA)
```

## Corpus Cordel Ei-Ai

Cada folheto aprovado vira também um arquivo JSON Lines para treinar modelos de linguagem: um registro por unidade de
texto (capa, editorial, destaque, cada nota do Radar, cada resumo de artigo, ABC, mirante, sextilha, transparência),
com metadados da edição, referências resolvidas, contagens e sha256, validado contra
`ferramentas/corpus-esquema.json`. Licença **CC0 1.0**. Os arquivos não ficam neste repositório nem no site: por
enquanto o acesso é por pedido, pelo formulário de contato do site.

## Publicar um folheto

Veja [PUBLICAR.md](PUBLICAR.md). Commits sempre como Bruno Menezes, na `main`.

---

<sub><b>Produção e revisão</b> <a href="https://brunoleomenezes.github.io/">Bruno Menezes</a></sub>
