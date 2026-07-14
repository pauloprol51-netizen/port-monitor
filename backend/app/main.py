from fastapi import FastAPI, Depends, HTTPException, Query, UploadFile, File
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from datetime import datetime
from typing import List, Optional
import os

from .database import engine, Base, get_db
from . import models, schemas, crud, scheduler, scraper

# Create database tables if they do not exist
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Port Monitor - Porto de Rio Grande",
    description="API para monitoramento do line up do Porto de Rio Grande"
)

# Enable CORS for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Startup / Shutdown Lifecycles
@app.on_event("startup")
def startup_event():
    # Start background scheduler
    scheduler.start_scheduler()

@app.on_event("shutdown")
def shutdown_event():
    scheduler.shutdown_scheduler()

# Serving UI
@app.get("/")
def read_root():
    static_file = os.path.join(os.path.dirname(__file__), "static", "index.html")
    if os.path.exists(static_file):
        return FileResponse(static_file)
    return {"message": "Port Monitor backend is running. Static files are missing."}

# REST APIs

@app.get("/api/vessels", response_model=List[schemas.Navio])
def read_vessels(
    skip: int = 0,
    limit: int = 100,
    nome: Optional[str] = Query(None, description="Filtrar por nome do navio"),
    imo: Optional[str] = Query(None, description="Filtrar por IMO"),
    agencia: Optional[str] = Query(None, description="Filtrar por agência"),
    terminal: Optional[str] = Query(None, description="Filtrar por terminal"),
    tipo: Optional[str] = Query(None, description="Filtrar por tipo de navio"),
    situacao: Optional[str] = Query(None, description="Filtrar por situação"),
    db: Session = Depends(get_db)
):
    return crud.get_vessels(
        db, skip=skip, limit=limit, nome=nome, imo=imo,
        agencia=agencia, terminal=terminal, tipo=tipo, situacao=situacao
    )

@app.get("/api/vessels/{imo}", response_model=schemas.NavioDetail)
def read_vessel_detail(imo: str, db: Session = Depends(get_db)):
    db_vessel = crud.get_vessel(db, imo=imo)
    if db_vessel is None:
        raise HTTPException(status_code=404, detail="Navio não encontrado")
    return db_vessel

@app.get("/api/events", response_model=List[schemas.Evento])
def read_events(
    imo: Optional[str] = Query(None, description="Filtrar eventos por IMO do navio"),
    limit: int = Query(50, description="Limite de registros"),
    db: Session = Depends(get_db)
):
    return crud.get_events(db, imo=imo, limit=limit)

@app.get("/api/dashboard", response_model=schemas.DashboardStats)
def read_dashboard_stats(db: Session = Depends(get_db)):
    vessels = db.query(models.Navio).all()
    
    esperados = sum(1 for v in vessels if v.situacao == "Esperado")
    fundeados = sum(1 for v in vessels if v.situacao == "Fundeado")
    operando = sum(1 for v in vessels if v.situacao == "Operando")
    
    # Departure today (local date match)
    today = datetime.now().date()
    saidos_hoje = sum(1 for v in vessels if v.situacao == "Saído" and v.atd and v.atd.date() == today)
    
    # Wait times and Operating times
    wait_times = []
    operating_times = []
    
    # Load events for wait time / operation time analysis
    # Map Atracação and Fundeamento dates per vessel
    events_by_imo = {}
    events = db.query(models.Evento).filter(models.Evento.evento.in_(["Atracação", "Fundeamento"])).all()
    for e in events:
        if e.imo not in events_by_imo:
            events_by_imo[e.imo] = {}
        events_by_imo[e.imo][e.evento] = e.data_hora

    for v in vessels:
        atracacao_t = events_by_imo.get(v.imo, {}).get("Atracação")
        
        # Calculate Wait Time: Arrival/Anchorage (ATA) to Start of Operation (Atracação event time)
        if atracacao_t and v.ata:
            diff = (atracacao_t - v.ata).total_seconds() / 3600.0
            if diff >= 0:
                wait_times.append(diff)
        elif v.situacao == "Fundeado" and v.ata:
            # If still waiting anchored, wait time is current time minus ATA
            diff = (datetime.now() - v.ata).total_seconds() / 3600.0
            if diff >= 0:
                wait_times.append(diff)
                
        # Calculate Operating Time: Start of Operation (Atracação time) to Departure (ATD)
        if v.situacao == "Saído" and v.atd:
            if atracacao_t:
                diff_op = (v.atd - atracacao_t).total_seconds() / 3600.0
            elif v.ata:
                diff_op = (v.atd - v.ata).total_seconds() / 3600.0
            else:
                diff_op = None
                
            if diff_op is not None and diff_op >= 0:
                operating_times.append(diff_op)
        elif v.situacao == "Operando" and atracacao_t:
            # If currently operating, operating time is current time minus Atracação event
            diff_op = (datetime.now() - atracacao_t).total_seconds() / 3600.0
            if diff_op >= 0:
                operating_times.append(diff_op)

    avg_wait = sum(wait_times) / len(wait_times) if wait_times else 0.0
    avg_op = sum(operating_times) / len(operating_times) if operating_times else 0.0

    return schemas.DashboardStats(
        esperados=esperados,
        operando=operando,
        fundeados=fundeados,
        saidos_hoje=saidos_hoje,
        tempo_medio_espera_horas=round(avg_wait, 1),
        tempo_medio_operacao_horas=round(avg_op, 1)
    )

@app.post("/api/sync")
def trigger_manual_sync():
    """
    Manually triggers the lineup scraper/mock generator sync job.
    """
    try:
        stats = scheduler.sync_job()
        return {"message": "Sincronização executada com sucesso!", "stats": stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Falha na sincronização: {str(e)}")

@app.post("/api/import")
async def import_file(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """
    Uploads a CSV or Excel spreadsheet and imports the vessels lineup list.
    """
    if not file.filename.endswith((".csv", ".xlsx", ".xls")):
        raise HTTPException(
            status_code=400,
            detail="Formato de arquivo inválido. Apenas planilhas CSV ou Excel (.xlsx, .xls) são aceitas."
        )
    try:
        content = await file.read()
        parsed_vessels = scraper.parse_uploaded_file(content, file.filename)
        if not parsed_vessels:
            raise HTTPException(
                status_code=400,
                detail="Nenhum navio válido pôde ser extraído da planilha. Verifique as colunas."
            )
            
        # Sync with database (includes filtering out ships older than 30 days)
        stats = crud.sync_lineup(db, parsed_vessels)
        return {
            "message": f"Planilha '{file.filename}' importada com sucesso!",
            "stats": stats
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao processar importação: {str(e)}")

@app.get("/api/config")
def get_system_config():
    # Return formatted config model
    cfg = scheduler.config
    return {
        "mock_mode": cfg["mock_mode"],
        "sync_interval_minutes": cfg["sync_interval_minutes"],
        "last_sync": cfg["last_sync"],
        "next_sync": cfg["next_sync"],
        "status": cfg["status"]
    }

@app.post("/api/config")
def update_system_config(config_data: dict):
    if "mock_mode" in config_data:
        scheduler.config["mock_mode"] = config_data["mock_mode"]
    if "sync_interval_minutes" in config_data:
        scheduler.update_interval(int(config_data["sync_interval_minutes"]))
    return get_system_config()

# Mount Static Files
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")
