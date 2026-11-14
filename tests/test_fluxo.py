"""Testes de ponta a ponta do sistema 3R.

Como rodar (MySQL ligado), dentro da pasta do projeto:
    python tests/test_fluxo.py

Usa um banco SEPARADO chamado 'inf4t_teste' (criado e apagado pelo próprio teste),
"""
import sys, os, io, re, time, importlib
DB_TESTE = 'inf4t_teste'
os.environ['DB_NAME'] = DB_TESTE
proj = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(proj); sys.path.insert(0, proj)
import mysql.connector

def conn(db=None):
    return mysql.connector.connect(host=os.environ.get('DB_HOST', 'localhost'), user=os.environ.get('DB_USER', 'root'), password=os.environ.get('DB_PASSWORD', ''), **({'database': db} if db else {}))

def reset_db():
    c = conn(); cur = c.cursor(); cur.execute(f"DROP DATABASE IF EXISTS {DB_TESTE}")
    sql = open('schema.sql', encoding='utf-8').read().replace('inf4t', DB_TESTE)
    for bloco in sql.split(';'):
        linhas = [l for l in bloco.split('\n') if l.strip() and not l.strip().startswith('--')]
        if linhas: cur.execute('\n'.join(linhas))
    c.commit(); c.close()

def q(sql, params=()):
    c = conn(DB_TESTE); cur = c.cursor(); cur.execute(sql, params)
    try: rows = cur.fetchall()
    except Exception: rows = []
    c.commit(); c.close(); return rows

reset_db()
app = importlib.import_module('app').app
app.config['TESTING'] = True
ok = total = 0
def run(nome, fn):
    global ok, total
    total += 1
    try: r = bool(fn())
    except Exception as e: r = False; nome += f' [erro: {type(e).__name__}: {str(e)[:60]}]'
    ok += r; print(('PASS ' if r else 'FAIL ') + nome)

SENHA = 'senha1234'
def cad(c, nome, cnpj, email, senha=SENHA, uf='RS', senha2=None):
    return c.post('/cadastro', data=dict(nome_empresa=nome, cnpj=cnpj, email=email, telefone='51999999999', cidade='Sapiranga', estado=uf, segmento='teste', senha_1=senha, senha_2=senha2 or senha)).get_data(as_text=True)
def login(c, email, senha=SENHA): return c.post('/login', data=dict(email=email, senha_1=senha))
def publicar(c, titulo, cat=5, desc='descricao de teste', qtd='10', un='kg', foto=None, nome_foto='f.png'):
    d = dict(titulo=titulo, categoria_id=str(cat), descricao=desc, quantidade=qtd, unidade=un)
    if foto is not None: d['foto'] = (io.BytesIO(foto), nome_foto)
    return c.post('/materiais/novo', data=d, content_type='multipart/form-data')
