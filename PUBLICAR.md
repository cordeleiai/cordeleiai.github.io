# Como publicar um folheto no site

Este roteiro é para a produção diária da Cordel Ei-Ai. Ele vale depois que o kit da revista gerou a edição com
**"REVISÃO JURÍDICA: aprovada"**.

## Regras

1. **Só a versão pública vai para o site.** São os arquivos de `saida/publica/`: o HTML num arquivo só, o PDF e a
   `capa.png`. A versão pessoal (`saida/web/`, `-pessoal.pdf`) nunca entra. O script recusa edição sem revisão
   jurídica aprovada e HTML com marcas da versão pessoal.
2. **Commits sempre como Bruno Menezes**, com o e-mail `professor.menezesbruno@gmail.com`, e **sempre na branch `main`**.
3. Não edite `index.html`, `feed.xml` nem `sitemap.xml` à mão: são gerados.
4. Não mude o projeto gráfico (`assets/site.css`, `marca/`, `fonts/`).

## Passo a passo

Com o repositório clonado em `<pwd>/cordeleiai.github.io` e a edição em `<pwd>/cordel/AAAA-MM-DD`:

```bash
cd <pwd>/cordeleiai.github.io
git pull origin main
python3 ferramentas/publicar_edicao.py <pwd>/cordel/AAAA-MM-DD --enviar
```

O script:

- confere a revisão jurídica e os arquivos de `saida/publica/`;
- copia o folheto para `edicoes/AAAA-MM-DD/` (`index.html`, PDF e `capa.png`);
- atualiza `edicoes/edicoes.json` e regrava a página inicial, o feed e o sitemap;
- com `--enviar`, faz o commit como Bruno Menezes e o push na `main`.

Depois de 1 a 2 minutos, o folheto aparece em `https://cordeleiai.github.io/edicoes/AAAA-MM-DD/`, e a página inicial
mostra a capa nova, na cor do dia.

Se o push falhar, a edição continua valendo: registre a falha na resposta final e no fim do e-mail pessoal. O próximo
folheto publica normalmente, porque cada folheto fica na sua própria pasta.
