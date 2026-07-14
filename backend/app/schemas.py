from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List

class EventoBase(BaseModel):
    data_hora: datetime
    evento: str
    observacao: Optional[str] = None
    atualizacao: datetime

class EventoCreate(EventoBase):
    imo: str

class Evento(EventoBase):
    id: int
    imo: str

    class Config:
        from_attributes = True

class NavioBase(BaseModel):
    imo: str
    nome: str
    agencia: Optional[str] = None
    terminal: Optional[str] = None
    berco: Optional[str] = None
    eta: Optional[datetime] = None
    ata: Optional[datetime] = None
    atd: Optional[datetime] = None
    situacao: str
    tipo: Optional[str] = None
    operacao: Optional[str] = None

class NavioCreate(NavioBase):
    pass

class Navio(NavioBase):
    ultima_atualizacao: datetime

    class Config:
        from_attributes = True

class NavioDetail(Navio):
    eventos: List[Evento] = []

    class Config:
        from_attributes = True

class DashboardStats(BaseModel):
    esperados: int
    operando: int
    fundeados: int
    saidos_hoje: int
    tempo_medio_espera_horas: float
    tempo_medio_operacao_horas: float

class SystemConfig(BaseModel):
    mock_mode: bool
    sync_interval_minutes: int
    last_sync: Optional[datetime] = None
    next_sync: Optional[datetime] = None
    status: str
