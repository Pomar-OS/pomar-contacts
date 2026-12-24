#!/usr/bin/env python3
"""Testes do Contatos, sem tela (offscreen), com HOME falso.
Uso: python3 teste_contatos.py [caminho/do/contatos]     SO=trecho filtra os casos."""
import base64
import os
import shutil
import sys
import tempfile
import traceback
from datetime import date
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['MACBOOK_APARENCIA'] = 'claro'
BASE = Path(tempfile.mkdtemp(prefix='teste-contatos-'))
os.environ['HOME'] = str(BASE)
os.environ['XDG_CONFIG_HOME'] = str(BASE / 'config')
os.environ['XDG_DATA_HOME'] = str(BASE / 'dados')
os.environ['POMAR_CONTATOS_DADOS'] = str(BASE / 'contatos')
AQUI = Path(__file__).resolve().parent
APP = Path(sys.argv[1] if len(sys.argv) > 1 else AQUI / 'contatos.py')
for p in (str(AQUI), '/usr/local/share/pomar/contatos'):
    if os.path.isfile(os.path.join(p, 'contatos_dados.py')):
        sys.path.insert(0, p)
        break
import contatos_dados as D     # noqa: E402

casos = []
PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAFklEQVR4nGP4z8DAwMDAxMDAwMDAAAANHQEDasKb6QAAAABJRU5ErkJggg==')


def caso(f):
    casos.append(f)
    return f


def igual(a, b, msg=''):
    assert a == b, f'{msg} esperado {b!r}, veio {a!r}'


def loja_nova():
    shutil.rmtree(BASE / 'contatos', ignore_errors=True)
    return D.Loja()


GOOGLE = (
    'BEGIN:VCARD\r\nVERSION:3.0\r\nFN:Ana Souza\r\nN:Souza;Ana;;;\r\nNICKNAME:Aninha\r\n'
    'EMAIL;TYPE=INTERNET;TYPE=HOME:ana.souza@exemplo.com\r\n'
    'EMAIL;TYPE=INTERNET;TYPE=WORK:ana@trabalho.exemplo.com\r\n'
    'TEL;TYPE=CELL:+55 11 91234-5678\r\n'
    'item1.TEL:+55 11 3222-1100\r\nitem1.X-ABLabel:Recado\r\n'
    'ADR;TYPE=HOME:;;Rua das Flores\\, 10;São Paulo;SP;01000-000;Brasil\r\n'
    'item2.URL:https\\://ana.exemplo.com\r\nitem2.X-ABLabel:_$!<HomePage>!$_\r\n'
    'BDAY:1990-07-21\r\nORG:Padaria Central\r\nTITLE:Gerente\r\n'
    'NOTE:Primeira linha\\nSegunda\\, com vírgula\r\n'
    'CATEGORIES:myContacts,Família\r\nEND:VCARD\r\n'
    'BEGIN:VCARD\r\nVERSION:3.0\r\nFN:Bruno Lima\r\nN:Lima;Bruno;;;\r\n'
    'TEL;TYPE=WORK;TYPE=FAX:+55 21 2555-0000\r\nCATEGORIES:myContacts,starred,Trabalho\r\nEND:VCARD\r\n'
    'BEGIN:VCARD\r\nVERSION:3.0\r\nFN:Padaria Pão Quente\r\nN:;;;;\r\nORG:Padaria Pão Quente\r\n'
    'X-ABShowAs:COMPANY\r\nTEL;TYPE=MAIN:3333-0000\r\nEND:VCARD\r\n')


# ---------------------------------------------------------------- vCard
@caso
def linhas_dobradas_e_escapes():
    t = ('BEGIN:VCARD\r\nVERSION:3.0\r\nN:Ara\r\n újo;José;;Dr.;\r\nFN:José Araújo\r\n'
         'NOTE:uma nota bem comprida que foi dobrada no meio da pala\r\n vra e continua\\; com ponto e vírgula\r\n'
         '\tdepois de um tab\r\nEMAIL;type=INTERNET;type=pref:\r\n jose@exemplo.com\r\nEND:VCARD\r\n')
    cs, _ = D.ler_vcards(t)
    igual(len(cs), 1)
    c = cs[0]
    igual((c['nome'], c['sobrenome'], c['prefixo']), ('José', 'Araújo', 'Dr.'))
    igual(c['notas'], 'uma nota bem comprida que foi dobrada no meio da palavra e continua; com ponto e vírguladepois '
                      'de um tab')
    igual(c['emails'][0]['valor'], 'jose@exemplo.com')
    # gravar dobra em 75 octetos sem cortar caracteres de 2 bytes
    c['notas'] = 'ç' * 200
    v = D.gravar_vcard(c)
    for l in v.split('\r\n'):
        assert len(l.encode('utf-8')) <= 75, l
    igual(D.ler_vcards(v)[0][0]['notas'], 'ç' * 200)


