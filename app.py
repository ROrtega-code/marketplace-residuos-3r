from flask import Flask, redirect, render_template, request, session, url_for
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import mysql.connector
import os
import re
import secrets
import uuid

from conexao import conectar

app = Flask(__name__)


def carregar_chave_secreta():
    """A chave que assina o cookie de sessão não fica mais escrita no código.
    Vem da variável de ambiente SECRET_KEY ou, se ela não existir, de um arquivo
    local '.secret_key', criado sozinho na primeira execução."""
    chave = os.environ.get('SECRET_KEY')
    if chave:
        return chave
    caminho = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.secret_key')
    if os.path.exists(caminho):
        with open(caminho, encoding='utf-8') as arquivo:
            return arquivo.read().strip()
    chave = secrets.token_hex(32)
    with open(caminho, 'w', encoding='utf-8') as arquivo:
        arquivo.write(chave)
    return chave


app.secret_key = carregar_chave_secreta()
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # limite de 5 MB por envio (fotos)

UPLOAD_FOLDER = os.path.join('static', 'uploads')
EXTENSOES_PERMITIDAS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
SENHA_MINIMA = 8
UNIDADES_PERMITIDAS = {'g', 'kg', 't'}
ESTADOS_BR = {'AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MT', 'MS',
              'MG', 'PA', 'PB', 'PR', 'PE', 'PI', 'RJ', 'RN', 'RS', 'RO', 'RR', 'SC',
              'SP', 'SE', 'TO'}


def extensao_permitida(nome_arquivo):
    return '.' in nome_arquivo and nome_arquivo.rsplit('.', 1)[1].lower() in EXTENSOES_PERMITIDAS


def normalizar_cnpj(cnpj):
    """Deixa só letras e números, em maiúsculas (tira pontos, barra e traço)."""
    return re.sub(r'[^0-9A-Z]', '', cnpj.upper())


def cnpj_valido(cnpj):
    """Confere o CNPJ pelo algoritmo real de dígito verificador, não só a
    quantidade de caracteres. Aceita o CNPJ numérico tradicional e o alfanumérico
    (12 caracteres entre letras e números + 2 dígitos) que a Receita Federal
    passou a emitir em 31/07/2026: cada caractere vale o seu código ASCII menos 48
    (0 a 9 valem 0 a 9; A vale 17, B vale 18...)."""
    cnpj = normalizar_cnpj(cnpj)
    if not re.fullmatch(r'[0-9A-Z]{12}[0-9]{2}', cnpj) or cnpj == cnpj[0] * 14:
        return False

    def calcular_digito(base, pesos):
        soma = sum((ord(c) - 48) * p for c, p in zip(base, pesos))
        resto = soma % 11
        return '0' if resto < 2 else str(11 - resto)

    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    pesos2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    digito1 = calcular_digito(cnpj[:12], pesos1)
    digito2 = calcular_digito(cnpj[:12] + digito1, pesos2)

    return cnpj[-2:] == digito1 + digito2


def email_valido(email):
    return len(email) <= 150 and re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email) is not None


def quantidade_valida(valor):
    return isinstance(valor, str) and valor.isdigit() and int(valor) > 0


def estado_valido(uf):
    return uf.upper() in ESTADOS_BR


def login_obrigatorio(rota):
    """Bloqueia o acesso a rotas que exigem uma empresa logada.
    Reaproveitável nas rotas de materiais/interesses das próximas etapas."""
    @wraps(rota)
    def wrapper(*args, **kwargs):
        if 'empresa_id' not in session:
            return redirect(url_for('login'))
        return rota(*args, **kwargs)
    return wrapper


@app.errorhandler(413)
def arquivo_grande(erro):
    return "A imagem é grande demais (máximo de 5 MB). Volte e escolha uma foto menor.", 413


@app.context_processor
def injetar_notificacoes():
    """Deixa notificacoes_count e mensagens_count disponíveis em todos os
    templates automaticamente, sem precisar passar isso em cada render_template."""
    if 'empresa_id' not in session:
        return {}
    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute(
        """SELECT COUNT(*) FROM interesses i
           JOIN materiais m ON m.id = i.material_id
           WHERE m.empresa_id = %s AND i.visualizado = FALSE""",
        (session['empresa_id'],)
    )
    count_interesses = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM mensagens WHERE destinatario_id = %s AND lida = FALSE",
        (session['empresa_id'],)
    )
    count_mensagens = cursor.fetchone()[0]

    cursor.close()
    conexao.close()
    return {'notificacoes_count': count_interesses, 'mensagens_count': count_mensagens}


