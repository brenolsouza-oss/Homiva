# HOMIVA — Design system e especificação de experiência

## Decisões de arquitetura e stack

- **Back-end**: Python com **FastAPI**, seguindo padrões **RESTful** sob o prefixo `/api/...`:
  - Recursos bem definidos (`/api/auth`, `/api/profile`, `/api/categories`, `/api/services`, `/api/quotes`, `/api/reviews`).
  - Uso semântico de verbos HTTP (`GET`, `POST`, `PUT`/`PATCH`, `DELETE`), códigos de status adequados (`200`, `201`, `400`, `401`, `403`, `404`, `422`) e respostas em JSON.
- **Persistência**: **SQLite** local (com índices em categoria, cidade/bairro, preço e chaves estrangeiras para atender ao `RNF02`), criação automática de tabelas e seed idempotente na inicialização.
- **Autenticação**: hash seguro de senha (ex.: PBKDF2/bcrypt) e tokens **JWT** para autenticação nas rotas protegidas.
- **Front-end**: **HTML5, CSS3 e JavaScript vanilla** servidos diretamente pelo FastAPI como arquivos estáticos, sem *bundlers* pesados, priorizando carregamento abaixo de 2s (`RNF01`).

## Design system e experiência (UX/UI)

- **Paleta de cores quentes**:
  - Primária: tons terracota/coral (ex.: `#D95D39` / `#C84B31`) para CTAs e destaques principais.
  - Secundária/Acento: âmbar/dourado quente (ex.: `#F0A500`) para estrelas de avaliação e badges.
  - Superfícies e fundo: creme/areia suave (ex.: `#FFFBF5` e `#F7EFE5`) para transmitir acolhimento residencial.
  - Texto: marrom-carvão escuro (ex.: `#2B2118` e `#6E5D4F`) garantindo contraste adequado para leitura.
  - Semântica de status: cores distintas e acessíveis para os estados do orçamento (`pendente`, `proposta_enviada`, `aceito`, `concluido`, `recusado`/`cancelado`).
- **Responsividade (`RNF03`)**:
  - Layout *mobile-first* com *breakpoints* para mobile (`< 640px`), tablet (`640px–1024px`) e desktop (`> 1024px`).
  - Barra de busca/filtros recolhível em telas menores e cards em grid fluido.
- **Jornadas principais na interface**:
  - **Descoberta e busca**: página inicial com categorias em destaque, busca textual, filtros (cidade/bairro, faixa de preço, avaliação) e resultados ordenados por compatibilidade.
  - **Detalhe do serviço e perfil profissional**: visualização completa do anúncio, reputação do prestador e formulário de solicitação de orçamento.
  - **Área da conta única**: abas/visões integradas para *Minhas solicitações* (como cliente) e, ao ativar o perfil profissional, *Meu perfil profissional*, *Meus anúncios* e *Orçamentos recebidos*.
