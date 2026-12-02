# HOMIVA

Protótipo funcional de plataforma web responsiva para conectar clientes e prestadores de serviços domésticos/residenciais (limpeza, elétrica, hidráulica, reparos gerais, jardinagem e pintura).

Documentação de referência:
- Especificação funcional e técnica: [specs/specs.md](specs/specs.md)
- Design system e arquitetura: [specs/design.md](specs/design.md)

---

## Principais Funcionalidades

- **Conta única (`RF03` / `RF04`)**: qualquer usuário cadastrado pode solicitar orçamentos e, na mesma conta, ativar e editar seu perfil profissional.
- **Anúncios de serviços (`RF02`)**: criação, edição, pausa/ativação e remoção de anúncios por usuários com perfil profissional ativo.
- **Busca por compatibilidade (`RF05` / `RNF02`)**: busca textual combinada com filtros de categoria, cidade/bairro, faixa de preço e avaliação mínima, com ordenação por compatibilidade, avaliação, preço ou recência.
- **Ciclo completo de orçamento (`RF01`)**:
  - `pendente` → `proposta_enviada` → `aceito` → `concluido` (além de `recusado` e `cancelado`).
  - Bloqueio de auto-contratação para anúncios próprios.
  - Avaliação (1 a 5 estrelas e comentário) liberada após conclusão do serviço.
- **Design responsivo com paleta quente (`RNF03`)**: interface *mobile-first* em HTML5, CSS3 e JavaScript vanilla servida diretamente pelo FastAPI.

---

## Stack e Arquitetura

- **Back-end**: Python + **FastAPI** seguindo padrão RESTful sob `/api/...`
- **Persistência**: **SQLite** local (`homiva.db`) com `WAL`, chaves estrangeiras ativadas, índices de busca e *seed* idempotente na inicialização
- **Autenticação**: hash `PBKDF2-HMAC-SHA256` + tokens **JWT** (`PyJWT`)
- **Front-end**: HTML5, CSS3 e JavaScript vanilla sem *bundlers* externos
- **Testes**: `pytest` + `httpx` (`TestClient`)

### Estrutura do Projeto

```text
.
├── app/
│   ├── config.py           # Variáveis de ambiente e caminhos
│   ├── database.py         # Conexão SQLite, schema, índices e seed idempotente
│   ├── main.py             # Aplicação FastAPI e arquivos estáticos
│   ├── schemas.py          # Modelos Pydantic v2
│   ├── security.py         # Hash PBKDF2 e autenticação JWT
│   └── routers/
│       ├── auth.py         # /api/auth/*
│       ├── categories.py   # /api/categories
│       ├── profile.py      # /api/profile e /api/professionals/{user_id}
│       ├── quotes.py       # /api/quotes/*
│       ├── reviews.py      # /api/reviews e /api/professionals/{user_id}/reviews
│       └── services.py     # /api/services/* e /api/my/services
├── specs/
│   ├── design.md
│   └── specs.md
├── static/
│   ├── app.js
│   ├── index.html
│   └── styles.css
├── tests/
│   ├── conftest.py
│   ├── test_auth_and_profile.py
│   ├── test_quotes_and_reviews.py
│   └── test_services_and_search.py
└── requirements.txt
```

---

## Como Executar Localmente

### 1. Criar ambiente virtual e instalar dependências

No Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
```

### 2. Iniciar o servidor

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Acesse no navegador:
- Aplicação web: `http://127.0.0.1:8000`
- Documentação interativa (Swagger UI): `http://127.0.0.1:8000/docs`
- Healthcheck: `http://127.0.0.1:8000/api/health`

### Variáveis de ambiente opcionais

| Variável | Descrição | Padrão |
| --- | --- | --- |
| `HOMIVA_DB_PATH` | Caminho do arquivo SQLite | `./homiva.db` |
| `HOMIVA_JWT_SECRET` | Segredo de assinatura JWT | Chave padrão de desenvolvimento |

---

## Contas de Demonstração (Seed)

Na primeira inicialização, o banco é populado automaticamente com categorias, anúncios, avaliações e contas de teste (todas com senha **`homiva123`**):

- **Cliente**: `cliente@homiva.com`
- **Profissionais**:
  - `mariana@homiva.com` (Limpeza Residencial — São Paulo)
  - `carlos@homiva.com` (Elétrica e Reparos — São Paulo)
  - `roberto@homiva.com` (Hidráulica — Rio de Janeiro)
  - `juliana@homiva.com` (Jardinagem — Belo Horizonte)
  - `fernando@homiva.com` (Pintura e Reparos — São Paulo)

---

## Endpoints Principais da API

- **Sistema**: `GET /api/health`
- **Autenticação**: `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`
- **Perfil profissional**: `GET /api/profile`, `PUT /api/profile`, `GET /api/professionals/{user_id}`
- **Categorias**: `GET /api/categories`
- **Serviços**: `GET /api/services`, `GET /api/services/{service_id}`, `GET /api/my/services`, `POST /api/services`, `PUT/PATCH /api/services/{service_id}`, `DELETE /api/services/{service_id}`
- **Orçamentos**: `POST /api/quotes`, `GET /api/quotes`, `POST /api/quotes/{quote_id}/proposal`, `POST /api/quotes/{quote_id}/accept`, `POST /api/quotes/{quote_id}/reject`, `POST /api/quotes/{quote_id}/complete`, `POST /api/quotes/{quote_id}/cancel`
- **Avaliações**: `POST /api/reviews`, `GET /api/professionals/{user_id}/reviews`

---

## Testes Automatizados

Execute a suíte de testes com:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
