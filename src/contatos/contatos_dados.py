"""Contatos do Pomar OS: os dados, sem interface (usados pelo app Contatos e pelo Correio, para completar endereços).

Formato no disco (compartilhado; ver README.md):
- Um vCard por contato em ~/.local/share/pomar/contatos/<UID>.vcf (gravado em vCard 3.0, UTF-8, CRLF, linhas
  dobradas em 75 octetos, como o Contatos do macOS exporta). Lê vCard 2.1, 3.0 e 4.0.
- As listas (grupos) de cada contato ficam no próprio cartão, em CATEGORIES. A ordem das listas (e as vazias),
  o "Meu Cartão" e a última importação ficam em .pomar-contatos.json, na mesma pasta.
- Apagar move o arquivo para .apagados/ (dá para desfazer); só os *.vcf da pasta contam.

Uso pelos outros apps (sem PyQt):
    import contatos_dados as C
    loja = C.Loja()                         # ou C.Loja('/outra/pasta')
    loja.buscar('ana')                      # contatos (dicts) que combinam com o texto
    C.completar('ana', n=8)                 # [{'nome', 'email', 'rotulo', 'uid'}] para o campo Para:
    loja.recarregar_se_mudou()              # relê se algum .vcf mudou

Um contato é um dict: uid, prefixo, nome, meio, sobrenome, sufixo, apelido, empresa, departamento, cargo,
e_empresa (bool), telefones/emails/urls ([{'rotulo', 'valor'}]), enderecos ([{'rotulo', 'rua', 'cidade',
'estado', 'cep', 'pais'}]), aniversario ('AAAA-MM-DD' ou '--MM-DD'), notas, foto (bytes ou None), foto_tipo,
grupos ([nomes]), extra (linhas do vCard que não entendemos, guardadas como vieram), rev.

Ambiente: POMAR_CONTATOS_DADOS (pasta dos dados; senão $XDG_DATA_HOME/pomar/contatos).
"""
import base64
import binascii
import copy
import json
import os
import re
import shutil
import time
import unicodedata
import uuid
from datetime import date

__version__ = '1.0'
META = '.pomar-contatos.json'
APAGADOS = '.apagados'
PRODID = '-//Pomar OS//Contatos 1.0//PT'

ROTULOS_TELEFONE = ['celular', 'iPhone', 'casa', 'trabalho', 'escola', 'principal', 'fax residencial',
                    'fax comercial', 'pager', 'outro']
ROTULOS_EMAIL = ['casa', 'trabalho', 'escola', 'iCloud', 'outro']
ROTULOS_ENDERECO = ['casa', 'trabalho', 'escola', 'outro']
ROTULOS_URL = ['página inicial', 'casa', 'trabalho', 'escola', 'outro']
ROTULOS = {'telefones': ROTULOS_TELEFONE, 'emails': ROTULOS_EMAIL, 'enderecos': ROTULOS_ENDERECO,
           'urls': ROTULOS_URL}
CAMPOS_LISTA = ('telefones', 'emails', 'urls', 'enderecos')
CAMPOS_TEXTO = ('prefixo', 'nome', 'meio', 'sobrenome', 'sufixo', 'apelido', 'empresa', 'departamento', 'cargo',
                'aniversario', 'notas')
PARTES_END = ('rua', 'cidade', 'estado', 'cep', 'pais')
GRUPOS_IGNORADOS = {'mycontacts', 'starred'}        # do Google Contatos: "Meus contatos" e "Com estrela"
MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro',
         'novembro', 'dezembro']

# Rótulos do macOS (X-ABLabel:_$!<Mobile>!$_) e tipos do vCard → rótulo em português
_APPLE = {'mobile': 'celular', 'iphone': 'iPhone', 'home': 'casa', 'work': 'trabalho', 'main': 'principal',
          'homefax': 'fax residencial', 'workfax': 'fax comercial', 'otherfax': 'fax', 'pager': 'pager',
          'other': 'outro', 'homepage': 'página inicial', 'school': 'escola', 'anniversary': 'aniversário de casamento'}
_TIPO_TEL = {'cell': 'celular', 'iphone': 'iPhone', 'home': 'casa', 'work': 'trabalho', 'main': 'principal',
             'pager': 'pager', 'other': 'outro', 'school': 'escola'}
_TIPO_GERAL = {'home': 'casa', 'work': 'trabalho', 'other': 'outro', 'school': 'escola', 'icloud': 'iCloud'}
# Ida: rótulo → TYPE (o que não estiver aqui vai como itemN.X-ABLabel)
_PARA_TIPO = {
    'telefones': {'celular': ['CELL', 'VOICE'], 'iPhone': ['IPHONE', 'CELL', 'VOICE'], 'casa': ['HOME', 'VOICE'],
                  'trabalho': ['WORK', 'VOICE'], 'principal': ['MAIN'], 'fax residencial': ['HOME', 'FAX'],
                  'fax comercial': ['WORK', 'FAX'], 'pager': ['PAGER'], 'outro': ['OTHER', 'VOICE']},
    'emails': {'casa': ['INTERNET', 'HOME'], 'trabalho': ['INTERNET', 'WORK'], 'outro': ['INTERNET', 'OTHER']},
    'enderecos': {'casa': ['HOME'], 'trabalho': ['WORK'], 'outro': ['OTHER']},
    'urls': {'casa': ['HOME'], 'trabalho': ['WORK'], 'outro': ['OTHER']},
}
_APPLE_IDA = {'página inicial': '_$!<HomePage>!$_', 'escola': '_$!<School>!$_', 'fax': '_$!<OtherFAX>!$_'}


def dir_dados():
    d = os.environ.get('POMAR_CONTATOS_DADOS')
    if not d:
        base = os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share')
        d = os.path.join(base, 'pomar', 'contatos')
    os.makedirs(d, exist_ok=True)
    return d


