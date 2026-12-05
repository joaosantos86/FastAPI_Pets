import os
from contextlib import closing
from pathlib import Path

import mysql.connector
import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

load_dotenv(Path(__file__).with_name(".env"))


def ler_configuracao():
    return {
        "host": os.environ["DB_HOST"],
        "port": int(os.environ["DB_PORT"]),
        "database": os.environ["DB_NAME"],
        "user": os.environ["DB_USER"],
        "password": os.environ["DB_PASSWORD"],
    }


def criar_conexao():
    return mysql.connector.connect(**ler_configuracao())


def executar_sql(sql, parametros=()):
    if database_url := os.environ.get("DATABASE_URL"):
        with psycopg.connect(database_url, row_factory=dict_row) as conexao:
            return conexao.execute(sql, parametros).fetchall()

    with closing(criar_conexao()) as conexao:
        with closing(conexao.cursor(dictionary=True)) as cursor:
            cursor.execute(sql, parametros)
            return cursor.fetchall()


if __name__ == "__main__":
    schema = Path(__file__).with_name("schema_postgresql.sql").read_text(encoding="utf-8")
    with psycopg.connect(os.environ["DATABASE_URL"]) as conexao:
        conexao.execute(schema)
