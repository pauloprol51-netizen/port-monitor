from sqlalchemy import Column, String, DateTime, Integer, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base

class Navio(Base):
    __tablename__ = "navios"

    imo = Column(String, primary_key=True, index=True)
    nome = Column(String, nullable=False, index=True)
    agencia = Column(String, index=True)
    terminal = Column(String, index=True)
    berco = Column(String, nullable=True)
    eta = Column(DateTime, nullable=True)
    ata = Column(DateTime, nullable=True)
    atd = Column(DateTime, nullable=True)
    situacao = Column(String, index=True)  # "Esperado", "Fundeado", "Operando", "Saído"
    tipo = Column(String, nullable=True, index=True)
    operacao = Column(String, nullable=True)
    ultima_atualizacao = Column(DateTime, default=datetime.utcnow)

    eventos = relationship("Evento", back_populates="navio", cascade="all, delete-orphan")

class Evento(Base):
    __tablename__ = "eventos"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    imo = Column(String, ForeignKey("navios.imo", ondelete="CASCADE"), nullable=False, index=True)
    data_hora = Column(DateTime, default=datetime.utcnow)
    evento = Column(String, nullable=False)  # "Cadastro", "Atracação", "Saída", "Fundeamento", etc.
    observacao = Column(String, nullable=True)
    atualizacao = Column(DateTime, default=datetime.utcnow)

    navio = relationship("Navio", back_populates="eventos")