def normalizar(s):
    """Sem acento e em minúsculas: 'José' → 'jose' (busca e ordem)."""
    s = unicodedata.normalize('NFKD', s or '')
    return ''.join(ch for ch in s if not unicodedata.combining(ch)).casefold()


def digitos(s):
    return re.sub(r'\D', '', s or '')


def novo_contato(**campos):
    c = {'uid': str(uuid.uuid4()).upper(), 'e_empresa': False, 'foto': None, 'foto_tipo': '', 'grupos': [],
         'extra': [], 'rev': ''}
    for k in CAMPOS_TEXTO:
        c[k] = ''
    for k in CAMPOS_LISTA:
        c[k] = []
    for k, v in campos.items():
        c[k] = v
    return c


# ---------------------------------------------------------------- vCard: leitura
def _desdobrar(texto):
    """Junta as linhas dobradas (CRLF + espaço/tab) e as quebras suaves do quoted-printable do vCard 2.1."""
    texto = texto.lstrip('\ufeff').replace('\r\n', '\n').replace('\r', '\n')
    texto = re.sub(r'\n[ \t]', '', texto)
    linhas, acum = [], None
    for l in texto.split('\n'):
        if acum is not None:
            acum = acum[:-1] + l
            if not acum.endswith('='):
                linhas.append(acum)
                acum = None
            continue
        cab = l.split(':', 1)[0].upper()
        if 'QUOTED-PRINTABLE' in cab and l.endswith('=') and ':' in l:
            acum = l
            continue
        linhas.append(l)
    if acum is not None:
        linhas.append(acum[:-1])
    return [l for l in linhas if l.strip()]


def _linha(l):
    """'item1.TEL;TYPE=CELL,VOICE;PREF=1:+55…' → (grupo, NOME, {param: [valores]}, valor)."""
    aspas, i = False, 0
    for i, ch in enumerate(l):
        if ch == '"':
            aspas = not aspas
        elif ch == ':' and not aspas:
            break
    else:
        return None
    cab, valor = l[:i], l[i + 1:]
    partes, atual, aspas = [], '', False
    for ch in cab:
        if ch == '"':
            aspas = not aspas
        if ch == ';' and not aspas:
            partes.append(atual)
            atual = ''
        else:
            atual += ch
    partes.append(atual)
    nome = partes[0].strip()
    grupo = ''
    if '.' in nome:
        grupo, nome = nome.rsplit('.', 1)
    params = {}
    for p in partes[1:]:
        if '=' in p:
            k, v = p.split('=', 1)
            vals = [x.strip().strip('"') for x in re.split(r',(?=(?:[^"]*"[^"]*")*[^"]*$)', v)]
        else:                              # vCard 2.1: ;HOME;VOICE
            k, vals = 'TYPE', [p]
        k = k.strip().upper()
        if k == 'TYPE':                    # TYPE="cell,voice" (4.0) = TYPE=cell,voice
            vals = [y.strip() for x in vals for y in x.split(',')]
        params.setdefault(k, []).extend(x for x in vals if x)
    return grupo.lower(), nome.upper(), params, valor


def _desescapar(s):
    return re.sub(r'\\(.)', lambda m: '\n' if m.group(1) in 'nN' else m.group(1), s)


def _dividir(s, sep=';'):
    """Divide nos separadores sem barra antes e desescapa cada parte."""
    partes, atual, i = [], '', 0
    while i < len(s):
        ch = s[i]
        if ch == '\\' and i + 1 < len(s):
            atual += s[i:i + 2]
            i += 2
            continue
        if ch == sep:
            partes.append(atual)
            atual = ''
        else:
            atual += ch
        i += 1
    partes.append(atual)
    return [_desescapar(p) for p in partes]


def _qp(valor, charset):
    bruto = re.sub(r'=([0-9A-Fa-f]{2})', lambda m: chr(int(m.group(1), 16)), valor)
    try:
        return bruto.encode('latin-1').decode(charset or 'utf-8')
    except (UnicodeError, LookupError):
        return bruto


def _tipos(params):
    return [t.lower() for t in params.get('TYPE', [])]


def _rotulo_apple(t):
    m = re.fullmatch(r'_\$!<(.+)>!\$_', t.strip())
    if m:
        return _APPLE.get(m.group(1).lower(), m.group(1).lower())
    return t.strip()


def _rotulo(campo, params):
    tipos = _tipos(params)
    if campo == 'telefones':
        if 'fax' in tipos:
            return 'fax residencial' if 'home' in tipos else 'fax comercial' if 'work' in tipos else 'fax'
        for t in ('iphone', 'cell', 'main', 'pager', 'home', 'work', 'school', 'other'):
            if t in tipos:
                return _TIPO_TEL[t]
        return 'celular' if not [t for t in tipos if t not in ('pref', 'cell')] else 'outro'
    for t in ('home', 'work', 'school', 'icloud', 'other'):
        if t in tipos:
            return _TIPO_GERAL[t]
    return {'urls': 'página inicial', 'emails': 'casa', 'enderecos': 'casa'}[campo]


def _data(valor, params=None):
    """BDAY em qualquer forma → 'AAAA-MM-DD' ou '--MM-DD' (ano omitido)."""
    v = valor.strip().split('T')[0]
    m = re.fullmatch(r'(\d{4})-?(\d{2})-?(\d{2})', v)
    if m:
        a, me, d = m.groups()
        if a == '1604' or (params and params.get('X-APPLE-OMIT-YEAR')):
            return f'--{me}-{d}'
        return f'{a}-{me}-{d}'
    m = re.fullmatch(r'--(\d{2})-?(\d{2})', v)
    if m:
        return f'--{m.group(1)}-{m.group(2)}'
    return ''


