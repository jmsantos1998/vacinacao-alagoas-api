import json
import sqlite3
from typing import List, Optional
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(
    title="API Vacinação Alagoas",
    description="API REST para consulta e cadastro de pontos de vacinação nos municípios de Alagoas.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_NAME = "vacinacao_alagoas.db"

CIDADES_ALAGOAS = [
    {
        "id": 1,
        "nome": "Maceió",
        "uf": "AL",
        "codigo_ibge": "2704302",
        "regiao_saude": "1ª Região de Saúde",
    },
    {
        "id": 2,
        "nome": "Arapiraca",
        "uf": "AL",
        "codigo_ibge": "2700300",
        "regiao_saude": "7ª Região de Saúde",
    },
    {
        "id": 3,
        "nome": "Palmeira dos Índios",
        "uf": "AL",
        "codigo_ibge": "2706307",
        "regiao_saude": "8ª Região de Saúde",
    },
    {
        "id": 4,
        "nome": "Marechal Deodoro",
        "uf": "AL",
        "codigo_ibge": "2705200",
        "regiao_saude": "1ª Região de Saúde",
    },
]


class PontoCreate(BaseModel):
    nome: str = Field(..., min_length=3, example="UBS Galba Novaes")
    cidade: str = Field(..., min_length=2, example="Maceió")
    bairro: str = Field(..., min_length=2, example="Tabuleiro do Martins")
    endereco: str = Field(..., min_length=5, example="Av. Durval de Góes Monteiro, 500")
    horario: str = Field(..., example="08:00 às 17:00")
    vacinas_disponiveis: List[str] = Field(default=[], example=["Influenza", "COVID-19"])


def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def buscar_cidade_por_id(city_id: int) -> Optional[dict]:
    for cidade in CIDADES_ALAGOAS:
        if cidade["id"] == city_id:
            return cidade
    return None


def inicializar_banco():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pontos_vacinacao (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            cidade TEXT NOT NULL,
            bairro TEXT NOT NULL,
            endereco TEXT NOT NULL,
            horario TEXT NOT NULL,
            vacinas_disponiveis TEXT NOT NULL
        )
    """)

    cursor.execute("SELECT COUNT(*) FROM pontos_vacinacao")
    total = cursor.fetchone()[0]

    if total == 0:
        dados_iniciais = [
            (
                "UBS Hamilton Falcão",
                "Maceió",
                "Benedito Bentes",
                "Av. Cachoeira do Meirim, s/n",
                "08:00 às 17:00",
                json.dumps(["Influenza", "COVID-19", "Febre Amarela"], ensure_ascii=False),
            ),
            (
                "UBS Dr. José da Silva",
                "Maceió",
                "Farol",
                "Rua das Flores, 120",
                "08:00 às 16:30",
                json.dumps(["Influenza", "Tríplice Viral"], ensure_ascii=False),
            ),
            (
                "UBS Central de Arapiraca",
                "Arapiraca",
                "Centro",
                "Rua Samaritana, 45",
                "07:30 às 17:00",
                json.dumps(["Influenza", "COVID-19", "Tétano"], ensure_ascii=False),
            ),
            (
                "UBS São Cristóvão",
                "Palmeira dos Índios",
                "São Cristóvão",
                "Praça Matriz, 88",
                "08:00 às 16:00",
                json.dumps(["Influenza", "Hepatite B"], ensure_ascii=False),
            ),
        ]
        cursor.executemany(
            """
            INSERT INTO pontos_vacinacao (nome, cidade, bairro, endereco, horario, vacinas_disponiveis)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            dados_iniciais,
        )

    conn.commit()
    conn.close()


def formatar_ponto(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "nome": row["nome"],
        "cidade": row["cidade"],
        "bairro": row["bairro"],
        "endereco": row["endereco"],
        "horario": row["horario"],
        "vacinas_disponiveis": json.loads(row["vacinas_disponiveis"]),
    }


inicializar_banco()


@app.get("/", tags=["Status"])
def inicio():
    return {"mensagem": "API de Vacinação de Alagoas funcionando!"}


# --- ENDPOINTS OBRIGATÓRIOS ---

@app.get("/cities", tags=["Cidades"])
def listar_cities():
    return CIDADES_ALAGOAS


@app.get("/cities/{city_id}", tags=["Cidades"])
def detalhe_city(city_id: int):
    cidade = buscar_cidade_por_id(city_id)
    if not cidade:
        raise HTTPException(status_code=404, detail="Cidade não encontrada.")
    return cidade


@app.get("/vaccination-points/{city_id}", tags=["Pontos de Vacinação"])
def pontos_por_city(city_id: int):
    cidade = buscar_cidade_por_id(city_id)
    if not cidade:
        raise HTTPException(status_code=404, detail="Cidade não encontrada.")

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM pontos_vacinacao WHERE LOWER(cidade) = LOWER(?)",
        (cidade["nome"],),
    )
    pontos = [formatar_ponto(row) for row in cursor.fetchall()]
    conn.close()

    return {
        "city": cidade,
        "vaccination_points": pontos,
    }


# --- ROTAS COMPLEMENTARES ---

@app.get("/pontos", tags=["Pontos de Vacinação"])
def listar_pontos(cidade: Optional[str] = None, vacina: Optional[str] = None):
    conn = get_db()
    cursor = conn.cursor()

    if cidade:
        cursor.execute(
            "SELECT * FROM pontos_vacinacao WHERE LOWER(cidade) = LOWER(?)",
            (cidade.strip(),),
        )
    else:
        cursor.execute("SELECT * FROM pontos_vacinacao")

    pontos = [formatar_ponto(row) for row in cursor.fetchall()]
    conn.close()

    if vacina:
        termo_vacina = vacina.strip().lower()
        pontos = [
            p
            for p in pontos
            if any(termo_vacina in v.lower() for v in p["vacinas_disponiveis"])
        ]

    return pontos


@app.get("/pontos/{ponto_id}", tags=["Pontos de Vacinação"])
def buscar_ponto(ponto_id: int):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM pontos_vacinacao WHERE id = ?", (ponto_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Ponto de vacinação não encontrado.")

    return formatar_ponto(row)


@app.post("/pontos", status_code=status.HTTP_201_CREATED, tags=["Gestão"])
def cadastrar_ponto(novo_ponto: PontoCreate):
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        """
        INSERT INTO pontos_vacinacao (nome, cidade, bairro, endereco, horario, vacinas_disponiveis)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            novo_ponto.nome.strip(),
            novo_ponto.cidade.strip(),
            novo_ponto.bairro.strip(),
            novo_ponto.endereco.strip(),
            novo_ponto.horario.strip(),
            json.dumps(novo_ponto.vacinas_disponiveis, ensure_ascii=False),
        ),
    )

    novo_id = cursor.lastrowid
    conn.commit()

    cursor.execute("SELECT * FROM pontos_vacinacao WHERE id = ?", (novo_id,))
    criado = formatar_ponto(cursor.fetchone())
    conn.close()

    return criado


@app.delete("/pontos/{ponto_id}", tags=["Gestão"])
def remover_ponto(ponto_id: int):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM pontos_vacinacao WHERE id = ?", (ponto_id,))
    apagados = cursor.rowcount
    conn.commit()
    conn.close()

    if apagados == 0:
        raise HTTPException(status_code=404, detail="Ponto de vacinação não encontrado.")

    return {"mensagem": f"Ponto {ponto_id} removido com sucesso."}