@caso
def vcard_21_quoted_printable():
    t = ('BEGIN:VCARD\nVERSION:2.1\nN;CHARSET=UTF-8;ENCODING=QUOTED-PRINTABLE:Concei=C3=A7=C3=A3o;Maria\n'
         'TEL;CELL;PREF:+5511999990000\nNOTE;ENCODING=QUOTED-PRINTABLE:linha um=0D=0A=\nlinha dois\nEND:VCARD\n')
    c = D.ler_vcards(t)[0][0]
    igual((c['nome'], c['sobrenome']), ('Maria', 'Conceição'))
    igual(c['telefones'], [{'rotulo': 'celular', 'valor': '+5511999990000'}])
    assert c['notas'].startswith('linha um') and c['notas'].endswith('linha dois')


@caso
def foto_base64_30_40_e_21():
    b64 = base64.b64encode(PNG).decode()
    dob = '\r\n '.join(b64[i:i + 60] for i in range(0, len(b64), 60))
    t3 = f'BEGIN:VCARD\r\nVERSION:3.0\r\nN:A;B\r\nPHOTO;ENCODING=b;TYPE=PNG:{dob}\r\nEND:VCARD\r\n'
    t4 = f'BEGIN:VCARD\r\nVERSION:4.0\r\nN:A;B\r\nPHOTO:data:image/png;base64,{b64}\r\nEND:VCARD\r\n'
    t21 = f'BEGIN:VCARD\r\nVERSION:2.1\r\nN:A;B\r\nPHOTO;PNG;ENCODING=BASE64:{b64}\r\n\r\nEND:VCARD\r\n'
    turl = 'BEGIN:VCARD\r\nVERSION:3.0\r\nN:A;B\r\nPHOTO;VALUE=uri:https://exemplo.com/f.jpg\r\nEND:VCARD\r\n'
    for t in (t3, t4, t21):
        c = D.ler_vcards(t)[0][0]
        igual(c['foto'], PNG, 'foto')
        igual(c['foto_tipo'], 'PNG')
    c = D.ler_vcards(turl)[0][0]
    assert c['foto'] is None and any('PHOTO' in l for l in c['extra']), 'URL guardada como veio'
    v = D.gravar_vcard(D.ler_vcards(t3)[0][0])
    assert 'PHOTO;ENCODING=b;TYPE=PNG:' in v
    igual(D.ler_vcards(v)[0][0]['foto'], PNG, 'ida e volta')


@caso
def vcard_40_aniversarios_e_rotulos_apple():
    t = ('BEGIN:VCARD\r\nVERSION:4.0\r\nFN:Carlos Dias\r\nTEL;VALUE=uri;TYPE="cell,voice";PREF=1:tel:+55-11-90000-1111\r\n'
         'BDAY:--0315\r\nUID:urn:uuid:abc-123\r\nEND:VCARD\r\n'
         'BEGIN:VCARD\r\nVERSION:3.0\r\nN:Reis;Lúcia;;;\r\nBDAY;X-APPLE-OMIT-YEAR=1604:1604-11-02\r\n'
         'item1.TEL;type=pref:+55 11 4000-0000\r\nitem1.X-ABLabel:_$!<WorkFAX>!$_\r\n'
         'item2.X-ABDATE:2010-05-01\r\nitem2.X-ABLabel:_$!<Anniversary>!$_\r\nEND:VCARD\r\n'
         'BEGIN:VCARD\r\nVERSION:3.0\r\nN:Melo;Rui;;;\r\nBDAY:19800229T000000Z\r\nEND:VCARD\r\n')
    a, b, c = D.ler_vcards(t)[0]
    igual((a['nome'], a['sobrenome'], a['uid']), ('Carlos', 'Dias', 'abc-123'), 'FN sem N')
    igual(a['telefones'], [{'rotulo': 'celular', 'valor': '+55-11-90000-1111'}])
    igual(a['aniversario'], '--03-15')
    igual(b['aniversario'], '--11-02')
    igual(b['telefones'][0]['rotulo'], 'fax comercial')
    assert any('X-ABDATE' in l for l in b['extra']) and any('Anniversary' in l for l in b['extra']), b['extra']
    igual(c['aniversario'], '1980-02-29')
    igual(D.proximo_aniversario(c, date(2027, 2, 1))[1], date(2027, 3, 1), '29/2 em ano comum')
    igual(D.proximo_aniversario(b, date(2026, 11, 2))[0], 0)
    igual(D.texto_aniversario(c), '29 de fevereiro de 1980')
    igual(D.interpretar_data('14/3'), '--03-14')
    igual(D.interpretar_data('14/03/1985'), '1985-03-14')
    igual(D.interpretar_data('31/02/2000'), None)
    igual(D.interpretar_data(''), '')
    # rótulo do Apple volta igual
    v = D.gravar_vcard(b)
    assert 'BDAY;X-APPLE-OMIT-YEAR=1604:1604-11-02' in v
    b2 = D.ler_vcards(v)[0][0]
    igual(b2['telefones'], b['telefones'])
    igual(b2['aniversario'], '--11-02')