def _foto(params, valor):
    """(bytes, tipo) da PHOTO: base64 do 2.1/3.0 ou data: URI do 4.0. URL externa → None."""
    enc = [e.lower() for e in params.get('ENCODING', [])]
    tipo = ''
    if valor.startswith('data:'):
        m = re.match(r'data:([^;,]*)(;base64)?,(.*)', valor, re.S)
        if not m:
            return None, ''
        tipo = m.group(1).split('/')[-1].upper()
        dado = m.group(3)
        if not m.group(2):
            return None, ''
    elif 'b' in enc or 'base64' in enc:
        dado = valor
        tipo = (params.get('TYPE') or [''])[0].split('/')[-1].upper()
    else:
        return None, ''
    try:
        b = base64.b64decode(re.sub(r'\s', '', dado) + '===', validate=False)
    except (binascii.Error, ValueError):
        return None, ''
    if not tipo:
        tipo = 'PNG' if b[:4] == b'\x89PNG' else 'JPEG'
    return (b or None), ('JPEG' if tipo == 'JPG' else tipo)


def ler_vcards(texto):
    """Texto com um ou mais vCards → (contatos, listas). `listas`: {nome: [uids]} dos cartões KIND:group."""
    contatos, listas = [], {}
    cartao = None
    for l in _desdobrar(texto):
        p = _linha(l)
        if not p:
            continue
        grupo, nome, params, valor = p
        if nome == 'BEGIN' and valor.strip().upper() == 'VCARD':
            cartao = []
            continue
        if nome == 'END' and valor.strip().upper() == 'VCARD':
            if cartao is not None:
                c, membros = _montar(cartao)
                if membros is not None:
                    listas.setdefault(c['nome'] or c['empresa'] or 'Lista', []).extend(membros)
                elif any(c[k] for k in CAMPOS_TEXTO + CAMPOS_LISTA) or c['foto']:
                    contatos.append(c)
            cartao = None
            continue
        if cartao is not None:
            cartao.append((grupo, nome, params, valor, l))
    return contatos, listas


def _montar(linhas):
    c = novo_contato()
    c['uid'] = ''
    rotulos, brutos = {}, {}         # itemN → rótulo (X-ABLabel) e a linha original
    for grupo, nome, params, valor, l in linhas:
        if nome == 'X-ABLABEL' and grupo:
            rotulos[grupo] = _rotulo_apple(_desescapar(valor))
            brutos[grupo] = l
    eh_lista, membros, fn = False, [], ''
    for grupo, nome, params, valor, bruta in linhas:
        if [e for e in params.get('ENCODING', []) if e.upper() == 'QUOTED-PRINTABLE']:
            valor = _qp(valor, (params.get('CHARSET') or [''])[0])
        if nome == 'VERSION' or nome == 'PRODID' or nome == 'X-ABLABEL':
            continue
        if nome == 'N':
            p = _dividir(valor) + [''] * 5
            c['sobrenome'], c['nome'], c['meio'], c['prefixo'], c['sufixo'] = [x.strip() for x in p[:5]]
        elif nome == 'FN':
            fn = _desescapar(valor).strip()
        elif nome == 'NICKNAME':
            c['apelido'] = _desescapar(valor).strip()
        elif nome == 'ORG':
            p = _dividir(valor) + ['']
            c['empresa'], c['departamento'] = p[0].strip(), '; '.join(x.strip() for x in p[1:] if x.strip())
        elif nome == 'TITLE':
            c['cargo'] = _desescapar(valor).strip()
        elif nome in ('TEL', 'EMAIL', 'URL'):
            campo = {'TEL': 'telefones', 'EMAIL': 'emails', 'URL': 'urls'}[nome]
            v = _desescapar(valor).strip()
            if nome == 'TEL' and v.lower().startswith('tel:'):
                v = v[4:]
            if not v:
                continue
            item = {'rotulo': rotulos.get(grupo) or _rotulo(campo, params), 'valor': v}
            pref = 'pref' in _tipos(params) or params.get('PREF') == ['1']
            c[campo].insert(0, item) if pref else c[campo].append(item)
        elif nome == 'ADR':
            p = [x.strip() for x in _dividir(valor)] + [''] * 7
            rua = ', '.join(x for x in (p[2], p[1]) if x)          # rua e complemento (extended)
            item = {'rotulo': rotulos.get(grupo) or _rotulo('enderecos', params), 'rua': rua, 'cidade': p[3],
                    'estado': p[4], 'cep': p[5], 'pais': p[6]}
            if any(item[k] for k in PARTES_END):
                c['enderecos'].append(item)
        elif nome == 'BDAY':
            c['aniversario'] = _data(valor, params)
        elif nome == 'NOTE':
            c['notas'] = _desescapar(valor).strip()
        elif nome == 'PHOTO':
            b, t = _foto(params, valor)
            if b:
                c['foto'], c['foto_tipo'] = b, t
            else:
                c['extra'].append(bruta)
        elif nome == 'CATEGORIES':
            for g in _dividir(valor, ','):
                g = g.strip()
                if g and normalizar(g) not in GRUPOS_IGNORADOS and g not in c['grupos']:
                    c['grupos'].append(g)
        elif nome == 'UID':
            c['uid'] = re.sub(r'^urn:uuid:', '', _desescapar(valor).strip(), flags=re.I)
        elif nome == 'REV':
            c['rev'] = valor.strip()
        elif nome == 'X-ABSHOWAS':
            c['e_empresa'] = valor.strip().upper() == 'COMPANY'
        elif nome in ('KIND', 'X-ADDRESSBOOKSERVER-KIND'):
            eh_lista = valor.strip().lower() == 'group'
        elif nome in ('MEMBER', 'X-ADDRESSBOOKSERVER-MEMBER'):
            membros.append(re.sub(r'^urn:uuid:', '', valor.strip(), flags=re.I))
        elif nome in ('LABEL', 'X-ABUID', 'X-ABADR', 'AGENT'):
            continue
        else:
            if grupo and grupo in rotulos:       # itemN.X-ABDATE etc.: guarda junto com o rótulo
                c['extra'].append(bruta)
                c['extra'].append(brutos[grupo])
            else:
                c['extra'].append(bruta)
    if not any(c[k] for k in ('nome', 'sobrenome', 'empresa')) and fn:
        p = fn.split()
        if len(p) > 1:
            c['nome'], c['sobrenome'] = ' '.join(p[:-1]), p[-1]
        else:
            c['nome'] = fn
    if not c['uid']:
        c['uid'] = str(uuid.uuid4()).upper()
    c['extra'] = list(dict.fromkeys(c['extra']))
    return c, (membros if eh_lista else None)


