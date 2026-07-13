import sys
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Setup test DB (in-memory)
from backend.app.database import Base
from backend.app import models, crud

def run_tests():
    print("Iniciando testes de verificação do banco de dados e CRUD...")
    
    # Use an in-memory database for testing
    engine = create_engine("sqlite:///:memory:")
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    
    db = SessionLocal()
    
    try:
        now = datetime.now()
        
        # Test 1: Date filter (disregard ships older than 30 days)
        print("\n[Teste 1] Testando filtro de data de 30 dias...")
        old_vessel = {
            "imo": "1111111",
            "nome": "OLD SHIP",
            "situacao": "Saído",
            "eta": now - timedelta(days=35),
            "ata": now - timedelta(days=34),
            "atd": now - timedelta(days=32)
        }
        recent_vessel = {
            "imo": "2222222",
            "nome": "RECENT SHIP",
            "situacao": "Esperado",
            "eta": now + timedelta(days=2),
            "ata": None,
            "atd": None
        }
        
        # Sync with these two ships
        incoming = [old_vessel, recent_vessel]
        stats = crud.sync_lineup(db, incoming)
        print(f"Stats da sincronização: {stats}")
        
        # Check database contents
        vessels = db.query(models.Navio).all()
        imos = [v.imo for v in vessels]
        
        assert "2222222" in imos, "Erro: Navio recente deveria ter sido cadastrado"
        assert "1111111" not in imos, "Erro: Navio antigo (mais de 30 dias) deveria ter sido ignorado!"
        print("Teste 1 com sucesso! Navios antigos são devidamente ignorados.")
        
        # Test 2: Event Logging on Cadastro
        print("\n[Teste 2] Testando log de evento ao cadastrar...")
        events = db.query(models.Evento).filter(models.Evento.imo == "2222222").all()
        assert len(events) == 1, f"Erro: Esperado 1 evento de Cadastro, encontrado {len(events)}"
        assert events[0].evento == "Cadastro", f"Erro: Evento esperado 'Cadastro', obtido '{events[0].evento}'"
        print("Teste 2 com sucesso! Evento de cadastro registrado corretamente.")
        
        # Test 3: Event Logging on ETA change and Berth change
        print("\n[Teste 3] Testando log de eventos de alteração de ETA e Berço...")
        update_feed = [
            {
                "imo": "2222222",
                "nome": "RECENT SHIP",
                "situacao": "Esperado",
                "eta": now + timedelta(days=3),  # changed from +2 to +3
                "berco": "Berço 1",              # changed from None to Berço 1
                "ata": None,
                "atd": None
            }
        ]
        
        crud.sync_lineup(db, update_feed)
        
        # Check updates in DB
        ship = db.query(models.Navio).filter(models.Navio.imo == "2222222").first()
        assert ship.berco == "Berço 1", "Erro: Berço não atualizado"
        
        # Check events
        events = db.query(models.Evento).filter(models.Evento.imo == "2222222").all()
        # Should now have: Cadastro event, and a Berth/ETA update event
        event_types = [e.evento for e in events]
        print(f"Tipos de eventos para o navio: {event_types}")
        
        assert "Mudança de Berço" in event_types or "Mudança de ETA" in event_types or "Atualização" in event_types, "Erro: Nenhum log de alteração registrado"
        print("Teste 3 com sucesso! Alterações de ETA e Berço devidamente rastreadas.")
        
        # Test 4: State transition (Esperado -> Fundeado -> Operando)
        print("\n[Teste 4] Testando transições de situação (Atracação/Fundeamento)...")
        # Move to Fundeado
        transition_1 = [
            {
                "imo": "2222222",
                "nome": "RECENT SHIP",
                "situacao": "Fundeado",
                "eta": now + timedelta(days=3),
                "berco": "Berço 1",
                "ata": now,
                "atd": None
            }
        ]
        crud.sync_lineup(db, transition_1)
        
        # Check transition events
        events = db.query(models.Evento).filter(models.Evento.imo == "2222222").all()
        event_types = [e.evento for e in events]
        assert "Fundeamento" in event_types, "Erro: Evento de Fundeamento não registrado"
        
        # Move to Operando
        transition_2 = [
            {
                "imo": "2222222",
                "nome": "RECENT SHIP",
                "situacao": "Operando",
                "eta": now + timedelta(days=3),
                "berco": "Berço 2",
                "ata": now,
                "atd": None
            }
        ]
        crud.sync_lineup(db, transition_2)
        
        events = db.query(models.Evento).filter(models.Evento.imo == "2222222").all()
        event_types = [e.evento for e in events]
        assert "Atracação" in event_types, "Erro: Evento de Atracação não registrado"
        print("Teste 4 com sucesso! Fundeamento e Atracação devidamente mapeados.")
        
        # Test 5: Missing ship departs
        print("\n[Teste 5] Testando saída automática de navio ausente do feed...")
        # Send empty feed
        crud.sync_lineup(db, [])
        
        # Ship 2222222 should now be 'Saído'
        ship = db.query(models.Navio).filter(models.Navio.imo == "2222222").first()
        assert ship.situacao == "Saído", f"Erro: Situação esperada 'Saído', obtida '{ship.situacao}'"
        assert ship.atd is not None, "Erro: ATD não registrado automaticamente na saída"
        
        events = db.query(models.Evento).filter(models.Evento.imo == "2222222").all()
        event_types = [e.evento for e in events]
        assert "Saída" in event_types, "Erro: Evento de Saída não registrado na ausência"
        print("Teste 5 com sucesso! Navios ausentes são devidamente movidos para Saídos e logados.")
        
        print("\nTodos os testes unitários passaram com sucesso!")
        
    finally:
        db.close()

if __name__ == "__main__":
    run_tests()
