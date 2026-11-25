# Projeto 3R — Marketplace de reutilização de resíduos industriais

## Como rodar

1. **Dependências:** 
   ```bash
   pip install -r requirements.txt
   ```

2. **Banco:** com o MySQL ligado, importe o `schema.sql`. Ele cria o banco `inf4t`, as 5 tabelas e as 8 categorias iniciais, e pode ser executado mais de uma vez sem erro.
   - Pelo terminal:
     ```bash
     mysql -u root < schema.sql
     ```
   - Ou pelo phpMyAdmin: aba Importar → escolher o `schema.sql`.

3. **Conexão:** por padrão, utiliza `localhost`, usuário `root`, sem senha e banco `inf4t` (arquivo `conexao.py`).
   
   Para outra configuração, defina as variáveis `DB_HOST`, `DB_USER`, `DB_PASSWORD` e `DB_NAME`.

4. **Rodar:** execute:
   ```bash
   python app.py
   ```
   Depois, abra [http://127.0.0.1:5000](http://127.0.0.1:5000).

   - Para executar em modo de desenvolvimento com recarga automática ao salvar o código, utilize no PowerShell:
     ```powershell
     flask --app app run --debug
     ```

5. **Chave de assinatura da sessão:** é criada automaticamente na primeira execução (arquivo `.secret_key`, que não deve ser compartilhado) ou pode ser definida pela variável `SECRET_KEY`.

## Testes automatizados

O comando `python tests/test_fluxo.py` executa 50 verificações de ponta a ponta (cadastro, validações, login, materiais, fotos, interesses, notificações, chat, perfil e segurança).

Utiliza um banco separado (`inf4t_teste`), criado e apagado pelo próprio teste, sem alterar os dados do banco `inf4t`.

Resultado esperado: `50/50`.

## Ambiente de produção

O projeto está hospedado em uma máquina virtual Azure com Ubuntu 24.04.

**Tecnologias e versões utilizadas:**

- Python 3.12
- Flask 3.1.3
- MySQL Server 8.0.46
- mysql-connector-python 26.10.0
- Gunicorn como servidor WSGI, configurado com 2 workers
- Nginx como proxy reverso

O Flask é executado internamente na porta 8000, recebendo as requisições encaminhadas pelo Nginx.

## Estrutura

- `app.py`: rotas e regras do sistema (Flask).
- `conexao.py`: conexão com o MySQL.
- `schema.sql`: cria o banco, as tabelas e as categorias.
- `templates/`: as 12 telas (HTML + Jinja2).
- `static/uploads/`: fotos dos materiais (criada automaticamente na primeira foto enviada).
- `tests/test_fluxo.py`: testes automatizados.

## Regras que o sistema aplica

- CNPJ conferido pelo dígito verificador (numérico e alfanumérico) e gravado sem pontuação.
- Senha com no mínimo 8 caracteres, gravada como hash.
- Foto com no máximo 5 MB, nos formatos PNG, JPG, JPEG, GIF e WEBP.

## Testado em

Testes automatizados: Python 3.12, Flask 3.1.3, mysql-connector-python 26.10.0 e MariaDB 10.11.

O ambiente de produção utiliza uma VM Azure com Ubuntu 24.04 e MySQL Server 8.0.46.

## Limitações conhecidas

- Formulários sem token CSRF e login sem limite de tentativas.
- O upload de foto confere somente a extensão do arquivo, não o conteúdo.
- O chat atualiza ao recarregar a página (não é em tempo real).
- Cada interesse fica sempre como "pendente": os status "aceito" e "recusado" existem no banco, mas ainda não há tela para utilizá-los.
- Ao trocar a foto de um material ou excluí-lo, o arquivo antigo continua em `static/uploads/`.
- O CSS e a barra de navegação estão repetidos em cada template (não há template base).
- A publicação atual utiliza HTTP, sem domínio próprio nem HTTPS.