@app.route('/')
def index():
    if 'empresa_id' in session:
        return redirect(url_for('home'))
    return redirect(url_for('login'))


@app.route('/materiais')
@login_obrigatorio
def materiais():
    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute(
        """SELECT m.id, m.titulo, m.quantidade, m.unidade, m.status, c.nome, m.foto
           FROM materiais m
           JOIN categorias c ON c.id = m.categoria_id
           WHERE m.empresa_id = %s
           ORDER BY m.data_publicacao DESC""",
        (session['empresa_id'],)
    )
    lista = cursor.fetchall()
    cursor.close()
    conexao.close()
    return render_template('materiais.html', materiais=lista)


@app.route('/materiais/novo', methods=['GET', 'POST'])
@login_obrigatorio
def novo_material():
    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute("SELECT id, nome FROM categorias ORDER BY nome")
    categorias = cursor.fetchall()
    cursor.close()
    conexao.close()

    if request.method == 'GET':
        return render_template('novo_material.html', categorias=categorias)

    titulo = request.form.get('titulo', '').strip()
    categoria_id = request.form.get('categoria_id', '').strip()
    descricao = request.form.get('descricao', '').strip()
    quantidade = request.form.get('quantidade', '').strip()
    unidade = request.form.get('unidade', '').strip()
    foto = request.files.get('foto')

    if not all([titulo, categoria_id, quantidade, unidade]):
        return render_template('novo_material.html', categorias=categorias, msg="Preencha todos os campos obrigatórios")

    if not quantidade_valida(quantidade):
        return render_template('novo_material.html', categorias=categorias, msg="Quantidade precisa ser um número inteiro maior que zero")

    if unidade not in UNIDADES_PERMITIDAS:
        return render_template('novo_material.html', categorias=categorias, msg="Selecione uma unidade válida")

    nome_foto = None
    if foto and foto.filename:
        if not extensao_permitida(foto.filename):
            return render_template('novo_material.html', categorias=categorias, msg="Formato de imagem não permitido")
        nome_seguro = secure_filename(foto.filename)
        nome_foto = f"{uuid.uuid4().hex}_{nome_seguro}"
        os.makedirs(UPLOAD_FOLDER, exist_ok=True)
        foto.save(os.path.join(UPLOAD_FOLDER, nome_foto))

    conexao = conectar()
    cursor = conexao.cursor()
    try:
        cursor.execute(
            """INSERT INTO materiais (empresa_id, categoria_id, titulo, descricao, quantidade, unidade, foto)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (session['empresa_id'], categoria_id, titulo, descricao, quantidade, unidade, nome_foto)
        )
        conexao.commit()
    except mysql.connector.Error:
        conexao.rollback()
        return render_template('novo_material.html', categorias=categorias, msg="Não foi possível publicar o material. Tente novamente.")
    finally:
        cursor.close()
        conexao.close()

    return redirect(url_for('materiais'))


@app.route('/materiais/editar/<int:material_id>', methods=['GET', 'POST'])
@login_obrigatorio
def editar_material(material_id):
    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute("SELECT id, nome FROM categorias ORDER BY nome")
    categorias = cursor.fetchall()
    cursor.execute(
        """SELECT id, empresa_id, titulo, categoria_id, descricao, quantidade, unidade, foto
           FROM materiais WHERE id = %s""",
        (material_id,)
    )
    material = cursor.fetchone()
    cursor.close()
    conexao.close()

    if not material or material[1] != session['empresa_id']:
        return redirect(url_for('materiais'))

    if request.method == 'GET':
        return render_template('editar_material.html', material=material, categorias=categorias)

    titulo = request.form.get('titulo', '').strip()
    categoria_id = request.form.get('categoria_id', '').strip()
    descricao = request.form.get('descricao', '').strip()
    quantidade = request.form.get('quantidade', '').strip()
    unidade = request.form.get('unidade', '').strip()
    foto = request.files.get('foto')

    if not all([titulo, categoria_id, quantidade, unidade]):
        return render_template('editar_material.html', material=material, categorias=categorias, msg="Preencha todos os campos obrigatórios")

    if not quantidade_valida(quantidade):
        return render_template('editar_material.html', material=material, categorias=categorias, msg="Quantidade precisa ser um número inteiro maior que zero")

    if unidade not in UNIDADES_PERMITIDAS:
        return render_template('editar_material.html', material=material, categorias=categorias, msg="Selecione uma unidade válida")

    nome_foto = material[7]
    if foto and foto.filename:
        if not extensao_permitida(foto.filename):
            return render_template('editar_material.html', material=material, categorias=categorias, msg="Formato de imagem não permitido")
        nome_seguro = secure_filename(foto.filename)
        nome_foto = f"{uuid.uuid4().hex}_{nome_seguro}"
        os.makedirs(UPLOAD_FOLDER, exist_ok=True)
        foto.save(os.path.join(UPLOAD_FOLDER, nome_foto))

    conexao = conectar()
    cursor = conexao.cursor()
    try:
        cursor.execute(
            """UPDATE materiais
               SET titulo=%s, categoria_id=%s, descricao=%s, quantidade=%s, unidade=%s, foto=%s
               WHERE id=%s AND empresa_id=%s""",
            (titulo, categoria_id, descricao, quantidade, unidade, nome_foto, material_id, session['empresa_id'])
        )
        conexao.commit()
    except mysql.connector.Error:
        conexao.rollback()
        return render_template('editar_material.html', material=material, categorias=categorias, msg="Não foi possível salvar as alterações. Tente novamente.")
    finally:
        cursor.close()
        conexao.close()

    return redirect(url_for('materiais'))


@app.route('/materiais/excluir/<int:material_id>', methods=['POST'])
@login_obrigatorio
def excluir_material(material_id):
    conexao = conectar()
    cursor = conexao.cursor()
    try:
        cursor.execute(
            "DELETE FROM materiais WHERE id=%s AND empresa_id=%s",
            (material_id, session['empresa_id'])
        )
        conexao.commit()
    except mysql.connector.Error:
        conexao.rollback()
    finally:
        cursor.close()
        conexao.close()

    return redirect(url_for('materiais'))


@app.route('/materiais/status/<int:material_id>', methods=['POST'])
@login_obrigatorio
def mudar_status(material_id):
    novo_status = request.form.get('status', '')
    if novo_status not in ('disponivel', 'reservado', 'concluido'):
        return redirect(url_for('materiais'))

    conexao = conectar()
    cursor = conexao.cursor()
    try:
        cursor.execute(
            "UPDATE materiais SET status=%s WHERE id=%s AND empresa_id=%s",
            (novo_status, material_id, session['empresa_id'])
        )
        conexao.commit()
    except mysql.connector.Error:
        conexao.rollback()
    finally:
        cursor.close()
        conexao.close()

    return redirect(url_for('materiais'))


@app.route('/comprar')
@login_obrigatorio
def comprar():
    termo = request.args.get('q', '').strip()

    conexao = conectar()
    cursor = conexao.cursor()

    sql = """SELECT m.id, m.titulo, m.descricao, m.quantidade, m.unidade, m.foto,
                    c.nome AS categoria, e.id AS vendedor_id, e.nome_empresa AS vendedor,
                    (SELECT COUNT(*) FROM interesses i
                       WHERE i.material_id = m.id AND i.empresa_interessada_id = %s) AS ja_interessado
             FROM materiais m
             JOIN categorias c ON c.id = m.categoria_id
             JOIN empresas e ON e.id = m.empresa_id
             WHERE m.empresa_id != %s AND m.status = 'disponivel'"""
    params = [session['empresa_id'], session['empresa_id']]

    if termo:
        sql += " AND (m.titulo LIKE %s OR m.descricao LIKE %s OR c.nome LIKE %s)"
        like = f"%{termo}%"
        params += [like, like, like]

    sql += " ORDER BY m.data_publicacao DESC"

    cursor.execute(sql, params)
    lista = cursor.fetchall()
    cursor.close()
    conexao.close()
    return render_template('comprar.html', materiais=lista, termo=termo)


@app.route('/interesses/novo/<int:material_id>', methods=['POST'])
@login_obrigatorio
def novo_interesse(material_id):
    conexao = conectar()
    cursor = conexao.cursor()
    try:
        # só vale pra material que existe, está disponível e é de outra empresa
        cursor.execute(
            "SELECT empresa_id, status FROM materiais WHERE id = %s",
            (material_id,)
        )
        material = cursor.fetchone()
        if not material or material[0] == session['empresa_id'] or material[1] != 'disponivel':
            return redirect(url_for('comprar'))

        cursor.execute(
            "SELECT id FROM interesses WHERE material_id = %s AND empresa_interessada_id = %s",
            (material_id, session['empresa_id'])
        )
        if not cursor.fetchone():
            cursor.execute(
                "INSERT INTO interesses (material_id, empresa_interessada_id) VALUES (%s, %s)",
                (material_id, session['empresa_id'])
            )
            conexao.commit()
    except mysql.connector.Error:
        conexao.rollback()
    finally:
        cursor.close()
        conexao.close()

    return redirect(url_for('comprar'))


@app.route('/interesses/recebidos')
@login_obrigatorio
def interesses_recebidos():
    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute(
        """SELECT e.id, m.titulo, e.nome_empresa, i.data_interesse
           FROM interesses i
           JOIN materiais m ON m.id = i.material_id
           JOIN empresas e ON e.id = i.empresa_interessada_id
           WHERE m.empresa_id = %s
           ORDER BY i.data_interesse DESC""",
        (session['empresa_id'],)
    )
    lista = cursor.fetchall()

    cursor.execute(
        """UPDATE interesses i
           JOIN materiais m ON m.id = i.material_id
           SET i.visualizado = TRUE
           WHERE m.empresa_id = %s""",
        (session['empresa_id'],)
    )
    conexao.commit()
    cursor.close()
    conexao.close()
    return render_template('interesses_recebidos.html', interesses=lista)


@app.route('/mensagens')
@login_obrigatorio
def mensagens():
    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute(
        """SELECT e.id, e.nome_empresa,
                  (SELECT m2.conteudo FROM mensagens m2
                     WHERE (m2.remetente_id = e.id AND m2.destinatario_id = %(eu)s)
                        OR (m2.remetente_id = %(eu)s AND m2.destinatario_id = e.id)
                     ORDER BY m2.data_envio DESC, m2.id DESC LIMIT 1) AS ultima_mensagem,
                  (SELECT COUNT(*) FROM mensagens m3
                     WHERE m3.remetente_id = e.id AND m3.destinatario_id = %(eu)s AND m3.lida = FALSE) AS nao_lidas,
                  (SELECT MAX(m4.id) FROM mensagens m4
                     WHERE (m4.remetente_id = e.id AND m4.destinatario_id = %(eu)s)
                        OR (m4.remetente_id = %(eu)s AND m4.destinatario_id = e.id)) AS ultima_id
           FROM empresas e
           WHERE e.id != %(eu)s AND e.id IN (
               SELECT remetente_id FROM mensagens WHERE destinatario_id = %(eu)s
               UNION
               SELECT destinatario_id FROM mensagens WHERE remetente_id = %(eu)s
           )
           ORDER BY ultima_id DESC""",
        {'eu': session['empresa_id']}
    )
    lista = cursor.fetchall()
    cursor.close()
    conexao.close()
    return render_template('mensagens.html', conversas=lista)


@app.route('/mensagens/<int:empresa_id>', methods=['GET', 'POST'])
@login_obrigatorio
def conversa(empresa_id):
    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute("SELECT id, nome_empresa FROM empresas WHERE id = %s", (empresa_id,))
    outra_empresa = cursor.fetchone()
    cursor.close()
    conexao.close()

    if not outra_empresa or empresa_id == session['empresa_id']:
        return redirect(url_for('mensagens'))

    if request.method == 'POST':
        conteudo = request.form.get('conteudo', '').strip()
        if conteudo:
            conexao = conectar()
            cursor = conexao.cursor()
            cursor.execute(
                "INSERT INTO mensagens (remetente_id, destinatario_id, conteudo) VALUES (%s, %s, %s)",
                (session['empresa_id'], empresa_id, conteudo)
            )
            conexao.commit()
            cursor.close()
            conexao.close()
        return redirect(url_for('conversa', empresa_id=empresa_id))

    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute(
        """SELECT remetente_id, conteudo, data_envio
           FROM mensagens
           WHERE (remetente_id = %s AND destinatario_id = %s)
              OR (remetente_id = %s AND destinatario_id = %s)
           ORDER BY data_envio ASC, id ASC""",
        (session['empresa_id'], empresa_id, empresa_id, session['empresa_id'])
    )
    lista = cursor.fetchall()

    cursor.execute(
        "UPDATE mensagens SET lida = TRUE WHERE remetente_id = %s AND destinatario_id = %s",
        (empresa_id, session['empresa_id'])
    )
    conexao.commit()
    cursor.close()
    conexao.close()

    return render_template('conversa.html', mensagens=lista, outra_empresa=outra_empresa)


@app.route('/sobre')
@login_obrigatorio
def sobre():
    return render_template('sobre.html')


@app.route('/perfil', methods=['GET', 'POST'])
@login_obrigatorio
def perfil():
    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute(
        "SELECT id, nome_empresa, cnpj, email, telefone, cidade, estado, segmento FROM empresas WHERE id = %s",
        (session['empresa_id'],)
    )
    empresa = cursor.fetchone()
    cursor.close()
    conexao.close()

    if request.method == 'GET':
        return render_template('perfil.html', empresa=empresa)

    nome_empresa = request.form.get('nome_empresa', '').strip()
    email = request.form.get('email', '').strip()
    telefone = request.form.get('telefone', '').strip()
    cidade = request.form.get('cidade', '').strip()
    estado = request.form.get('estado', '').strip().upper()
    segmento = request.form.get('segmento', '').strip()
    nova_senha = request.form.get('nova_senha', '')
    nova_senha_2 = request.form.get('nova_senha_2', '')

    if not all([nome_empresa, email, cidade, estado]):
        return render_template('perfil.html', empresa=empresa, msg="Preencha todos os campos obrigatórios")

    if not estado_valido(estado):
        return render_template('perfil.html', empresa=empresa, msg="Estado (UF) inválido")

    if not email_valido(email):
        return render_template('perfil.html', empresa=empresa, msg="E-mail inválido")

    if nova_senha and len(nova_senha) < SENHA_MINIMA:
        return render_template('perfil.html', empresa=empresa, msg=f"A nova senha precisa ter pelo menos {SENHA_MINIMA} caracteres")

    if nova_senha and nova_senha != nova_senha_2:
        return render_template('perfil.html', empresa=empresa, msg="As senhas não são iguais")

    conexao = conectar()
    cursor = conexao.cursor()
    try:
        cursor.execute(
            "SELECT id FROM empresas WHERE email = %s AND id != %s",
            (email, session['empresa_id'])
        )
        if cursor.fetchone():
            return render_template('perfil.html', empresa=empresa, msg="Esse e-mail já está em uso por outra empresa")

        if nova_senha:
            senha_hash = generate_password_hash(nova_senha)
            cursor.execute(
                """UPDATE empresas SET nome_empresa=%s, email=%s, telefone=%s, cidade=%s, estado=%s, segmento=%s, senha=%s
                   WHERE id=%s""",
                (nome_empresa, email, telefone, cidade, estado, segmento, senha_hash, session['empresa_id'])
            )
        else:
            cursor.execute(
                """UPDATE empresas SET nome_empresa=%s, email=%s, telefone=%s, cidade=%s, estado=%s, segmento=%s
                   WHERE id=%s""",
                (nome_empresa, email, telefone, cidade, estado, segmento, session['empresa_id'])
            )
        conexao.commit()
        session['empresa_nome'] = nome_empresa
    except mysql.connector.Error:
        conexao.rollback()
        return render_template('perfil.html', empresa=empresa, msg="Não foi possível salvar. Tente novamente.")
    finally:
        cursor.close()
        conexao.close()

    return redirect(url_for('perfil'))


@app.route('/home')
@login_obrigatorio
def home():
    conexao = conectar()
    cursor = conexao.cursor()

    cursor.execute(
        """SELECT m.titulo, m.foto, c.nome, e.nome_empresa
           FROM materiais m
           JOIN categorias c ON c.id = m.categoria_id
           JOIN empresas e ON e.id = m.empresa_id
           WHERE m.empresa_id != %s AND m.status = 'disponivel'
           ORDER BY m.data_publicacao DESC
           LIMIT 4""",
        (session['empresa_id'],)
    )
    recentes = cursor.fetchall()

    cursor.execute("SELECT nome FROM categorias ORDER BY nome")
    categorias = cursor.fetchall()

    cursor.close()
    conexao.close()

    return render_template(
        'home.html',
        msg=f"Bem-vindo, {session['empresa_nome']}!",
        recentes=recentes,
        categorias=categorias
    )


@app.route('/cadastro', methods=['GET', 'POST'])
def cadastro():
    if request.method == 'GET':
        return render_template('cadastro.html')

    # pegar dados do formulário
    nome_empresa = request.form.get('nome_empresa', '').strip()
    cnpj = request.form.get('cnpj', '').strip()
    email = request.form.get('email', '').strip()
    telefone = request.form.get('telefone', '').strip()
    cidade = request.form.get('cidade', '').strip()
    estado = request.form.get('estado', '').strip().upper()
    segmento = request.form.get('segmento', '').strip()
    senha_1 = request.form.get('senha_1', '')
    senha_2 = request.form.get('senha_2', '')

    # validar campos obrigatórios
    if not all([nome_empresa, cnpj, email, cidade, estado, senha_1, senha_2]):
        return render_template('cadastro.html', msg="Preencha todos os campos obrigatórios")

    if senha_1 != senha_2:
        return render_template('cadastro.html', msg="As senhas não são iguais")

    if not cnpj_valido(cnpj):
        return render_template('cadastro.html', msg="CNPJ inválido")

    if not estado_valido(estado):
        return render_template('cadastro.html', msg="Estado (UF) inválido")

    if not email_valido(email):
        return render_template('cadastro.html', msg="E-mail inválido")

    if len(senha_1) < SENHA_MINIMA:
        return render_template('cadastro.html', msg=f"A senha precisa ter pelo menos {SENHA_MINIMA} caracteres")

    cnpj = normalizar_cnpj(cnpj)  # grava sempre sem pontuação, em maiúsculas

    # criptografar senha
    senha_hash = generate_password_hash(senha_1)

    conexao = conectar()
    cursor = conexao.cursor()

    try:
        # verifica duplicidade de e-mail/CNPJ antes de inserir
        # compara o CNPJ sem pontuação, inclusive com cadastros antigos gravados formatados
        cursor.execute(
            """SELECT id FROM empresas
               WHERE email = %s
                  OR REPLACE(REPLACE(REPLACE(UPPER(cnpj), '.', ''), '/', ''), '-', '') = %s""",
            (email, cnpj)
        )
        if cursor.fetchone():
            return render_template('cadastro.html', msg="E-mail ou CNPJ já cadastrado")

        sql = """INSERT INTO empresas
                    (nome_empresa, cnpj, email, telefone, senha, cidade, estado, segmento)
                 VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"""
        valores = (nome_empresa, cnpj, email, telefone, senha_hash, cidade, estado, segmento)
        cursor.execute(sql, valores)
        conexao.commit()

    except mysql.connector.Error:
        conexao.rollback()
        return render_template('cadastro.html', msg="Não foi possível concluir o cadastro. Tente novamente.")

    finally:
        cursor.close()
        conexao.close()

    return render_template('login.html', msg="Cadastro realizado com sucesso! Faça login.")


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        return render_template('login.html')

    email = request.form.get('email', '').strip()
    senha = request.form.get('senha_1', '')

    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute(
        "SELECT id, nome_empresa, senha FROM empresas WHERE email = %s",
        (email,)
    )
    empresa = cursor.fetchone()
    cursor.close()
    conexao.close()

    if empresa and check_password_hash(empresa[2], senha):
        session['empresa_id'] = empresa[0]
        session['empresa_nome'] = empresa[1]
        return redirect(url_for('home'))

    msg = "Senha incorreta" if empresa else "E-mail não cadastrado"
    return render_template('login.html', msg=msg)


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


# executa o servidor
if __name__ == '__main__':
    app.run(
        host='0.0.0.0',
        port=5000,
        debug=os.environ.get('FLASK_DEBUG') == '1'
    )