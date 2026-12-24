🇧🇷 Português · [🇺🇸 English](README.en.md)

# Pomar Contatos

O Contatos do macOS: cartões com foto, listas, duplicados e arquivos vCard que qualquer app lê.

Faz parte do **[Pomar OS](https://github.com/Pomar-OS/pomar-os)**, que dá o jeito do Mac a qualquer computador com Ubuntu 24.04, principalmente aos Macs antigos. O desenvolvimento acontece no `pomar-os`; este repositório é uma cópia sincronizada a cada versão, para quem quer estudar ou reaproveitar só este programa.

![Contatos](https://raw.githubusercontent.com/Pomar-OS/pomar-os/main/docs/imagens/contatos.webp)

## O que faz

- Três colunas: listas, nomes com A–Z e busca, e o cartão com foto redonda ou iniciais coloridas
- Editar com ⊖ e ⊕ e rótulos (casa, trabalho, celular…), foto, aniversário com ou sem ano e nota
- Clique no e-mail para escrever, no telefone para copiar, no endereço para ver no mapa (OpenStreetMap)
- Listas com arrastar e soltar, Aniversários e Última Importação, Meu Cartão
- Procurar Duplicados e Combinar Cartões sem perder nenhum telefone, e-mail ou foto
- Um arquivo .vcf por contato; importa e exporta vCard (o do Google Contatos e do iCloud inclusive)

## Atalhos

| Atalho | O que faz |
|---|---|
| ⌘N | novo contato |
| ⇧⌘N | nova lista |
| ⌘L | editar o cartão |
| ⌘F | buscar |
| ⌘⌫ | apagar o cartão (pede confirmação) |
| ⌘Z | desfazer |
| ⌘O | importar .vcf |
| ⇧⌘E | exportar vCard |
| ⇧⌘M | ir para Meu Cartão |
| ⌘1 / ⌘2 | Todos os Contatos / Aniversários |
| ⌃⌘S | mostrar ou ocultar as listas |

## Usar

O jeito mais simples é instalar o Pomar OS inteiro: veja o [guia de instalação](https://github.com/Pomar-OS/pomar-os/blob/main/docs/INSTALAR.md).

Para estudar ou rodar só este programa num Ubuntu 24.04 com KDE Plasma 5, o código está em `src/` (com `src/comum/`, a biblioteca comum dos apps). As dependências de cada app estão na etapa `75-macos.sh` do pomar-os.

Os nomes que aparecem na tela vêm do pacote de marca (`src/comum/marca.py`).

## Testes

Os arquivos `teste_*.py` rodam sem tela (`QT_QPA_PLATFORM=offscreen`), com dados e serviços falsos.

## Licença e autores

GPL-3.0. Criado por **Alan Grossi** e **Claude** (Anthropic), 2026.