@caso
def importa_varios_cartoes_do_google():
    loja = loja_nova()
    feitos = loja.importar(GOOGLE)
    igual(len(feitos), 3)
    igual(len(list((BASE / 'contatos').glob('*.vcf'))), 3, 'um arquivo por contato')
    ana = loja.buscar('ana souza')[0]
    igual(ana['apelido'], 'Aninha')
    igual([e['rotulo'] for e in ana['emails']], ['casa', 'trabalho'])
    igual(ana['telefones'], [{'rotulo': 'celular', 'valor': '+55 11 91234-5678'},
                             {'rotulo': 'Recado', 'valor': '+55 11 3222-1100'}])
    igual(ana['enderecos'][0]['rua'], 'Rua das Flores, 10')
    igual(ana['urls'], [{'rotulo': 'página inicial', 'valor': 'https://ana.exemplo.com'}])
    igual(ana['notas'], 'Primeira linha\nSegunda, com vírgula')
    igual(ana['grupos'], ['Família'], 'myContacts não vira lista')
    bruno = loja.buscar('bruno')[0]
    igual(bruno['grupos'], ['Trabalho'], 'starred também não')
    igual(bruno['telefones'][0]['rotulo'], 'fax comercial')
    pad = loja.buscar('pão quente')[0]
    assert pad['e_empresa'] and D.nome_exibicao(pad) == 'Padaria Pão Quente'
    igual(D.letra(pad), 'P')
    igual(sorted(loja.grupos()), ['Família', 'Trabalho'])
    igual(sorted(loja.ultima_importacao()), sorted(feitos))
    # importar de novo combina (não duplica)
    loja.importar(GOOGLE)
    igual(len(loja), 3)
    # manter os dois
    loja.importar(GOOGLE, combinar=False)
    igual(len(loja), 6)
    # cartões KIND:group (vCard 4.0) viram listas
    loja = loja_nova()
    t = ('BEGIN:VCARD\r\nVERSION:4.0\r\nFN:Ze\r\nUID:z1\r\nEND:VCARD\r\nBEGIN:VCARD\r\nVERSION:4.0\r\nKIND:group\r\n'
         'FN:Vizinhos\r\nMEMBER:urn:uuid:z1\r\nEND:VCARD\r\n')
    loja.importar(t)
    igual(len(loja), 1)
    igual([c['nome'] for c in loja.membros('Vizinhos')], ['Ze'])


@caso
def busca_sem_acento_telefone_e_email():
    loja = loja_nova()
    loja.importar(GOOGLE)
    igual([D.nome_exibicao(c) for c in loja.buscar('SOUZA')], ['Ana Souza'])
    igual([D.nome_exibicao(c) for c in loja.buscar('pao')], ['Padaria Pão Quente'])
    igual([D.nome_exibicao(c) for c in loja.buscar('91234')], ['Ana Souza'], 'dígitos do telefone')
    igual([D.nome_exibicao(c) for c in loja.buscar('(11) 9123')], ['Ana Souza'], 'telefone com máscara')
    igual([D.nome_exibicao(c) for c in loja.buscar('trabalho.exemplo')], ['Ana Souza'])
    igual([D.nome_exibicao(c) for c in loja.buscar('ana gerente')], ['Ana Souza'], 'todas as palavras')
    igual(loja.buscar('ninguem'), [])
    igual(len(loja.buscar('')), 3)
    igual([D.nome_exibicao(c) for c in loja.buscar('', grupo='Trabalho')], ['Bruno Lima'])
    # ordem por sobrenome e por nome
    igual([D.nome_exibicao(c) for c in loja.contatos()], ['Bruno Lima', 'Padaria Pão Quente', 'Ana Souza'])
    igual([D.nome_exibicao(c) for c in loja.contatos(por_sobrenome=False)],
          ['Ana Souza', 'Bruno Lima', 'Padaria Pão Quente'])


