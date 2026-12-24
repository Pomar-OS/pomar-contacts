#!/usr/bin/env python3
"""Contatos: o Contatos do macOS para o Pomar OS (PyQt5).

- Três colunas: listas à esquerda (Todos os Contatos, listas inteligentes Aniversários e Última Importação, e as
  suas listas), os nomes com cabeçalhos A–Z e busca (⌘F), e o cartão com a foto redonda (ou as iniciais em cor),
  nome, empresa e os campos com rótulo (telefone, e-mail, endereço, aniversário, URL, nota).
- Editar (⌘L): campos com ⊖ e ⊕ e rótulos (casa, trabalho, celular…), foto, aniversário com ou sem ano.
- Clique no e-mail abre o Correio (mailto:), no telefone copia, no endereço abre o mapa (OpenStreetMap), na URL
  abre o navegador. O rótulo tem o menu de cada campo (Copiar, Mostrar em Letras Grandes…).
- Listas com arrastar e soltar, Procurar Duplicados e Combinar, Meu Cartão, importar e exportar .vcf (um ou vários
  cartões, o do Google Contatos inclusive), arrastar um .vcf para a janela.
- Os dados ficam em ~/.local/share/pomar/contatos, um .vcf por contato (contatos_dados.py, lido também pelo Correio).
Claro/escuro seguem ~/.config/macbook-aparencia.
"""
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import quote, quote_plus

AQUI = os.path.dirname(os.path.abspath(__file__))
for _p in (AQUI, '/usr/local/share/pomar/contatos', os.path.join(AQUI, '..', 'comum')):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import contatos_dados as D          # noqa: E402

try:
    import marca
except ImportError:
    marca = None
try:
    import macmenu
except ImportError:
    macmenu = None

from PyQt5.QtCore import (QBuffer, QByteArray, QEvent, QFileSystemWatcher, QIODevice, QMimeData, QPoint,  # noqa
                          QPointF, QRect, QRectF, QSize, QTimer, QUrl, Qt, pyqtSignal)
from PyQt5.QtGui import (QBrush, QColor, QDrag, QFont, QFontMetricsF, QIcon, QImage, QKeySequence,  # noqa: E402
                         QLinearGradient, QPainter, QPainterPath, QPalette, QPen, QPixmap)
from PyQt5.QtWidgets import (QAbstractButton, QAbstractItemView, QAction, QApplication, QCheckBox,  # noqa: E402
                             QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLabel,
                             QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox,
                             QPlainTextEdit, QPushButton, QScrollArea, QSplitter, QStackedWidget,
                             QStyledItemDelegate, QStyle, QToolButton, QVBoxLayout, QWidget)

__version__ = '1.0.0'
NOME = marca.nome('contatos', 'Contatos') if marca else 'Contatos'
AZUL = QColor('#0a84ff')
CFG_DIR = os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config')
APARENCIA = os.path.join(CFG_DIR, 'macbook-aparencia')
CONFIG = os.path.join(CFG_DIR, 'macbook-contatos.json')
MIME_CONTATOS = 'application/x-pomar-contatos'
TONS = [('#b4bccb', '#8f97a7'), ('#ffb575', '#f5873a'), ('#86d1ff', '#3d9df0'), ('#8fe09c', '#3fb95a'),
        ('#ffa3b6', '#f45d84'), ('#cfa8ff', '#9a68ec'), ('#ffd77a', '#f0ad32'), ('#86e3d8', '#2bb3a4'),
        ('#d2b394', '#a37f5b')]
NOMES_CAMPO = {'telefones': 'telefone', 'emails': 'e-mail', 'enderecos': 'endereço', 'urls': 'URL'}


