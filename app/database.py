"""Camada de conexão SQLite, schema com índices e seed idempotente."""

import sqlite3
from collections.abc import Generator
from datetime import datetime, timezone

from app.config import get_db_path
from app.security import hash_password

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS professional_profiles (
    user_id INTEGER PRIMARY KEY,
    display_name TEXT NOT NULL,
    bio TEXT NOT NULL,
    city TEXT NOT NULL,
    neighborhoods TEXT NOT NULL DEFAULT '',
    specialties TEXT NOT NULL DEFAULT '',
    phone TEXT NOT NULL DEFAULT '',
    is_active INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    icon TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS services (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider_id INTEGER NOT NULL,
    category_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    city TEXT NOT NULL,
    neighborhood TEXT NOT NULL DEFAULT '',
    base_price REAL NOT NULL,
    price_unit TEXT NOT NULL DEFAULT 'serviço',
    availability TEXT NOT NULL DEFAULT 'Seg a Sáb',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    FOREIGN KEY (provider_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS quotes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    service_id INTEGER NOT NULL,
    client_id INTEGER NOT NULL,
    provider_id INTEGER NOT NULL,
    description TEXT NOT NULL,
    preferred_date TEXT NOT NULL,
    location TEXT NOT NULL,
    status TEXT NOT NULL,
    proposed_price REAL,
    proposal_notes TEXT,
    estimated_duration TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE CASCADE,
    FOREIGN KEY (client_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (provider_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quote_id INTEGER NOT NULL UNIQUE,
    service_id INTEGER NOT NULL,
    client_id INTEGER NOT NULL,
    provider_id INTEGER NOT NULL,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (quote_id) REFERENCES quotes(id) ON DELETE CASCADE,
    FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE CASCADE,
    FOREIGN KEY (client_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (provider_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_services_search
    ON services(is_active, category_id, city, base_price);
CREATE INDEX IF NOT EXISTS idx_services_provider
    ON services(provider_id);
CREATE INDEX IF NOT EXISTS idx_quotes_client
    ON quotes(client_id, status);
CREATE INDEX IF NOT EXISTS idx_quotes_provider
    ON quotes(provider_id, status);
CREATE INDEX IF NOT EXISTS idx_reviews_provider
    ON reviews(provider_id);
"""


def now_iso() -> str:
    """Retorna timestamp UTC em formato ISO-8601."""
    return datetime.now(timezone.utc).isoformat()


def get_connection() -> sqlite3.Connection:
    """Abre conexão SQLite configurada com foreign keys e WAL."""
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def get_db() -> Generator[sqlite3.Connection, None, None]:
    """Dependência FastAPI para prover conexão por requisição."""
    conn = get_connection()
    try:
        yield conn
    finally:
        conn.close()


def init_db(seed: bool = True) -> None:
    """Inicializa schema, índices e dados iniciais opcionais."""
    conn = get_connection()
    try:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
        if seed:
            seed_database(conn)
    finally:
        conn.close()


def seed_database(conn: sqlite3.Connection) -> None:
    """Popula categorias, contas demo, serviços, orçamentos e avaliações iniciais."""
    existing = conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
    if existing > 0:
        return

    ts = now_iso()
    categories = [
        ("limpeza", "Limpeza Residencial", "Faxina completa, pós-obra, higienização e organização.", "✨"),
        ("eletrica", "Elétrica", "Instalação de luminárias, tomadas, chuveiros e reparos elétricos.", "⚡"),
        ("hidraulica", "Hidráulica", "Vazamentos, troca de torneiras, sifões, registros e desentupimentos.", "💧"),
        ("reparos", "Reparos Gerais", "Montagem de móveis, fixação de suportes, portas e pequenos consertos.", "🔧"),
        ("jardinagem", "Jardinagem", "Poda, corte de grama, paisagismo e manutenção de áreas verdes.", "🌿"),
        ("pintura", "Pintura", "Pintura interna, externa, massa corrida e acabamento de paredes.", "🎨"),
    ]
    conn.executemany(
        "INSERT INTO categories (slug, name, description, icon) VALUES (?, ?, ?, ?)",
        categories,
    )

    cat_map = {
        row["slug"]: row["id"]
        for row in conn.execute("SELECT id, slug FROM categories").fetchall()
    }

    demo_hash = hash_password("homiva123")
    users = [
        ("Ana Clara Souza", "cliente@homiva.com", demo_hash, ts),
        ("Mariana Lima", "mariana@homiva.com", demo_hash, ts),
        ("Carlos Eduardo", "carlos@homiva.com", demo_hash, ts),
        ("Roberto Mendes", "roberto@homiva.com", demo_hash, ts),
        ("Juliana Costa", "juliana@homiva.com", demo_hash, ts),
        ("Fernando Alves", "fernando@homiva.com", demo_hash, ts),
    ]
    conn.executemany(
        "INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
        users,
    )

    user_map = {
        row["email"]: row["id"]
        for row in conn.execute("SELECT id, email FROM users").fetchall()
    }

    profiles = [
        (
            user_map["mariana@homiva.com"],
            "Mariana Lima — Organização & Limpeza",
            "8 anos de experiência com limpeza residencial detalhada, pós-mudança e organização de ambientes.",
            "São Paulo",
            "Pinheiros, Vila Madalena, Perdizes",
            "Faxina completa, Organização de closets, Limpeza pós-obra",
            "(11) 99123-4501",
            1,
            ts,
        ),
        (
            user_map["carlos@homiva.com"],
            "Carlos Eduardo — Elétrica & Manutenção",
            "Eletricista residencial certificado. Atendimento ágil para instalações seguras e manutenção preventiva.",
            "São Paulo",
            "Moema, Vila Mariana, Brooklin",
            "Instalação de chuveiro, Quadro de disjuntores, Tomadas e luminárias",
            "(11) 99234-5602",
            1,
            ts,
        ),
        (
            user_map["roberto@homiva.com"],
            "Roberto Mendes — Soluções Hidráulicas",
            "Especialista em detecção de vazamentos, troca de registros e reparos hidráulicos sem quebra-quebra desnecessário.",
            "Rio de Janeiro",
            "Botafogo, Copacabana, Flamengo",
            "Caça vazamentos, Troca de torneiras e sifão, Caixa acoplada",
            "(21) 99345-6703",
            1,
            ts,
        ),
        (
            user_map["juliana@homiva.com"],
            "Juliana Costa — Jardim & Paisagismo",
            "Técnica em paisagismo dedicada a jardins residenciais, varandas verdes e poda ornamental.",
            "Belo Horizonte",
            "Savassi, Funcionários, Lourdes",
            "Poda de arbustos, Corte de grama, Revitalização de varandas",
            "(31) 99456-7804",
            1,
            ts,
        ),
        (
            user_map["fernando@homiva.com"],
            "Fernando Alves — Pintura Residencial",
            "Pintor profissional com foco em acabamento limpo, proteção de móveis e cumprimento rigoroso de prazo.",
            "São Paulo",
            "Perdizes, Lapa, Barra Funda",
            "Pintura acrílica, Correção de trincas, Massa corrida",
            "(11) 99567-8905",
            1,
            ts,
        ),
    ]
    conn.executemany(
        """
        INSERT INTO professional_profiles (
            user_id, display_name, bio, city, neighborhoods, specialties, phone, is_active, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        profiles,
    )

    services = [
        (
            user_map["mariana@homiva.com"],
            cat_map["limpeza"],
            "Faxina Residencial Completa (Apartamentos e Casas)",
            "Limpeza profunda de cozinha, banheiros, quartos e sala com produtos inclusos opcionais.",
            "São Paulo",
            "Pinheiros",
            220.0,
            "diária",
            "Seg a Sáb • 08h às 18h",
            1,
            ts,
        ),
        (
            user_map["mariana@homiva.com"],
            cat_map["limpeza"],
            "Organização de Closets e Armários",
            "Triagem, dobra funcional e setorização para otimizar espaço no dia a dia.",
            "São Paulo",
            "Vila Madalena",
            260.0,
            "sessão",
            "Ter a Sáb • 09h às 17h",
            1,
            ts,
        ),
        (
            user_map["carlos@homiva.com"],
            cat_map["eletrica"],
            "Instalação de Chuveiros, Luminárias e Tomadas",
            "Instalação segura com teste de aterramento, troca de disjuntores e revisão de pontos elétricos.",
            "São Paulo",
            "Moema",
            150.0,
            "visita",
            "Seg a Sex • 08h às 19h",
            1,
            ts,
        ),
        (
            user_map["carlos@homiva.com"],
            cat_map["reparos"],
            "Montagem de Móveis e Fixação de Painéis/TV",
            "Montagem precisa de guarda-roupas, estantes, instalação de suportes articulados e prateleiras.",
            "São Paulo",
            "Vila Mariana",
            140.0,
            "serviço",
            "Seg a Sáb • 08h às 18h",
            1,
            ts,
        ),
        (
            user_map["roberto@homiva.com"],
            cat_map["hidraulica"],
            "Reparo de Vazamentos e Troca de Torneiras",
            "Atendimento rápido para vazamentos em pias, registros, válvulas e caixas acopladas.",
            "Rio de Janeiro",
            "Botafogo",
            160.0,
            "visita",
            "Todos os dias • 08h às 20h",
            1,
            ts,
        ),
        (
            user_map["juliana@homiva.com"],
            cat_map["jardinagem"],
            "Manutenção de Jardim e Poda Ornamental",
            "Corte de grama, adubação, controle preventivo de pragas e cuidado com vasos internos.",
            "Belo Horizonte",
            "Savassi",
            190.0,
            "visita",
            "Seg a Sáb • 07h30 às 16h30",
            1,
            ts,
        ),
        (
            user_map["fernando@homiva.com"],
            cat_map["pintura"],
            "Pintura de Quartos e Salas com Acabamento Fino",
            "Preparação de paredes, lixamento sem excesso de poeira, duas demãos e proteção completa do piso.",
            "São Paulo",
            "Perdizes",
            480.0,
            "ambiente",
            "Seg a Sex • 08h às 17h",
            1,
            ts,
        ),
        (
            user_map["fernando@homiva.com"],
            cat_map["reparos"],
            "Pequenos Consertos e Regulagem de Portas",
            "Ajuste de dobradiças, troca de fechaduras, rejunte de banheiro e reparos em drywall.",
            "São Paulo",
            "Lapa",
            130.0,
            "serviço",
            "Seg a Sáb • 08h às 18h",
            1,
            ts,
        ),
    ]
    conn.executemany(
        """
        INSERT INTO services (
            provider_id, category_id, title, description, city, neighborhood,
            base_price, price_unit, availability, is_active, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        services,
    )

    svc_rows = conn.execute("SELECT id, provider_id, title FROM services ORDER BY id").fetchall()
    client_id = user_map["cliente@homiva.com"]

    # Orçamentos concluídos para popular avaliações reais dos profissionais
    completed_quotes = [
        (
            svc_rows[0]["id"],
            client_id,
            svc_rows[0]["provider_id"],
            "Limpeza completa de apartamento de 2 quartos após troca de móveis.",
            "2026-11-18 09:00",
            "São Paulo - Pinheiros",
            "concluido",
            240.0,
            "Levo produtos neutros para piso laminado.",
            "5 horas",
            ts,
            ts,
        ),
        (
            svc_rows[2]["id"],
            client_id,
            svc_rows[2]["provider_id"],
            "Instalação de 2 luminárias de teto e troca de 3 tomadas antigas.",
            "2026-11-20 14:00",
            "São Paulo - Moema",
            "concluido",
            190.0,
            "Inclui revisão dos disjuntores do circuito.",
            "2 horas",
            ts,
            ts,
        ),
        (
            svc_rows[4]["id"],
            user_map["mariana@homiva.com"],
            svc_rows[4]["provider_id"],
            "Troca de registro de gaveta pingando no banheiro social.",
            "2026-11-22 10:30",
            "Rio de Janeiro - Botafogo",
            "concluido",
            175.0,
            "Substituição do reparo interno sem quebrar azulejo.",
            "1h30",
            ts,
            ts,
        ),
        (
            svc_rows[5]["id"],
            client_id,
            svc_rows[5]["provider_id"],
            "Poda e adubação de jardim em área externa de casa.",
            "2026-11-24 08:30",
            "Belo Horizonte - Savassi",
            "concluido",
            210.0,
            "Inclui recolhimento das folhas podadas.",
            "3 horas",
            ts,
            ts,
        ),
        # Orçamento com proposta enviada aguardando aceite do cliente demo
        (
            svc_rows[6]["id"],
            client_id,
            svc_rows[6]["provider_id"],
            "Pintura de sala de 22m² em tom areia com correção de 2 pequenos furos.",
            "2026-12-06 08:30",
            "São Paulo - Perdizes",
            "proposta_enviada",
            520.0,
            "Lona de proteção inclusa; tinta fornecida pelo cliente.",
            "1 dia útil",
            ts,
            ts,
        ),
        # Orçamento pendente aguardando proposta do profissional
        (
            svc_rows[3]["id"],
            client_id,
            svc_rows[3]["provider_id"],
            "Montagem de escrivaninha e fixação de suporte de TV 55 polegadas.",
            "2026-12-08 15:00",
            "São Paulo - Vila Mariana",
            "pendente",
            None,
            None,
            None,
            ts,
            ts,
        ),
    ]
    conn.executemany(
        """
        INSERT INTO quotes (
            service_id, client_id, provider_id, description, preferred_date, location,
            status, proposed_price, proposal_notes, estimated_duration, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        completed_quotes,
    )

    quote_rows = conn.execute(
        "SELECT id, service_id, client_id, provider_id FROM quotes WHERE status = 'concluido' ORDER BY id"
    ).fetchall()

    reviews = [
        (
            quote_rows[0]["id"],
            quote_rows[0]["service_id"],
            quote_rows[0]["client_id"],
            quote_rows[0]["provider_id"],
            5,
            "Pontual, super cuidadosa e deixou o apartamento impecável!",
            ts,
        ),
        (
            quote_rows[1]["id"],
            quote_rows[1]["service_id"],
            quote_rows[1]["client_id"],
            quote_rows[1]["provider_id"],
            5,
            "Trabalho limpo, explicou tudo sobre o quadro elétrico e resolveu rápido.",
            ts,
        ),
        (
            quote_rows[2]["id"],
            quote_rows[2]["service_id"],
            quote_rows[2]["client_id"],
            quote_rows[2]["provider_id"],
            4,
            "Vazamento resolvido na hora sem sujeira. Recomendo.",
            ts,
        ),
        (
            quote_rows[3]["id"],
            quote_rows[3]["service_id"],
            quote_rows[3]["client_id"],
            quote_rows[3]["provider_id"],
            5,
            "Revitalizou todo o jardim com muito capricho e boas orientações.",
            ts,
        ),
    ]
    conn.executemany(
        """
        INSERT INTO reviews (
            quote_id, service_id, client_id, provider_id, rating, comment, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        reviews,
    )
    conn.commit()
