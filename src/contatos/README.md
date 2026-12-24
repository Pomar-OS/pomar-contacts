# Contatos

O app Contatos do macOS, feito em PyQt5. Binário: `macbook-contatos`. O nome visível vem da marca
(`marca.nome('contatos', 'Contatos')`).

- **Três colunas**, como no Mac: as listas à esquerda (Todos os Contatos; Listas Inteligentes *Aniversários* e
  *Última Importação*; as suas listas, com a contagem), os nomes com cabeçalhos A–Z e a busca (⌘F, sem acento, por
  nome, empresa, e-mail, telefone, endereço e nota), e o cartão: foto redonda (ou as iniciais num círculo em
  degradê, com cor estável por contato), nome, cargo e empresa, os botões e-mail / telefone / mapa / compartilhar
  e os campos com rótulo (telefone, e-mail, aniversário, endereço, URL, apelido, nota, listas).
  A parte pela qual a lista está ordenada vai em negrito ("Ana **Souza**"); o Meu Cartão tem a silhueta ao lado.
- **Editar** (⌘L, ou o botão Editar/Concluído): Nome, Sobrenome, Empresa e a caixa *Empresa* (mostrar como
  empresa); cada campo com ⊖ e "⊕ adicionar telefone/e-mail/endereço/URL/aniversário", rótulos com menu (casa,
  trabalho, celular, iPhone, principal, fax, escola, outro, Personalizado…), endereço em Rua / Cidade / Estado /
  CEP / País, aniversário com ou sem ano (`14/3` ou `14/03/1985`), nota, foto (clique na foto: Escolher Foto… /
  Remover Foto; recorte quadrado em JPEG) e Adicionar Campo (prefixo, nome do meio, sufixo, apelido, cargo,
  departamento). Esc cancela; ⌘Z desfaz a última edição ou o último apagar.
- **Ações nos campos**: clique no e-mail abre o app de e-mail (`xdg-open mailto:`), no telefone copia (o balão
  "Telefone copiado"), no endereço abre o OpenStreetMap, na URL abre o navegador. Clique no rótulo (ou o botão
  direito) dá o menu: Enviar E-mail, Mostrar no Mapa, Abrir no Navegador, Copiar, Mostrar em Letras Grandes.
- **Listas**: ⇧⌘N cria (o nome já fica em edição; clique duplo renomeia), arraste nomes para uma lista, Cartão ▸
  Adicionar à Lista / Remover da Lista, Arquivo ▸ Nova Lista com os Selecionados. Apagar uma lista não apaga os
  contatos. ⌫ dentro de uma lista pergunta: Remover da Lista, Apagar ou Cancelar.
- **Apagar** (⌘⌫, ou ⌫/Delete na lista) **sempre pergunta**; o arquivo vai para `.apagados/` e ⌘Z traz de volta.
- **Procurar Duplicados…** (mesmo nome, sem acento; ou mesma empresa/e-mail se não houver nome) mostra os grupos
  e combina os marcados; **Combinar Cartões Selecionados** (⇧⌘|) junta os escolhidos. Ninguém perde telefone,
  e-mail, endereço, nota, foto ou lista (o mesmo número com e sem máscara conta uma vez).
- **Meu Cartão**: Cartão ▸ Tornar Este o Meu Cartão; Ir para Meu Cartão (⇧⌘M).
- **Importar/exportar .vcf**: Arquivo ▸ Importar… (⌘O), arrastar um .vcf para a janela (ou para uma lista: entra
  nela) ou abrir o arquivo (o app é o padrão de `text/vcard` e `text/x-vcard`). Um ou vários cartões por arquivo
  (o export do Google Contatos e do iCloud inclusive). Se algum já existe (mesmo UID ou nome), pergunta: Combinar /
  Manter os Dois / Cancelar. Exportar vCard… (⇧⌘E, o botão compartilhar) grava os selecionados num .vcf; arrastar
  nomes para fora leva um .vcf.
- Visualizar ▸ Ordenar por Sobrenome/Nome e Mostrar Nome antes/depois do Sobrenome. ⌘1 Todos, ⌘2 Aniversários,
  ⌃⌘S mostra/oculta as listas. Claro/escuro seguem `~/.config/macbook-aparencia`.

Linha de comando: `macbook-contatos [arquivo.vcf…]`, `--novo`, `--aniversarios`, `--mostrar <UID>`.

## Dados (compartilhados com o Correio)

Pasta: `~/.local/share/pomar/contatos/` (ou `$XDG_DATA_HOME/pomar/contatos`, ou `POMAR_CONTATOS_DADOS`).

- **Um vCard por contato**: `<UID>.vcf`, vCard 3.0, UTF-8, CRLF, linhas dobradas em 75 octetos (como o Contatos do
  macOS exporta). Lê vCard 2.1 (quoted-printable), 3.0 e 4.0, `PHOTO` em base64 ou `data:` URI, `BDAY` com ou sem
  ano (`--MMDD`, `X-APPLE-OMIT-YEAR=1604`), rótulos do Apple (`item1.X-ABLabel:_$!<Mobile>!$_`) e os
  personalizados. Campos desconhecidos são guardados como vieram.
- As listas de cada contato ficam no próprio cartão, em `CATEGORIES` (`myContacts`/`starred` do Google são
  ignorados). Ordem das listas (e as vazias), Meu Cartão e Última Importação: `.pomar-contatos.json`.
- Gravação atômica (temporário + `fsync` + troca). Apagados vão para `.apagados/`. Só os `*.vcf` da pasta contam:
  pode-se copiar um `.vcf` para lá à mão (o app relê sozinho).

API (sem PyQt; instalada em `/usr/local/share/pomar/contatos/contatos_dados.py`):

```python
import sys; sys.path.insert(0, '/usr/local/share/pomar/contatos')
import contatos_dados as C
C.completar('ana', n=8)        # [{'nome': 'Ana Souza', 'email': 'ana@…', 'rotulo': 'casa', 'uid': '…'}]
loja = C.Loja()                # loja.contatos(), loja.buscar('texto'), loja.obter(uid), loja.por_email(e)
loja.todos_os_emails()         # [{'nome', 'email', 'rotulo', 'uid'}]
loja.recarregar_se_mudou()     # True se algum .vcf mudou
C.nome_exibicao(c), C.iniciais(c), C.ler_vcards(texto), C.gravar_vcard(c)
```

`completar` casa o começo de qualquer palavra do nome, apelido ou empresa (sem acento) ou do e-mail, e relê a
pasta se algo mudou. Um contato é um dict (ver o topo de `contatos_dados.py`). Quem só lê não precisa de trava.

## Instalar e testar

`sudo bash instalar.sh` (remover: `--remover`). Testes: `python3 teste_contatos.py [/usr/local/bin/macbook-contatos]`.
Agenda de exemplo (nomes fictícios, "fotos" geradas): `python3 amostras.py /tmp/contatos-amostra` e
`POMAR_CONTATOS_DADOS=/tmp/contatos-amostra macbook-contatos`.

## Limites

- Sem sincronização (iCloud, Google, CardDAV): por ora entra por importar/exportar `.vcf`.
- Sem Listas Inteligentes com regras editáveis (só Aniversários e Última Importação), sem impressão de etiquetas,
  sem datas extras (aniversário de casamento etc. ficam guardados, mas não aparecem), sem campos de redes sociais.
- Abrir um segundo .vcf com o app aberto abre outra janela (a primeira relê a pasta sozinha).
