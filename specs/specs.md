# HOMIVA — Especificação funcional e técnica do protótipo

Criar um site para conectar pessoas que oferecem serviços domésticos/residenciais ("serviços de casa", como limpeza, reparos, elétrica, hidráulica e jardinagem) e clientes que desejam contratar esses serviços.

## Modelo de Conta e Domínio

- **Conta única**: o mesmo usuário cadastrado pode contratar serviços e, opcionalmente, ativar seu perfil profissional para anunciar serviços.
- **Seed de demonstração**: o protótipo deve iniciar com categorias residenciais, profissionais, anúncios e avaliações de exemplo para testes imediatos.

# Requisitos

## Requisitos funcionais

- **RF01 — Contratar um serviço (fluxo de orçamento)**
  - Permitir que um cliente autenticado envie uma solicitação de orçamento para um serviço anunciado, informando descrição da necessidade, data/horário pretendido e local (cidade/bairro).
  - Permitir que o profissional responsável envie uma proposta com valor e observações/prazo.
  - Permitir que o cliente aceite ou recuse a proposta recebida.
  - Gerenciar o ciclo de status da contratação (`pendente`, `proposta_enviada`, `aceito`, `concluido`, `recusado`, `cancelado`).
  - Impedir que um usuário solicite orçamento para um serviço anunciado por si mesmo.
  - Permitir que o cliente avalie o profissional (nota e comentário) após a conclusão do serviço.

- **RF02 — Anunciar serviços**
  - Permitir que usuários com perfil profissional ativo criem, editem, ativem/pausem e removam anúncios de serviços.
  - Cada anúncio deve conter título, categoria, descrição, cidade/bairro de atendimento, preço de referência e disponibilidade.

- **RF03 — Criar conta e autenticação**
  - Permitir cadastro de conta única (nome, e-mail e senha) e login/logout.
  - Armazenar senhas com hash seguro e autenticar sessões via JWT/sessão.

- **RF04 — Definir perfil profissional**
  - Permitir que o usuário ative e edite seu perfil profissional (nome profissional, biografia/experiência, categorias/especialidades e área de atendimento).
  - Exibir perfil público do profissional com seus anúncios ativos e média das avaliações recebidas.

- **RF05 — Buscar profissionais compatíveis**
  - Permitir busca textual combinada com filtros de categoria, cidade/bairro, faixa de preço e avaliação mínima, ordenando por compatibilidade/relevância, avaliação ou preço.

## Requisitos não funcionais

- **RNF01 — Carregamento rápido**: carregar as páginas principais do site em menos de 2s em ambiente local/padrão.
- **RNF02 — Busca rápida**: retornar profissionais e serviços compatíveis em menos de 2s usando consultas indexadas.
- **RNF03 — Design responsivo**: interface adaptada para mobile, tablet e desktop.
- **RNF04 — Autorização e segurança básica**: validar entradas e garantir que apenas os participantes autorizados alterem perfis, anúncios e etapas do orçamento.
