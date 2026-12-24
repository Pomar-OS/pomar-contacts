# Integrar: Contatos

Tudo do app está em `scripts/remote/arquivos/contatos/`. **Nada fora desta pasta foi alterado.**
O Correio (`correio/`, outro agente) pode ler a mesma loja para completar endereços (seção 8).

## 1. Instalação (75-macos.sh)

Depois de instalar os apps do macOS (perto do Calendário, antes do bloco "7) Aplica agora na sessão aberta"):

```bash
# Contatos (estilo macOS): um .vcf por contato em ~/.local/share/pomar/contatos; a loja
# (/usr/local/share/pomar/contatos/contatos_dados.py) também é lida pelo Correio para completar endereços
bash "$ARQ/contatos/instalar.sh" "$DESKTOP_USER" || aviso "Contatos não instalado"
```

No bloco `--remover`:

```bash
  bash "$ARQ/contatos/instalar.sh" --remover || true
```

Sem pacote novo (só `python3-pyqt5`). O `instalar.sh` roda o `py_compile`, instala o `.desktop` com
`MimeType=text/vcard;text/x-vcard;text/directory;` e atualiza o `mimeinfo.cache`.

## 2. App padrão de .vcf (70-usuario.sh)

Junto das outras linhas `padrao` (depois de `padrao macbook-correio.desktop x-scheme-handler/mailto`):

```bash
padrao macbook-contatos.desktop text/vcard text/x-vcard text/directory
```

## 3. Dock e Apps (não editei)

Dock, como no Mac (Contatos logo antes do Calendário): em `70-usuario.sh`, na linha
`for a in arquivos macbook-launchpad ...`:

```
... macbook-lembretes macbook-notas macbook-contatos macbook-calendario libreoffice-startcenter ...
```

Apps: `macos/launchpad.py` já reserva `'macbook-contatos.desktop'` na `PRIMEIRA` página (entre Fotos e
Calendário); nada a fazer. `Categories=Office;ContactManagement;Qt;`.

## 4. Marca (proposta; não editei os arquivos de marca)

"Contatos" é o nome do macOS em português, igual nas duas marcas; a chave existe para o `.desktop` e o app lerem o
nome da marca, como os outros. As três mudanças juntas (o `teste_marca.py` confere que `PADRAO` = `marca/pomar/nomes`):

- `marca/pomar/nomes`: `contatos=Contatos`, `contatos.genero=m`, `contatos.en=Contacts`
- `marca/apple/nomes`: `contatos=Contatos`, `contatos.genero=m`, `contatos.en=Contacts`
- `comum/marca.py`, `PADRAO`: `'contatos': 'Contatos', 'contatos.genero': 'm', 'contatos.en': 'Contacts',`

O `macbook-contatos.desktop` já tem `X-Pomar-Nome=contatos` e `X-Pomar-Name[en]={contatos.en}`. **Se as chaves não
entrarem, tirar essas duas linhas** (o aplicar-marca.sh escreveria "contatos" no nome). O app já usa
`marca.nome('contatos', 'Contatos')` (com o padrão, funciona sem a chave).

## 5. Testes (85-testes.sh)

```bash
teste_app "Contatos"             contatos/teste_contatos.py /usr/local/bin/macbook-contatos
chk "Contatos: abre .vcf"        "grep -q 'text/vcard=.*macbook-contatos.desktop' /usr/local/share/applications/mimeinfo.cache"
chk "Contatos: padrão de vCard"  "[ \"\$(sess xdg-mime query default text/vcard)\" = macbook-contatos.desktop ]"
chk "Contatos: loja para o Correio" "python3 -c 'import sys; sys.path.insert(0, \"/usr/local/share/pomar/contatos\"); import contatos_dados as C; C.completar(\"a\")'"
```

Capturas (na lista `app NN-...`), com a agenda de exemplo (nomes fictícios) numa pasta à parte, para não tocar nos
contatos do usuário:

