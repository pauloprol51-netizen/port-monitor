from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from . import models, schemas
from typing import List, Dict, Any, Optional

def is_old_vessel(vessel: Dict[str, Any], cutoff: datetime) -> bool:
    """
    Checks if a vessel is older than the cutoff date.
    Returns True if ALL non-null dates (eta, ata, atd) are older than cutoff.
    If no dates are present, returns False.
    """
    dates = []
    for field in ['eta', 'ata', 'atd']:
        val = vessel.get(field)
        if isinstance(val, str):
            try:
                val = datetime.fromisoformat(val.replace("Z", "+00:00"))
            except ValueError:
                val = None
        if isinstance(val, datetime):
            dates.append(val)
    
    if not dates:
        return False
    
    # If all dates in the incoming record are older than the 30-day cutoff, disregard it.
    return all(d.replace(tzinfo=None) < cutoff for d in dates)

def get_vessel(db: Session, imo: str) -> Optional[models.Navio]:
    return db.query(models.Navio).filter(models.Navio.imo == imo).first()

def get_vessels(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    nome: Optional[str] = None,
    imo: Optional[str] = None,
    agencia: Optional[str] = None,
    terminal: Optional[str] = None,
    tipo: Optional[str] = None,
    situacao: Optional[str] = None
) -> List[models.Navio]:
    query = db.query(models.Navio)
    
    if nome:
        query = query.filter(models.Navio.nome.ilike(f"%{nome}%"))
    if imo:
        query = query.filter(models.Navio.imo.ilike(f"%{imo}%"))
    if agencia:
        query = query.filter(models.Navio.agencia.ilike(f"%{agencia}%"))
    if terminal:
        query = query.filter(models.Navio.terminal.ilike(f"%{terminal}%"))
    if tipo:
        query = query.filter(models.Navio.tipo.ilike(f"%{tipo}%"))
    if situacao:
        query = query.filter(models.Navio.situacao == situacao)
        
    return query.order_by(models.Navio.ultima_atualizacao.desc()).offset(skip).limit(limit).all()

def get_events(db: Session, imo: Optional[str] = None, limit: int = 50) -> List[models.Evento]:
    query = db.query(models.Evento)
    if imo:
        query = query.filter(models.Evento.imo == imo)
    return query.order_by(models.Evento.data_hora.desc()).limit(limit).all()