def abrir_externo(url):
    """Abre um endereço (mailto:, https:) no app padrão. Os testes trocam esta função."""
    try:
        subprocess.Popen(['xdg-open', url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    except OSError:
        pass


def url_mapa(endereco):
    linha = ', '.join(x for x in (endereco.get('rua'), endereco.get('cidade'), endereco.get('estado'),
                                  endereco.get('cep'), endereco.get('pais')) if x)
    return 'https://www.openstreetmap.org/search?query=' + quote_plus(linha)


def url_web(u):
    u = u.strip()
    return u if re.match(r'^[a-z][a-z0-9+.-]*:', u, re.I) else 'https://' + u


# ---------------------------------------------------------------- aparência
def tema_escuro():
    v = os.environ.get('MACBOOK_APARENCIA', '').strip()
    if v in ('claro', 'escuro'):
        return v == 'escuro'
    try:
        with open(APARENCIA) as f:
            return f.read().strip() == 'escuro'
    except OSError:
        app = QApplication.instance()
        return bool(app) and app.palette().color(QPalette.Window).lightness() < 128


class Cores:
    def __init__(self, escuro):
        self.escuro = escuro
        if escuro:
            self.fundo, self.lista, self.lateral = QColor('#1e1e1e'), QColor('#242426'), QColor('#2c2c2e')
            self.texto, self.sub, self.terc = QColor('#f5f5f7'), QColor('#98989d'), QColor('#636366')
            self.linha, self.borda = QColor(255, 255, 255, 26), QColor('#000000')
            self.sel_lateral, self.sel_fraca = QColor(255, 255, 255, 30), QColor(255, 255, 255, 34)
            self.botao, self.campo = QColor('#3a3a3c'), QColor('#2c2c2e')
            self.acao = QColor('#3a3a3c')
        else:
            self.fundo, self.lista, self.lateral = QColor('#ffffff'), QColor('#ffffff'), QColor('#ebebed')
            self.texto, self.sub, self.terc = QColor('#1d1d1f'), QColor('#86868b'), QColor('#b8b8bd')
            self.linha, self.borda = QColor(0, 0, 0, 22), QColor('#d6d6d9')
            self.sel_lateral, self.sel_fraca = QColor(0, 0, 0, 22), QColor(0, 0, 0, 20)
            self.botao, self.campo = QColor('#ffffff'), QColor('#ffffff')
            self.acao = QColor('#eeeef0')
        self.destaque = AZUL


def paleta(escuro):
    c = Cores(escuro)
    p = QPalette()
    for papel, cor in ((QPalette.Window, c.fundo), (QPalette.WindowText, c.texto), (QPalette.Text, c.texto),
                       (QPalette.Base, c.campo), (QPalette.AlternateBase, c.lateral),
                       (QPalette.Button, c.botao), (QPalette.ButtonText, c.texto), (QPalette.Highlight, AZUL),
                       (QPalette.HighlightedText, QColor('#ffffff')), (QPalette.ToolTipBase, c.lateral),
                       (QPalette.ToolTipText, c.texto), (QPalette.PlaceholderText, c.sub),
                       (QPalette.Link, AZUL)):
        p.setColor(papel, cor)
    p.setColor(QPalette.Disabled, QPalette.Text, c.sub)
    p.setColor(QPalette.Disabled, QPalette.WindowText, c.sub)
    p.setColor(QPalette.Disabled, QPalette.ButtonText, c.sub)
    return p


def css(escuro):
    c = Cores(escuro)
    h = lambda q: q.name(QColor.HexArgb) if q.alpha() < 255 else q.name()     # noqa: E731
    fundo_d, campo, borda = ('#2c2c2e', '#3a3a3c', 'rgba(255,255,255,0.12)') if escuro else \
        ('#f5f5f7', '#ffffff', 'rgba(0,0,0,0.16)')
    botao = '#4a4a4d' if escuro else '#ffffff'
    return f"""
        QMainWindow, QWidget#central {{ background: {h(c.fundo)}; }}
        QWidget#lateral {{ background: {h(c.lateral)}; }}
        QWidget#colLista {{ background: {h(c.lista)}; }}
        QWidget#colCartao, QWidget#ficha, QWidget#editor {{ background: {h(c.fundo)}; }}
        QWidget#rodape {{ background: {h(c.fundo)}; border-top: 1px solid {h(c.linha)}; }}
        QSplitter::handle {{ background: {h(c.borda)}; }}
        QLabel#contagem {{ color: {h(c.sub)}; font-size: 11px; }}
        QLabel#vazio {{ color: {h(c.terc)}; font-size: 20px; }}
        QLineEdit#busca {{ background: {'#363638' if escuro else '#ffffff'}; color: {h(c.texto)};
            border: 1px solid {'rgba(255,255,255,0.10)' if escuro else 'rgba(0,0,0,0.13)'}; border-radius: 7px;
            padding: 3px 6px; font-size: 13px; }}
        QLineEdit#busca:focus {{ border: 2px solid rgba(10,132,255,0.55); padding: 2px 5px; }}
        QListWidget {{ background: transparent; border: none; outline: none; }}
        QScrollArea {{ background: transparent; border: none; }}
        QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
        QScrollBar::handle:vertical {{ background: {'rgba(255,255,255,70)' if escuro else 'rgba(0,0,0,60)'};
                                       border-radius: 3px; min-height: 30px; }}
        QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page
            {{ background: none; height: 0; width: 0; }}
        QPushButton#rodapeBotao {{ background: {botao}; color: {h(c.texto)}; border: 1px solid {borda};
            border-radius: 6px; padding: 3px 14px; font-size: 13px; min-height: 18px; }}
        QPushButton#rodapeBotao:pressed {{ background: {h(c.sel_fraca)}; }}
        QPushButton#rodapeBotao[principal="true"] {{ background: {AZUL.name()}; color: white; border: none; }}
        QWidget#editor QLineEdit, QWidget#editor QPlainTextEdit {{ background: {campo}; color: {h(c.texto)};
            border: 1px solid {borda}; border-radius: 5px; padding: 3px 6px; font-size: 13px;
            selection-background-color: {AZUL.name()}; selection-color: white; }}
        QWidget#editor QLineEdit:focus, QWidget#editor QPlainTextEdit:focus {{
            border: 2px solid rgba(10,132,255,0.6); padding: 2px 5px; }}
        QWidget#editor QLineEdit[erro="true"] {{ border: 2px solid #ff453a; padding: 2px 5px; }}
        QWidget#editor QLineEdit#nomeGrande {{ font-size: 18px; font-weight: 600; }}
        QWidget#editor QCheckBox {{ color: {h(c.sub)}; font-size: 12px; spacing: 6px; }}
        QWidget#editor QCheckBox::indicator {{ width: 14px; height: 14px; border-radius: 4px; border: 1px solid {borda};
            background: {campo}; }}
        QWidget#editor QCheckBox::indicator:checked {{ background: {AZUL.name()}; border: 1px solid {AZUL.name()}; }}
        QPushButton#rotulo {{ color: {h(c.sub)}; border: none; background: transparent; font-size: 12px;
            padding: 4px 2px; text-align: right; }}
        QPushButton#rotulo:hover {{ color: {h(c.texto)}; }}
        QPushButton#rotulo::menu-indicator {{ image: none; width: 0; }}
        QToolButton#adicionar, QToolButton#adicionarCampo {{ color: {h(c.sub)}; border: none; background: transparent;
            font-size: 12px; text-align: left; padding: 2px 0; }}
        QToolButton#adicionar:hover, QToolButton#adicionarCampo:hover {{ color: {AZUL.name()}; }}
        QToolButton#adicionarCampo::menu-indicator {{ image: none; width: 0; }}
        QLabel#rotuloFixo {{ color: {h(c.sub)}; font-size: 12px; }}
        QDialog {{ background: {fundo_d}; }}
        QDialog QLabel {{ color: {h(c.texto)}; font-size: 13px; }}
        QDialog QLabel#subtitulo {{ color: {h(c.sub)}; font-size: 12px; }}
        QDialog QPushButton {{ background: {botao}; color: {h(c.texto)}; border: 1px solid {borda}; border-radius: 6px;
            padding: 4px 16px; min-height: 18px; outline: none; }}
        QDialog QPushButton:default {{ background: {AZUL.name()}; color: white; border: none; }}
        QDialog QListWidget {{ background: {campo}; color: {h(c.texto)}; border: 1px solid {borda};
            border-radius: 8px; padding: 2px; }}
        QDialog QListWidget::item {{ padding: 5px 6px; }}
        QDialog QLineEdit {{ background: {campo}; color: {h(c.texto)}; border: 1px solid {borda}; border-radius: 6px;
            padding: 4px 8px; }}
        QMessageBox {{ background: {fundo_d}; }}
        QMessageBox QLabel {{ color: {h(c.texto)}; font-size: 13px; }}
        QMessageBox QPushButton {{ background: {botao}; color: {h(c.texto)}; border: 1px solid {borda};
            border-radius: 6px; padding: 4px 14px; min-width: 70px; outline: none; }}
        QMessageBox QPushButton:default {{ background: {AZUL.name()}; color: white; border: none; }}
        QMenu {{ background: {'#2c2c2e' if escuro else '#f6f6f6'}; color: {h(c.texto)};
            border: 1px solid {'#48484a' if escuro else '#d0d0d4'}; border-radius: 8px; padding: 4px; }}
        QMenu::item {{ padding: 3px 22px 3px 18px; border-radius: 4px; }}
        QMenu::item:selected {{ background: {AZUL.name()}; color: white; }}
        QMenu::item:disabled {{ color: {h(c.sub)}; }}
        QMenu::separator {{ height: 1px; background: {h(c.linha)}; margin: 4px 8px; }}
    """


def fonte(px, peso=QFont.Normal):
    f = QFont()
    f.setPixelSize(max(1, int(px)))
    f.setWeight(peso)
    return f


# ---------------------------------------------------------------- desenhos
def tom(chave):
    h = int(hashlib.md5((chave or '').encode()).hexdigest(), 16)
    return TONS[h % len(TONS)]


_cache_fotos = {}


def pixmap_avatar(c, tam, dpr=2.0):
    """Foto redonda do contato, ou as iniciais num círculo em degradê (a cor é estável por contato)."""
    foto = c.get('foto')
    chave = (c.get('uid'), tam, hashlib.md5(foto).hexdigest() if foto else D.iniciais(c))
    if chave in _cache_fotos:
        return _cache_fotos[chave]
    px = QPixmap(int(tam * dpr), int(tam * dpr))
    px.setDevicePixelRatio(dpr)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    r = QRectF(0, 0, tam, tam)
    img = QImage()
    if foto:
        img.loadFromData(QByteArray(foto))
    if not img.isNull():
        cam = QPainterPath()
        cam.addEllipse(r)
        p.setClipPath(cam)
        lado = min(img.width(), img.height())
        quad = img.copy((img.width() - lado) // 2, (img.height() - lado) // 2, lado, lado)
        p.drawImage(r, quad.scaled(int(tam * dpr), int(tam * dpr), Qt.KeepAspectRatio, Qt.SmoothTransformation))
    else:
        a, b = tom(c.get('uid') or D.nome_exibicao(c))
        g = QLinearGradient(0, 0, 0, tam)
        g.setColorAt(0, QColor(a))
        g.setColorAt(1, QColor(b))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(r)
        p.setPen(QColor('#ffffff'))
        ini = D.iniciais(c)
        p.setFont(fonte(tam * (0.40 if len(ini) < 2 else 0.36), QFont.DemiBold))
        p.drawText(r, Qt.AlignCenter, ini)
    p.end()
    if len(_cache_fotos) > 400:
        _cache_fotos.clear()
    _cache_fotos[chave] = px
    return px


def caneta(cor, larg=1.6):
    return QPen(QColor(cor), larg, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)


def desenhar_simbolo(p, nome, r, cor, larg=1.5):
    """Símbolos desenhados aqui (no lugar dos SF Symbols): pessoas, lista, engrenagem, presente, importar,
    envelope, telefone, mapa, compartilhar, lupa, eu."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(caneta(cor, larg))
    p.setBrush(Qt.NoBrush)
    cx, cy, s = r.center().x(), r.center().y(), min(r.width(), r.height())
    if nome == 'pessoas':
        p.drawEllipse(QPointF(cx - s * 0.12, cy - s * 0.18), s * 0.16, s * 0.16)
        cam = QPainterPath()
        cam.moveTo(cx - s * 0.44, cy + s * 0.36)
        cam.cubicTo(cx - s * 0.44, cy - s * 0.02, cx + s * 0.20, cy - s * 0.02, cx + s * 0.20, cy + s * 0.36)
        cam.closeSubpath()
        p.drawPath(cam)
        p.drawArc(QRectF(cx + s * 0.08, cy - s * 0.38, s * 0.28, s * 0.28), 120 * 16, -260 * 16)
        p.drawArc(QRectF(cx + s * 0.14, cy - s * 0.04, s * 0.36, s * 0.70), 90 * 16, -90 * 16)
    elif nome == 'eu':
        p.drawEllipse(QPointF(cx, cy - s * 0.16), s * 0.18, s * 0.18)
        cam = QPainterPath()
        cam.moveTo(cx - s * 0.36, cy + s * 0.38)
        cam.cubicTo(cx - s * 0.36, cy + s * 0.02, cx + s * 0.36, cy + s * 0.02, cx + s * 0.36, cy + s * 0.38)
        cam.closeSubpath()
        p.drawPath(cam)
    elif nome == 'lista':
        q = QRectF(cx - s * 0.40, cy - s * 0.36, s * 0.80, s * 0.72)
        p.drawRoundedRect(q, s * 0.12, s * 0.12)
        p.drawEllipse(QPointF(cx - s * 0.10, cy - s * 0.08), s * 0.10, s * 0.10)
        cam = QPainterPath()
        cam.moveTo(cx - s * 0.28, cy + s * 0.24)
        cam.cubicTo(cx - s * 0.28, cy + s * 0.04, cx + s * 0.08, cy + s * 0.04, cx + s * 0.08, cy + s * 0.24)
        p.drawPath(cam)
        p.drawLine(QPointF(cx + s * 0.16, cy - s * 0.10), QPointF(cx + s * 0.28, cy - s * 0.10))
        p.drawLine(QPointF(cx + s * 0.16, cy + s * 0.06), QPointF(cx + s * 0.28, cy + s * 0.06))
    elif nome == 'engrenagem':
        import math
        cam = QPainterPath()
        n = 8
        for i in range(n * 2):
            a = math.pi * 2 * i / (n * 2)
            rr = s * (0.40 if i % 2 == 0 else 0.31)
            for da in (-0.17, 0.17):
                pt = QPointF(cx + rr * math.cos(a + da), cy + rr * math.sin(a + da))
                cam.moveTo(pt) if (i == 0 and da < 0) else cam.lineTo(pt)
        cam.closeSubpath()
        p.drawPath(cam)
        p.drawEllipse(QPointF(cx, cy), s * 0.12, s * 0.12)
    elif nome == 'presente':
        q = QRectF(cx - s * 0.36, cy - s * 0.10, s * 0.72, s * 0.46)
        p.drawRect(q)
        p.drawRect(QRectF(cx - s * 0.42, cy - s * 0.24, s * 0.84, s * 0.14))
        p.drawLine(QPointF(cx, cy - s * 0.24), QPointF(cx, cy + s * 0.36))
        p.drawArc(QRectF(cx - s * 0.26, cy - s * 0.44, s * 0.26, s * 0.22), 0, 200 * 16)
        p.drawArc(QRectF(cx, cy - s * 0.44, s * 0.26, s * 0.22), -20 * 16, 200 * 16)
    elif nome == 'importar':
        p.drawLine(QPointF(cx, cy - s * 0.38), QPointF(cx, cy + s * 0.12))
        p.drawPolyline(QPointF(cx - s * 0.18, cy - s * 0.06), QPointF(cx, cy + s * 0.12),
                       QPointF(cx + s * 0.18, cy - s * 0.06))
        p.drawPolyline(QPointF(cx - s * 0.38, cy + s * 0.04), QPointF(cx - s * 0.38, cy + s * 0.36),
                       QPointF(cx + s * 0.38, cy + s * 0.36), QPointF(cx + s * 0.38, cy + s * 0.04))
    elif nome == 'envelope':
        q = QRectF(cx - s * 0.40, cy - s * 0.28, s * 0.80, s * 0.56)
        p.drawRoundedRect(q, s * 0.06, s * 0.06)
        p.drawPolyline(QPointF(q.left() + 1, q.top() + 1), QPointF(cx, cy + s * 0.04),
                       QPointF(q.right() - 1, q.top() + 1))
    elif nome == 'telefone':
        cam = QPainterPath()
        cam.moveTo(cx - s * 0.30, cy - s * 0.38)
        cam.lineTo(cx - s * 0.14, cy - s * 0.38)
        cam.lineTo(cx - s * 0.06, cy - s * 0.18)
        cam.lineTo(cx - s * 0.16, cy - s * 0.08)
        cam.cubicTo(cx - s * 0.08, cy + s * 0.08, cx + s * 0.06, cy + s * 0.20, cx + s * 0.10, cy + s * 0.18)
        cam.lineTo(cx + s * 0.20, cy + s * 0.08)
        cam.lineTo(cx + s * 0.38, cy + s * 0.16)
        cam.lineTo(cx + s * 0.38, cy + s * 0.32)
        cam.cubicTo(cx + s * 0.20, cy + s * 0.46, cx - s * 0.46, cy + s * 0.02, cx - s * 0.30, cy - s * 0.38)
        p.setBrush(QColor(cor))
        p.drawPath(cam)
    elif nome == 'mapa':
        cam = QPainterPath()
        cam.moveTo(cx, cy + s * 0.40)
        cam.cubicTo(cx - s * 0.30, cy + s * 0.05, cx - s * 0.30, cy - s * 0.10, cx - s * 0.30, cy - s * 0.10)
        cam.arcTo(QRectF(cx - s * 0.30, cy - s * 0.42, s * 0.60, s * 0.62), 180, -180)
        cam.cubicTo(cx + s * 0.30, cy - s * 0.10, cx + s * 0.30, cy + s * 0.05, cx, cy + s * 0.40)
        p.drawPath(cam)
        p.drawEllipse(QPointF(cx, cy - s * 0.11), s * 0.10, s * 0.10)
    elif nome == 'compartilhar':
        p.drawLine(QPointF(cx, cy - s * 0.40), QPointF(cx, cy + s * 0.08))
        p.drawPolyline(QPointF(cx - s * 0.16, cy - s * 0.24), QPointF(cx, cy - s * 0.40),
                       QPointF(cx + s * 0.16, cy - s * 0.24))
        p.drawPolyline(QPointF(cx - s * 0.12, cy - s * 0.10), QPointF(cx - s * 0.32, cy - s * 0.10),
                       QPointF(cx - s * 0.32, cy + s * 0.40), QPointF(cx + s * 0.32, cy + s * 0.40),
                       QPointF(cx + s * 0.32, cy - s * 0.10), QPointF(cx + s * 0.12, cy - s * 0.10))
    elif nome == 'lupa':
        p.drawEllipse(QPointF(cx - s * 0.08, cy - s * 0.08), s * 0.28, s * 0.28)
        p.drawLine(QPointF(cx + s * 0.13, cy + s * 0.13), QPointF(cx + s * 0.38, cy + s * 0.38))
    elif nome == 'mais':
        p.drawLine(QPointF(cx - s * 0.32, cy), QPointF(cx + s * 0.32, cy))
        p.drawLine(QPointF(cx, cy - s * 0.32), QPointF(cx, cy + s * 0.32))
    p.restore()


def icone(nome, cor, tam=16):
    px = QPixmap(tam * 2, tam * 2)
    px.setDevicePixelRatio(2)
    px.fill(Qt.transparent)
    p = QPainter(px)
    desenhar_simbolo(p, nome, QRectF(0, 0, tam, tam), cor)
    p.end()
    return QIcon(px)


def foto_de_arquivo(caminho, lado=512):
    """Imagem qualquer → JPEG quadrado (recorte central) em bytes."""
    img = QImage(caminho)
    if img.isNull():
        return None
    m = min(img.width(), img.height())
    img = img.copy((img.width() - m) // 2, (img.height() - m) // 2, m, m)
    if m > lado:
        img = img.scaled(lado, lado, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.convertToFormat(QImage.Format_RGB32).save(buf, 'JPEG', 88)
    return bytes(buf.data())


# ---------------------------------------------------------------- barra lateral
CHAVE, TIPO = Qt.UserRole, Qt.UserRole + 1


class DelegadoLateral(QStyledItemDelegate):
    def __init__(self, lista):
        super().__init__(lista)
        self.lista = lista

    def sizeHint(self, op, ind):
        return QSize(180, 26 if ind.data(TIPO) == 'cab' else 28)

    def paint(self, p, op, ind):
        c = self.lista.cores
        r = QRectF(op.rect)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        if ind.data(TIPO) == 'cab':
            p.setPen(c.sub)
            p.setFont(fonte(11, QFont.DemiBold))
            p.drawText(r.adjusted(18, 6, 0, 0), Qt.AlignLeft | Qt.AlignVCenter, ind.data(Qt.DisplayRole))
            p.restore()
            return
        sel = bool(op.state & QStyle.State_Selected)
        alvo = self.lista.alvo == ind.data(CHAVE)
        q = r.adjusted(10, 1, -10, -1)
        if alvo:
            p.setPen(QPen(AZUL, 2))
            p.setBrush(QColor(10, 132, 255, 40))
            p.drawRoundedRect(q.adjusted(1, 1, -1, -1), 6, 6)
        elif sel:
            p.setPen(Qt.NoPen)
            p.setBrush(c.sel_lateral)
            p.drawRoundedRect(q, 6, 6)
        simb = ind.data(Qt.UserRole + 2) or 'lista'
        desenhar_simbolo(p, simb, QRectF(q.left() + 8, q.center().y() - 8, 16, 16), AZUL, 1.4)
        p.setPen(c.texto)
        p.setFont(fonte(13))
        texto = ind.data(Qt.DisplayRole)
        p.drawText(q.adjusted(32, 0, -30, 0), Qt.AlignLeft | Qt.AlignVCenter,
                   QFontMetricsF(p.font()).elidedText(texto, Qt.ElideRight, q.width() - 64))
        n = ind.data(Qt.UserRole + 3)
        if n is not None:
            p.setPen(c.sub)
            p.setFont(fonte(12))
            p.drawText(q.adjusted(0, 0, -8, 0), Qt.AlignRight | Qt.AlignVCenter, str(n))
        p.restore()

    def updateEditorGeometry(self, ed, op, ind):
        ed.setGeometry(op.rect.adjusted(40, 2, -12, -2))


class Lateral(QListWidget):
    """Todos os Contatos, as listas inteligentes e as listas; recebe contatos e arquivos .vcf arrastados."""
    soltou_contatos = pyqtSignal(str, list)      # grupo, uids
    soltou_arquivos = pyqtSignal(str, list)      # chave ('' ou 'g:nome'), caminhos
    renomeou = pyqtSignal(str, str)

    def __init__(self):
        super().__init__()
        self.cores = Cores(False)
        self.alvo = None
        self.setItemDelegate(DelegadoLateral(self))
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DropOnly)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFocusPolicy(Qt.StrongFocus)
        self.itemChanged.connect(self._mudou)

    def montar(self, linhas, atual):
        """linhas: [(tipo, chave, texto, simbolo, contagem)]."""
        self.blockSignals(True)
        self.clear()
        for tipo, chave, texto, simb, n in linhas:
            it = QListWidgetItem(texto)
            it.setData(CHAVE, chave)
            it.setData(TIPO, tipo)
            it.setData(Qt.UserRole + 2, simb)
            it.setData(Qt.UserRole + 3, n)
            it.setData(Qt.UserRole + 4, texto)
            if tipo == 'cab':
                it.setFlags(Qt.NoItemFlags)
            elif chave.startswith('g:'):
                it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsEditable)
            self.addItem(it)
            if chave == atual:
                self.setCurrentItem(it)
        self.blockSignals(False)

    def item_de(self, chave):
        for i in range(self.count()):
            if self.item(i).data(CHAVE) == chave:
                return self.item(i)
        return None

    def _mudou(self, it):
        antigo, novo = it.data(Qt.UserRole + 4), it.text().strip()
        if it.data(CHAVE).startswith('g:') and novo and novo != antigo:
            self.renomeou.emit(antigo, novo)

    @staticmethod
    def _vcfs(md):
        return [u.toLocalFile() for u in md.urls() if u.isLocalFile() and
                u.toLocalFile().lower().endswith(('.vcf', '.vcard'))]

    def dragEnterEvent(self, e):
        md = e.mimeData()
        if md.hasFormat(MIME_CONTATOS) or self._vcfs(md):
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragMoveEvent(self, e):
        it = self.itemAt(e.pos())
        chave = it.data(CHAVE) if it else ''
        md = e.mimeData()
        ok = (md.hasFormat(MIME_CONTATOS) and chave.startswith('g:')) or \
             (not md.hasFormat(MIME_CONTATOS) and bool(self._vcfs(md)))
        novo = chave if ok and chave.startswith('g:') else None
        if novo != self.alvo:
            self.alvo = novo
            self.viewport().update()
        e.setDropAction(Qt.CopyAction)
        e.accept() if ok else e.ignore()

    def dragLeaveEvent(self, e):
        self.alvo = None
        self.viewport().update()

    def dropEvent(self, e):
        it = self.itemAt(e.pos())
        chave = it.data(CHAVE) if it else ''
        self.alvo = None
        self.viewport().update()
        md = e.mimeData()
        if md.hasFormat(MIME_CONTATOS):
            if chave.startswith('g:'):
                uids = bytes(md.data(MIME_CONTATOS)).decode().split('\n')
                self.soltou_contatos.emit(chave[2:], [u for u in uids if u])
        else:
            arqs = self._vcfs(md)
            if arqs:
                self.soltou_arquivos.emit(chave if chave.startswith('g:') else '', arqs)
        e.setDropAction(Qt.CopyAction)
        e.accept()


# ---------------------------------------------------------------- lista de nomes
class DelegadoLista(QStyledItemDelegate):
    def __init__(self, lista):
        super().__init__(lista)
        self.lista = lista

    def sizeHint(self, op, ind):
        return QSize(200, 30 if ind.data(TIPO) == 'cab' else 26)

    def paint(self, p, op, ind):
        c = self.lista.cores
        r = QRectF(op.rect)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        if ind.data(TIPO) == 'cab':
            p.setPen(c.sub)
            p.setFont(fonte(12, QFont.Bold))
            p.drawText(r.adjusted(18, 8, -10, -2), Qt.AlignLeft | Qt.AlignVCenter, ind.data(Qt.DisplayRole))
            p.setPen(QPen(c.linha, 1))
            p.drawLine(QPointF(r.left() + 16, r.bottom() - 0.5), QPointF(r.right() - 10, r.bottom() - 0.5))
            p.restore()
            return
        sel = bool(op.state & QStyle.State_Selected)
        q = r.adjusted(8, 1, -8, -1)
        cor_txt, cor_sub = c.texto, c.sub
        if sel:
            p.setPen(Qt.NoPen)
            if self.lista.hasFocus():
                p.setBrush(AZUL)
                cor_txt = cor_sub = QColor('#ffffff')
            else:
                p.setBrush(c.sel_fraca)
            p.drawRoundedRect(q, 5, 5)
        partes = ind.data(Qt.UserRole + 2) or [(ind.data(Qt.DisplayRole), False)]
        direita = ind.data(Qt.UserRole + 3) or ''
        meu = ind.data(Qt.UserRole + 4)
        x = q.left() + 10
        limite = q.right() - 10 - (QFontMetricsF(fonte(12)).horizontalAdvance(direita) + 8 if direita else 0) - \
            (20 if meu else 0)
        p.setPen(cor_txt)
        for i, (t, negrito) in enumerate(partes):
            f = fonte(13, QFont.Bold if negrito else QFont.Normal)
            fm = QFontMetricsF(f)
            t = (' ' if i else '') + t
            w = fm.horizontalAdvance(t)
            if x + w > limite:
                t = fm.elidedText(t, Qt.ElideRight, max(0, limite - x))
                w = limite - x
            p.setFont(f)
            p.drawText(QRectF(x, q.top(), max(0, w) + 2, q.height()), Qt.AlignLeft | Qt.AlignVCenter, t)
            x += w
        if meu:
            desenhar_simbolo(p, 'eu', QRectF(min(x + 6, limite + 4), q.center().y() - 7, 14, 14), cor_sub, 1.3)
        if direita:
            p.setPen(cor_sub if sel and self.lista.hasFocus() else AZUL if direita in ('hoje', 'amanhã') else cor_sub)
            p.setFont(fonte(12))
            p.drawText(q.adjusted(0, 0, -10, 0), Qt.AlignRight | Qt.AlignVCenter, direita)
        p.restore()


class ListaContatos(QListWidget):
    """Os nomes, com cabeçalhos A–Z; arrastar leva os cartões (para uma lista, ou como .vcf para fora)."""

    def __init__(self, janela):
        super().__init__()
        self.janela = janela
        self.cores = Cores(False)
        self.setItemDelegate(DelegadoLista(self))
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragOnly)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setUniformItemSizes(False)
        self._tmp = None

    def uids(self):
        return [it.data(CHAVE) for it in self.selectedItems() if it.data(TIPO) == 'contato']

    def focusInEvent(self, e):
        super().focusInEvent(e)
        self.viewport().update()

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.viewport().update()

    def mime_de(self, uids):
        loja = self.janela.loja
        md = QMimeData()
        md.setData(MIME_CONTATOS, '\n'.join(uids).encode())
        texto = loja.exportar(uids)
        md.setData('text/vcard', texto.encode())
        md.setText('\n'.join(D.nome_exibicao(loja.obter(u)) for u in uids if loja.obter(u)))
        if self._tmp is None:
            self._tmp = tempfile.mkdtemp(prefix='pomar-contatos-')
        if len(uids) == 1:
            nome = D.nome_exibicao(loja.obter(uids[0]))
        else:
            nome = f'{len(uids)} contatos'
        nome = re.sub(r'[/\\:*?"<>|]', '-', nome).strip() or 'Contato'
        caminho = os.path.join(self._tmp, nome + '.vcf')
        try:
            with open(caminho, 'w', encoding='utf-8', newline='') as f:
                f.write(texto)
            md.setUrls([QUrl.fromLocalFile(caminho)])
        except OSError:
            pass
        return md

    def startDrag(self, acoes):
        uids = self.uids()
        if not uids:
            return
        d = QDrag(self)
        d.setMimeData(self.mime_de(uids))
        loja = self.janela.loja
        texto = D.nome_exibicao(loja.obter(uids[0])) if len(uids) == 1 else f'{len(uids)} cartões'
        f = fonte(13, QFont.DemiBold)
        w = int(QFontMetricsF(f).horizontalAdvance(texto)) + 28
        px = QPixmap(w * 2, 26 * 2)
        px.setDevicePixelRatio(2)
        px.fill(Qt.transparent)
        p = QPainter(px)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(AZUL)
        p.drawRoundedRect(QRectF(0, 0, w, 26), 13, 13)
        p.setPen(QColor('white'))
        p.setFont(f)
        p.drawText(QRectF(0, 0, w, 26), Qt.AlignCenter, texto)
        p.end()
        d.setPixmap(px)
        d.setHotSpot(QPoint(14, 13))
        d.exec_(Qt.CopyAction)

    def __del__(self):
        if self._tmp:
            shutil.rmtree(self._tmp, ignore_errors=True)


# ---------------------------------------------------------------- cartão (ver)
class Ficha(QWidget):
    """O cartão para ver: foto, nome, botões de ação e os campos com rótulo (clicáveis)."""
    M, ROT, AV = 36, 112, 96

    def __init__(self, janela):
        super().__init__()
        self.setObjectName('ficha')
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.janela = janela
        self.cores = Cores(False)
        self.c = None
        self.meu = False
        self.sob = None
        self.setMouseTracking(True)
        self._linhas, self._acoes, self._largura = [], [], -1

    def definir(self, c, meu=False):
        self.c, self.meu, self.sob, self._largura = c, meu, None, -1
        self._montar()
        self.update()

    # ---------- geometria
    def acoes(self):
        c = self.c or {}
        return [('envelope', 'e-mail', bool(c.get('emails'))), ('telefone', 'telefone', bool(c.get('telefones'))),
                ('mapa', 'mapa', bool(c.get('enderecos'))), ('compartilhar', 'compartilhar', True)]

    def _montar(self):
        w = max(320, self.width())
        self._largura = w
        self._linhas, self._acoes = [], []
        if not self.c:
            self.setMinimumHeight(0)
            return
        c = self.c
        M, ROT = self.M, self.ROT
        y = 30 + self.AV + 18
        for i, (simb, texto, ok) in enumerate(self.acoes()):
            self._acoes.append((QRectF(M + i * 76, y, 60, 54), simb, texto, ok))
        y += 54 + 14
        self._sep = y
        y += 16
        fv = fonte(13)
        fm = QFontMetricsF(fv)
        larg_valor = min(w - M - ROT - 14 - M, 460)
        x_valor = M + ROT + 14

        def linha(campo, indice, rotulo, texto, acao=None):
            nonlocal y
            rr = fm.boundingRect(QRectF(0, 0, larg_valor, 10000), Qt.TextWordWrap, texto)
            h = max(20, rr.height()) + 8
            self._linhas.append(dict(campo=campo, indice=indice, rotulo=rotulo, texto=texto, acao=acao,
                                     r_rot=QRectF(M, y, ROT, 20), r_val=QRectF(x_valor, y + 1, larg_valor, h - 8),
                                     r=QRectF(M - 8, y - 3, ROT + 22 + larg_valor, h)))
            y += h

        for campo in ('telefones', 'emails'):
            for i, it in enumerate(c.get(campo, [])):
                linha(campo, i, it.get('rotulo') or 'outro', it['valor'], campo)
            if c.get(campo):
                y += 6
        if c.get('aniversario'):
            prox = D.proximo_aniversario(c)
            texto = D.texto_aniversario(c)
            linha('aniversario', 0, 'aniversário', texto, None)
            if prox and prox[0] <= 30:
                quando = 'hoje' if prox[0] == 0 else 'amanhã' if prox[0] == 1 else f'em {prox[0]} dias'
                self._linhas[-1]['nota'] = quando + (f' · faz {prox[2]} anos' if prox[2] else '')
            y += 6
        for i, it in enumerate(c.get('enderecos', [])):
            linha('enderecos', i, it.get('rotulo') or 'casa', D.texto_endereco(it), 'enderecos')
        if c.get('enderecos'):
            y += 6
        for i, it in enumerate(c.get('urls', [])):
            linha('urls', i, it.get('rotulo') or 'página inicial', it['valor'], 'urls')
        if c.get('urls'):
            y += 6
        if c.get('apelido'):
            linha('apelido', 0, 'apelido', c['apelido'])
        if c.get('notas'):
            y += 4
            linha('notas', 0, 'nota', c['notas'])
        if c.get('grupos'):
            linha('grupos', 0, 'listas', ', '.join(c['grupos']))
        self.setMinimumHeight(int(y + 30))

    def resizeEvent(self, e):
        if self.width() != self._largura:
            self._montar()
        super().resizeEvent(e)

    # ---------- desenho
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        k = self.cores
        if not self.c:
            return
        if self._largura != max(320, self.width()):
            self._montar()
        c, M = self.c, self.M
        p.drawPixmap(QPointF(M, 30), pixmap_avatar(c, self.AV))
        x = M + self.AV + 22
        nome = D.nome_exibicao(c, self.janela.sobrenome_primeiro())
        sub = []
        if not c.get('e_empresa'):
            if c.get('cargo') or c.get('departamento'):
                sub.append(' · '.join(x for x in (c.get('cargo'), c.get('departamento')) if x))
            if c.get('empresa'):
                sub.append(c['empresa'])
        fn = fonte(26, QFont.DemiBold)
        fm = QFontMetricsF(fn)
        h_total = fm.height() + 20 * len(sub) + (22 if self.meu else 0)
        y = 30 + (self.AV - h_total) / 2
        p.setFont(fn)
        p.setPen(k.texto)
        larg = self.width() - x - M
        p.drawText(QRectF(x, y, larg, fm.height()), Qt.AlignLeft | Qt.AlignVCenter,
                   fm.elidedText(nome, Qt.ElideRight, larg))
        y += fm.height() + 2
        p.setFont(fonte(14))
        p.setPen(k.sub)
        for s in sub:
            p.drawText(QRectF(x, y, larg, 20), Qt.AlignLeft | Qt.AlignVCenter,
                       QFontMetricsF(p.font()).elidedText(s, Qt.ElideRight, larg))
            y += 20
        if self.meu:
            f = fonte(11, QFont.DemiBold)
            w = QFontMetricsF(f).horizontalAdvance('Meu Cartão') + 16
            q = QRectF(x, y + 3, w, 18)
            p.setPen(Qt.NoPen)
            p.setBrush(k.acao)
            p.drawRoundedRect(q, 9, 9)
            p.setPen(k.sub)
            p.setFont(f)
            p.drawText(q, Qt.AlignCenter, 'Meu Cartão')
        # botões de ação
        for i, (r, simb, texto, ok) in enumerate(self._acoes):
            circ = QRectF(r.center().x() - 17, r.top(), 34, 34)
            sob = self.sob == ('acao', i)
            p.setPen(Qt.NoPen)
            p.setBrush(k.acao.darker(108 if not k.escuro else 85) if sob and ok else k.acao)
            p.drawEllipse(circ)
            cor = AZUL if ok else k.terc
            desenhar_simbolo(p, simb, circ.adjusted(9, 9, -9, -9), cor, 1.6)
            p.setPen(AZUL if ok else k.terc)
            p.setFont(fonte(11))
            p.drawText(QRectF(r.left() - 10, circ.bottom() + 3, r.width() + 20, 16), Qt.AlignHCenter | Qt.AlignTop,
                       texto)
        p.setPen(QPen(k.linha, 1))
        p.drawLine(QPointF(M, self._sep + 0.5), QPointF(self.width() - M, self._sep + 0.5))
        # campos
        for i, l in enumerate(self._linhas):
            sob = self.sob == ('linha', i)
            if sob:
                p.setPen(Qt.NoPen)
                p.setBrush(k.sel_fraca if k.escuro else QColor(0, 0, 0, 10))
                p.drawRoundedRect(l['r'], 6, 6)
            p.setPen(k.sub)
            p.setFont(fonte(12))
            p.drawText(l['r_rot'], Qt.AlignRight | Qt.AlignVCenter,
                       QFontMetricsF(p.font()).elidedText(l['rotulo'], Qt.ElideRight, self.ROT))
            p.setFont(fonte(13))
            p.setPen(AZUL if (l['acao'] and l['acao'] != 'telefones') else k.texto)
            p.drawText(l['r_val'], Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, l['texto'])
            if l.get('nota'):
                fm = QFontMetricsF(p.font())
                xn = l['r_val'].left() + fm.horizontalAdvance(l['texto']) + 10
                p.setPen(k.sub)
                p.setFont(fonte(12))
                p.drawText(QRectF(xn, l['r_val'].top(), 300, 18), Qt.AlignLeft | Qt.AlignVCenter, l['nota'])

    # ---------- mouse
    def _sob(self, pt):
        for i, (r, *_x, ok) in enumerate(self._acoes):
            if r.contains(pt) and ok:
                return ('acao', i)
        for i, l in enumerate(self._linhas):
            if l['r'].contains(pt):
                return ('linha', i)
        return None

    def mouseMoveEvent(self, e):
        s = self._sob(QPointF(e.pos()))
        if s != self.sob:
            self.sob = s
            ativo = s and (s[0] == 'acao' or self._linhas[s[1]]['acao'])
            self.setCursor(Qt.PointingHandCursor if ativo else Qt.ArrowCursor)
            self.update()

    def leaveEvent(self, e):
        self.sob = None
        self.update()

    def mouseReleaseEvent(self, e):
        pt = QPointF(e.pos())
        s = self._sob(pt)
        if not s:
            return
        if s[0] == 'acao':
            self.janela.acao_botao(self._acoes[s[1]][1], self.mapToGlobal(e.pos()))
            return
        l = self._linhas[s[1]]
        if e.button() == Qt.RightButton or l['r_rot'].adjusted(-8, -3, 4, 3).contains(pt) or not l['acao']:
            self.janela.menu_campo(l['campo'], l['indice'], self.mapToGlobal(e.pos()))
        else:
            self.janela.acao_campo(l['campo'], l['indice'])

    def contextMenuEvent(self, e):
        e.accept()


# ---------------------------------------------------------------- cartão (editar)
class BotaoRedondo(QAbstractButton):
    """⊖ vermelho ou ⊕ verde dos campos em edição."""

    def __init__(self, tipo, dica=''):
        super().__init__()
        self.tipo = tipo
        self.setFixedSize(18, 18)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(dica)
        self.setFocusPolicy(Qt.NoFocus)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor('#ff453a' if self.tipo == '-' else '#30d158'))
        if self.isDown():
            p.setBrush(p.brush().color().darker(115))
        p.drawEllipse(QRectF(1, 1, 16, 16))
        p.setPen(caneta('#ffffff', 2))
        p.drawLine(QPointF(5, 9), QPointF(13, 9))
        if self.tipo == '+':
            p.drawLine(QPointF(9, 5), QPointF(9, 13))


class AvatarEditavel(QAbstractButton):
    def __init__(self, tam=96):
        super().__init__()
        self.tam = tam
        self.c = {}
        self.setFixedSize(tam, tam)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip('Escolher ou remover a foto')

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.drawPixmap(0, 0, pixmap_avatar(self.c, self.tam))
        cam = QPainterPath()
        cam.addEllipse(QRectF(0, 0, self.tam, self.tam))
        p.setClipPath(cam)
        p.fillRect(QRectF(0, self.tam * 0.72, self.tam, self.tam), QColor(0, 0, 0, 120))
        p.setPen(QColor('white'))
        p.setFont(fonte(11, QFont.DemiBold))
        p.drawText(QRectF(0, self.tam * 0.72, self.tam, self.tam * 0.2), Qt.AlignCenter, 'editar')


class Editor(QWidget):
    """O cartão em edição: nome, empresa, foto e os campos com ⊖/⊕ e rótulos, como no Contatos."""
    OPCIONAIS = [('prefixo', 'Prefixo'), ('meio', 'Nome do Meio'), ('sufixo', 'Sufixo'), ('apelido', 'Apelido'),
                 ('cargo', 'Cargo'), ('departamento', 'Departamento')]

    def __init__(self, janela):
        super().__init__()
        self.setObjectName('editor')
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.janela = janela
        self.dados = D.novo_contato()
        self.mostrar = set()
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(36, 28, 36, 28)
        self.v.setSpacing(8)
        self.campos = {}

    def definir(self, c):
        self.dados = copy.deepcopy(c)
        self.mostrar = {k for k, _ in self.OPCIONAIS if c.get(k)}
        if c.get('aniversario'):
            self.mostrar.add('aniversario')
        self._construir()

    # ---------- construção
    def _limpar(self):
        def tirar(lay):
            while lay.count():
                it = lay.takeAt(0)
                if it.widget():
                    it.widget().hide()
                    it.widget().deleteLater()
                elif it.layout():
                    tirar(it.layout())
        tirar(self.v)

    def _linha_edit(self, texto, dica, nome=None, largura=None):
        e = QLineEdit(texto)
        e.setPlaceholderText(dica)
        if nome:
            e.setObjectName(nome)
        if largura:
            e.setFixedWidth(largura)
        return e

    def _construir(self, foco=None):
        self._limpar()
        d = self.dados
        self.campos = {'listas': {}}
        topo = QHBoxLayout()
        topo.setSpacing(20)
        self.avatar = AvatarEditavel()
        self.avatar.c = d
        self.avatar.clicked.connect(self._menu_foto)
        topo.addWidget(self.avatar, 0, Qt.AlignTop)
        nomes = QGridLayout()
        nomes.setHorizontalSpacing(8)
        nomes.setVerticalSpacing(6)
        lin = 0
        for k, dica in (('prefixo', 'Prefixo'),):
            if k in self.mostrar:
                self.campos[k] = self._linha_edit(d.get(k, ''), dica)
                nomes.addWidget(self.campos[k], lin, 0, 1, 2)
                lin += 1
        self.campos['nome'] = self._linha_edit(d.get('nome', ''), 'Nome', 'nomeGrande')
        self.campos['sobrenome'] = self._linha_edit(d.get('sobrenome', ''), 'Sobrenome', 'nomeGrande')
        nomes.addWidget(self.campos['nome'], lin, 0)
        nomes.addWidget(self.campos['sobrenome'], lin, 1)
        lin += 1
        for k, dica in (('meio', 'Nome do Meio'), ('sufixo', 'Sufixo'), ('apelido', 'Apelido'), ('cargo', 'Cargo'),
                        ('departamento', 'Departamento')):
            if k in self.mostrar:
                self.campos[k] = self._linha_edit(d.get(k, ''), dica)
                nomes.addWidget(self.campos[k], lin, 0, 1, 2)
                lin += 1
        self.campos['empresa'] = self._linha_edit(d.get('empresa', ''), 'Empresa')
        nomes.addWidget(self.campos['empresa'], lin, 0, 1, 2)
        lin += 1
        self.campos['e_empresa'] = QCheckBox('Empresa')
        self.campos['e_empresa'].setChecked(bool(d.get('e_empresa')))
        self.campos['e_empresa'].setToolTip('Mostrar como empresa (na lista e no cartão)')
        nomes.addWidget(self.campos['e_empresa'], lin, 0, 1, 2)
        topo.addLayout(nomes, 1)
        self.v.addLayout(topo)
        self.v.addSpacing(14)
        g = QGridLayout()
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(6)
        g.setColumnMinimumWidth(1, 110)
        g.setColumnStretch(2, 1)
        self.grade = g
        lin = 0
        for campo in ('telefones', 'emails', 'enderecos', 'urls'):
            self.campos['listas'][campo] = []
            for i, it in enumerate(d.get(campo, [])):
                lin = self._linha_item(g, lin, campo, i, it)
            lin = self._linha_mais(g, lin, f'adicionar {NOMES_CAMPO[campo]}', lambda _=0, c=campo: self.adicionar(c))
            g.setRowMinimumHeight(lin, 8)
            lin += 1
        if 'aniversario' in self.mostrar:
            menos = BotaoRedondo('-', 'Apagar o aniversário')
            menos.clicked.connect(lambda: self._tirar_opcional('aniversario'))
            g.addWidget(menos, lin, 0, Qt.AlignVCenter)
            r = QLabel('aniversário')
            r.setObjectName('rotuloFixo')
            r.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            g.addWidget(r, lin, 1)
            self.campos['aniversario'] = self._linha_edit(D.data_para_texto(d.get('aniversario', '')),
                                                          'dd/mm/aaaa (o ano é opcional)')
            self.campos['aniversario'].setFixedWidth(220)
            g.addWidget(self.campos['aniversario'], lin, 2, Qt.AlignLeft)
            lin += 1
        else:
            lin = self._linha_mais(g, lin, 'adicionar aniversário', lambda: self._por_opcional('aniversario'))
        g.setRowMinimumHeight(lin, 8)
        lin += 1
        r = QLabel('nota')
        r.setObjectName('rotuloFixo')
        r.setAlignment(Qt.AlignRight | Qt.AlignTop)
        g.addWidget(r, lin, 1)
        self.campos['notas'] = QPlainTextEdit(d.get('notas', ''))
        self.campos['notas'].setFixedHeight(84)
        self.campos['notas'].setTabChangesFocus(True)
        g.addWidget(self.campos['notas'], lin, 2)
        lin += 1
        self.v.addLayout(g)
        mais = QToolButton()
        mais.setObjectName('adicionarCampo')
        mais.setText('Adicionar Campo ▾')
        mais.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(mais)
        for k, t in self.OPCIONAIS:
            a = m.addAction(t, lambda k=k: self._por_opcional(k))
            a.setEnabled(k not in self.mostrar)
        m.addSeparator()
        m.addAction('Aniversário', lambda: self._por_opcional('aniversario')).setEnabled(
            'aniversario' not in self.mostrar)
        mais.setMenu(m)
        h = QHBoxLayout()
        h.setContentsMargins(118, 6, 0, 0)
        h.addWidget(mais)
        h.addStretch(1)
        self.v.addLayout(h)
        self.v.addStretch(1)
        alvo = foco or self.campos['nome']
        QTimer.singleShot(0, lambda: alvo.setFocus() if alvo and not alvo.isHidden() else None)

    def _botao_rotulo(self, campo, rotulo, ao_mudar):
        b = QPushButton(rotulo + ' ▾')
        b.setObjectName('rotulo')
        b.setFlat(True)
        b.setCursor(Qt.PointingHandCursor)
        b.setFixedWidth(110)
        b.setFocusPolicy(Qt.NoFocus)
        m = QMenu(b)
        for r in D.ROTULOS[campo]:
            m.addAction(r, lambda r=r: ao_mudar(r))
        m.addSeparator()
        m.addAction('Personalizado…', lambda: self._rotulo_personalizado(b, ao_mudar))
        b.setMenu(m)
        return b

    def _rotulo_personalizado(self, botao, ao_mudar):
        t, ok = QInputDialog.getText(self, 'Rótulo Personalizado', 'Rótulo:')
        if ok and t.strip():
            ao_mudar(t.strip())

    def _linha_item(self, g, lin, campo, i, it):
        menos = BotaoRedondo('-', f'Apagar este {NOMES_CAMPO[campo]}')
        menos.clicked.connect(lambda _=0, c=campo, i=i: self.remover(c, i))
        reg = {'rotulo': it.get('rotulo') or D.ROTULOS[campo][0]}

        def mudar(r, reg=reg):
            reg['rotulo'] = r
            reg['botao'].setText(r + ' ▾')
        b = self._botao_rotulo(campo, reg['rotulo'], mudar)
        reg['botao'] = b
        g.addWidget(menos, lin, 0, Qt.AlignTop | Qt.AlignHCenter)
        g.addWidget(b, lin, 1, Qt.AlignTop)
        if campo == 'enderecos':
            caixa = QGridLayout()
            caixa.setSpacing(6)
            reg['partes'] = {}
            for k, dica, linha, col, span in (('rua', 'Rua, número e complemento', 0, 0, 2),
                                               ('cidade', 'Cidade', 1, 0, 1), ('estado', 'Estado', 1, 1, 1),
                                               ('cep', 'CEP', 2, 0, 1), ('pais', 'País', 2, 1, 1)):
                e = self._linha_edit(it.get(k, ''), dica)
                reg['partes'][k] = e
                caixa.addWidget(e, linha, col, 1, span)
            g.addLayout(caixa, lin, 2)
        else:
            dica = {'telefones': 'Telefone', 'emails': 'E-mail', 'urls': 'URL'}[campo]
            e = self._linha_edit(it.get('valor', ''), dica)
            reg['valor'] = e
            g.addWidget(e, lin, 2)
        self.campos['listas'][campo].append(reg)
        return lin + 1

    def _linha_mais(self, g, lin, texto, f):
        mais = BotaoRedondo('+', texto)
        mais.clicked.connect(f)
        g.addWidget(mais, lin, 0, Qt.AlignVCenter | Qt.AlignHCenter)
        b = QToolButton()
        b.setObjectName('adicionar')
        b.setText(texto)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(f)
        g.addWidget(b, lin, 1, 1, 2, Qt.AlignLeft)
        return lin + 1

    # ---------- ações
    def coletar(self):
        """Copia os campos da tela para self.dados (sem validar)."""
        d = self.dados
        for k in ('prefixo', 'nome', 'meio', 'sobrenome', 'sufixo', 'apelido', 'empresa', 'cargo', 'departamento'):
            if k in self.campos:
                d[k] = self.campos[k].text().strip()
        d['e_empresa'] = self.campos['e_empresa'].isChecked()
        d['notas'] = self.campos['notas'].toPlainText().strip()
        for campo, regs in self.campos['listas'].items():
            itens = []
            for reg in regs:
                if campo == 'enderecos':
                    it = {'rotulo': reg['rotulo']}
                    it.update({k: e.text().strip() for k, e in reg['partes'].items()})
                else:
                    it = {'rotulo': reg['rotulo'], 'valor': reg['valor'].text().strip()}
                itens.append(it)
            d[campo] = itens
        if 'aniversario' in self.campos:
            d['_aniv_texto'] = self.campos['aniversario'].text()
        return d

    def adicionar(self, campo):
        self.coletar()
        usados = [x.get('rotulo') for x in self.dados[campo]]
        livres = [r for r in D.ROTULOS[campo] if r not in usados] or D.ROTULOS[campo]
        item = {'rotulo': livres[0]}
        if campo == 'enderecos':
            item.update({k: '' for k in D.PARTES_END})
            item['pais'] = 'Brasil'
        else:
            item['valor'] = ''
        self.dados[campo].append(item)
        self._reconstruir_mantendo(campo, len(self.dados[campo]) - 1)

    def remover(self, campo, i):
        self.coletar()
        if 0 <= i < len(self.dados[campo]):
            del self.dados[campo][i]
        self._reconstruir_mantendo()

    def _por_opcional(self, k):
        self.coletar()
        self.mostrar.add(k)
        self._reconstruir_mantendo(foco_chave=k)

    def _tirar_opcional(self, k):
        self.coletar()
        self.mostrar.discard(k)
        self.dados[k] = ''
        self.dados.pop('_aniv_texto', None)
        self._reconstruir_mantendo()

    def _reconstruir_mantendo(self, campo=None, indice=None, foco_chave=None):
        aniv = self.dados.pop('_aniv_texto', None)
        if aniv is not None:
            v = D.interpretar_data(aniv)
            self.dados['aniversario'] = v if v is not None else self.dados.get('aniversario', '')
        self._construir()
        alvo = None
        if campo:
            reg = self.campos['listas'][campo][indice]
            alvo = reg.get('valor') or reg['partes']['rua']
        elif foco_chave and foco_chave in self.campos:
            alvo = self.campos[foco_chave]
        if alvo:
            QTimer.singleShot(0, alvo.setFocus)

    def _menu_foto(self):
        m = QMenu(self)
        m.addAction('Escolher Foto…', self.escolher_foto)
        a = m.addAction('Remover Foto', self.remover_foto)
        a.setEnabled(bool(self.dados.get('foto')))
        m.exec_(self.avatar.mapToGlobal(QPoint(0, self.avatar.height())))

    def escolher_foto(self, caminho=None):
        if not caminho:
            caminho, _ = QFileDialog.getOpenFileName(self, 'Escolher Foto', os.path.expanduser('~/Imagens'),
                                                     'Imagens (*.png *.jpg *.jpeg *.webp *.bmp *.gif)')
        if caminho:
            b = foto_de_arquivo(caminho)
            if b:
                self.coletar()
                self.dados['foto'], self.dados['foto_tipo'] = b, 'JPEG'
                self.avatar.c = self.dados
                self.avatar.update()

    def remover_foto(self):
        self.dados['foto'], self.dados['foto_tipo'] = None, ''
        self.avatar.c = self.dados
        self.avatar.update()

    def valores(self):
        """O contato pronto para gravar, ou None se o aniversário for inválido (o campo fica vermelho)."""
        d = copy.deepcopy(self.coletar())
        texto = d.pop('_aniv_texto', None)
        if texto is not None:
            v = D.interpretar_data(texto)
            if v is None:
                e = self.campos['aniversario']
                e.setProperty('erro', True)
                e.style().unpolish(e)
                e.style().polish(e)
                e.setFocus()
                return None
            d['aniversario'] = v
        elif 'aniversario' not in self.mostrar:
            d['aniversario'] = ''
        for campo in D.CAMPOS_LISTA:
            if campo == 'enderecos':
                d[campo] = [x for x in d[campo] if any(x.get(k) for k in ('rua', 'cidade', 'estado', 'cep'))]
            else:
                d[campo] = [x for x in d[campo] if x.get('valor')]
        return d


# ---------------------------------------------------------------- avisos e diálogos
class Aviso(QLabel):
    """O balão "Copiado" que some sozinho."""

    def __init__(self, pai):
        super().__init__(pai)
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet('background: rgba(40,40,42,0.92); color: white; border-radius: 10px; '
                           'padding: 8px 16px; font-size: 13px;')
        self.hide()
        self.t = QTimer(self, singleShot=True, interval=1400)
        self.t.timeout.connect(self.hide)

    def mostrar(self, texto):
        self.setText(texto)
        self.adjustSize()
        pai = self.parentWidget()
        self.move((pai.width() - self.width()) // 2, pai.height() - self.height() - 60)
        self.raise_()
        self.show()
        self.t.start()


class LetrasGrandes(QWidget):
    """Mostrar em Letras Grandes: o número no meio da tela, bem grande. Clique ou Esc fecha."""

    def __init__(self, texto):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.texto = texto
        tela = QApplication.primaryScreen().availableGeometry()
        f = fonte(min(140, tela.width() / max(6, len(texto)) * 1.5), QFont.DemiBold)
        self.f = f
        w = min(tela.width() - 40, int(QFontMetricsF(f).horizontalAdvance(texto)) + 80)
        h = int(QFontMetricsF(f).height()) + 60
        self.setGeometry(tela.center().x() - w // 2, tela.center().y() - h // 2, w, h)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 200))
        p.drawRoundedRect(QRectF(self.rect()), 24, 24)
        p.setPen(QColor('white'))
        p.setFont(self.f)
        p.drawText(QRectF(self.rect()), Qt.AlignCenter, self.texto)

    def mousePressEvent(self, e):
        self.close()

    def keyPressEvent(self, e):
        self.close()


class DialogoDuplicados(QDialog):
    def __init__(self, pai, loja, grupos):
        super().__init__(pai)
        self.setWindowTitle('Procurar Duplicados')
        self.setMinimumWidth(420)
        v = QVBoxLayout(self)
        v.setContentsMargins(20, 18, 20, 16)
        n = sum(len(g) for g in grupos)
        t = QLabel(f'<b>Foram encontrados {n} cartões duplicados.</b>')
        v.addWidget(t)
        s = QLabel('Deseja combiná-los? Os telefones, e-mails, endereços e notas de cada grupo vão para um só cartão.')
        s.setObjectName('subtitulo')
        s.setWordWrap(True)
        v.addWidget(s)
        self.lista = QListWidget()
        for g in grupos:
            c = loja.obter(g[0])
            it = QListWidgetItem(f'{D.nome_exibicao(c)} — {len(g)} cartões')
            it.setData(Qt.UserRole, g)
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked)
            self.lista.addItem(it)
        self.lista.setMaximumHeight(220)
        v.addWidget(self.lista)
        h = QHBoxLayout()
        h.addStretch(1)
        cancelar = QPushButton('Cancelar')
        cancelar.clicked.connect(self.reject)
        ok = QPushButton('Combinar')
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        h.addWidget(cancelar)
        h.addWidget(ok)
        v.addLayout(h)

    def escolhidos(self):
        return [self.lista.item(i).data(Qt.UserRole) for i in range(self.lista.count())
                if self.lista.item(i).checkState() == Qt.Checked]


# ---------------------------------------------------------------- janela
class Contatos(QMainWindow):
    def __init__(self, loja=None):
        super().__init__()
        self.setWindowTitle(NOME)
        self.loja = loja or D.Loja()
        self.cfg = self._ler_cfg()
        self.escuro = None
        self.atual = 'todos'            # 'todos', 'aniversarios', 'ultima', 'g:<lista>'
        self.uid = None                 # cartão mostrado
        self.editando = False
        self.novo = None                # contato novo ainda não gravado
        self.desfazer_pilha = []
        self.setAcceptDrops(True)
        central = QWidget()
        central.setObjectName('central')
        self.setCentralWidget(central)
        fora = QHBoxLayout(central)
        fora.setContentsMargins(0, 0, 0, 0)
        self.divisor = QSplitter(Qt.Horizontal)
        self.divisor.setHandleWidth(1)
        self.divisor.setChildrenCollapsible(False)
        fora.addWidget(self.divisor)
        # lateral
        self.col_lateral = QWidget()
        self.col_lateral.setObjectName('lateral')
        self.col_lateral.setAttribute(Qt.WA_StyledBackground, True)
        lv = QVBoxLayout(self.col_lateral)
        lv.setContentsMargins(0, 10, 0, 6)
        self.lateral = Lateral()
        self.lateral.currentItemChanged.connect(self._lateral_mudou)
        self.lateral.soltou_contatos.connect(self._soltou_contatos)
        self.lateral.soltou_arquivos.connect(self._soltou_arquivos)
        self.lateral.renomeou.connect(self._renomear_lista)
        self.lateral.setContextMenuPolicy(Qt.CustomContextMenu)
        self.lateral.customContextMenuRequested.connect(self._menu_lateral)
        self.lateral.itemDoubleClicked.connect(lambda it: it.data(CHAVE).startswith('g:') and
                                               self.lateral.editItem(it))
        lv.addWidget(self.lateral)
        self.divisor.addWidget(self.col_lateral)
        # lista
        self.col_lista = QWidget()
        self.col_lista.setObjectName('colLista')
        self.col_lista.setAttribute(Qt.WA_StyledBackground, True)
        cl = QVBoxLayout(self.col_lista)
        cl.setContentsMargins(0, 10, 0, 6)
        cl.setSpacing(6)
        self.busca = QLineEdit()
        self.busca.setObjectName('busca')
        self.busca.setPlaceholderText('Buscar')
        self.busca.setClearButtonEnabled(True)
        self.a_lupa = self.busca.addAction(icone('lupa', '#8e8e93', 14), QLineEdit.LeadingPosition)
        self.busca.textChanged.connect(lambda *_: self.atualizar_lista())
        self.busca.returnPressed.connect(self._primeiro)
        self.busca.installEventFilter(self)
        hb = QHBoxLayout()
        hb.setContentsMargins(12, 0, 12, 2)
        hb.addWidget(self.busca)
        cl.addLayout(hb)
        self.lista = ListaContatos(self)
        self.lista.itemSelectionChanged.connect(self._selecao_mudou)
        self.lista.setContextMenuPolicy(Qt.CustomContextMenu)
        self.lista.customContextMenuRequested.connect(self._menu_lista)
        self.lista.itemDoubleClicked.connect(lambda it: it.data(TIPO) == 'contato' and self.editar())
        cl.addWidget(self.lista, 1)
        self.contagem = QLabel()
        self.contagem.setObjectName('contagem')
        self.contagem.setAlignment(Qt.AlignCenter)
        cl.addWidget(self.contagem)
        self.divisor.addWidget(self.col_lista)
        # cartão
        self.col_cartao = QWidget()
        self.col_cartao.setObjectName('colCartao')
        self.col_cartao.setAttribute(Qt.WA_StyledBackground, True)
        cc = QVBoxLayout(self.col_cartao)
        cc.setContentsMargins(0, 0, 0, 0)
        cc.setSpacing(0)
        self.pilha = QStackedWidget()
        self.vazio = QLabel('Nenhum Cartão Selecionado')
        self.vazio.setObjectName('vazio')
        self.vazio.setAlignment(Qt.AlignCenter)
        self.ficha = Ficha(self)
        self.rolo_ficha = QScrollArea()
        self.rolo_ficha.setWidgetResizable(True)
        self.rolo_ficha.setWidget(self.ficha)
        self.rolo_ficha.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.editor = Editor(self)
        self.rolo_editor = QScrollArea()
        self.rolo_editor.setWidgetResizable(True)
        self.rolo_editor.setWidget(self.editor)
        self.rolo_editor.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        for w in (self.vazio, self.rolo_ficha, self.rolo_editor):
            self.pilha.addWidget(w)
        cc.addWidget(self.pilha, 1)
        rod = QWidget()
        rod.setObjectName('rodape')
        rod.setAttribute(Qt.WA_StyledBackground, True)
        rod.setFixedHeight(46)
        rh = QHBoxLayout(rod)
        rh.setContentsMargins(16, 0, 16, 0)
        self.b_mais = QPushButton('+')
        self.b_mais.setObjectName('rodapeBotao')
        self.b_mais.setToolTip('Novo contato ou nova lista')
        self.b_mais.setFixedWidth(36)
        self.b_mais.clicked.connect(self._menu_mais)
        rh.addWidget(self.b_mais)
        rh.addStretch(1)
        self.b_editar = QPushButton('Editar')
        self.b_editar.setObjectName('rodapeBotao')
        self.b_editar.setToolTip('Editar o cartão (⌘L)')
        self.b_editar.clicked.connect(self.editar)
        rh.addWidget(self.b_editar)
        self.b_compartilhar = QPushButton()
        self.b_compartilhar.setObjectName('rodapeBotao')
        self.b_compartilhar.setToolTip('Compartilhar (exportar vCard)')
        self.b_compartilhar.setFixedWidth(40)
        self.b_compartilhar.clicked.connect(lambda: self.acao_botao('compartilhar', None))
        rh.addWidget(self.b_compartilhar)
        cc.addWidget(rod)
        self.divisor.addWidget(self.col_cartao)
        self.divisor.setStretchFactor(0, 0)
        self.divisor.setStretchFactor(1, 0)
        self.divisor.setStretchFactor(2, 1)
        self.aviso = Aviso(self)
        self._menus()
        tam = self.cfg.get('tamanho') or [1040, 680]
        self.resize(int(tam[0]), int(tam[1]))
        self.setMinimumSize(760, 480)
        self.divisor.setSizes(self.cfg.get('divisor') or [210, 270, 560])
        self.col_lateral.setVisible(self.cfg.get('lateral', True))
        self._aparencia()
        self.atualizar_lateral()
        self.atualizar_lista()
        self.vigia = QFileSystemWatcher(self)
        self._vigiar()
        self.vigia.fileChanged.connect(lambda *_: (self._vigiar(), QTimer.singleShot(150, self._aparencia)))
        self.vigia.directoryChanged.connect(lambda *_: (self._vigiar(), QTimer.singleShot(150, self._aparencia)))
        self.vigia_dados = QFileSystemWatcher([self.loja.pasta], self)
        self.vigia_dados.directoryChanged.connect(lambda *_: QTimer.singleShot(400, self._recarregar))

    # ---------- configuração
    def _ler_cfg(self):
        try:
            with open(CONFIG, encoding='utf-8') as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def salvar_cfg(self):
        self.cfg.update(lateral=self.col_lateral.isVisibleTo(self), tamanho=[self.width(), self.height()],
                        divisor=self.divisor.sizes())
        try:
            os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
            with open(CONFIG + '.tmp', 'w', encoding='utf-8') as f:
                json.dump(self.cfg, f)
            os.replace(CONFIG + '.tmp', CONFIG)
        except OSError:
            pass

    def por_sobrenome(self):
        return self.cfg.get('ordem', 'sobrenome') == 'sobrenome'

    def sobrenome_primeiro(self):
        return self.cfg.get('exibir', 'nome') == 'sobrenome'

    def _vigiar(self):
        for p in (APARENCIA, os.path.dirname(APARENCIA)):
            if os.path.exists(p) and p not in self.vigia.files() + self.vigia.directories():
                self.vigia.addPath(p)

    def _recarregar(self):
        if not self.editando and self.loja.recarregar_se_mudou():
            self.atualizar_lateral()
            self.atualizar_lista()

    # ---------- aparência
    def _aparencia(self):
        escuro = tema_escuro()
        if escuro == self.escuro:
            return
        self.escuro = escuro
        c = Cores(escuro)
        QApplication.instance().setPalette(paleta(escuro))
        for w in (self.lateral, self.lista, self.ficha):
            w.cores = c
        self.setStyleSheet(css(escuro))
        self.b_compartilhar.setIcon(icone('compartilhar', c.texto.name(), 16))
        self.a_lupa.setIcon(icone('lupa', c.sub.name(), 14))
        for w in (self.lateral.viewport(), self.lista.viewport(), self.ficha):
            w.update()

    def changeEvent(self, e):
        if e.type() == QEvent.ApplicationPaletteChange and not getattr(self, '_pintando', False):
            self._pintando = True
            esc, self.escuro = self.escuro, None
            self._aparencia() if tema_escuro() != esc else setattr(self, 'escuro', esc)
            self._pintando = False
        super().changeEvent(e)

    # ---------- menus
    def _acao(self, menu, texto, f, atalho=None, contexto=Qt.WindowShortcut, marcavel=False):
        a = QAction(texto, self)
        if atalho:
            a.setShortcuts([QKeySequence(x) for x in atalho] if isinstance(atalho, list) else [QKeySequence(atalho)])
            a.setShortcutContext(contexto)
        a.setCheckable(marcavel)
        a.triggered.connect(lambda *_: f())
        menu.addAction(a)
        return a

    def _menus(self):
        b = self.menuBar()
        m = b.addMenu('Arquivo')
        self.a_novo = self._acao(m, 'Novo Contato', self.novo_contato, 'Ctrl+N')
        self.a_nova_lista = self._acao(m, 'Nova Lista', self.nova_lista, 'Ctrl+Shift+N')
        self._acao(m, 'Nova Lista com os Selecionados', lambda: self.nova_lista(self.lista.uids()))
        m.addSeparator()
        self._acao(m, 'Importar…', self.importar_dialogo, 'Ctrl+O')
        exp = m.addMenu('Exportar')
        self._acao(exp, 'Exportar vCard…', self.exportar_selecionados, 'Ctrl+Shift+E')
        self._acao(exp, 'Exportar Todos os Contatos…', lambda: self.exportar(None))
        m.addSeparator()
        self._acao(m, 'Fechar', self.close, 'Ctrl+W')
        m = b.addMenu('Editar')
        self.a_desfazer = self._acao(m, 'Desfazer', self.desfazer, 'Ctrl+Z')
        m.addSeparator()
        self._acao(m, 'Selecionar Tudo', self._selecionar_tudo, 'Ctrl+A', Qt.WidgetWithChildrenShortcut)
        self.a_apagar = self._acao(m, 'Apagar Cartão…', self.apagar_selecionados, 'Ctrl+Backspace')
        # ⌫ e Delete sozinhos só na lista (nos campos de texto continuam apagando letras)
        self.a_apagar_tecla = QAction(self)
        self.a_apagar_tecla.setShortcuts([QKeySequence('Backspace'), QKeySequence('Delete')])
        self.a_apagar_tecla.setShortcutContext(Qt.WidgetWithChildrenShortcut)
        self.a_apagar_tecla.triggered.connect(lambda *_: self.apagar_selecionados())
        self.lista.addAction(self.a_apagar_tecla)
        m.addSeparator()
        self._acao(m, 'Buscar', self.focar_busca, 'Ctrl+F')
        m = b.addMenu('Cartão')
        self.a_editar = self._acao(m, 'Editar Cartão', self.editar, 'Ctrl+L')
        m.addSeparator()
        self.a_ir_meu = self._acao(m, 'Ir para Meu Cartão', self.ir_meu_cartao, 'Ctrl+Shift+M')
        self.a_meu = self._acao(m, 'Tornar Este o Meu Cartão', self.tornar_meu_cartao)
        m.addSeparator()
        self._acao(m, 'Procurar Duplicados…', self.procurar_duplicados)
        self.a_combinar = self._acao(m, 'Combinar Cartões Selecionados', self.combinar_selecionados,
                                     'Ctrl+Shift+|')
        m.addSeparator()
        self.m_adicionar = m.addMenu('Adicionar à Lista')
        self.m_adicionar.aboutToShow.connect(lambda: self._preencher_adicionar(self.m_adicionar))
        self.a_remover_lista = self._acao(m, 'Remover da Lista', self.remover_da_lista)
        m.addSeparator()
        self._acao(m, 'Mostrar no Mapa', lambda: self.acao_botao('mapa', None))
        self._acao(m, 'Enviar E-mail', lambda: self.acao_botao('envelope', None))
        m = b.addMenu('Visualizar')
        self.a_lateral = self._acao(m, 'Mostrar Listas', self.alternar_lateral, 'Ctrl+Meta+S', marcavel=True)
        m.addSeparator()
        ordem = m.addMenu('Ordenar por')
        self.a_ord_sobrenome = self._acao(ordem, 'Sobrenome', lambda: self.definir('ordem', 'sobrenome'),
                                          marcavel=True)
        self.a_ord_nome = self._acao(ordem, 'Nome', lambda: self.definir('ordem', 'nome'), marcavel=True)
        exibir = m.addMenu('Mostrar Nome')
        self.a_exib_nome = self._acao(exibir, 'Nome antes do Sobrenome', lambda: self.definir('exibir', 'nome'),
                                      marcavel=True)
        self.a_exib_sobrenome = self._acao(exibir, 'Sobrenome antes do Nome',
                                           lambda: self.definir('exibir', 'sobrenome'), marcavel=True)
        m.addSeparator()
        self._acao(m, 'Todos os Contatos', lambda: self.escolher('todos'), 'Ctrl+1')
        self._acao(m, 'Aniversários', lambda: self.escolher('aniversarios'), 'Ctrl+2')
        self._marcar_menus()

    def _marcar_menus(self):
        self.a_lateral.setChecked(self.col_lateral.isVisibleTo(self) if self.isVisible() else
                                  self.cfg.get('lateral', True))
        self.a_ord_sobrenome.setChecked(self.por_sobrenome())
        self.a_ord_nome.setChecked(not self.por_sobrenome())
        self.a_exib_nome.setChecked(not self.sobrenome_primeiro())
        self.a_exib_sobrenome.setChecked(self.sobrenome_primeiro())

    def definir(self, k, v):
        self.cfg[k] = v
        self._marcar_menus()
        self.atualizar_lista()
        self.salvar_cfg()

    def alternar_lateral(self):
        self.col_lateral.setVisible(not self.col_lateral.isVisibleTo(self))
        self._marcar_menus()

    def _preencher_adicionar(self, menu):
        menu.clear()
        uids = self.lista.uids()
        gs = self.loja.grupos()
        for g in gs:
            menu.addAction(g, lambda g=g: self.adicionar_a_lista(g, uids)).setEnabled(bool(uids))
        if gs:
            menu.addSeparator()
        menu.addAction('Nova Lista…', lambda: self.nova_lista(uids))

    # ---------- lateral
    def linhas_lateral(self):
        aniv = len(self.loja.aniversarios())
        linhas = [('item', 'todos', 'Todos os Contatos', 'pessoas', len(self.loja)),
                  ('cab', 'h:inteligentes', 'Listas Inteligentes', None, None),
                  ('item', 'aniversarios', 'Aniversários', 'presente', aniv)]
        ult = self.loja.ultima_importacao()
        if ult:
            linhas.append(('item', 'ultima', 'Última Importação', 'engrenagem', len(ult)))
        gs = self.loja.grupos()
        linhas.append(('cab', 'h:listas', 'Listas', None, None))
        for g in gs:
            linhas.append(('item', 'g:' + g, g, 'lista', len(self.loja.membros(g))))
        return linhas

    def atualizar_lateral(self):
        linhas = self.linhas_lateral()
        if not any(l[1] == self.atual for l in linhas):
            self.atual = 'todos'
        self.lateral.montar(linhas, self.atual)

    def _lateral_mudou(self, it, _ant=None):
        if it is None or it.data(TIPO) == 'cab':
            return
        if self.editando and not self.concluir_edicao():
            return
        self.atual = it.data(CHAVE)
        self.atualizar_lista(manter=False)

    def escolher(self, chave):
        it = self.lateral.item_de(chave)
        if it:
            self.lateral.setCurrentItem(it)
        if self.atual != chave:
            self.atual = chave
            self.atualizar_lista(manter=False)

    def _menu_lateral(self, pos):
        it = self.lateral.itemAt(pos)
        chave = it.data(CHAVE) if it else ''
        m = macmenu.Menu('', self) if macmenu else QMenu(self)
        if chave.startswith('g:'):
            g = chave[2:]
            m.addAction('Renomear Lista', lambda: self.lateral.editItem(it))
            m.addAction('Exportar Lista…', lambda: self.exportar([c['uid'] for c in self.loja.membros(g)], g))
            m.addSeparator()
            m.addAction('Apagar Lista…', lambda: self.apagar_lista(g))
        else:
            m.addAction('Nova Lista', self.nova_lista)
            m.addAction('Exportar Todos os Contatos…', lambda: self.exportar(None))
        m.exec_(self.lateral.viewport().mapToGlobal(pos))

    def nova_lista(self, uids=None):
        nome = self.loja.criar_grupo('Nova Lista')
        if uids:
            self.loja.adicionar_ao_grupo(nome, uids)
        self.atual = 'g:' + nome
        self.atualizar_lateral()
        self.atualizar_lista(manter=False)
        it = self.lateral.item_de('g:' + nome)
        if it and self.isVisible():
            self.lateral.editItem(it)
        return nome

    def _renomear_lista(self, antigo, novo):
        if self.loja.renomear_grupo(antigo, novo):
            if self.atual == 'g:' + antigo:
                self.atual = 'g:' + novo
        QTimer.singleShot(0, self.atualizar_lateral)

    def apagar_lista(self, g):
        r = self.perguntar('Apagar Lista', f'Deseja apagar a lista "{g}"?',
                           'Os contatos continuam em Todos os Contatos.', ['Apagar', 'Cancelar'])
        if r != 'Apagar':
            return False
        self.loja.apagar_grupo(g)
        if self.atual == 'g:' + g:
            self.atual = 'todos'
        self.atualizar_lateral()
        self.atualizar_lista(manter=False)
        return True

    def adicionar_a_lista(self, g, uids):
        n = self.loja.adicionar_ao_grupo(g, uids)
        self.atualizar_lateral()
        if n:
            self.aviso.mostrar(f'{"Adicionado" if n == 1 else f"{n} adicionados"} a "{g}"')
        return n

    def _soltou_contatos(self, g, uids):
        self.adicionar_a_lista(g, uids)

    def _soltou_arquivos(self, chave, arqs):
        self.importar_arquivos(arqs, grupo=chave[2:] if chave.startswith('g:') else None)

    def remover_da_lista(self):
        if not self.atual.startswith('g:'):
            return
        g = self.atual[2:]
        self.loja.remover_do_grupo(g, self.lista.uids())
        self.atualizar_lateral()
        self.atualizar_lista()

    # ---------- lista
    def contatos_visiveis(self):
        """[(contato, texto à direita)] da lista/busca atual, já na ordem."""
        t = self.busca.text()
        ps = self.por_sobrenome()
        if self.atual == 'aniversarios':
            r = []
            for dias, quando, idade, c in self.loja.aniversarios():
                if D.combina(c, t):
                    txt = 'hoje' if dias == 0 else 'amanhã' if dias == 1 else \
                        f'{quando.day} de {D.MESES[quando.month - 1][:3]}.'
                    r.append((c, txt))
            return r
        if self.atual == 'ultima':
            ult = set(self.loja.ultima_importacao())
            return [(c, '') for c in self.loja.buscar(t, por_sobrenome=ps) if c['uid'] in ult]
        grupo = self.atual[2:] if self.atual.startswith('g:') else None
        return [(c, '') for c in self.loja.buscar(t, grupo, por_sobrenome=ps)]

    def _partes_nome(self, c):
        """[(texto, negrito)]: a parte pela qual a lista está ordenada vai em negrito, como no Mac."""
        if (c.get('e_empresa') and c.get('empresa')) or not (c.get('nome') or c.get('sobrenome')):
            return [(D.nome_exibicao(c), True)]
        n = ' '.join(x for x in (c.get('nome'), c.get('meio')) if x)
        s = c.get('sobrenome', '')
        neg_s = self.por_sobrenome() or not n
        if self.sobrenome_primeiro() and n and s:
            return [(s + ',', neg_s), (n, not neg_s)]
        return [(x, ng) for x, ng in ((n, not neg_s), (s, neg_s)) if x]

    def atualizar_lista(self, manter=True):
        alvo = self.uid if manter else None
        sel = set(self.lista.uids()) if manter else set()
        itens = self.contatos_visiveis()
        meu = self.loja.meu_cartao()
        self.lista.blockSignals(True)
        self.lista.clear()
        ultimo = None
        ps = self.por_sobrenome()
        for c, direita in itens:
            if self.atual == 'aniversarios':
                p = D.proximo_aniversario(c)
                cab = D.MESES[p[1].month - 1].capitalize() if p else ''
            else:
                cab = D.letra(c, ps)
            if cab != ultimo and not self.busca.text():
                h = QListWidgetItem(cab)
                h.setData(TIPO, 'cab')
                h.setFlags(Qt.NoItemFlags)
                self.lista.addItem(h)
                ultimo = cab
            it = QListWidgetItem(D.nome_exibicao(c, self.sobrenome_primeiro()))
            it.setData(CHAVE, c['uid'])
            it.setData(TIPO, 'contato')
            it.setData(Qt.UserRole + 2, self._partes_nome(c))
            it.setData(Qt.UserRole + 3, direita)
            it.setData(Qt.UserRole + 4, c['uid'] == meu)
            self.lista.addItem(it)
            if c['uid'] in sel or c['uid'] == alvo:
                it.setSelected(True)
                if c['uid'] == alvo:
                    self.lista.setCurrentItem(it, QItemSelectionModelNoUpdate())
        self.lista.blockSignals(False)
        n = len(itens)
        self.contagem.setText(f'{n} cartão' if n == 1 else f'{n} cartões')
        if not self.lista.uids():
            primeiro = self._primeiro_item()
            if primeiro is not None and not self.busca.text():
                primeiro.setSelected(True)
                self.lista.setCurrentItem(primeiro, QItemSelectionModelNoUpdate())
        self._selecao_mudou()

    def _primeiro_item(self):
        for i in range(self.lista.count()):
            if self.lista.item(i).data(TIPO) == 'contato':
                return self.lista.item(i)
        return None

    def _primeiro(self):
        it = self._primeiro_item()
        if it:
            self.lista.clearSelection()
            it.setSelected(True)
            self.lista.setCurrentItem(it)
            self.lista.setFocus()

    def _selecionar_tudo(self):
        if self.busca.hasFocus():
            self.busca.selectAll()
            return
        for i in range(self.lista.count()):
            if self.lista.item(i).data(TIPO) == 'contato':
                self.lista.item(i).setSelected(True)

    def selecionar(self, uid):
        for i in range(self.lista.count()):
            it = self.lista.item(i)
            if it.data(CHAVE) == uid and it.data(TIPO) == 'contato':
                self.lista.clearSelection()
                it.setSelected(True)
                self.lista.setCurrentItem(it)
                self.lista.scrollToItem(it)
                return True
        return False

    def _selecao_mudou(self):
        if self.editando:
            return
        uids = self.lista.uids()
        self.uid = uids[0] if len(uids) == 1 else (self.lista.currentItem().data(CHAVE) if
                                                    self.lista.currentItem() and len(uids) > 1 and
                                                    self.lista.currentItem().data(TIPO) == 'contato' else
                                                    (uids[0] if uids else None))
        self.mostrar_cartao()

    def mostrar_cartao(self):
        c = self.loja.obter(self.uid) if self.uid else None
        n = len(self.lista.uids())
        if n > 1:
            self.vazio.setText(f'{n} Cartões Selecionados')
            self.pilha.setCurrentWidget(self.vazio)
        elif c:
            self.ficha.definir(c, c['uid'] == self.loja.meu_cartao())
            self.pilha.setCurrentWidget(self.rolo_ficha)
        else:
            self.vazio.setText('Nenhum Cartão Selecionado' if len(self.loja) else 'Nenhum Cartão')
            self.pilha.setCurrentWidget(self.vazio)
        self.b_editar.setEnabled(bool(c) and n <= 1)
        self.b_compartilhar.setEnabled(n >= 1)
        self.a_editar.setEnabled(bool(c))
        self.a_apagar.setEnabled(n >= 1)
        self.a_combinar.setEnabled(n > 1)
        self.a_meu.setEnabled(bool(c))
        self.a_remover_lista.setEnabled(self.atual.startswith('g:') and n >= 1)

    def _menu_lista(self, pos):
        it = self.lista.itemAt(pos)
        if it is None or it.data(TIPO) != 'contato':
            return
        if not it.isSelected():
            self.lista.clearSelection()
            it.setSelected(True)
            self.lista.setCurrentItem(it)
        uids = self.lista.uids()
        m = macmenu.Menu('', self) if macmenu else QMenu(self)
        if len(uids) == 1:
            m.addAction('Editar Cartão', self.editar)
            m.addAction('Tornar Este o Meu Cartão', self.tornar_meu_cartao)
            m.addSeparator()
        sub = m.addMenu('Adicionar à Lista')
        self._preencher_adicionar(sub)
        if self.atual.startswith('g:'):
            m.addAction(f'Remover de "{self.atual[2:]}"', self.remover_da_lista)
        m.addSeparator()
        m.addAction('Exportar vCard…', self.exportar_selecionados)
        if len(uids) > 1:
            m.addAction('Combinar Cartões Selecionados', self.combinar_selecionados)
        m.addSeparator()
        m.addAction('Apagar Cartão…' if len(uids) == 1 else f'Apagar {len(uids)} Cartões…',
                    self.apagar_selecionados)
        m.exec_(self.lista.viewport().mapToGlobal(pos))

    def _menu_mais(self):
        m = QMenu(self)
        m.addAction('Novo Contato', self.novo_contato)
        m.addAction('Nova Lista', self.nova_lista)
        m.exec_(self.b_mais.mapToGlobal(QPoint(0, -m.sizeHint().height() - 4)))

    def focar_busca(self):
        if self.editando and not self.concluir_edicao():
            return
        self.busca.setFocus()
        self.busca.selectAll()

    def eventFilter(self, obj, e):
        if obj is self.busca and e.type() == QEvent.KeyPress and e.key() == Qt.Key_Down:
            self._primeiro()
            return True
        return super().eventFilter(obj, e)

    # ---------- edição
    def editar(self):
        """⌘L: entra na edição; se já estiver editando, conclui (como o botão Concluído)."""
        if self.editando:
            return self.concluir_edicao()
        c = self.loja.obter(self.uid) if self.uid else None
        if not c or len(self.lista.uids()) > 1:
            return False
        self._entrar_edicao(c)
        return True

    def _entrar_edicao(self, c):
        self.editando = True
        self.editor.definir(c)
        self.pilha.setCurrentWidget(self.rolo_editor)
        self.b_editar.setText('Concluído')
        self.b_editar.setProperty('principal', True)
        self.b_editar.setEnabled(True)
        self.b_editar.style().unpolish(self.b_editar)
        self.b_editar.style().polish(self.b_editar)
        self.a_apagar.setEnabled(False)
        self.a_apagar_tecla.setEnabled(False)

    def _sair_edicao(self):
        self.editando = False
        self.novo = None
        self.b_editar.setText('Editar')
        self.b_editar.setProperty('principal', False)
        self.b_editar.style().unpolish(self.b_editar)
        self.b_editar.style().polish(self.b_editar)
        self.a_apagar_tecla.setEnabled(True)

    def novo_contato(self):
        if self.editando and not self.concluir_edicao():
            return None
        c = D.novo_contato()
        if self.atual.startswith('g:'):
            c['grupos'] = [self.atual[2:]]
        self.novo = c
        self.lista.clearSelection()
        self._entrar_edicao(c)
        return c

    def concluir_edicao(self):
        if not self.editando:
            return True
        d = self.editor.valores()
        if d is None:
            return False
        vazio = not any(d.get(k) for k in D.CAMPOS_TEXTO + D.CAMPOS_LISTA) and not d.get('foto')
        antigo = self.loja.obter(d['uid'])
        self._sair_edicao()
        if vazio:
            if antigo:                    # apagar tudo de um cartão existente não o apaga: volta como estava
                self.mostrar_cartao()
            else:
                self.atualizar_lista()
            return True
        if antigo is None or self._mudou(antigo, d):
            self.desfazer_pilha.append(('editar', copy.deepcopy(antigo), d['uid']))
            self.loja.salvar(d)
        self.uid = d['uid']
        self.atualizar_lateral()
        self.atualizar_lista()
        if not self.selecionar(d['uid']):
            self.busca.clear()
            self.escolher('todos')
            self.selecionar(d['uid'])
        self.mostrar_cartao()
        return True

    @staticmethod
    def _mudou(a, b):
        limpar = lambda c: {k: v for k, v in c.items() if not k.startswith('_') and k != 'rev'}   # noqa: E731
        return limpar(a) != limpar(b)

    def cancelar_edicao(self):
        if not self.editando:
            return
        self._sair_edicao()
        self.atualizar_lista()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            if self.editando:
                self.cancelar_edicao()
                return
            if self.busca.text():
                self.busca.clear()
                return
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and e.modifiers() & Qt.ControlModifier and self.editando:
            self.concluir_edicao()
            return
        super().keyPressEvent(e)

    # ---------- apagar e desfazer
    def perguntar(self, titulo, texto, info, botoes, padrao=0):
        """Caixa de confirmação; devolve o texto do botão escolhido (ou None). Os testes trocam este método."""
        mb = QMessageBox(self)
        mb.setWindowTitle(titulo)
        ic = QApplication.windowIcon()
        if not ic.isNull():                      # como no Mac: o ícone do app no alerta
            mb.setIconPixmap(ic.pixmap(QSize(56, 56)))
        else:
            mb.setIcon(QMessageBox.Warning if 'Apagar' in botoes else QMessageBox.Question)
        mb.setText(texto)
        if info:
            mb.setInformativeText(info)
        bs = []
        for i, t in enumerate(botoes):
            papel = QMessageBox.RejectRole if t == 'Cancelar' else \
                QMessageBox.DestructiveRole if t.startswith('Apagar') else QMessageBox.AcceptRole
            b = mb.addButton(t, papel)
            bs.append(b)
            if i == padrao:
                mb.setDefaultButton(b)
            if t == 'Cancelar':
                mb.setEscapeButton(b)
        mb.exec_()
        for b, t in zip(bs, botoes):
            if mb.clickedButton() is b:
                return t
        return None

    def apagar_selecionados(self):
        """⌘⌫ / ⌫: sempre pergunta antes. Numa lista, oferece também Remover da Lista."""
        if self.editando:
            return False
        uids = self.lista.uids()
        if not uids:
            return False
        if len(uids) == 1:
            texto = f'Tem certeza de que deseja apagar o cartão de "{D.nome_exibicao(self.loja.obter(uids[0]))}"?'
        else:
            texto = f'Tem certeza de que deseja apagar estes {len(uids)} cartões?'
        info = 'Você pode desfazer com ⌘Z.'
        if self.atual.startswith('g:'):
            g = self.atual[2:]
            r = self.perguntar('Apagar', texto, f'Ou apenas tirá-los da lista "{g}". ' + info,
                               ['Remover da Lista', 'Apagar', 'Cancelar'])
            if r == 'Remover da Lista':
                self.remover_da_lista()
                return True
        else:
            r = self.perguntar('Apagar', texto, info, ['Apagar', 'Cancelar'])
        if r != 'Apagar':
            return False
        linha = self.lista.row(self.lista.selectedItems()[0]) if self.lista.selectedItems() else 0
        saiu = self.loja.apagar(uids)
        self.desfazer_pilha.append(('apagar', saiu))
        self.uid = None
        self.atualizar_lateral()
        self.atualizar_lista(manter=False)
        # seleciona o vizinho, como o Mac
        self.lista.clearSelection()
        for i in list(range(linha, self.lista.count())) + list(range(linha - 1, -1, -1)):
            it = self.lista.item(i)
            if it and it.data(TIPO) == 'contato':
                it.setSelected(True)
                self.lista.setCurrentItem(it)
                break
        self._selecao_mudou()
        return True

    def desfazer(self):
        if self.editando:
            return
        if not self.desfazer_pilha:
            return
        op = self.desfazer_pilha.pop()
        if op[0] == 'apagar':
            self.loja.restaurar(op[1])
            uid = op[1][0]['uid'] if op[1] else None
        else:
            antigo, uid = op[1], op[2]
            if antigo is None:
                self.loja.apagar([uid])
                uid = None
            else:
                self.loja.salvar(antigo)
        self.atualizar_lateral()
        self.atualizar_lista()
        if uid:
            self.selecionar(uid)

    # ---------- meu cartão, duplicados
    def tornar_meu_cartao(self):
        if self.uid:
            self.loja.definir_meu_cartao(self.uid)
            self.atualizar_lista()

    def ir_meu_cartao(self):
        u = self.loja.meu_cartao()
        if not u:
            self.aviso.mostrar('Nenhum cartão é o seu. Use Cartão ▸ Tornar Este o Meu Cartão.')
            return False
        self.busca.clear()
        if not self.selecionar(u):
            self.escolher('todos')
            self.selecionar(u)
        return True

    def procurar_duplicados(self, confirmar=None):
        grupos = self.loja.duplicados()
        if not grupos:
            self.perguntar('Procurar Duplicados', 'Nenhum cartão duplicado foi encontrado.', '', ['OK'])
            return 0
        if confirmar is None:
            d = DialogoDuplicados(self, self.loja, grupos)
            if d.exec_() != QDialog.Accepted:
                return 0
            grupos = d.escolhidos()
        n = 0
        for g in grupos:
            if self.loja.combinar(g):
                n += 1
        self.desfazer_pilha.clear()
        self.atualizar_lateral()
        self.atualizar_lista()
        if n:
            self.aviso.mostrar(f'{n} {"cartão combinado" if n == 1 else "cartões combinados"}')
        return n

    def combinar_selecionados(self):
        uids = self.lista.uids()
        if len(uids) < 2:
            return None
        cs = sorted((self.loja.obter(u) for u in uids), key=lambda c: -D._peso(c))
        r = self.perguntar('Combinar Cartões', f'Combinar {len(uids)} cartões em um só?',
                           f'Fica o cartão de "{D.nome_exibicao(cs[0])}", com os dados dos outros.',
                           ['Combinar', 'Cancelar'])
        if r != 'Combinar':
            return None
        u = self.loja.combinar([c['uid'] for c in cs])
        self.desfazer_pilha.clear()
        self.atualizar_lateral()
        self.atualizar_lista(manter=False)
        self.selecionar(u)
        return u

    # ---------- ações dos campos
    def contato_atual(self):
        return self.loja.obter(self.uid) if self.uid else None

    def acao_campo(self, campo, i):
        c = self.contato_atual()
        if not c:
            return
        if campo == 'emails':
            abrir_externo('mailto:' + quote(c['emails'][i]['valor'].strip(), safe='@.+-_~!$&\'*=,;'))
        elif campo == 'telefones':
            QApplication.clipboard().setText(c['telefones'][i]['valor'])
            self.aviso.mostrar('Telefone copiado')
        elif campo == 'enderecos':
            abrir_externo(url_mapa(c['enderecos'][i]))
        elif campo == 'urls':
            abrir_externo(url_web(c['urls'][i]['valor']))

    def texto_campo(self, c, campo, i):
        if campo in ('telefones', 'emails', 'urls'):
            return c[campo][i]['valor']
        if campo == 'enderecos':
            return D.texto_endereco(c['enderecos'][i])
        if campo == 'aniversario':
            return D.texto_aniversario(c)
        if campo == 'grupos':
            return ', '.join(c['grupos'])
        return c.get(campo, '')

    def menu_campo(self, campo, i, pos):
        c = self.contato_atual()
        if not c:
            return
        m = macmenu.Menu('', self) if macmenu else QMenu(self)
        texto = self.texto_campo(c, campo, i)
        if campo == 'emails':
            m.addAction('Enviar E-mail', lambda: self.acao_campo(campo, i))
        elif campo == 'enderecos':
            m.addAction('Mostrar no Mapa', lambda: self.acao_campo(campo, i))
        elif campo == 'urls':
            m.addAction('Abrir no Navegador', lambda: self.acao_campo(campo, i))
        m.addAction('Copiar', lambda: (QApplication.clipboard().setText(texto), self.aviso.mostrar('Copiado')))
        if campo in ('telefones', 'emails'):
            m.addAction('Mostrar em Letras Grandes', lambda: self.letras_grandes(texto))
        m.exec_(pos)

    def letras_grandes(self, texto):
        self._grandes = LetrasGrandes(texto)
        self._grandes.show()
        self._grandes.activateWindow()
        return self._grandes

    def acao_botao(self, simb, pos):
        c = self.contato_atual()
        if simb == 'compartilhar':
            return self.exportar_selecionados()
        if not c:
            return None
        campo = {'envelope': 'emails', 'telefone': 'telefones', 'mapa': 'enderecos'}[simb]
        itens = c.get(campo, [])
        if not itens:
            return None
        if len(itens) == 1 or pos is None:
            return self.acao_campo(campo, 0)
        m = QMenu(self)
        for i, it in enumerate(itens):
            v = it['valor'] if campo != 'enderecos' else D.texto_endereco(it).replace('\n', ', ')
            m.addAction(f"{it.get('rotulo', '')}  {v}", lambda i=i: self.acao_campo(campo, i))
        m.exec_(pos)
        return None

    # ---------- importar e exportar
    def importar_dialogo(self):
        arqs, _ = QFileDialog.getOpenFileNames(self, 'Importar', os.path.expanduser('~'),
                                               'Cartões de visita (*.vcf *.vcard);;Todos os arquivos (*)')
        if arqs:
            self.importar_arquivos(arqs)

    def importar_arquivos(self, arqs, grupo=None, perguntar=True):
        texto = ''
        for a in arqs:
            try:
                t = D.Loja._ler_texto(a)
            except OSError:
                continue
            texto += t if t.endswith('\n') else t + '\n'
        cs, _listas, dup = self.loja.analisar_importacao(texto)
        if not cs:
            self.perguntar('Importar', 'Nenhum cartão encontrado no arquivo.', '', ['OK'])
            return []
        combinar = True
        if perguntar:
            if len(cs) == 1:
                texto_q = f'Deseja importar o cartão de "{D.nome_exibicao(cs[0])}"?'
            else:
                texto_q = f'Deseja importar {len(cs)} cartões?'
            if dup:
                info = (f'{dup} {"cartão já existe" if dup == 1 else "cartões já existem"} em {NOME}. '
                        'Combinar junta os dados no cartão que já existe.')
                r = self.perguntar('Importar', texto_q, info, ['Combinar', 'Manter os Dois', 'Cancelar'])
                if r not in ('Combinar', 'Manter os Dois'):
                    return []
                combinar = r == 'Combinar'
            else:
                if self.perguntar('Importar', texto_q, '', ['Importar', 'Cancelar']) != 'Importar':
                    return []
        if self.editando:
            self.concluir_edicao()
        feitos = self.loja.importar(texto, combinar=combinar, grupo=grupo)
        self.desfazer_pilha.clear()
        self.busca.clear()
        self.atual = ('g:' + grupo) if grupo else 'ultima'
        self.atualizar_lateral()
        self.atualizar_lista(manter=False)
        if feitos:
            self.selecionar(feitos[0])
        return feitos

    def exportar_selecionados(self):
        uids = self.lista.uids()
        if not uids and self.uid:
            uids = [self.uid]
        if uids:
            return self.exportar(uids)
        return None

    def exportar(self, uids, nome=None, caminho=None):
        if uids is not None and not uids:
            return None
        if nome is None:
            if uids is None:
                nome = 'Contatos'
            elif len(uids) == 1:
                nome = D.nome_exibicao(self.loja.obter(uids[0]))
            else:
                nome = f'{len(uids)} contatos'
        nome = re.sub(r'[/\\:*?"<>|]', '-', nome)
        if caminho is None:
            caminho, _ = QFileDialog.getSaveFileName(self, 'Exportar vCard',
                                                     os.path.join(os.path.expanduser('~'), nome + '.vcf'),
                                                     'vCard (*.vcf)')
        if not caminho:
            return None
        if not caminho.lower().endswith('.vcf'):
            caminho += '.vcf'
        with open(caminho, 'w', encoding='utf-8', newline='') as f:
            f.write(self.loja.exportar(uids))
        return caminho

    # ---------- arrastar para a janela
    def dragEnterEvent(self, e):
        if Lateral._vcfs(e.mimeData()) and not e.mimeData().hasFormat(MIME_CONTATOS):
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        if Lateral._vcfs(e.mimeData()) and not e.mimeData().hasFormat(MIME_CONTATOS):
            e.acceptProposedAction()

    def dropEvent(self, e):
        arqs = Lateral._vcfs(e.mimeData())
        if arqs:
            e.acceptProposedAction()
            QTimer.singleShot(0, lambda: self.importar_arquivos(arqs))

    def closeEvent(self, e):
        if self.editando:
            self.concluir_edicao()
        self.salvar_cfg()
        super().closeEvent(e)


def QItemSelectionModelNoUpdate():
    from PyQt5.QtCore import QItemSelectionModel
    return QItemSelectionModel.NoUpdate


def main():
    if '--version' in sys.argv:
        print(f'macbook-contatos {__version__}')
        return
    for k, v in (('XDG_CURRENT_DESKTOP', 'KDE'), ('KDE_FULL_SESSION', 'true'), ('KDE_SESSION_VERSION', '5')):
        os.environ.setdefault(k, v)
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    if macmenu:
        macmenu.instalar(app)
    app.setApplicationName(NOME)
    app.setDesktopFileName('macbook-contatos')
    app.setWindowIcon(QIcon.fromTheme('macbook-contatos', QIcon.fromTheme('x-office-address-book')))
    j = Contatos()
    args = sys.argv[1:]
    arqs = []
    for i, a in enumerate(args):
        if a == '--novo':
            QTimer.singleShot(300, j.novo_contato)
        elif a == '--mostrar' and i + 1 < len(args):
            QTimer.singleShot(200, lambda u=args[i + 1]: j.selecionar(u))
        elif a == '--aniversarios':
            j.escolher('aniversarios')
        elif a.startswith('file://'):
            arqs.append(QUrl(a).toLocalFile())
        elif not a.startswith('-') and os.path.isfile(a):
            arqs.append(a)
    if arqs:
        QTimer.singleShot(300, lambda: j.importar_arquivos(arqs))
    j.show()
    j.lista.setFocus()
    if shutil.which('wmctrl'):
        QTimer.singleShot(250, lambda: subprocess.call(['wmctrl', '-ia', hex(int(j.winId()))],
                                                       stderr=subprocess.DEVNULL))
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