@caso
def completar_para_o_correio():
    loja = loja_nova()
    loja.importar(GOOGLE)
    r = D.completar('ana', pasta=loja.pasta)
    igual([x['email'] for x in r], ['ana.souza@exemplo.com', 'ana@trabalho.exemplo.com'])
    igual(r[0]['nome'], 'Ana Souza')
    igual([x['email'] for x in D.completar('souz', pasta=loja.pasta)][:1], ['ana.souza@exemplo.com'])
    igual([x['email'] for x in D.completar('trabalho', pasta=loja.pasta)], ['ana@trabalho.exemplo.com'])
    igual(D.completar('', pasta=loja.pasta), [])
    # outro processo grava: completar relê sozinho
    outra = D.Loja(loja.pasta)
    outra.salvar(D.novo_contato(nome='Anabela', sobrenome='Reis', emails=[{'rotulo': 'casa', 'valor': 'ab@x.com'}]))
    assert 'ab@x.com' in [x['email'] for x in D.completar('anab', pasta=loja.pasta)]
    igual(loja.por_email('AB@x.com') is None, True, 'a loja antiga ainda não releu')
    loja.recarregar_se_mudou()
    igual(loja.por_email('AB@x.com')['nome'], 'Anabela')


@caso
def listas_e_membros():
    loja = loja_nova()
    loja.importar(GOOGLE)
    ana = loja.buscar('ana')[0]['uid']
    bruno = loja.buscar('bruno')[0]['uid']
    g = loja.criar_grupo('Amigos')
    igual(loja.criar_grupo('Amigos'), 'Amigos 2', 'nome único')
    igual(loja.adicionar_ao_grupo(g, [ana, bruno]), 2)
    igual(loja.adicionar_ao_grupo(g, [ana]), 0, 'não repete')
    loja2 = D.Loja(loja.pasta)
    igual(sorted(D.nome_exibicao(c) for c in loja2.membros('Amigos')), ['Ana Souza', 'Bruno Lima'])
    assert 'CATEGORIES:Família,Amigos' in open(loja2.arquivo[ana], encoding='utf-8').read()
    assert loja2.renomear_grupo('Amigos', 'Turma')
    igual(D.Loja(loja.pasta).obter(ana)['grupos'], ['Família', 'Turma'])
    loja2.remover_do_grupo('Turma', [bruno])
    igual([c['uid'] for c in D.Loja(loja.pasta).membros('Turma')], [ana])
    loja2.apagar_grupo('Turma')
    l3 = D.Loja(loja.pasta)
    assert 'Turma' not in l3.grupos() and l3.obter(ana) and 'Turma' not in l3.obter(ana)['grupos']
    igual(l3.grupos(), ['Família', 'Trabalho', 'Amigos 2'], 'lista vazia continua')


@caso
def duplicados_e_combinar():
    loja = loja_nova()
    a = loja.salvar(D.novo_contato(nome='Rita', sobrenome='Mendes', telefones=[{'rotulo': 'celular',
                                                                                 'valor': '+55 11 98888-7777'}],
                                   grupos=['Família']))
    b = loja.salvar(D.novo_contato(nome='rita', sobrenome='Méndes', emails=[{'rotulo': 'casa', 'valor': 'rita@x.com'}],
                                   telefones=[{'rotulo': 'casa', 'valor': '11988887777'}], notas='Vizinha',
                                   foto=PNG, foto_tipo='PNG', aniversario='--05-04', grupos=['Futebol']))
    loja.salvar(D.novo_contato(nome='Rui', sobrenome='Mendes'))
    loja.definir_meu_cartao(b)
    dups = loja.duplicados()
    igual(len(dups), 1)
    igual(sorted(dups[0]), sorted([a, b]))
    igual(dups[0][0], b, 'o mais completo primeiro')
    u = loja.combinar(dups[0])
    igual(len(loja), 2)
    c = loja.obter(u)
    igual(len(c['telefones']), 1, 'mesmo número com e sem máscara')
    igual(c['emails'][0]['valor'], 'rita@x.com')
    igual((c['notas'], c['foto'], c['aniversario']), ('Vizinha', PNG, '--05-04'))
    igual(sorted(c['grupos']), ['Família', 'Futebol'])
    igual(loja.meu_cartao(), u, 'Meu Cartão segue o combinado')
    igual(loja.duplicados(), [])
    assert list((BASE / 'contatos' / D.APAGADOS).glob('*.vcf')), 'o outro foi para .apagados'


