# Projeto 3R — Marketplace de reutilização de resíduos industriais

## Como rodar
1. Dependências:  `pip install -r requirements.txt`
2. Banco: com o MySQL ligado, importe o `schema.sql`. Ele cria o banco `inf4t`, as 5 tabelas e as
   8 categorias iniciais, e pode ser executado mais de uma vez sem erro.
   - Pelo terminal: `mysql -u root < schema.sql`
   - Ou pelo phpMyAdmin: aba Importar > escolher o `schema.sql`
3. Conexão: por padrão `localhost`, usuário `root`, sem senha, banco `inf4t` (arquivo `conexao.py`).
   Para outra configuração, defina as variáveis `DB_HOST`, `DB_USER`, `DB_PASSWORD` e `DB_NAME`.
4. Rodar: `python app.py` e abrir http://127.0.0.1:5000
   - Para recarregar sozinho ao salvar o código (modo debug), no PowerShell:
     `$env:FLASK_DEBUG = "1"` e depois `python app.py`
5. A chave de assinatura da sessão é criada sozinha na 1a execução (arquivo `.secret_key`, que não deve
   ser compartilhado) ou vem da variável `SECRET_KEY`.

## Testes automatizados
`python tests/test_fluxo.py` roda 50 verificações de ponta a ponta (cadastro, validações, login, materiais,
fotos, interesses, notificações, chat, perfil, segurança). Usa um banco separado (`inf4t_teste`),
criado e apagado pelo próprio teste, sem tocar nos dados do `inf4t`. Resultado esperado: `50/50`.

## Estrutura
- `app.py`: rotas e regras do sistema (Flask)
- `conexao.py`: conexão com o MySQL
- `schema.sql`: cria o banco, as tabelas e as categorias
- `templates/`: as 12 telas (HTML + Jinja2)
- `static/uploads/`: fotos dos materiais (criada sozinha na 1a foto enviada)
- `tests/test_fluxo.py`: testes automatizados

## Regras que o sistema aplica
- CNPJ conferido pelo dígito verificador (numérico e alfanumérico) e gravado sem pontuação.
- Senha com no mínimo 8 caracteres, gravada como hash. Foto com no máximo 5 MB (png, jpg, jpeg, gif, webp).

## Testado em
Python 3.12, Flask 3.1, mysql-connector-python 26.10 e MariaDB 10.11. Ainda não rodado no MySQL 8.4 do WAMP.
