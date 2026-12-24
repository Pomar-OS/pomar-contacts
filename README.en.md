[🇧🇷 Português](README.md) · 🇺🇸 English

# Pomar Contacts

The macOS Contacts app: cards with photos, lists, duplicate merging and plain vCard files any app can read.

Part of **[Pomar OS](https://github.com/Pomar-OS/pomar-os)**, which brings the Mac way of working to any computer running Ubuntu 24.04, especially old Macs. Development happens in `pomar-os`; this repository is a copy synced on every release, for anyone who wants to study or reuse just this program. The interface is in Brazilian Portuguese (in Pomar OS this app is called **Contatos**).

![Contacts](https://raw.githubusercontent.com/Pomar-OS/pomar-os/main/docs/imagens/contatos.webp)

## What it does

- Three columns: lists, names with A–Z headers and search, and the card with a round photo or coloured initials
- Edit with ⊖ and ⊕ and labels (home, work, mobile…), photo, birthday with or without the year, and notes
- Click an e-mail to write, a phone number to copy it, an address to see it on the map (OpenStreetMap)
- Lists with drag and drop, Birthdays and Last Import, My Card
- Find Duplicates and Merge Cards without losing any phone number, e-mail or photo
- One .vcf file per contact; imports and exports vCard (including Google Contacts and iCloud exports)

## Shortcuts

| Shortcut | What it does |
|---|---|
| ⌘N | new contact |
| ⇧⌘N | new list |
| ⌘L | edit card |
| ⌘F | search |
| ⌘⌫ | delete card (asks first) |
| ⌘Z | undo |
| ⌘O | import .vcf |
| ⇧⌘E | export vCard |
| ⇧⌘M | go to My Card |
| ⌘1 / ⌘2 | All Contacts / Birthdays |
| ⌃⌘S | show or hide the lists |

## Use

The easiest way is to install the whole of Pomar OS: see the [install guide](https://github.com/Pomar-OS/pomar-os/blob/main/docs/INSTALL.en.md).

To study or run just this program on Ubuntu 24.04 with KDE Plasma 5, the code is in `src/` (with `src/comum/`, the library shared by the apps). Dependencies for each app are listed in step `75-macos.sh` of pomar-os.

The names shown on screen come from the brand package (`src/comum/marca.py`).

## Tests

The `teste_*.py` files run headless (`QT_QPA_PLATFORM=offscreen`) with fake data and services.

## License and authors

GPL-3.0. Created by **Alan Grossi** and **Claude** (Anthropic), 2026.

