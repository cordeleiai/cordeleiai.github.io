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
ainda tiver conteúdo embutido. Com `--enviar`, confere o site inteiro (`ferramentas/conferir_site.py`, abaixo) e só então
faz o commit como **Bruno Menezes**, com o endereço noreply do GitHub, e o push na **`main`**. O folheto aparece em `https://cordeleiai.github.io/edicoes/AAAA-MM-DD/` e a página inicial passa
a mostrar a capa nova, na cor do dia.

## Corpus (JSONL)

Na mesma passagem, depois de publicar, a tarefa gera o JSONL da edição a partir da página aprovada e o guarda na
pasta do corpus no Google Drive (não no site nem neste repositório):

```bash
python3 ferramentas/corpus.py jsonl /tmp/pacote-nNNN -o cordel-ei-ai-nNNN-AAAA-MM-DD.jsonl
python3 ferramentas/corpus.py catalogo --atual catalogo-antigo.json --jsonl cordel-ei-ai-nNNN-AAAA-MM-DD.jsonl --drive-id ID -o catalogo.json
```

O arquivo vai para `edicoes/AAAA/MM/` na pasta do corpus; `catalogo.json` e `catalogo.csv` são regravados na raiz.

## Designação numérica dos números

Cada número leva a designação numérica e cronológica que o Centro Brasileiro do ISSN pede para recurso contínuo
diário: **`Vol. 1, No. 2 (7 dez. 2026)`**. Um volume por ano civil, e o **No. recomeça em 1** em cada volume; o
folheto guarda, em paralelo, sua numeração contínua (`Folheto nº 2`), que é só o nome do folheto. O termo
**edição** não entra na área da designação (ele se aplica a livros, não a publicações seriadas), e por isso os
rótulos do site são "Número atual" e "Números anteriores".

A designação sai de `ferramentas/cordel_site.py` (`designacao`, `volume`, `numero_volume`) e entra na página do
folheto, na barra do topo e nos créditos, por `moldura_desig` de `publicar_edicao.py`, junto com o ISSN quando
`expediente.json` tiver o campo `issn` preenchido. A escrita é idempotente.

Quando o padrão muda, ou quando o ISSN é atribuído, reaplique em tudo que já está publicado:

```bash
python3 ferramentas/redesignar.py --enviar
```

O script reescreve a designação e os metadados de citação de cada folheto publicado, regera a página inicial, o
feed e o sitemap, confere o site e faz o commit. Não mexe no conteúdo da edição nem no PDF: PDF publicado no
Zenodo não se troca, só metadado.

## Conferência antes de cada commit

`publicar_edicao.py`, `ativar_contato.py` e `registrar_doi.py`, com `--enviar`, só fazem o commit se
`ferramentas/conferir_site.py` passar. Ela confere os formulários (endereço do serviço, a chave de `contato.json` em
todos, a armadilha `botcheck`, os assuntos dos pedidos dos leitores e as páginas de retorno), os links, âncoras e
arquivos internos, os `.json`, `.xml` e `.svg`, e que nada esteja exposto: e-mail (fora os de exemplo e o noreply do
GitHub), segredo de verdade, arquivo da lista de leitores, da fonte ou da versão pessoal, marca da versão pessoal nas
páginas ou metadado do gerador nos PDFs. Se falhar, nada vai para a `main`. Para rodar à mão:
`python3 ferramentas/conferir_site.py`.

A chave do Web3Forms em `contato.json` e nos formulários é pública por natureza: só permite mandar mensagens para a
caixa da redação, e o e-mail de destino fica só na conta do serviço. Ela precisa estar no HTML para o formulário
funcionar; a conferência garante que todos os formulários usem a mesma chave.

## Regras

- Commits só pelos scripts (autor Bruno Menezes, com o endereço noreply do GitHub, nunca um e-mail pessoal; sem linhas
  de coautoria), sempre na `main` e só depois da conferência do site.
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

Saída protegida: o pedido de saída só traz o e-mail, então qualquer um poderia tirar da lista o endereço de outra
pessoa. Por isso a saída vale na hora, mas o endereço que estava ativo recebe um aviso de saída com um link pessoal
para voltar (página /confirmar/, vale 30 dias). Convites e avisos saem juntos de `convites.json`, no máximo 40 por
rodada.