def sync_lineup(db: Session, incoming_vessels: List[Dict[str, Any]]) -> Dict[str, int]:
    """
    Syncs incoming vessel lineup list with the database.
    Performs:
    1. Filter out vessels older than 30 days.
    2. Insert new vessels and log a "Cadastro" event.
    3. Update changed fields (ETA, berth, situation) and log corresponding "EVENTOS" entries.
    4. Detect missing vessels and transition them to "Saído" with a "Saída" event log.
    """
    now = datetime.now()
    cutoff = now - timedelta(days=30)
    
    # 1. Filter out old data
    active_vessels = [v for v in incoming_vessels if not is_old_vessel(v, cutoff)]
    
    stats = {
        "inserted": 0,
        "updated": 0,
        "departed": 0,
        "ignored_old": len(incoming_vessels) - len(active_vessels)
    }
    
    # Track current active IMOs to detect departures
    active_imos = set()
    
    # Load all existing vessels in database to compare
    db_vessels = {v.imo: v for v in db.query(models.Navio).all()}
    
    def format_dt(dt: Optional[datetime]) -> str:
        return dt.strftime("%d/%m/%Y %H:%M") if dt else "N/A"
    
    for vessel in active_vessels:
        imo = vessel.get("imo")
        if not imo:
            continue
        
        active_imos.add(imo)
        
        # Parse dates safely to datetime objects
        parsed_dates = {}
        for field in ['eta', 'ata', 'atd']:
            val = vessel.get(field)
            if isinstance(val, str):
                try:
                    # Strip timezone suffix for sqlite datetime compatibility
                    val = datetime.fromisoformat(val.replace("Z", "+00:00")).replace(tzinfo=None)
                except ValueError:
                    val = None
            elif isinstance(val, datetime):
                val = val.replace(tzinfo=None)
            parsed_dates[field] = val

        if imo not in db_vessels:
            # 2. Insert new ship
            db_v = models.Navio(
                imo=imo,
                nome=vessel["nome"],
                agencia=vessel.get("agencia"),
                terminal=vessel.get("terminal"),
                berco=vessel.get("berco"),
                eta=parsed_dates.get("eta"),
                ata=parsed_dates.get("ata"),
                atd=parsed_dates.get("atd"),
                situacao=vessel.get("situacao", "Esperado"),
                tipo=vessel.get("tipo"),
                operacao=vessel.get("operacao"),
                ultima_atualizacao=now
            )
            db.add(db_v)
            
            # Log registration
            evt = models.Evento(
                imo=imo,
                data_hora=now,
                evento="Cadastro",
                observacao=f"Navio cadastrado como '{db_v.situacao}' no terminal {db_v.terminal or 'N/A'}.",
                atualizacao=now
            )
            db.add(evt)
            stats["inserted"] += 1
        else:
            # 3. Update existing ship and check changes
            db_v = db_vessels[imo]
            changes = []
            
            # Check situation change
            situacao_changed = db_v.situacao != vessel["situacao"]
            old_situacao = db_v.situacao
            new_situacao = vessel["situacao"]
            
            if situacao_changed:
                changes.append(f"Situação alterada de '{old_situacao}' para '{new_situacao}'")
                db_v.situacao = new_situacao
            
            # Check berth change
            berco_changed = db_v.berco != vessel.get("berco")
            if berco_changed:
                changes.append(f"Berço alterado de '{db_v.berco or 'N/A'}' para '{vessel.get('berco') or 'N/A'}'")
                db_v.berco = vessel.get("berco")
            
            # Check ETA change (only if present in incoming data)
            new_eta = parsed_dates.get("eta")
            eta_changed = new_eta is not None and db_v.eta != new_eta
            if eta_changed:
                changes.append(f"ETA alterado de {format_dt(db_v.eta)} para {format_dt(new_eta)}")
                db_v.eta = new_eta
            
            # Check ATA change
            new_ata = parsed_dates.get("ata")
            ata_changed = new_ata is not None and db_v.ata != new_ata
            if ata_changed:
                changes.append(f"ATA alterado de {format_dt(db_v.ata)} para {format_dt(new_ata)}")
                db_v.ata = new_ata

            # Check ATD change
            new_atd = parsed_dates.get("atd")
            atd_changed = new_atd is not None and db_v.atd != new_atd
            if atd_changed:
                changes.append(f"ATD alterado de {format_dt(db_v.atd)} para {format_dt(new_atd)}")
                db_v.atd = new_atd
                
            # Update other metadata fields directly if they changed
            if db_v.nome != vessel["nome"]:
                db_v.nome = vessel["nome"]
            if vessel.get("agencia") and db_v.agencia != vessel.get("agencia"):
                db_v.agencia = vessel.get("agencia")
            if vessel.get("terminal") and db_v.terminal != vessel.get("terminal"):
                db_v.terminal = vessel.get("terminal")
            if vessel.get("tipo") and db_v.tipo != vessel.get("tipo"):
                db_v.tipo = vessel.get("tipo")
            if vessel.get("operacao") and db_v.operacao != vessel.get("operacao"):
                db_v.operacao = vessel.get("operacao")

            if changes:
                db_v.ultima_atualizacao = now
                obs = "; ".join(changes)
                
                # Determine specific event type for history logging
                evt_type = "Atualização"
                if situacao_changed:
                    if old_situacao == "Esperado" and new_situacao == "Fundeado":
                        evt_type = "Fundeamento"
                    elif new_situacao == "Operando":
                        evt_type = "Atracação"
                    elif new_situacao == "Saído":
                        evt_type = "Saída"
                    else:
                        evt_type = "Mudança de Situação"
                elif berco_changed:
                    evt_type = "Mudança de Berço"
                elif eta_changed:
                    evt_type = "Mudança de ETA"
                
                evt = models.Evento(
                    imo=imo,
                    data_hora=now,
                    evento=evt_type,
                    observacao=obs,
                    atualizacao=now
                )
                db.add(evt)
                stats["updated"] += 1
                
    # 4. Detect departures: Ships currently not in 'Saído' state that did not show up in the active lineup feed
    for imo, db_v in db_vessels.items():
        if db_v.situacao != "Saído" and imo not in active_imos:
            old_situacao = db_v.situacao
            db_v.situacao = "Saído"
            db_v.atd = now
            db_v.ultima_atualizacao = now
            
            evt = models.Evento(
                imo=imo,
                data_hora=now,
                evento="Saída",
                observacao=f"Navio desatracou ou saiu da escala ativa. Situação alterada de '{old_situacao}' para 'Saído'. ATD registrado automaticamente.",
                atualizacao=now
            )
            db.add(evt)
            stats["departed"] += 1

    db.commit()
    return stats