```bash
  sess python3 /usr/local/share/pomar/contatos/amostras.py /tmp/contatos-amostra >/dev/null 2>&1
  app 45f-contatos               -E POMAR_CONTATOS_DADOS=/tmp/contatos-amostra macbook-contatos --mostrar AMOSTRA-013
  app 45g-contatos-aniversarios  -E POMAR_CONTATOS_DADOS=/tmp/contatos-amostra macbook-contatos --aniversarios
```

(`app` passa os argumentos ao `systemd-run --user --scope`, que aceita `-E NOME=valor` antes do comando.)

Página pública: `capturas/<modo>/45f-contatos.png` (claro → `contatos`, escuro → `contatos-escuro`) e
`45g-contatos-aniversarios.png` (→ `contatos-aniversarios`). Capturas desta versão, feitas na VM (só a janela):
`contatos-vm-claro.png`, `contatos-vm-escuro.png`, `contatos-vm-editar.png`, `contatos-vm-aniversarios.png` na
pasta de rascunho da sessão (não copiei para `capturas/`).

## 6. docs/DECISOES.md

| Data | Decisão | Motivo |
|---|---|---|
| 2026-12-24 | Contatos próprio (`macbook-contatos`, PyQt5) em vez do KAddressBook/Merkuro Contacts | Esses puxam o Akonadi (banco e vários processos) e não têm o visual do Mac; o nosso tem as três colunas, cartão com foto/iniciais, edição com ⊖/⊕ e rótulos, listas com arrastar, duplicados e Meu Cartão; ~55 MB (PSS) na VM, como o Calendário |
| 2026-12-24 | **Um vCard 3.0 por contato** em `~/.local/share/pomar/contatos/<UID>.vcf` (listas em `CATEGORIES`, extras em `.pomar-contatos.json`) | Formato aberto, legível e copiável; o mesmo que o Contatos do macOS exporta; outro app (Correio) lê sem biblioteca; importar é copiar arquivos |
| 2026-12-24 | Leitor/gravador vCard próprio (`contatos_dados.py`, sem dependências) | Cobre 2.1 (quoted-printable), 3.0 e 4.0, linhas dobradas, `PHOTO` base64/`data:`, rótulos do Apple (`X-ABLabel`), ano omitido (`1604`); campos desconhecidos são preservados |
| 2026-12-24 | Apagar sempre pede confirmação e move para `.apagados/` (⌘Z desfaz) | Pedido do dono (nunca apagar sem confirmar) e segurança contra engano |
| 2026-12-24 | Sincronização (iCloud/Google/CardDAV) fora desta versão | Pede contas, OAuth e conflitos; por ora o Google entra pelo export `.vcf` (testado) |

## 7. scripts/publicar/apps.py

