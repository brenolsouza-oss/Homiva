"""Modelos Pydantic para validação dos contratos RESTful do HOMIVA."""

from typing import Literal

from pydantic import BaseModel, EmailStr, Field

QuoteStatus = Literal[
    "pendente",
    "proposta_enviada",
    "aceito",
    "concluido",
    "recusado",
    "cancelado",
]


class UserRegisterRequest(BaseModel):
    """Payload de criação de conta única."""

    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class UserLoginRequest(BaseModel):
    """Payload de login."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    """Representação pública resumida da conta."""

    id: int
    name: str
    email: EmailStr
    created_at: str
    has_professional_profile: bool


class AuthResponse(BaseModel):
    """Resposta padrão de autenticação com JWT."""

    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ProfessionalProfileUpsert(BaseModel):
    """Payload para ativação/atualização do perfil profissional."""

    display_name: str = Field(min_length=2, max_length=120)
    bio: str = Field(min_length=10, max_length=1000)
    city: str = Field(min_length=2, max_length=80)
    neighborhoods: str = Field(default="", max_length=200)
    specialties: str = Field(default="", max_length=250)
    phone: str = Field(default="", max_length=30)
    is_active: bool = True


class ServiceCreateRequest(BaseModel):
    """Payload para criação de anúncio de serviço."""

    category_id: int = Field(gt=0)
    title: str = Field(min_length=4, max_length=120)
    description: str = Field(min_length=10, max_length=1500)
    city: str = Field(min_length=2, max_length=80)
    neighborhood: str = Field(default="", max_length=80)
    base_price: float = Field(gt=0, le=100_000)
    price_unit: str = Field(default="serviço", min_length=2, max_length=30)
    availability: str = Field(default="Seg a Sáb", min_length=2, max_length=100)


class ServiceUpdateRequest(BaseModel):
    """Payload para atualização parcial de anúncio de serviço."""

    category_id: int | None = Field(default=None, gt=0)
    title: str | None = Field(default=None, min_length=4, max_length=120)
    description: str | None = Field(default=None, min_length=10, max_length=1500)
    city: str | None = Field(default=None, min_length=2, max_length=80)
    neighborhood: str | None = Field(default=None, max_length=80)
    base_price: float | None = Field(default=None, gt=0, le=100_000)
    price_unit: str | None = Field(default=None, min_length=2, max_length=30)
    availability: str | None = Field(default=None, min_length=2, max_length=100)
    is_active: bool | None = None


class QuoteCreateRequest(BaseModel):
    """Payload de solicitação de orçamento enviada pelo cliente."""

    service_id: int = Field(gt=0)
    description: str = Field(min_length=8, max_length=1200)
    preferred_date: str = Field(min_length=4, max_length=60)
    location: str = Field(min_length=3, max_length=160)


class QuoteProposalRequest(BaseModel):
    """Payload de proposta enviada pelo profissional."""

    proposed_price: float = Field(gt=0, le=500_000)
    proposal_notes: str = Field(min_length=4, max_length=1000)
    estimated_duration: str = Field(min_length=2, max_length=80)


class ReviewCreateRequest(BaseModel):
    """Payload de avaliação pós-conclusão do serviço."""

    quote_id: int = Field(gt=0)
    rating: int = Field(ge=1, le=5)
    comment: str = Field(min_length=4, max_length=800)
