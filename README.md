# Cordel Ei-Ai · cordeleiai.github.io

Site da **Cordel Ei-Ai**, revista diária de pesquisa em inteligência artificial: https://cordeleiai.github.io/

O site segue o projeto gráfico da revista: cores de pigmentos brasileiros (urucum, ipê, mata, arara, pitanga, açaí, jenipapo; uma por dia da semana), papel `#FBF7EE` e tinta `#17130F`, tipografia Tomorrow, Fraunces, Newsreader e IBM Plex Mono (SIL OFL, em `fonts/`) e o cordão de folhetos.

## Estrutura

```
index.html                 página inicial (GERADA, não edite à mão)
feed.xml, sitemap.xml      gerados
assets/site.css            estilo do site
fonts/                     fontes da revista + licenças OFL
marca/                     símbolo (simbolo.svg), favicon, avatar e cartão de compartilhamento
edicoes/edicoes.json       lista de folhetos publicados
edicoes/AAAA-MM-DD/        cada folheto: index.html (versão pública), PDF e capa.png
ferramentas/cordel_site.py       regrava index.html, feed e sitemap a partir de edicoes.json
ferramentas/publicar_edicao.py   publica um folheto a partir da pasta gerada pelo kit
```

## Publicar um folheto

Veja [PUBLICAR.md](PUBLICAR.md).

## Símbolo

`marca/simbolo.svg`: um folheto de cordel pendurado no cordão, com a gravura do sol. `marca/avatar.png` é a versão quadrada (fundo urucum) para o avatar da organização no GitHub.