@caso
def gravar_ida_e_volta_e_apagar():
    loja = loja_nova()
    c = D.novo_contato(prefixo='Dra.', nome='Helena', meio='Maria', sobrenome='Vasconcelos', sufixo='Jr.',
                       apelido='Lena', empresa='Clínica; Saúde, Bem', departamento='Pediatria', cargo='Médica',
                       telefones=[{'rotulo': 'celular', 'valor': '+55 11 90000-0000'},
                                  {'rotulo': 'iPhone', 'valor': '+55 11 90000-0001'},
                                  {'rotulo': 'fax residencial', 'valor': '1'},
                                  {'rotulo': 'Plantão', 'valor': '2'}],
                       emails=[{'rotulo': 'trabalho', 'valor': 'helena@x.com'}, {'rotulo': 'iCloud', 'valor': 'h@y'}],
                       enderecos=[{'rotulo': 'trabalho', 'rua': 'Rua A; 1', 'cidade': 'Campinas', 'estado': 'SP',
                                   'cep': '13000-000', 'pais': 'Brasil'}],
                       urls=[{'rotulo': 'página inicial', 'valor': 'https://helena.exemplo'}],
                       aniversario='1979-12-01', notas='a\nb, c; d\\e', foto=PNG, foto_tipo='PNG',
                       grupos=['Saúde', 'A,B'])
    u = loja.salvar(c)
    l2 = D.Loja(loja.pasta)
    d = l2.obter(u)
    for k in D.CAMPOS_TEXTO + D.CAMPOS_LISTA + ('foto', 'foto_tipo', 'grupos'):
        igual(d[k], c[k], k)
    txt = open(l2.arquivo[u], encoding='utf-8', newline='').read()
    assert txt.startswith('BEGIN:VCARD\r\nVERSION:3.0\r\n') and txt.endswith('END:VCARD\r\n')
    assert all(len(l.encode()) <= 75 for l in txt.split('\r\n'))
    igual(os.path.basename(l2.arquivo[u]), u + '.vcf')
    # exportar vários e reimportar
    loja.salvar(D.novo_contato(nome='Zeca'))
    exp = loja.exportar()
    igual(exp.count('BEGIN:VCARD'), 2)
    igual(len(D.ler_vcards(exp)[0]), 2)
    # apagar: vai para .apagados e dá para restaurar
    saiu = loja.apagar([u])
    assert not os.path.exists(os.path.join(loja.pasta, u + '.vcf')) and loja.obter(u) is None
    loja.restaurar(saiu)
    igual(D.Loja(loja.pasta).obter(u)['nome'], 'Helena')
    # arquivo com vários cartões posto à mão na pasta: apagar um não perde o outro
    with open(os.path.join(loja.pasta, 'varios.vcf'), 'w', encoding='utf-8') as f:
        f.write(D.gravar_vcards([D.novo_contato(nome='Um', uid='U1'), D.novo_contato(nome='Dois', uid='U2')]))
    l3 = D.Loja(loja.pasta)
    l3.apagar(['U1'])
    l4 = D.Loja(loja.pasta)
    igual((l4.obter('U1'), l4.obter('U2')['nome']), (None, 'Dois'))


@caso
def aniversarios_em_ordem():
    loja = loja_nova()
    hoje = date(2026, 12, 24)
    for n, a in (('A', '1990-12-24'), ('B', '--01-02'), ('C', '1985-12-20'), ('D', '')):
        loja.salvar(D.novo_contato(nome=n, aniversario=a))
    r = loja.aniversarios(hoje)
    igual([(x[3]['nome'], x[0], x[2]) for x in r], [('A', 0, 36), ('B', 9, None), ('C', 361, 42)])


# ---------------------------------------------------------------- interface
_app = None


def janela():
    global _app
    from PyQt5.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    loader = SourceFileLoader('contatos_app', str(APP))
    m = module_from_spec(spec_from_loader('contatos_app', loader))
    loader.exec_module(m)
    return _app, m


def agenda():
    loja = loja_nova()
    loja.importar(GOOGLE)
    loja.salvar(D.novo_contato(nome='Zélia', sobrenome='Alves', emails=[{'rotulo': 'casa', 'valor': 'z@x.com'}]))
    loja.meta['ultima_importacao'] = []
    loja._gravar_meta()
    return D.Loja()


