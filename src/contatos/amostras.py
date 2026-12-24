#!/usr/bin/env python3
"""Agenda de exemplo (nomes fictícios) para as capturas e testes manuais do Contatos.

Uso: python3 amostras.py [pasta]          (padrão: a pasta de dados do usuário; não apaga nada que já exista)
     python3 amostras.py --vcf arquivo.vcf (só gera um .vcf com vários cartões, para testar Importar)
"""
import os
import sys
from datetime import date, timedelta

AQUI = os.path.dirname(os.path.abspath(__file__))
for _p in (AQUI, '/usr/local/share/pomar/contatos'):
    if os.path.isfile(os.path.join(_p, 'contatos_dados.py')) and _p not in sys.path:
        sys.path.insert(0, _p)
import contatos_dados as D      # noqa: E402

PESSOAS = [
    # nome, sobrenome, empresa, cargo, celular, e-mail, cidade/UF, grupos, aniversário (dias a partir de hoje ou '')
    ('Ana Beatriz', 'Moreira', 'Estúdio Ladrilho', 'Arquiteta', '+55 11 98123-4410', 'ana.moreira@exemplo.com.br',
     ('Rua das Laranjeiras, 120, apto 52', 'São Paulo', 'SP', '01310-100'), ['Família'], 3),
    ('Bruno', 'Tavares', 'Oficina Boa Roda', 'Mecânico', '+55 11 97770-1288', 'bruno@boaroda.exemplo.com',
     None, ['Futebol de Quinta'], 40),
    ('Bruno', 'Tavares', '', '', '', 'bruno.tavares@exemplo.net', None, [], ''),
    ('Carla', 'Nogueira', 'Clínica Sorriso Leve', 'Dentista', '+55 21 99654-0021', 'carla@sorrisoleve.exemplo.com',
     ('Av. Atlântica, 2200', 'Rio de Janeiro', 'RJ', '22021-001'), ['Saúde'], ''),
    ('Daniel', 'Furtado', '', '', '+55 31 98877-3300', 'daniel.furtado@exemplo.com.br', None,
     ['Futebol de Quinta'], 11),
    ('Eduarda', 'Lins', 'Colégio Ipê Amarelo', 'Professora', '+55 81 99123-7788', 'eduarda.lins@exemplo.com.br',
     ('Rua do Bom Jesus, 45', 'Recife', 'PE', '50030-170'), ['Família'], 0),
    ('Felipe', 'Arantes', 'Pomar Digital', 'Desenvolvedor', '+55 11 99300-4545', 'felipe@pomardigital.exemplo.com',
     None, ['Trabalho'], 120),
    ('Gabriela', 'Rocha', 'Pomar Digital', 'Designer', '+55 11 98444-1212', 'gabi.rocha@pomardigital.exemplo.com',
     ('Rua Augusta, 1500', 'São Paulo', 'SP', '01305-100'), ['Trabalho'], 9),
    ('Heitor', 'Sampaio', '', '', '+55 41 99812-6000', '', None, ['Futebol de Quinta'], ''),
    ('Isabela', 'Duarte', 'Livraria Página Viva', 'Livreira', '+55 51 99701-2233', 'isabela@paginaviva.exemplo.com',
     ('Rua da Praia, 870', 'Porto Alegre', 'RS', '90010-000'), [], 200),
    ('João Pedro', 'Valente', '', '', '+55 62 98100-5566', 'jp.valente@exemplo.com.br', None, ['Família'], 25),
    ('Larissa', 'Quintela', 'Pomar Digital', 'Gerente de Projetos', '+55 11 97222-9090',
     'larissa.quintela@pomardigital.exemplo.com', None, ['Trabalho'], ''),
    ('Marcos', 'Teixeira', '', '', '+55 85 99666-3434', 'marcos.teixeira@exemplo.com.br',
     ('Av. Beira Mar, 3000', 'Fortaleza', 'CE', '60165-121'), [], 70),
    ('Marina', 'Costa', 'Pomar Digital', 'Engenheira de Software', '+55 11 99876-5432', 'marina.costa@exemplo.com.br',
     ('Rua dos Pinheiros, 410', 'São Paulo', 'SP', '05422-001'), ['Trabalho'], 150),
    ('Natália', 'Brandão', '', '', '+55 71 98555-1010', 'natalia.brandao@exemplo.com.br', None, ['Família'], ''),
    ('Otávio', 'Leme', 'Leme & Filhos Advocacia', 'Advogado', '+55 19 99444-2020', 'otavio@lemefilhos.exemplo.com',
     None, [], 300),
    ('Paula', 'Cerqueira', '', '', '+55 27 99333-8080', 'paula.cerqueira@exemplo.com.br', None, [], 18),
    ('Rafael', 'Menezes', 'Café Grão de Ouro', 'Barista', '+55 11 98222-6060', 'rafael@graodeouro.exemplo.com',
     ('Rua Fradique Coutinho, 900', 'São Paulo', 'SP', '05416-001'), ['Futebol de Quinta'], ''),
    ('Sofia', 'Albuquerque', '', '', '+55 61 99111-7070', 'sofia.albuquerque@exemplo.com.br', None,
     ['Família'], 55),
    ('Thiago', 'Barcellos', 'Pomar Digital', 'Diretor de Arte', '+55 11 97111-3030',
     'thiago.barcellos@pomardigital.exemplo.com', None, ['Trabalho'], ''),
    ('Vitória', 'Amaral', '', '', '+55 48 99000-4040', 'vitoria.amaral@exemplo.com.br',
     ('Rua Felipe Schmidt, 300', 'Florianópolis', 'SC', '88010-000'), [], 90),
    ('Yuri', 'Castanheira', '', '', '+55 92 98999-5050', 'yuri.castanheira@exemplo.com.br', None, [], ''),
]
EMPRESAS = [('Padaria Pão Dourado', '+55 11 3333-1200', 'contato@paodourado.exemplo.com',
             ('Rua Harmonia, 77', 'São Paulo', 'SP', '05435-000'), 'https://paodourado.exemplo.com')]