# ---------------------------------------------------------------- vCard: gravação
def _escapar(s):
    return (s or '').replace('\\', '\\\\').replace('\n', '\\n').replace(';', '\\;').replace(',', '\\,')


def dobrar(linha):
    """Dobra em 75 octetos (UTF-8), sem cortar um caractere ao meio; continuação começa com espaço."""
    b = linha.encode('utf-8')
    if len(b) <= 75:
        return linha
    partes, atual, tam, limite = [], '', 0, 75
    for ch in linha:
        n = len(ch.encode('utf-8'))
        if tam + n > limite:
            partes.append(atual)
            atual, tam, limite = '', 0, 74
        atual += ch
        tam += n
    partes.append(atual)
    return '\r\n '.join(partes)


def nome_completo(c):
    p = [c.get(k, '') for k in ('prefixo', 'nome', 'meio', 'sobrenome', 'sufixo')]
    return ' '.join(x for x in p if x).strip()


def gravar_vcard(c):
    """Um contato → texto vCard 3.0 (CRLF, dobrado)."""
    L = ['BEGIN:VCARD', 'VERSION:3.0', 'PRODID:' + PRODID]
    L.append('N:' + ';'.join(_escapar(c.get(k, '')) for k in ('sobrenome', 'nome', 'meio', 'prefixo', 'sufixo')))
    L.append('FN:' + _escapar(nome_exibicao(c)))
    if c.get('apelido'):
        L.append('NICKNAME:' + _escapar(c['apelido']))
    if c.get('empresa') or c.get('departamento'):
        L.append('ORG:' + _escapar(c.get('empresa', '')) + (';' + _escapar(c['departamento'])
                                                            if c.get('departamento') else ''))
    if c.get('cargo'):
        L.append('TITLE:' + _escapar(c['cargo']))
    if c.get('e_empresa'):
        L.append('X-ABShowAs:COMPANY')
    # itemN novos depois dos que vieram guardados em `extra` (X-ABDATE etc.), para os rótulos não se trocarem
    n = max([int(m.group(1)) for l in c.get('extra', []) for m in [re.match(r'item(\d+)\.', l, re.I)] if m] or [0])

    def item(prop, campo, rot, valor, pref):
        nonlocal n
        tipos = _PARA_TIPO.get(campo, {}).get(rot)
        if tipos is not None:
            t = ''.join(f';TYPE={x}' for x in tipos + (['pref'] if pref else []))
            L.append(f'{prop}{t}:{valor}')
            return
        n += 1
        base = {'emails': ['INTERNET'], 'telefones': ['VOICE']}.get(campo, [])
        t = ''.join(f';TYPE={x}' for x in base + (['pref'] if pref else []))
        L.append(f'item{n}.{prop}{t}:{valor}')
        L.append(f'item{n}.X-ABLabel:' + _APPLE_IDA.get(rot, _escapar(rot or 'outro')))

    for i, t in enumerate(c.get('telefones', [])):
        item('TEL', 'telefones', t.get('rotulo'), _escapar(t['valor']), i == 0)
    for i, e in enumerate(c.get('emails', [])):
        item('EMAIL', 'emails', e.get('rotulo'), _escapar(e['valor']), i == 0)
    for a in c.get('enderecos', []):
        v = ';'.join(_escapar(x) for x in ('', '', a.get('rua', ''), a.get('cidade', ''), a.get('estado', ''),
                                           a.get('cep', ''), a.get('pais', '')))
        item('ADR', 'enderecos', a.get('rotulo'), v, False)
    for u in c.get('urls', []):
        item('URL', 'urls', u.get('rotulo'), _escapar(u['valor']), False)
    aniv = c.get('aniversario', '')
    if aniv.startswith('--'):
        L.append(f'BDAY;X-APPLE-OMIT-YEAR=1604:1604-{aniv[2:]}')
    elif aniv:
        L.append('BDAY:' + aniv)
    if c.get('notas'):
        L.append('NOTE:' + _escapar(c['notas']))
    if c.get('foto'):
        L.append(f"PHOTO;ENCODING=b;TYPE={c.get('foto_tipo') or 'JPEG'}:" +
                 base64.b64encode(c['foto']).decode('ascii'))
    if c.get('grupos'):
        L.append('CATEGORIES:' + ','.join(_escapar(g) for g in c['grupos']))
    L.extend(c.get('extra', []))
    L.append('UID:' + c['uid'])
    if c.get('rev'):
        L.append('REV:' + c['rev'])
    L.append('END:VCARD')
    return '\r\n'.join(dobrar(l) for l in L) + '\r\n'


def gravar_vcards(contatos):
    return ''.join(gravar_vcard(c) for c in contatos)