@caso
def interface_monta_claro_e_escuro():
    app, M = janela()
    agenda()
    j = M.Contatos()
    j.show()
    app.processEvents()
    assert not j.escuro and j.lista.cores.fundo.lightness() > 200
    textos = [j.lista.item(i).text() for i in range(j.lista.count())]
    igual(textos, ['A', 'Zélia Alves', 'L', 'Bruno Lima', 'P', 'Padaria Pão Quente', 'S', 'Ana Souza'],
          'cabeçalhos A–Z')
    igual([j.lateral.item(i).text() for i in range(j.lateral.count())],
          ['Todos os Contatos', 'Listas Inteligentes', 'Aniversários', 'Listas', 'Família', 'Trabalho'])
    igual(j.contagem.text(), '4 cartões')
    assert j.pilha.currentWidget() is j.rolo_ficha and j.uid, 'o primeiro já aparece'
    j.selecionar(j.loja.buscar('ana')[0]['uid'])
    assert j.ficha.c['nome'] == 'Ana'
    igual([l['rotulo'] for l in j.ficha._linhas][:4], ['celular', 'Recado', 'casa', 'trabalho'])
    assert not j.grab().isNull()
    # negrito no sobrenome, depois no nome
    igual(j._partes_nome(j.ficha.c), [('Ana', False), ('Souza', True)])
    j.definir('ordem', 'nome')
    igual(j._partes_nome(j.ficha.c), [('Ana', True), ('Souza', False)])
    igual(j.lista.item(1).text(), 'Ana Souza')
    j.definir('ordem', 'sobrenome')
    # busca
    j.busca.setText('pao')
    igual([j.lista.item(i).text() for i in range(j.lista.count())], ['Padaria Pão Quente'], 'busca sem cabeçalhos')
    j.busca.clear()
    j.close()
    os.environ['MACBOOK_APARENCIA'] = 'escuro'
    j = M.Contatos()
    j.show()
    app.processEvents()
    assert j.escuro and j.ficha.cores.fundo.lightness() < 60
    assert not j.grab().isNull()
    j.close()
    os.environ['MACBOOK_APARENCIA'] = 'claro'


@caso
def interface_editar_novo_e_cancelar():
    app, M = janela()
    agenda()
    j = M.Contatos()
    j.show()
    uid = j.loja.buscar('zélia')[0]['uid']
    j.selecionar(uid)
    assert j.editar() and j.editando and j.b_editar.text() == 'Concluído'
    ed = j.editor
    ed.adicionar('telefones')
    regs = ed.campos['listas']['telefones']
    igual(len(regs), 1)
    regs[0]['valor'].setText('+55 11 95555-0000')
    regs[0]['botao'].menu().actions()[2].trigger()        # casa
    ed.adicionar('enderecos')
    ed.campos['listas']['enderecos'][0]['partes']['rua'].setText('Rua Nova, 5')
    ed.campos['listas']['enderecos'][0]['partes']['cidade'].setText('Santos')
    ed._por_opcional('aniversario')
    ed.campos['aniversario'].setText('31/02')
    assert not j.concluir_edicao() and j.editando, 'data inválida não grava'
    ed.campos['aniversario'].setText('5/6/1992')
    ed.remover('emails', 0)
    assert j.editar(), '⌘L de novo conclui'
    assert not j.editando
    c = D.Loja().obter(uid)
    igual(c['telefones'], [{'rotulo': 'casa', 'valor': '+55 11 95555-0000'}])
    igual((c['enderecos'][0]['cidade'], c['aniversario'], c['emails']), ('Santos', '1992-06-05', []))
    # ⌘Z desfaz a edição
    j.desfazer()
    igual(D.Loja().obter(uid)['emails'][0]['valor'], 'z@x.com')
    # novo contato numa lista: já entra nela; vazio não grava
    j.escolher('g:Família')
    n0 = len(j.loja)
    j.novo_contato()
    j.concluir_edicao()
    igual(len(j.loja), n0, 'vazio descartado')
    c = j.novo_contato()
    j.editor.campos['nome'].setText('Caio')
    j.editor.campos['sobrenome'].setText('Prado')
    j.concluir_edicao()
    novo = j.loja.obter(c['uid'])
    igual((novo['nome'], novo['grupos']), ('Caio', ['Família']))
    igual(j.uid, c['uid'])
    # Esc cancela
    j.editar()
    j.editor.campos['nome'].setText('Outro')
    j.cancelar_edicao()
    igual(j.loja.obter(c['uid'])['nome'], 'Caio')
    # foto
    img = BASE / 'foto.png'
    from PyQt5.QtGui import QImage, QColor
    q = QImage(300, 200, QImage.Format_RGB32)
    q.fill(QColor('#ff9500'))
    q.save(str(img))
    j.editar()
    j.editor.escolher_foto(str(img))
    j.concluir_edicao()
    f = j.loja.obter(c['uid'])['foto']
    assert f and f[:2] == b'\xff\xd8', 'JPEG quadrado'
    j.close()