FOTOS = {'Ana Beatriz': ('#f6d365', '#fda085'), 'Gabriela': ('#a1c4fd', '#c2e9fb'),
         'Marina': ('#84fab0', '#8fd3f4'), 'Rafael': ('#fbc2eb', '#a6c1ee'), 'Sofia': ('#ffecd2', '#fcb69f')}


def foto(cores):
    """Retrato abstrato (degradê + silhueta), gerado na hora: nenhuma foto de pessoa real."""
    try:
        from PyQt5.QtCore import QBuffer, QIODevice, QPointF, QRectF
        from PyQt5.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QRadialGradient
        from PyQt5.QtWidgets import QApplication
    except ImportError:
        return None
    _app = QApplication.instance() or QApplication(['amostras', '-platform', 'offscreen'])     # noqa: F841
    img = QImage(256, 256, QImage.Format_RGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    g = QLinearGradient(0, 0, 256, 256)
    g.setColorAt(0, QColor(cores[0]))
    g.setColorAt(1, QColor(cores[1]))
    p.fillRect(0, 0, 256, 256, g)
    r = QRadialGradient(QPointF(128, 100), 60)
    r.setColorAt(0, QColor(255, 255, 255, 230))
    r.setColorAt(1, QColor(255, 255, 255, 170))
    p.setPen(QColor(0, 0, 0, 0))
    p.setBrush(r)
    p.drawEllipse(QPointF(128, 104), 46, 50)
    cam = QPainterPath()
    cam.moveTo(40, 256)
    cam.cubicTo(40, 170, 216, 170, 216, 256)
    p.setBrush(QColor(255, 255, 255, 200))
    p.drawPath(cam)
    p.end()
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, 'JPEG', 85)
    return bytes(buf.data())


def contatos(hoje=None):
    hoje = hoje or date.today()
    out = []
    for i, (n, s, emp, cargo, cel, mail, end, grupos, aniv) in enumerate(PESSOAS):
        c = D.novo_contato(nome=n, sobrenome=s, empresa=emp, cargo=cargo, grupos=list(grupos))
        c['uid'] = f'AMOSTRA-{i:03d}'
        if cel:
            c['telefones'].append({'rotulo': 'celular', 'valor': cel})
        if mail:
            c['emails'].append({'rotulo': 'trabalho' if emp else 'casa', 'valor': mail})
        if end:
            c['enderecos'].append({'rotulo': 'casa', 'rua': end[0], 'cidade': end[1], 'estado': end[2],
                                   'cep': end[3], 'pais': 'Brasil'})
        if aniv != '':
            d = hoje + timedelta(days=aniv)
            ano = 1970 + (i * 7) % 35
            c['aniversario'] = f'{ano:04d}-{d.month:02d}-{d.day:02d}' if i % 3 else f'--{d.month:02d}-{d.day:02d}'
        if n in FOTOS:
            b = foto(FOTOS[n])
            if b:
                c['foto'], c['foto_tipo'] = b, 'JPEG'
        if n == 'Marina':
            c['telefones'].append({'rotulo': 'trabalho', 'valor': '+55 11 3030-4000'})
            c['emails'].append({'rotulo': 'casa', 'valor': 'marina.c@exemplo.net'})
            c['urls'].append({'rotulo': 'página inicial', 'valor': 'marinacosta.exemplo.com'})
            c['notas'] = 'Prefere mensagens de manhã.\nCafé sem açúcar.'
        if n == 'Ana Beatriz':
            c['telefones'].append({'rotulo': 'casa', 'valor': '+55 11 3456-7788'})
            c['urls'].append({'rotulo': 'trabalho', 'valor': 'https://ladrilho.exemplo.com'})
            c['notas'] = 'Madrinha da Sofia. Projeto da cozinha em março.'
            c['apelido'] = 'Bia'
        out.append(c)
    for j, (emp, tel, mail, end, url) in enumerate(EMPRESAS):
        c = D.novo_contato(empresa=emp, e_empresa=True)
        c['uid'] = f'AMOSTRA-E{j:02d}'
        c['telefones'].append({'rotulo': 'trabalho', 'valor': tel})
        c['emails'].append({'rotulo': 'trabalho', 'valor': mail})
        c['enderecos'].append({'rotulo': 'trabalho', 'rua': end[0], 'cidade': end[1], 'estado': end[2],
                               'cep': end[3], 'pais': 'Brasil'})
        c['urls'].append({'rotulo': 'página inicial', 'valor': url})
        out.append(c)
    return out


def popular(pasta=None):
    loja = D.Loja(pasta)
    cs = contatos()
    for c in cs:
        if not loja.obter(c['uid']):
            loja.salvar(c)
    for g in ('Família', 'Trabalho', 'Futebol de Quinta', 'Saúde'):
        if g not in loja.grupos():
            loja.criar_grupo(g)
    loja.definir_meu_cartao('AMOSTRA-013')
    return loja


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['--vcf'] and len(a) > 1:
        with open(a[1], 'w', encoding='utf-8', newline='') as f:
            f.write(D.gravar_vcards(contatos()))
        print(a[1])
    else:
        l = popular(a[0] if a else None)
        print(f'{len(l)} contatos em {l.pasta}')