```python
    dict(repo='pomar-contacts', nome='Contatos', en='Contacts', pagina='contatos',
         papel='Contatos', papel_en='Contacts',
         fontes=['contatos'], bin='macbook-contatos',
         imagens=['contatos', 'contatos-escuro', 'contatos-aniversarios'],
         resumo='O Contatos do macOS: cartões com foto, listas, duplicados e arquivos vCard que qualquer app lê.',
         resumo_en='The macOS Contacts app: cards with photos, lists, duplicate merging and plain vCard files any app can read.',
         itens=['Três colunas: listas, nomes com A–Z e busca, e o cartão com foto redonda ou iniciais coloridas',
                'Editar com ⊖ e ⊕ e rótulos (casa, trabalho, celular…), foto, aniversário com ou sem ano e nota',
                'Clique no e-mail para escrever, no telefone para copiar, no endereço para ver no mapa (OpenStreetMap)',
                'Listas com arrastar e soltar, Aniversários e Última Importação, Meu Cartão',
                'Procurar Duplicados e Combinar Cartões sem perder nenhum telefone, e-mail ou foto',
                'Um arquivo .vcf por contato; importa e exporta vCard (o do Google Contatos e do iCloud inclusive)'],
         itens_en=['Three columns: lists, names with A–Z headers and search, and the card with a round photo or coloured initials',
                   'Edit with ⊖ and ⊕ and labels (home, work, mobile…), photo, birthday with or without the year, and notes',
                   'Click an e-mail to write, a phone number to copy it, an address to see it on the map (OpenStreetMap)',
                   'Lists with drag and drop, Birthdays and Last Import, My Card',
                   'Find Duplicates and Merge Cards without losing any phone number, e-mail or photo',
                   'One .vcf file per contact; imports and exports vCard (including Google Contacts and iCloud exports)'],
         atalhos=[('⌘N', 'novo contato', 'new contact'), ('⇧⌘N', 'nova lista', 'new list'),
                  ('⌘L', 'editar o cartão', 'edit card'), ('⌘F', 'buscar', 'search'),
                  ('⌘⌫', 'apagar o cartão (pede confirmação)', 'delete card (asks first)'),
                  ('⌘Z', 'desfazer', 'undo'), ('⌘O', 'importar .vcf', 'import .vcf'),
                  ('⇧⌘E', 'exportar vCard', 'export vCard'), ('⇧⌘M', 'ir para Meu Cartão', 'go to My Card'),
                  ('⌘1 / ⌘2', 'Todos os Contatos / Aniversários', 'All Contacts / Birthdays'),
                  ('⌃⌘S', 'mostrar ou ocultar as listas', 'show or hide the lists')]),
```

EQUIVALENCIAS (macOS → Pomar):

| pt | en |
|---|---|
| Contatos → Contatos (`macbook-contatos`) | Contacts → Contatos (`macbook-contatos`) |
| Contatos ▸ Listas e Listas Inteligentes → Listas (arrastar e soltar), Aniversários e Última Importação | Contacts ▸ Lists and Smart Lists → Lists (drag and drop), Birthdays and Last Import |
| Contatos ▸ Cartão ▸ Procurar Duplicados / Combinar Cartões Selecionados → os mesmos | Contacts ▸ Card ▸ Look for Duplicates / Merge Selected Cards → the same |
| Contatos ▸ Arquivo ▸ Importar / Exportar vCard → os mesmos (`.vcf` 2.1, 3.0 e 4.0) | Contacts ▸ File ▸ Import / Export vCard → the same (`.vcf` 2.1, 3.0 and 4.0) |
| Contatos ▸ Meu Cartão → Meu Cartão (⇧⌘M) | Contacts ▸ My Card → Meu Cartão (⇧⌘M) |
| Contatos ▸ Mostrar em Letras Grandes → o mesmo | Contacts ▸ Large Type → the same |
| Contas do iCloud/CardDAV → ainda não; importar o `.vcf` do Google ou do iCloud | iCloud/CardDAV accounts → not yet; import the Google or iCloud `.vcf` |

## 8. Para o Correio (outro agente; não editei `correio/`)

O completar do Para/Cc/Cco pode somar os contatos ao histórico. Sugestão, em `correio/banco.py` ou `compor.py`:

```python
try:
    sys.path.insert(0, '/usr/local/share/pomar/contatos')
    import contatos_dados
except ImportError:
    contatos_dados = None

def completar_com_contatos(banco, texto, n=8):
    r = [] if contatos_dados is None else [(x['nome'], x['email']) for x in contatos_dados.completar(texto, n)]
    vistos = {e.casefold() for _, e in r}
    r += [(nome, e) for nome, e in banco.completar(texto, n) if e.casefold() not in vistos]
    return r[:n]
```

`contatos_dados.completar` relê a pasta sozinho quando um `.vcf` muda (barato: só `os.stat` na pasta).
Formato e API completos: `contatos/README.md`, seção "Dados".

## 9. Limitações

- Sem sincronização (iCloud, Google, CardDAV), sem listas inteligentes com regras, sem impressão.
- Datas extras (aniversário de casamento etc.) e redes sociais ficam guardadas no vCard, mas não aparecem.
- Abrir outro .vcf com o app aberto abre uma segunda janela (a primeira relê a pasta sozinha).
