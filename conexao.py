import os

import mysql.connector


def conectar():
    """Abre e retorna uma nova conexão com o banco 'inf4t'.

    Usada por cada rota individualmente (abre -> executa -> fecha),
    em vez de manter uma conexão global compartilhada entre requisições.

    Os valores padrão servem pro ambiente local (WAMP). Em outra máquina, ou em
    produção, defina DB_HOST, DB_USER, DB_PASSWORD e DB_NAME.
    """
    return mysql.connector.connect(
        host=os.environ.get("DB_HOST", "localhost"),
        user=os.environ.get("DB_USER", "root"),
        password=os.environ.get("DB_PASSWORD", ""),
        database=os.environ.get("DB_NAME", "inf4t")
    )