def n(sql, p=()): return q(sql, p)[0][0]
def gerar_cnpj(base12):
    def dv(base, pesos):
        r = sum((ord(c) - 48) * p for c, p in zip(base, pesos)) % 11
        return '0' if r < 2 else str(11 - r)
    d1 = dv(base12, [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    d2 = dv(base12 + d1, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    return base12 + d1 + d2
PNG = b'\x89PNG\r\n\x1a\n' + b'0' * 100

ca, cb, cc = app.test_client(), app.test_client(), app.test_client()
print('--- CADASTRO E VALIDAÇÕES ---')
run('cadastro válido (CNPJ numérico formatado)', lambda: 'Cadastro realizado' in cad(ca, 'Empresa Alfa', '00.000.000/0001-91', 'alfa@t.com'))
run('cadastro válido (CNPJ só dígitos)', lambda: 'Cadastro realizado' in cad(cb, 'Empresa Beta', '33000167000101', 'beta@t.com'))
run('cadastro válido (terceira empresa)', lambda: 'Cadastro realizado' in cad(cc, 'Empresa Gama', '00.360.305/0001-04', 'gama@t.com'))
run('CNPJ alfanumérico com dígito errado é recusado', lambda: 'CNPJ inválido' in cad(app.test_client(), 'Alfa Ruim', '12.ABC.345/01DE-36', 'ar@t.com'))
run('CNPJ inválido é recusado', lambda: 'CNPJ inválido' in cad(app.test_client(), 'X', '11111111111111', 'x@t.com'))
run('CNPJ repetido com outra formatação é recusado', lambda: 'já cadastrado' in cad(app.test_client(), 'Empresa Clone', '00000000000191', 'clone@t.com') and n("SELECT COUNT(*) FROM empresas WHERE nome_empresa='Empresa Clone'") == 0)
run('CNPJ alfanumérico (formato novo da Receita) é aceito', lambda: 'Cadastro realizado' in cad(app.test_client(), 'Empresa Delta', '12.ABC.345/01DE-35', 'delta@t.com'))
run('UF inválida é recusada', lambda: n("SELECT COUNT(*) FROM empresas WHERE nome_empresa='UF Ruim'") == 0 if 'inválido' in cad(app.test_client(), 'UF Ruim', gerar_cnpj('222222220001'), 'uf@t.com', uf='XX') else False)
run('e-mail sem formato válido é recusado', lambda: (cad(app.test_client(), 'Sem Email', gerar_cnpj('112223330001'), 'semarroba'), n("SELECT COUNT(*) FROM empresas WHERE nome_empresa='Sem Email'") == 0)[1])
run('senha curta (3 caracteres) é recusada', lambda: (cad(app.test_client(), 'Senha Curta', gerar_cnpj('114447770001'), 'curta@t.com', senha='abc'), n("SELECT COUNT(*) FROM empresas WHERE nome_empresa='Senha Curta'") == 0)[1])
run('senhas diferentes são recusadas', lambda: 'não são iguais' in cad(app.test_client(), 'Dif', gerar_cnpj('123456780001'), 'dif@t.com', senha2='outrasenha1'))

print('--- LOGIN E ACESSO ---')
run('login correto vai pra /home', lambda: login(ca, 'alfa@t.com').headers['Location'].endswith('/home'))
login(cb, 'beta@t.com'); login(cc, 'gama@t.com')
run('senha errada: "Senha incorreta"', lambda: 'Senha incorreta' in login(app.test_client(), 'alfa@t.com', 'errada123').get_data(as_text=True))
run('injeção de SQL no login não entra', lambda: 'E-mail não cadastrado' in app.test_client().post('/login', data={'email': "' OR '1'='1", 'senha_1': 'x'}).get_data(as_text=True))
run('rota protegida sem login redireciona pro login', lambda: app.test_client().get('/materiais').headers['Location'].endswith('/login'))

print('--- MATERIAIS ---')
idA = n("SELECT id FROM empresas WHERE email='alfa@t.com'"); idB = n("SELECT id FROM empresas WHERE email='beta@t.com'"); idC = n("SELECT id FROM empresas WHERE email='gama@t.com'")
publicar(ca, 'Vidro Temperado', desc='DESC-UNICA-123', foto=PNG)
m1 = n("SELECT id FROM materiais WHERE titulo='Vidro Temperado'")
run('publicar com foto grava o nome da foto e o arquivo existe', lambda: (lambda f: f and os.path.exists(os.path.join('static', 'uploads', f)))(q("SELECT foto FROM materiais WHERE id=%s", (m1,))[0][0]))
run('foto publicada é servida pelo navegador', lambda: app.test_client().get('/static/uploads/' + q("SELECT foto FROM materiais WHERE id=%s", (m1,))[0][0]).status_code == 200)
run('quantidade negativa é recusada', lambda: (publicar(ca, 'Neg', qtd='-5'), n("SELECT COUNT(*) FROM materiais WHERE titulo='Neg'") == 0)[1])
run('quantidade zero é recusada', lambda: (publicar(ca, 'Zero', qtd='0'), n("SELECT COUNT(*) FROM materiais WHERE titulo='Zero'") == 0)[1])
run('formato de foto não permitido (.exe) é recusado', lambda: 'Formato de imagem não permitido' in publicar(ca, 'Exe', foto=b'MZ', nome_foto='virus.exe').get_data(as_text=True))
run('upload muito grande (6 MB) é recusado com 413', lambda: publicar(ca, 'Grande', foto=b'0' * (6 * 1024 * 1024)).status_code == 413)
run('XSS: <script> no título aparece como texto', lambda: (publicar(ca, '<script>alert(1)</script>'), (lambda h: '&lt;script&gt;alert(1)' in h and '<script>alert(1)' not in h)(cb.get('/comprar').get_data(as_text=True)))[1])
run('editar material de outra empresa é bloqueado', lambda: cb.get(f'/materiais/editar/{m1}').headers['Location'].endswith('/materiais'))
cb.post(f'/materiais/excluir/{m1}'); cb.post(f'/materiais/status/{m1}', data={'status': 'concluido'})
run('excluir/mudar status de outra empresa não afeta o material', lambda: q("SELECT status FROM materiais WHERE id=%s", (m1,))[0][0] == 'disponivel')

print('--- COMPRAR E INTERESSE ---')
htmlB = cb.get('/comprar').get_data(as_text=True)
run('Comprar mostra o material de outra empresa', lambda: 'Vidro Temperado' in htmlB)
run('Comprar mostra a descrição do material', lambda: 'DESC-UNICA-123' in htmlB)
run('Comprar não mostra os materiais da própria empresa', lambda: 'Vidro Temperado' not in ca.get('/comprar').get_data(as_text=True))
cb.post(f'/interesses/novo/{m1}'); cb.post(f'/interesses/novo/{m1}')
run('interesse grava uma única vez (sem duplicar)', lambda: n("SELECT COUNT(*) FROM interesses WHERE material_id=%s AND empresa_interessada_id=%s", (m1, idB)) == 1)
ca.post(f'/interesses/novo/{m1}')
run('empresa não pode demonstrar interesse no próprio material', lambda: n("SELECT COUNT(*) FROM interesses WHERE empresa_interessada_id=%s", (idA,)) == 0)
publicar(ca, 'Madeira Reservada', cat=3); m2 = n("SELECT id FROM materiais WHERE titulo='Madeira Reservada'")
ca.post(f'/materiais/status/{m2}', data={'status': 'reservado'}); cc.post(f'/interesses/novo/{m2}')
run('não dá pra demonstrar interesse em material reservado', lambda: n("SELECT COUNT(*) FROM interesses WHERE material_id=%s", (m2,)) == 0)
run('interesse em material inexistente não quebra', lambda: cc.post('/interesses/novo/99999').status_code in (301, 302))
bell = lambda h: re.search(r'Interesses recebidos">\s*🔔\s*<span class="badge">(\d+)</span>', h)
msgb = lambda h: re.search(r'title="Mensagens">\s*💬\s*<span class="badge">(\d+)</span>', h)
run('vendedor vê o sino com contador 1', lambda: (lambda m: m and m.group(1) == '1')(bell(ca.get('/home').get_data(as_text=True))))
run('tela de interesses lista quem se interessou', lambda: 'Empresa Beta' in ca.get('/interesses/recebidos').get_data(as_text=True))
run('contador do sino zera depois de abrir a tela', lambda: bell(ca.get('/home').get_data(as_text=True)) is None)

print('--- CHAT ---')
cb.post(f'/mensagens/{idA}', data={'conteudo': 'MSG-UM-xyz'}); cb.post(f'/mensagens/{idA}', data={'conteudo': 'MSG-DOIS-xyz'})
time.sleep(1.1); cc.post(f'/mensagens/{idA}', data={'conteudo': 'aaa segunda empresa'})
run('vendedor vê contador de mensagens 3', lambda: (lambda m: m and m.group(1) == '3')(msgb(ca.get('/home').get_data(as_text=True))))
hl = ca.get('/mensagens').get_data(as_text=True)
run('lista de conversas: a mais recente aparece primeiro', lambda: 0 <= hl.find('Empresa Gama') < hl.find('Empresa Beta'))
hc = ca.get(f'/mensagens/{idB}').get_data(as_text=True)
run('conversa mostra as mensagens na ordem de envio', lambda: 0 <= hc.find('MSG-UM-xyz') < hc.find('MSG-DOIS-xyz'))
run('abrir a conversa marca como lida (sobra 1 de outra empresa)', lambda: (lambda m: m and m.group(1) == '1')(msgb(ca.get('/home').get_data(as_text=True))))
run('não dá pra abrir conversa consigo mesma', lambda: ca.get(f'/mensagens/{idA}').headers['Location'].endswith('/mensagens'))

print('--- PERFIL, HOME E SOBRE ---')
run('perfil abre e mostra a empresa', lambda: 'Empresa Alfa' in ca.get('/perfil').get_data(as_text=True))
def perfil(**kw):
    d = dict(nome_empresa='Empresa Alfa', email='alfa@t.com', telefone='5133334444', cidade='Sapiranga', estado='RS', segmento='vidros', nova_senha='', nova_senha_2=''); d.update(kw)
    return ca.post('/perfil', data=d)
perfil(telefone='5133334444', segmento='vidros planos')
run('perfil salva alterações', lambda: q("SELECT telefone, segmento FROM empresas WHERE id=%s", (idA,))[0] == ('5133334444', 'vidros planos'))
run('perfil recusa UF inválida', lambda: 'inválido' in perfil(estado='XX').get_data(as_text=True))
run('perfil recusa e-mail de outra empresa', lambda: 'já está em uso' in perfil(email='beta@t.com').get_data(as_text=True))
run('perfil recusa nova senha curta', lambda: 'pelo menos' in perfil(nova_senha='abc', nova_senha_2='abc').get_data(as_text=True))
run('perfil recusa e-mail sem formato válido', lambda: 'inválido' in perfil(email='semarroba').get_data(as_text=True))
perfil(nova_senha='novasenha99', nova_senha_2='novasenha99')
run('troca de senha no perfil: nova senha entra e a antiga não', lambda: login(app.test_client(), 'alfa@t.com', 'novasenha99').headers['Location'].endswith('/home') and 'Senha incorreta' in login(app.test_client(), 'alfa@t.com', SENHA).get_data(as_text=True))
hh = ca.get('/home')
run('home abre com categorias, feed e rodapé', lambda: hh.status_code == 200 and 'Recém-publicados' in hh.get_data(as_text=True) and 'Área de atuação' in hh.get_data(as_text=True))
run('página Sobre nós abre', lambda: ca.get('/sobre').status_code == 200)
run('busca por categoria encontra o material', lambda: 'Vidro Temperado' in cb.get('/comprar?q=Vidro').get_data(as_text=True))
print('--- CONFIGURAÇÃO ---')
run('chave da sessão não é a que estava fixa no código', lambda: app.secret_key != 'meu_segredo_123')
fotos = [r[0] for r in q("SELECT foto FROM materiais WHERE foto IS NOT NULL")]
for f in fotos:
    caminho = os.path.join('static', 'uploads', f)
    if os.path.exists(caminho): os.remove(caminho)
c = conn(); cur = c.cursor(); cur.execute(f"DROP DATABASE IF EXISTS {DB_TESTE}"); c.close()
print(f'\nRESULTADO: {ok}/{total} verificações passaram')
sys.exit(0 if ok == total else 1)