# ---------------------------------------------------------------- nomes, ordem, aniversários
def nome_exibicao(c, sobrenome_primeiro=False):
    """O nome da lista e do cartão: 'Ana Souza' (ou 'Souza, Ana'); empresa se marcada ou sem nome."""
    if c.get('e_empresa') and c.get('empresa'):
        return c['empresa']
    n, s = ' '.join(x for x in (c.get('nome'), c.get('meio')) if x), c.get('sobrenome', '')
    if n or s:
        if sobrenome_primeiro and n and s:
            return f'{s}, {n}'
        return ' '.join(x for x in (n, s) if x)
    if c.get('empresa'):
        return c['empresa']
    if c.get('apelido'):
        return c['apelido']
    for k in ('emails', 'telefones'):
        if c.get(k):
            return c[k][0]['valor']
    return 'Sem Nome'


def chave_ordem(c, por_sobrenome=True):
    if c.get('e_empresa') and c.get('empresa'):
        k = [c['empresa']]
    elif por_sobrenome:
        k = [c.get('sobrenome') or c.get('nome') or '', c.get('nome') if c.get('sobrenome') else '']
    else:
        k = [c.get('nome') or c.get('sobrenome') or '', c.get('sobrenome') if c.get('nome') else '']
    if not k[0]:
        k = [nome_exibicao(c)]
    return tuple(normalizar(x) for x in k) + (c.get('uid', ''),)


def letra(c, por_sobrenome=True):
    """Letra do cabeçalho da seção (A–Z, ou #)."""
    k = chave_ordem(c, por_sobrenome)[0][:1].upper()
    return k if 'A' <= k <= 'Z' else '#'


def iniciais(c):
    if c.get('e_empresa') and c.get('empresa'):
        return c['empresa'][:1].upper()
    n, s = c.get('nome', ''), c.get('sobrenome', '')
    r = (n[:1] + s[:1]).upper()
    if r:
        return r
    t = nome_exibicao(c)
    return (t[:1] if t[:1].isalnum() else '?').upper()