@caso
def interface_apagar_sempre_pergunta():
    app, M = janela()
    agenda()
    j = M.Contatos()
    j.show()
    perguntas = []
    resposta = ['Cancelar']
    j.perguntar = lambda *a, **k: (perguntas.append(a), resposta[0])[1]
    uid = j.loja.buscar('bruno')[0]['uid']
    j.selecionar(uid)
    n = len(j.loja)
    assert not j.apagar_selecionados()
    igual((len(perguntas), len(j.loja)), (1, n), 'cancelar não apaga')
    assert 'Bruno Lima' in perguntas[0][1]
    # ⌫ na lista também pergunta
    j.lista.setFocus()
    j.a_apagar_tecla.trigger()
    igual((len(perguntas), len(j.loja)), (2, n))
    resposta[0] = 'Apagar'
    assert j.apagar_selecionados()
    igual(len(j.loja), n - 1)
    assert j.uid and j.uid != uid, 'seleciona o vizinho'
    j.desfazer()
    igual(len(j.loja), n)
    # numa lista: Remover da Lista não apaga o cartão
    j.escolher('g:Trabalho')
    j.selecionar(uid)
    resposta[0] = 'Remover da Lista'
    assert j.apagar_selecionados()
    igual((len(j.loja), j.loja.obter(uid)['grupos']), (n, []))
    # editando, ⌘⌫ não apaga
    j.escolher('todos')
    j.selecionar(uid)
    j.editar()
    resposta[0] = 'Apagar'
    assert not j.apagar_selecionados()
    j.cancelar_edicao()
    # apagar lista pergunta
    resposta[0] = 'Cancelar'
    assert not j.apagar_lista('Família')
    resposta[0] = 'Apagar'
    assert j.apagar_lista('Família') and 'Família' not in j.loja.grupos()
    j.close()


