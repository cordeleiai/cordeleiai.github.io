# Como um folheto chega ao site

Só a **versão pública** vai para o site, e só **depois que o editor aprova**: ele lê o PDF e envia o rascunho
público que a produção deixou no Gmail. Nada é publicado sem esse envio.

## 1. Na produção do dia (depois da revisão jurídica aprovada e do rascunho público criado)

```bash
python3 ferramentas/preparar_pacote.py <pwd>/cordel/AAAA-MM-DD
```

Gera `<pwd>/cordel/AAAA-MM-DD/pacote-site/`: a página pública (figuras em `figs/`, fontes do site), `capa.png`,
`registro.json` (metadados e sha256 do PDF público) e `manifesto.json`. O pacote é guardado num artefato privado
"Cordel Ei-Ai · versão pública aguardando aprovação · Folheto nº N" até a aprovação. **Nada vai para o site nesta etapa.**

## 2. Depois da aprovação (na rodada seguinte da produção)

A aprovação é um e-mail **enviado** pelo editor (`in:sent`) com assunto `Cordel Ei-Ai · Folheto nº N: ...` e o anexo
`Cordel-Ei-Ai-nNNN-AAAA-MM-DD.pdf`. Para cada folheto aprovado que ainda não está em `edicoes/edicoes.json`:

1. baixe os arquivos do artefato do pacote para uma pasta;
2. baixe o PDF anexado ao e-mail enviado;
3. publique:

```bash
python3 ferramentas/publicar_edicao.py /tmp/pacote-nNNN --restaurar-de PASTA_BAIXADA --pdf PDF_DO_EMAIL --enviar
```

O script recusa se o PDF do e-mail não for idêntico ao guardado, se o HTML tiver marcas da versão pessoal ou se
ainda tiver conteúdo embutido. Com `--enviar`, faz o commit como **Bruno Menezes** (e-mail de commit na variável `CORDEL_AUTOR_EMAIL`, que fica só na tarefa agendada)
e o push na **`main`**. O folheto aparece em `https://cordeleiai.github.io/edicoes/AAAA-MM-DD/` e a página inicial passa
a mostrar a capa nova, na cor do dia.

## Corpus (JSONL)

Na mesma passagem, depois de publicar, a tarefa gera o JSONL da edição a partir da página aprovada e o guarda na
pasta do corpus no Google Drive (não no site nem neste repositório):

```bash
python3 ferramentas/corpus.py jsonl /tmp/pacote-nNNN -o cordel-ei-ai-nNNN-AAAA-MM-DD.jsonl
python3 ferramentas/corpus.py catalogo --atual catalogo-antigo.json --jsonl cordel-ei-ai-nNNN-AAAA-MM-DD.jsonl --drive-id ID -o catalogo.json
```

O arquivo vai para `edicoes/AAAA/MM/` na pasta do corpus; `catalogo.json` e `catalogo.csv` são regravados na raiz.

## Regras

- Commits só pelo script (autor Bruno Menezes, sem linhas de coautoria), sempre na `main`.
- Não edite `index.html`, `feed.xml` nem `sitemap.xml` à mão: são gerados.
- Não mude o projeto gráfico (`assets/site.css`, `marca/`, `fonts/`) nem o conteúdo da página do folheto: o script só
  acrescenta a moldura do site (ícone, link para a página inicial, link do editor).
- Rascunho não enviado = folheto não publicado. Rascunho apagado = nunca publicado.

## Lista de leitores por e-mail

A seção "Receba por e-mail" da página inicial, mais as páginas /inscricao/, /confirmar/ e /sair/, recebem os
pedidos pelo mesmo serviço de formulários do contato (assuntos "Cordel Ei-Ai · leitores · inscrever",
"· confirmar" e "· sair"). A lista em si NUNCA fica neste repositório: mora no Google Drive da redação, na pasta
"Cordel Ei-Ai · Leitores" (leitores.csv, eventos.csv, envios.csv). Na rodada da madrugada, a produção trata os
pedidos com `ferramentas/leitores.py processar`, envia os convites de confirmação e, para cada folheto que acabou
de entrar no site, envia aos leitores ativos o e-mail do leitor (pasta email/ do pacote, gerada por
preparar_pacote.py a partir do e-mail público aprovado), em cópia oculta, sem o PDF anexado.