def data_aniversario(c):
    """(ano ou None, mês, dia) do aniversário, ou None."""
    a = c.get('aniversario') or ''
    m = re.fullmatch(r'(\d{4}|-)-?(\d{2})-(\d{2})', a.replace('--', '-'))
    if not m:
        return None
    ano = None if m.group(1) == '-' else int(m.group(1))
    try:
        date(2000, int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None
    return ano, int(m.group(2)), int(m.group(3))


def proximo_aniversario(c, hoje=None):
    """(dias até o próximo, data, idade que fará ou None)."""
    d = data_aniversario(c)
    if not d:
        return None
    hoje = hoje or date.today()
    ano, m, dia = d
    for a in (hoje.year, hoje.year + 1, hoje.year + 2):
        try:
            prox = date(a, m, dia)
        except ValueError:            # 29/2 em ano comum: 1º/3
            prox = date(a, 3, 1)
        if prox >= hoje:
            return (prox - hoje).days, prox, (prox.year - ano if ano else None)
    return None


def texto_aniversario(c):
    d = data_aniversario(c)
    if not d:
        return ''
    ano, m, dia = d
    return f'{dia} de {MESES[m - 1]}' + (f' de {ano}' if ano else '')


def texto_endereco(a):
    """Endereço no formato brasileiro, em linhas."""
    linhas = [a.get('rua', '')]
    cid = ' – '.join(x for x in (a.get('cidade', ''), a.get('estado', '')) if x)
    linhas.append(cid)
    if a.get('cep'):
        linhas.append(('CEP ' if re.fullmatch(r'\d{5}-?\d{3}', a['cep']) else '') + a['cep'])
    linhas.append(a.get('pais', ''))
    return '\n'.join(x for x in linhas if x)


def interpretar_data(texto):
    """'14/03/1985', '14/3', '1985-03-14' → 'AAAA-MM-DD' / '--MM-DD'; inválida → None; vazia → ''."""
    t = (texto or '').strip()
    if not t:
        return ''
    m = re.fullmatch(r'(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{2,4}))?', t)
    if m:
        d, me, a = int(m.group(1)), int(m.group(2)), m.group(3)
        if a and len(a) == 2:
            a = str(1900 + int(a) if int(a) > date.today().year % 100 else 2000 + int(a))
    else:
        v = _data(t)
        if not v:
            return None
        return v
    try:
        date(int(a) if a else 2000, me, d)
    except ValueError:
        return None
    return f'{int(a):04d}-{me:02d}-{d:02d}' if a else f'--{me:02d}-{d:02d}'


def data_para_texto(aniv):
    d = data_aniversario({'aniversario': aniv})
    if not d:
        return ''
    ano, m, dia = d
    return f'{dia:02d}/{m:02d}' + (f'/{ano}' if ano else '')


# ---------------------------------------------------------------- busca
def _texto_busca(c):
    p = [c.get(k, '') for k in ('prefixo', 'nome', 'meio', 'sobrenome', 'sufixo', 'apelido', 'empresa',
                                'departamento', 'cargo', 'notas')]
    p += [e['valor'] for e in c.get('emails', [])] + [u['valor'] for u in c.get('urls', [])]
    p += [a.get(k, '') for a in c.get('enderecos', []) for k in PARTES_END]
    p += c.get('grupos', [])
    return normalizar(' '.join(p))


def combina(c, texto):
    """Todas as palavras do texto aparecem no cartão (sem acento); números também batem com telefones."""
    palavras = normalizar(texto).split()
    if not palavras:
        return True
    alvo = c.get('_busca')
    if alvo is None:
        alvo = _texto_busca(c)
    tels = ' '.join(digitos(t['valor']) for t in c.get('telefones', []))
    for p in palavras:
        if p in alvo:
            continue
        d = digitos(p)
        if d and len(d) >= 2 and d == re.sub(r'[\s()+.-]', '', p) and d in tels:
            continue
        return False
    return True


# ---------------------------------------------------------------- duplicados e combinação
def _chave_dup(c):
    n = normalizar(' '.join(x for x in (c.get('nome'), c.get('meio'), c.get('sobrenome')) if x))
    n = re.sub(r'\s+', ' ', n).strip()
    if n:
        return 'n:' + n
    if c.get('empresa'):
        return 'e:' + normalizar(c['empresa']).strip()
    if c.get('emails'):
        return 'm:' + c['emails'][0]['valor'].strip().casefold()
    return None


def _igual_valor(campo, a, b):
    if campo == 'telefones':
        da, db = digitos(a['valor']), digitos(b['valor'])
        return da[-8:] == db[-8:] if min(len(da), len(db)) >= 8 else da == db
    if campo == 'enderecos':
        return all(normalizar(a.get(k, '')).strip() == normalizar(b.get(k, '')).strip() for k in ('rua', 'cep')) \
            and normalizar(a.get('cidade', '')) == normalizar(b.get('cidade', ''))
    return a['valor'].strip().casefold() == b['valor'].strip().casefold()


def combinar_cartoes(cartoes):
    """Vários dicts → um (o primeiro é a base; os outros completam o que faltar, sem repetir)."""
    base = copy.deepcopy(cartoes[0])
    for c in cartoes[1:]:
        for k in CAMPOS_TEXTO:
            if k == 'notas':
                if c.get('notas') and c['notas'].strip() not in (base.get('notas') or ''):
                    base['notas'] = '\n\n'.join(x for x in (base.get('notas'), c['notas']) if x)
            elif not base.get(k) and c.get(k):
                base[k] = c[k]
        for k in CAMPOS_LISTA:
            for item in c.get(k, []):
                if not any(_igual_valor(k, item, b) for b in base[k]):
                    base[k].append(copy.deepcopy(item))
        if not base.get('foto') and c.get('foto'):
            base['foto'], base['foto_tipo'] = c['foto'], c.get('foto_tipo', '')
        for g in c.get('grupos', []):
            if g not in base['grupos']:
                base['grupos'].append(g)
        for l in c.get('extra', []):
            if l not in base['extra']:
                base['extra'].append(l)
        base['e_empresa'] = base.get('e_empresa') or (c.get('e_empresa') and not (base.get('nome') or
                                                                                  base.get('sobrenome')))
    return base


def _peso(c):
    return sum(len(c.get(k, [])) for k in CAMPOS_LISTA) + sum(1 for k in CAMPOS_TEXTO if c.get(k)) + \
        (3 if c.get('foto') else 0)


# ---------------------------------------------------------------- loja
class Loja:
    def __init__(self, pasta=None):
        self.pasta = pasta or dir_dados()
        os.makedirs(self.pasta, exist_ok=True)
        self.por_uid = {}
        self.arquivo = {}
        self.meta = {}
        self._marcas = None
        self.carregar()

    # ---------- arquivos
    def _arq(self, uid):
        return os.path.join(self.pasta, re.sub(r'[^A-Za-z0-9._-]', '_', uid).lstrip('.') + '.vcf')

    def _marca(self):
        m = []
        try:
            for n in sorted(os.listdir(self.pasta)):
                if n.endswith('.vcf') or n == META:
                    st = os.stat(os.path.join(self.pasta, n))
                    m.append((n, st.st_mtime_ns, st.st_size))
        except OSError:
            pass
        return m

    @staticmethod
    def _ler_texto(caminho):
        with open(caminho, 'rb') as f:
            b = f.read()
        for cod in ('utf-8-sig', 'cp1252', 'latin-1'):
            try:
                return b.decode(cod)
            except UnicodeDecodeError:
                continue
        return b.decode('utf-8', 'replace')

    def carregar(self):
        self.por_uid, self.arquivo = {}, {}
        try:
            nomes = sorted(n for n in os.listdir(self.pasta) if n.endswith('.vcf') and not n.startswith('.'))
        except OSError:
            nomes = []
        for n in nomes:
            caminho = os.path.join(self.pasta, n)
            try:
                cs, _ = ler_vcards(self._ler_texto(caminho))
            except OSError:
                continue
            for c in cs:
                if c['uid'] in self.por_uid:          # mesmo UID em dois arquivos: o primeiro vale
                    continue
                c['_busca'] = _texto_busca(c)
                self.por_uid[c['uid']] = c
                self.arquivo[c['uid']] = caminho
        try:
            with open(os.path.join(self.pasta, META), encoding='utf-8') as f:
                m = json.load(f)
            self.meta = m if isinstance(m, dict) else {}
        except (OSError, ValueError):
            self.meta = {}
        self.meta.setdefault('grupos', [])
        self.meta.setdefault('meu_cartao', None)
        self.meta.setdefault('ultima_importacao', [])
        for c in self.por_uid.values():               # listas que só existem nos cartões entram na ordem
            for g in c['grupos']:
                if g not in self.meta['grupos']:
                    self.meta['grupos'].append(g)
        self._marcas = self._marca()

    def recarregar_se_mudou(self):
        if self._marca() != self._marcas:
            self.carregar()
            return True
        return False

    def _gravar_atomico(self, caminho, texto):
        tmp = caminho + '.tmp'
        with open(tmp, 'w', encoding='utf-8', newline='') as f:
            f.write(texto)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, caminho)

    def _gravar_meta(self):
        self._gravar_atomico(os.path.join(self.pasta, META), json.dumps(self.meta, ensure_ascii=False, indent=1))
        self._marcas = self._marca()

    # ---------- consulta
    def contatos(self, por_sobrenome=True):
        return sorted(self.por_uid.values(), key=lambda c: chave_ordem(c, por_sobrenome))

    def obter(self, uid):
        return self.por_uid.get(uid)

    def __len__(self):
        return len(self.por_uid)

    def buscar(self, texto='', grupo=None, por_sobrenome=True):
        r = []
        for c in self.contatos(por_sobrenome):
            if grupo is not None and grupo not in c['grupos']:
                continue
            if combina(c, texto):
                r.append(c)
        return r

    def completar(self, texto, n=8):
        """Para o Para:/Cc: do Correio: [{'nome', 'email', 'rotulo', 'uid'}] cujo nome ou e-mail começa com o texto
        (em qualquer palavra, sem acento). Meu cartão por último."""
        t = normalizar(texto).strip()
        if not t:
            return []
        r = []
        for c in self.contatos(por_sobrenome=False):
            nome = nome_exibicao(c)
            palavras = normalizar(' '.join((nome, c.get('apelido', ''), c.get('empresa', '')))).split()
            casa_nome = any(p.startswith(t) for p in palavras) or normalizar(nome).startswith(t)
            for e in c.get('emails', []):
                em = e['valor'].strip()
                if casa_nome or em.casefold().startswith(t) or \
                        any(p.startswith(t) for p in re.split(r'[@._-]', em.casefold())):
                    r.append({'nome': nome, 'email': em, 'rotulo': e.get('rotulo', ''), 'uid': c['uid']})
        meu = self.meta.get('meu_cartao')
        r.sort(key=lambda x: x['uid'] == meu)
        return r[:n]

    def todos_os_emails(self):
        return [{'nome': nome_exibicao(c), 'email': e['valor'], 'rotulo': e.get('rotulo', ''), 'uid': c['uid']}
                for c in self.contatos(False) for e in c.get('emails', [])]

    def por_email(self, email):
        e = (email or '').strip().casefold()
        for c in self.por_uid.values():
            if any(x['valor'].strip().casefold() == e for x in c.get('emails', [])):
                return c
        return None

    def aniversarios(self, hoje=None):
        """[(dias até, data, idade ou None, contato)] dos que têm aniversário, do mais próximo ao mais distante."""
        r = []
        for c in self.por_uid.values():
            p = proximo_aniversario(c, hoje)
            if p:
                r.append((p[0], p[1], p[2], c))
        r.sort(key=lambda x: (x[0], chave_ordem(x[3])))
        return r

    # ---------- gravação
    def salvar(self, c):
        """Grava (cria ou atualiza) um contato; devolve o uid."""
        c = {k: v for k, v in c.items() if not k.startswith('_')}
        if not c.get('uid'):
            c['uid'] = str(uuid.uuid4()).upper()
        for k in CAMPOS_TEXTO:
            c.setdefault(k, '')
        for k in CAMPOS_LISTA + ('grupos', 'extra'):
            c.setdefault(k, [])
        c['rev'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        caminho = self.arquivo.get(c['uid']) or self._arq(c['uid'])
        if caminho in self.arquivo.values() and self._outros_no_arquivo(c['uid'], caminho):
            caminho = self._arq(c['uid'])                # arquivo com vários cartões: este passa a ter o seu
        self._gravar_atomico(caminho, gravar_vcard(c))
        c['_busca'] = _texto_busca(c)
        self.por_uid[c['uid']] = c
        self.arquivo[c['uid']] = caminho
        novos = [g for g in c['grupos'] if g not in self.meta['grupos']]
        if novos:
            self.meta['grupos'].extend(novos)
            self._gravar_meta()
        self._marcas = self._marca()
        return c['uid']

    def _outros_no_arquivo(self, uid, caminho):
        return any(u != uid and a == caminho for u, a in self.arquivo.items())

    def apagar(self, uids):
        """Move os arquivos para .apagados/ e devolve os contatos (para desfazer com `restaurar`)."""
        if isinstance(uids, str):
            uids = [uids]
        lixo = os.path.join(self.pasta, APAGADOS)
        os.makedirs(lixo, exist_ok=True)
        saiu = []
        for u in uids:
            c = self.por_uid.pop(u, None)
            if not c:
                continue
            saiu.append(c)
            caminho = self.arquivo.pop(u, None)
            if caminho and os.path.exists(caminho):
                for outro in [x for x, a in self.arquivo.items() if a == caminho]:
                    novo = self._arq(outro)                    # arquivo com vários cartões: separa os outros antes
                    if novo == caminho:
                        novo = novo[:-4] + '-' + uuid.uuid4().hex[:6] + '.vcf'
                    self.arquivo[outro] = novo
                    self.salvar(self.por_uid[outro])
                destino = os.path.join(lixo, f'{int(time.time())}-{os.path.basename(caminho)}')
                try:
                    shutil.move(caminho, destino)
                except OSError:
                    os.remove(caminho)
            if self.meta.get('meu_cartao') == u:
                self.meta['meu_cartao'] = None
        self._gravar_meta()
        return saiu

    def restaurar(self, contatos):
        for c in contatos:
            self.salvar(c)

    # ---------- meu cartão
    def meu_cartao(self):
        u = self.meta.get('meu_cartao')
        return u if u in self.por_uid else None

    def definir_meu_cartao(self, uid):
        self.meta['meu_cartao'] = uid
        self._gravar_meta()

    # ---------- listas (grupos)
    def grupos(self):
        return list(self.meta['grupos'])

    def membros(self, grupo):
        return [c for c in self.contatos() if grupo in c['grupos']]

    def criar_grupo(self, nome='Nova Lista'):
        base, n, nome = nome.strip() or 'Nova Lista', 2, nome.strip() or 'Nova Lista'
        while nome in self.meta['grupos']:
            nome = f'{base} {n}'
            n += 1
        self.meta['grupos'].append(nome)
        self._gravar_meta()
        return nome

    def renomear_grupo(self, antigo, novo):
        novo = novo.strip()
        if not novo or novo == antigo or novo in self.meta['grupos']:
            return False
        self.meta['grupos'] = [novo if g == antigo else g for g in self.meta['grupos']]
        for c in list(self.por_uid.values()):
            if antigo in c['grupos']:
                c['grupos'] = [novo if g == antigo else g for g in c['grupos']]
                self.salvar(c)
        self._gravar_meta()
        return True

    def apagar_grupo(self, nome):
        """Tira a lista (os contatos ficam)."""
        for c in list(self.por_uid.values()):
            if nome in c['grupos']:
                c['grupos'] = [g for g in c['grupos'] if g != nome]
                self.salvar(c)
        self.meta['grupos'] = [g for g in self.meta['grupos'] if g != nome]
        self._gravar_meta()

    def adicionar_ao_grupo(self, nome, uids):
        if nome not in self.meta['grupos']:
            self.meta['grupos'].append(nome)
            self._gravar_meta()
        n = 0
        for u in uids:
            c = self.por_uid.get(u)
            if c and nome not in c['grupos']:
                c['grupos'].append(nome)
                self.salvar(c)
                n += 1
        return n

    def remover_do_grupo(self, nome, uids):
        for u in uids:
            c = self.por_uid.get(u)
            if c and nome in c['grupos']:
                c['grupos'] = [g for g in c['grupos'] if g != nome]
                self.salvar(c)

    # ---------- duplicados
    def duplicados(self):
        """[[uids]] de cartões com o mesmo nome (ou mesma empresa/e-mail se sem nome), o mais completo primeiro."""
        grupos = {}
        for c in self.contatos():
            k = _chave_dup(c)
            if k:
                grupos.setdefault(k, []).append(c)
        r = []
        for cs in grupos.values():
            if len(cs) > 1:
                cs.sort(key=lambda c: -_peso(c))
                r.append([c['uid'] for c in cs])
        return r

    def combinar(self, uids):
        """Combina os cartões num só (o primeiro uid fica); devolve o uid que ficou."""
        cs = [self.por_uid[u] for u in uids if u in self.por_uid]
        if not cs:
            return None
        if len(cs) == 1:
            return cs[0]['uid']
        novo = combinar_cartoes(cs)
        meu = self.meta.get('meu_cartao') in [c['uid'] for c in cs]
        outros = [c['uid'] for c in cs[1:]]
        self.salvar(novo)
        self.apagar(outros)
        if meu:
            self.definir_meu_cartao(novo['uid'])
        return novo['uid']

    # ---------- importar e exportar
    def analisar_importacao(self, texto):
        """(contatos, listas, quantos já existem: mesmo UID ou mesmo nome)."""
        cs, listas = ler_vcards(texto)
        chaves = {_chave_dup(c): c['uid'] for c in self.por_uid.values()}
        dup = sum(1 for c in cs if c['uid'] in self.por_uid or (_chave_dup(c) and _chave_dup(c) in chaves))
        return cs, listas, dup

    def importar(self, origem, combinar=True, grupo=None):
        """Importa um texto ou arquivo .vcf (um ou vários cartões). combinar=True junta com o cartão que já existe
        (mesmo UID ou mesmo nome); False mantém os dois. Devolve os uids importados (Última Importação)."""
        texto = origem
        if '\n' not in origem and os.path.isfile(origem):
            texto = self._ler_texto(origem)
        cs, listas, _dup = self.analisar_importacao(texto)
        uid_antigo_novo = {}
        chaves = {}
        for c in self.por_uid.values():
            k = _chave_dup(c)
            if k:
                chaves.setdefault(k, c['uid'])
        feitos = []
        for c in cs:
            antigo = c['uid']
            if grupo and grupo not in c['grupos']:
                c['grupos'].append(grupo)
            alvo = None
            if combinar:
                if c['uid'] in self.por_uid:
                    alvo = c['uid']
                elif _chave_dup(c) in chaves:
                    alvo = chaves[_chave_dup(c)]
            if alvo:
                novo = combinar_cartoes([self.por_uid[alvo], c])
                novo['uid'] = alvo
                for k in CAMPOS_TEXTO:          # o importado é mais novo: os textos dele valem
                    if c.get(k) and k != 'notas':
                        novo[k] = c[k]
                if c.get('foto'):
                    novo['foto'], novo['foto_tipo'] = c['foto'], c['foto_tipo']
                self.salvar(novo)
                u = alvo
            else:
                if c['uid'] in self.por_uid or c['uid'] in uid_antigo_novo.values():
                    c['uid'] = str(uuid.uuid4()).upper()
                u = self.salvar(c)
                k = _chave_dup(c)
                if k:
                    chaves.setdefault(k, u)
            uid_antigo_novo[antigo] = u
            if u not in feitos:
                feitos.append(u)
        for nome, membros in listas.items():
            self.adicionar_ao_grupo(nome, [uid_antigo_novo.get(m, m) for m in membros])
        self.meta['ultima_importacao'] = feitos
        self._gravar_meta()
        return feitos

    def ultima_importacao(self):
        return [u for u in self.meta.get('ultima_importacao', []) if u in self.por_uid]

    def exportar(self, uids=None):
        """Texto .vcf com os contatos (todos, se uids=None), na ordem da lista."""
        if uids is None:
            cs = self.contatos()
        else:
            cs = [self.por_uid[u] for u in uids if u in self.por_uid]
        return gravar_vcards(cs)


# ---------------------------------------------------------------- atalho para o Correio
_loja = None


def completar(texto, n=8, pasta=None):
    """[{'nome', 'email', 'rotulo', 'uid'}] para completar endereços. Relê sozinho se os arquivos mudaram."""
    global _loja
    alvo = pasta or dir_dados()
    if _loja is None or _loja.pasta != alvo:
        _loja = Loja(alvo)
    else:
        _loja.recarregar_se_mudou()
    return _loja.completar(texto, n)