@caso
def interface_acoes_dos_campos():
    app, M = janela()
    agenda()
    abertos = []
    M.abrir_externo = abertos.append
    j = M.Contatos()
    j.show()
    j.selecionar(j.loja.buscar('ana souza')[0]['uid'])
    j.acao_campo('emails', 0)
    igual(abertos[-1], 'mailto:ana.souza@exemplo.com')
    j.acao_campo('enderecos', 0)
    igual(abertos[-1], 'https://www.openstreetmap.org/search?query=Rua+das+Flores%2C+10%2C+S%C3%A3o+Paulo%2C+SP%2C+'
                       '01000-000%2C+Brasil')
    j.acao_campo('urls', 0)
    igual(abertos[-1], 'https://ana.exemplo.com')
    j.acao_campo('telefones', 0)
    from PyQt5.QtWidgets import QApplication
    igual(QApplication.clipboard().text(), '+55 11 91234-5678')
    igual(len(abertos), 3, 'telefone não abre nada')
    igual(M.url_web('exemplo.com'), 'https://exemplo.com')
    # clique no valor da ficha faz a ação; no rótulo abre o menu
    from PyQt5.QtCore import QEvent, QPointF, Qt
    from PyQt5.QtGui import QMouseEvent
    l = [x for x in j.ficha._linhas if x['campo'] == 'emails'][0]
    pt = l['r_val'].center()
    ev = QMouseEvent(QEvent.MouseButtonRelease, QPointF(pt), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
    j.ficha.mouseReleaseEvent(ev)
    igual(abertos[-1], 'mailto:ana.souza@exemplo.com')
    # botões de ação
    j.acao_botao('mapa', None)
    assert abertos[-1].startswith('https://www.openstreetmap.org/')
    g = j.letras_grandes('+55 11 91234-5678')
    assert g.isVisible()
    g.close()
    j.close()


@caso
def interface_listas_arrastar_e_meu_cartao():
    app, M = janela()
    agenda()
    j = M.Contatos()
    j.show()
    nome = j.nova_lista()
    igual(nome, 'Nova Lista')
    igual(j.atual, 'g:Nova Lista')
    j.lateral.renomeou.emit('Nova Lista', 'Vizinhos')
    app.processEvents()
    assert 'Vizinhos' in j.loja.grupos() and j.atual == 'g:Vizinhos'
    j.escolher('todos')
    ana = j.loja.buscar('ana souza')[0]['uid']
    j.selecionar(ana)
    md = j.lista.mime_de([ana])
    assert md.hasFormat(M.MIME_CONTATOS) and b'BEGIN:VCARD' in bytes(md.data('text/vcard'))
    assert md.urls() and md.urls()[0].toLocalFile().endswith('Ana Souza.vcf')
    j.lateral.soltou_contatos.emit('Vizinhos', [ana])
    igual([c['uid'] for c in j.loja.membros('Vizinhos')], [ana])
    it = j.lateral.item_de('g:Vizinhos')
    igual(it.data(M.Qt.UserRole + 3), 1, 'contagem na lateral')
    # meu cartão
    j.tornar_meu_cartao()
    igual(j.loja.meu_cartao(), ana)
    j.selecionar(j.loja.buscar('bruno')[0]['uid'])
    assert j.ir_meu_cartao() and j.uid == ana
    assert j.ficha.meu
    # aniversários
    j.escolher('aniversarios')
    igual([j.lista.item(i).text() for i in range(j.lista.count()) if j.lista.item(i).data(M.TIPO) == 'contato'],
          ['Ana Souza'])
    j.close()


@caso
def interface_importar_exportar_e_duplicados():
    app, M = janela()
    agenda()
    j = M.Contatos()
    j.show()
    respostas = []
    j.perguntar = lambda t, texto, info, botoes, padrao=0: (respostas.append((texto, info, botoes)),
                                                            botoes[0])[1]
    arq = BASE / 'google.vcf'
    arq.write_text(GOOGLE, encoding='utf-8')
    n = len(j.loja)
    feitos = j.importar_arquivos([str(arq)])
    igual(len(feitos), 3)
    igual(respostas[-1][2], ['Combinar', 'Manter os Dois', 'Cancelar'], 'avisa os que já existem')
    igual(len(j.loja), n, 'combinou')
    igual(j.atual, 'ultima')
    assert j.lateral.item_de('ultima') is not None
    # arrastar um .vcf para uma lista importa nela
    novo = BASE / 'novo.vcf'
    novo.write_text('BEGIN:VCARD\r\nVERSION:3.0\r\nN:Teles;Iara;;;\r\nEND:VCARD\r\n', encoding='utf-8')
    j.lateral.soltou_arquivos.emit('g:Família', [str(novo)])
    iara = j.loja.buscar('iara')[0]
    igual(iara['grupos'], ['Família'])
    igual(respostas[-1][2], ['Importar', 'Cancelar'])
    # soltar na janela
    from PyQt5.QtCore import QMimeData, QPoint, QUrl, Qt
    from PyQt5.QtGui import QDropEvent
    md = QMimeData()
    md.setUrls([QUrl.fromLocalFile(str(arq))])
    j.dropEvent(QDropEvent(QPoint(10, 10), Qt.CopyAction, md, Qt.LeftButton, Qt.NoModifier))
    app.processEvents()
    # exportar os selecionados
    j.escolher('todos')
    j.selecionar(iara['uid'])
    saida = j.exportar(j.lista.uids(), caminho=str(BASE / 'saida'))
    assert saida.endswith('saida.vcf')
    igual(D.ler_vcards(open(saida, encoding='utf-8').read())[0][0]['nome'], 'Iara')
    # duplicados
    j.loja.importar(GOOGLE, combinar=False)
    j.atualizar_lista()
    igual(len(j.loja.duplicados()), 3)
    igual(j.procurar_duplicados(confirmar=True), 3)
    igual(j.loja.duplicados(), [])
    # combinar selecionados
    a = j.loja.salvar(D.novo_contato(nome='Lia'))
    b = j.loja.salvar(D.novo_contato(nome='Lia M', emails=[{'rotulo': 'casa', 'valor': 'lia@x'}]))
    j.atualizar_lista()
    j.lista.clearSelection()
    for i in range(j.lista.count()):
        if j.lista.item(i).data(M.CHAVE) in (a, b):
            j.lista.item(i).setSelected(True)
    u = j.combinar_selecionados()
    igual(u, b, 'fica o mais completo')
    assert j.loja.obter(a) is None
    j.close()


@caso
def desktop_e_instalador():
    d = (AQUI / 'macbook-contatos.desktop').read_text(encoding='utf-8')
    for k in ('Exec=macbook-contatos %F', 'MimeType=text/vcard;text/x-vcard;text/directory;', 'X-Pomar-Nome=contatos',
              'Icon=macbook-contatos', 'StartupWMClass=macbook-contatos'):
        assert k in d, k
    s = (AQUI / 'instalar.sh').read_text(encoding='utf-8')
    assert '/usr/local/share/pomar/contatos/contatos_dados.py' in s and '--remover' in s
    assert (AQUI / 'macbook-contatos.svg').read_text().startswith('<svg')


def main():
    so = os.environ.get('SO', '')
    sel = [c for c in casos if so in c.__name__]
    ok = 0
    for c in sel:
        try:
            c()
            ok += 1
            print(f'OK    contatos: {c.__name__.replace("_", " ")}')
        except Exception as e:
            print(f'FALHA contatos: {c.__name__.replace("_", " ")}\n        → {e}')
            if os.environ.get('DEPURAR'):
                traceback.print_exc()
    print(f'== Contatos: {ok}/{len(sel)} OK')
    shutil.rmtree(BASE, ignore_errors=True)
    return 0 if ok == len(sel) else 1


if __name__ == '__main__':
    sys.exit(main())
