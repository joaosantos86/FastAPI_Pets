import logging

from fastapi import FastAPI, HTTPException, Path, Query, Request
from fastapi.responses import JSONResponse
from mysql.connector import Error as MySQLError
from mysql.connector.errorcode import ER_NO_REFERENCED_ROW_2, ER_ROW_IS_REFERENCED_2
from psycopg import Error as PostgreSQLError
from psycopg.errors import ForeignKeyViolation
from pydantic import BaseModel, Field

from database import executar_alteracao, executar_sql

app = FastAPI(title="API de pets e tutores — Projeto Integrador II")


class NovoTutor(BaseModel):
    nome: str = Field(min_length=1, max_length=120)
    telefone: str | None = Field(default=None, max_length=25)


class NovoPet(BaseModel):
    nome: str = Field(min_length=1, max_length=100)
    especie: str = Field(min_length=1, max_length=60)
    tutor_id: int = Field(gt=0)


@app.exception_handler(MySQLError)
@app.exception_handler(PostgreSQLError)
def erro_de_banco(request: Request, exc: MySQLError | PostgreSQLError):
    logging.getLogger("uvicorn.error").error("Erro no banco de dados: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "Não foi possível acessar o banco de dados."},
    )


def resposta_didatica(dados, sql, parametros=()):
    return {"dados": dados, "didatica": {"sql": sql, "parametros": list(parametros)}}


@app.get("/listartutores", include_in_schema=False)
@app.get("/tutores", summary="Listar tutores")
def listartutores():
    sql = "SELECT id, nome, telefone FROM tutores ORDER BY id"
    tutores = executar_sql(sql)
    return resposta_didatica(tutores, sql)


@app.get("/consultartutor/{id}", include_in_schema=False)
@app.get("/tutores/{id}", summary="Consultar tutor por ID")
def consultartutor(id: int = Path(gt=0)):
    sql = "SELECT id, nome, telefone FROM tutores WHERE id = %s"
    parametros = (id,)
    tutores = executar_sql(sql, parametros)
    if not tutores:
        raise HTTPException(status_code=404, detail="Tutor não encontrado")
    return resposta_didatica(tutores[0], sql, parametros)


@app.get("/listarpets", include_in_schema=False)
@app.get("/pets", summary="Listar pets")
def listarpets(especie: str | None = Query(default=None, min_length=1, max_length=60)):
    sql = "SELECT id, nome, especie, tutor_id FROM pets"
    parametros = ()
    if especie is not None:
        sql += " WHERE especie = %s"
        parametros = (especie,)
    sql += " ORDER BY id"
    pets = executar_sql(sql, parametros)
    return resposta_didatica(pets, sql, parametros)


@app.get("/consultarpet/{id}", include_in_schema=False)
@app.get("/pets/{id}", summary="Consultar pet por ID")
def consultarpet(id: int = Path(gt=0)):
    sql = "SELECT id, nome, especie, tutor_id FROM pets WHERE id = %s"
    parametros = (id,)
    pets = executar_sql(sql, parametros)
    if not pets:
        raise HTTPException(status_code=404, detail="Pet não encontrado")
    return resposta_didatica(pets[0], sql, parametros)


@app.post("/criartutor", status_code=201, summary="Criar tutor")
def criartutor(tutor: NovoTutor):
    sql = "INSERT INTO tutores (nome, telefone) VALUES (%s, %s)"
    parametros = (tutor.nome, tutor.telefone)
    tutor_id = executar_alteracao(sql, parametros, retornar_id=True)
    return resposta_didatica({"id": tutor_id, **tutor.model_dump()}, sql, parametros)


@app.post("/criarpet", status_code=201, summary="Criar pet")
def criarpet(pet: NovoPet):
    sql = "INSERT INTO pets (nome, especie, tutor_id) SELECT %s, %s, id FROM tutores WHERE id = %s"
    parametros = (pet.nome, pet.especie, pet.tutor_id)
    try:
        pet_id = executar_alteracao(sql, parametros, retornar_id=True)
    except (ForeignKeyViolation, MySQLError) as exc:
        if isinstance(exc, MySQLError) and exc.errno != ER_NO_REFERENCED_ROW_2:
            raise
        raise HTTPException(status_code=404, detail="Tutor não encontrado") from exc
    if pet_id is None:
        raise HTTPException(status_code=404, detail="Tutor não encontrado")
    return resposta_didatica({"id": pet_id, **pet.model_dump()}, sql, parametros)


@app.delete("/excluitutor/{id}", status_code=204, summary="Excluir tutor")
def excluitutor(id: int = Path(gt=0)):
    try:
        excluidos = executar_alteracao("DELETE FROM tutores WHERE id = %s", (id,))
    except (ForeignKeyViolation, MySQLError) as exc:
        if isinstance(exc, MySQLError) and exc.errno != ER_ROW_IS_REFERENCED_2:
            raise
        raise HTTPException(status_code=409, detail="O tutor ainda tem pets vinculados") from exc
    if not excluidos:
        raise HTTPException(status_code=404, detail="Tutor não encontrado")


@app.delete("/excluipet/{id}", status_code=204, summary="Excluir pet")
def excluipet(id: int = Path(gt=0)):
    excluidos = executar_alteracao("DELETE FROM pets WHERE id = %s", (id,))
    if not excluidos:
        raise HTTPException(status_code=404, detail="Pet não encontrado")
