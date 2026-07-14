import io
import random
from datetime import datetime, timedelta
import pandas as pd
from typing import List, Dict, Any, Optional

# Realistic lists for Port of Rio Grande mock data
SHIPS_POOL = [
    {"nome": "MSC BRUNELLA", "imo": "9445899", "tipo": "Porta-Contêiner", "agencia": "Wilson Sons"},
    {"nome": "MAERSK VITORIA", "imo": "9720079", "tipo": "Porta-Contêiner", "agencia": "Lachmann"},
    {"nome": "PANAMAX GRACE", "imo": "9321456", "tipo": "Graneleiro", "agencia": "Cargonave"},
    {"nome": "SAGAMORE", "imo": "9234890", "tipo": "Petroleiro", "agencia": "Orion"},
    {"nome": "GLOBAL SPLENDOR", "imo": "9647289", "tipo": "Graneleiro", "agencia": "Cargonave"},
    {"nome": "VALE BRASIL", "imo": "9578321", "tipo": "Mineraleiro", "agencia": "Wilson Sons"},
    {"nome": "SOPHIA N", "imo": "9812457", "tipo": "Carga Geral", "agencia": "Unimar"},
    {"nome": "APL NEW YORK", "imo": "9501348", "tipo": "Porta-Contêiner", "agencia": "Wilson Sons"},
    {"nome": "COSCO SPAIN", "imo": "9612038", "tipo": "Porta-Contêiner", "agencia": "Intermarine"},
    {"nome": "CAPE AMBER", "imo": "9491823", "tipo": "Graneleiro", "agencia": "Orion"},
    {"nome": "NORDIC PASSAGE", "imo": "9304859", "tipo": "Graneleiro", "agencia": "Cargonave"},
    {"nome": "GOLDEN EMPRESS", "imo": "9673948", "tipo": "Petroleiro", "agencia": "Unimar"},
    {"nome": "CELTIC STAR", "imo": "9283948", "tipo": "Carga Geral", "agencia": "Lachmann"},
    {"nome": "ATLANTIC PEGASUS", "imo": "9519283", "tipo": "Graneleiro", "agencia": "Wilson Sons"},
    {"nome": "OCEAN PROMISE", "imo": "9473829", "tipo": "Ro-Ro", "agencia": "Intermarine"}
]

TERMINALS_BERTHS = {
    "Tecon RG": ["Berço 1", "Berço 2", "Berço 3"],
    "Termasa": ["Berço Sul", "Berço Norte"],
    "Bianchini": ["Píer Principal", "Píer Secundário"],
    "Cotrijal": ["Cais Público Novo"],
    "Yara": ["Berço Yara Fertilizantes"],
    "Terasa": ["Terminal Terasa"]
}

OPERACOES = ["Carga de Soja", "Descarga de Fertilizantes", "Embarque de Farelo", "Carga/Descarga de Contêineres", "Descarga de Petróleo Crude"]

def parse_uploaded_file(file_bytes: bytes, filename: str) -> List[Dict[str, Any]]:
    """
    Parses CSV or Excel spreadsheet bytes into a standard list of vessel dictionaries.
    Uses column header heuristics to find fields: IMO, Nome, Agência, Terminal, Berço, ETA, ATA, ATD, Situação, Tipo, Operação.
    """
    try:
        if filename.endswith(".csv"):
            df = pd.read_csv(io.BytesIO(file_bytes))
        elif filename.endswith((".xlsx", ".xls")):
            df = pd.read_excel(io.BytesIO(file_bytes))
        else:
            raise ValueError("Formato de arquivo não suportado. Use CSV ou Excel.")
    except Exception as e:
        raise ValueError(f"Erro ao ler planilha: {str(e)}")

    vessels = []
    
    # Simple normalizer for columns
    cols_map = {}
    for col in df.columns:
        norm = str(col).strip().lower()
        if "imo" in norm:
            cols_map["imo"] = col
        elif "nome" in norm or "navio" in norm or "vessel" in norm:
            cols_map["nome"] = col
        elif "agenc" in norm or "agency" in norm:
            cols_map["agencia"] = col
        elif "terminal" in norm:
            cols_map["terminal"] = col
        elif "berco" in norm or "berço" in norm:
            cols_map["berco"] = col
        elif "eta" in norm or "previst" in norm or "chegada" in norm:
            cols_map["eta"] = col
        elif "ata" in norm or "atracad" in norm:
            cols_map["ata"] = col
        elif "atd" in norm or "said" in norm or "saíd" in norm:
            cols_map["atd"] = col
        elif "situac" in norm or "situaç" in norm or "status" in norm:
            cols_map["situacao"] = col
        elif "tipo" in norm or "class" in norm:
            cols_map["tipo"] = col
        elif "operac" in norm or "operaç" in norm or "carga" in norm:
            cols_map["operacao"] = col

    # Check for minimal columns
    if "nome" not in cols_map:
        # Fallback to column index if names not detected
        if len(df.columns) >= 2:
            cols_map["nome"] = df.columns[1]
            if len(df.columns) >= 1 and "imo" not in cols_map:
                cols_map["imo"] = df.columns[0]
        else:
            raise ValueError("Não foi possível identificar a coluna de 'Nome do Navio'. Certifique-se de que a planilha tem cabeçalhos válidos.")

    # Iterate rows and build vessels list
    for idx, row in df.iterrows():
        # Get IMO, if empty or invalid generate a pseudo one
        raw_imo = str(row[cols_map["imo"]]) if "imo" in cols_map and pd.notna(row[cols_map["imo"]]) else ""
        raw_imo = "".join(filter(str.isdigit, raw_imo))
        if not raw_imo or len(raw_imo) < 5:
            # Skip if we don't have a name
            if pd.isna(row[cols_map["nome"]]):
                continue
            # Make a pseudo-IMO from index/name to make it unique
            name_str = str(row[cols_map["nome"]]).strip()
            raw_imo = f"99{abs(hash(name_str)) % 100000:05d}"
            
        nome = str(row[cols_map["nome"]]).strip().upper()
        if not nome or nome == "NAN":
            continue
            
        vessel = {
            "imo": raw_imo,
            "nome": nome,
            "agencia": str(row[cols_map["agencia"]]).strip() if "agencia" in cols_map and pd.notna(row[cols_map["agencia"]]) else "N/A",
            "terminal": str(row[cols_map["terminal"]]).strip() if "terminal" in cols_map and pd.notna(row[cols_map["terminal"]]) else "Porto Novo",
            "berco": str(row[cols_map["berco"]]).strip() if "berco" in cols_map and pd.notna(row[cols_map["berco"]]) else None,
            "tipo": str(row[cols_map["tipo"]]).strip() if "tipo" in cols_map and pd.notna(row[cols_map["tipo"]]) else "Outros",
            "operacao": str(row[cols_map["operacao"]]).strip() if "operacao" in cols_map and pd.notna(row[cols_map["operacao"]]) else "Carga/Descarga",
        }

        # Handle Date fields
        for field in ["eta", "ata", "atd"]:
            if field in cols_map and pd.notna(row[cols_map[field]]):
                val = row[cols_map[field]]
                if isinstance(val, (datetime, pd.Timestamp)):
                    vessel[field] = val.to_pydatetime()
                else:
                    # Try to parse string
                    try:
                        vessel[field] = pd.to_datetime(str(val)).to_pydatetime()
                    except Exception:
                        vessel[field] = None
            else:
                vessel[field] = None

        # Determine situation
        raw_sit = str(row[cols_map["situacao"]]).strip().lower() if "situacao" in cols_map and pd.notna(row[cols_map["situacao"]]) else ""
        if "esper" in raw_sit or "expected" in raw_sit:
            vessel["situacao"] = "Esperado"
        elif "fund" in raw_sit or "anch" in raw_sit:
            vessel["situacao"] = "Fundeado"
        elif "oper" in raw_sit or "work" in raw_sit:
            vessel["situacao"] = "Operando"
        elif "saí" in raw_sit or "sai" in raw_sit or "depart" in raw_sit:
            vessel["situacao"] = "Saído"
        else:
            # Fallback based on dates
            if vessel["atd"]:
                vessel["situacao"] = "Saído"
            elif vessel["ata"] and vessel["berco"]:
                vessel["situacao"] = "Operando"
            elif vessel["ata"]:
                vessel["situacao"] = "Fundeado"
            else:
                vessel["situacao"] = "Esperado"

        vessels.append(vessel)
        
    return vessels


def generate_mock_feed(db_vessels: List[Any]) -> List[Dict[str, Any]]:
    """
    Generates a list of vessel dictionaries simulating the port lineup.
    If the database is empty, creates a baseline lineup.
    If database contains vessels, performs transitions:
    - Moves Esperado -> Fundeado or Operando
    - Moves Fundeado -> Operando
    - Moves Operando -> Saído (setting ATD)
    - Tweaks ETAs and Berths randomly to generate history changes.
    - Adds new Expected vessels.
    """
    now = datetime.now()
    
    if not db_vessels:
        # Create a baseline set of 12 vessels in different situations
        baseline = []
        random.seed(datetime.now().timestamp())
        
        # 4 Esperados
        for i in range(4):
            ship = SHIPS_POOL[i]
            terminal = random.choice(list(TERMINALS_BERTHS.keys()))
            berco = random.choice(TERMINALS_BERTHS[terminal])
            baseline.append({
                "imo": ship["imo"],
                "nome": ship["nome"],
                "agencia": ship["agencia"],
                "tipo": ship["tipo"],
                "terminal": terminal,
                "berco": berco,
                "eta": now + timedelta(days=random.randint(1, 5), hours=random.randint(0, 23)),
                "ata": None,
                "atd": None,
                "situacao": "Esperado",
                "operacao": random.choice(OPERACOES)
            })
            
        # 3 Fundeados
        for i in range(4, 7):
            ship = SHIPS_POOL[i]
            terminal = random.choice(list(TERMINALS_BERTHS.keys()))
            baseline.append({
                "imo": ship["imo"],
                "nome": ship["nome"],
                "agencia": ship["agencia"],
                "tipo": ship["tipo"],
                "terminal": terminal,
                "berco": None,
                "eta": now - timedelta(days=random.randint(1, 3)),
                "ata": now - timedelta(days=random.randint(1, 2), hours=random.randint(2, 18)),
                "atd": None,
                "situacao": "Fundeado",
                "operacao": random.choice(OPERACOES)
            })
            
        # 3 Operando
        for i in range(7, 10):
            ship = SHIPS_POOL[i]
            terminal = random.choice(list(TERMINALS_BERTHS.keys()))
            berco = random.choice(TERMINALS_BERTHS[terminal])
            baseline.append({
                "imo": ship["imo"],
                "nome": ship["nome"],
                "agencia": ship["agencia"],
                "tipo": ship["tipo"],
                "terminal": terminal,
                "berco": berco,
                "eta": now - timedelta(days=2),
                "ata": now - timedelta(days=1, hours=random.randint(1, 20)),
                "atd": None,
                "situacao": "Operando",
                "operacao": random.choice(OPERACOES)
            })
            
        # 2 Saídos
        for i in range(10, 12):
            ship = SHIPS_POOL[i]
            terminal = random.choice(list(TERMINALS_BERTHS.keys()))
            berco = random.choice(TERMINALS_BERTHS[terminal])
            ata_time = now - timedelta(days=4)
            baseline.append({
                "imo": ship["imo"],
                "nome": ship["nome"],
                "agencia": ship["agencia"],
                "tipo": ship["tipo"],
                "terminal": terminal,
                "berco": berco,
                "eta": ata_time - timedelta(hours=12),
                "ata": ata_time,
                "atd": now - timedelta(days=random.randint(0, 1), hours=random.randint(2, 10)),
                "situacao": "Saído",
                "operacao": random.choice(OPERACOES)
            })
            
        return baseline
    
    # Database is not empty: simulate mutations from current DB state
    feed = []
    
    # Maps db objects to dict format
    for db_v in db_vessels:
        feed.append({
            "imo": db_v.imo,
            "nome": db_v.nome,
            "agencia": db_v.agencia,
            "terminal": db_v.terminal,
            "berco": db_v.berco,
            "eta": db_v.eta,
            "ata": db_v.ata,
            "atd": db_v.atd,
            "situacao": db_v.situacao,
            "tipo": db_v.tipo,
            "operacao": db_v.operacao
        })
        
    # Apply random events to simulate port activity (roll a die)
    # We select only active vessels (non-Saído) for transitions
    active_feed = [v for v in feed if v["situacao"] != "Saído"]
    
    if active_feed:
        # Choose one random vessel to transition
        vessel_to_change = random.choice(active_feed)
        situacao = vessel_to_change["situacao"]
        
        if situacao == "Esperado":
            # 50% change to Fundear (Anchored), 50% to Atracar (Operating)
            if random.random() < 0.5:
                vessel_to_change["situacao"] = "Fundeado"
                vessel_to_change["ata"] = now
                vessel_to_change["berco"] = None
            else:
                vessel_to_change["situacao"] = "Operando"
                vessel_to_change["ata"] = now
                if not vessel_to_change["berco"]:
                    vessel_to_change["berco"] = random.choice(TERMINALS_BERTHS.get(vessel_to_change["terminal"], ["Berço 1"]))
        
        elif situacao == "Fundeado":
            # Transition to Operating (Atracando)
            vessel_to_change["situacao"] = "Operando"
            vessel_to_change["berco"] = random.choice(TERMINALS_BERTHS.get(vessel_to_change["terminal"], ["Berço 1"]))
            # Keep ata as the arrival date, but we can update it or keep it as start of anchorage
            
        elif situacao == "Operando":
            # Transition to Saído
            vessel_to_change["situacao"] = "Saído"
            vessel_to_change["atd"] = now
            
        # Randomly tweak another vessel's details (berth change or ETA tweak)
        tweak_vessel = random.choice(active_feed)
        if tweak_vessel["situacao"] == "Esperado":
            # Tweak ETA by some hours
            tweak_vessel["eta"] = tweak_vessel["eta"] + timedelta(hours=random.choice([-4, -2, 2, 4, 8]))
        elif tweak_vessel["situacao"] == "Operando":
            # Tweak berth
            berths = TERMINALS_BERTHS.get(tweak_vessel["terminal"], ["Berço 1"])
            if len(berths) > 1:
                old_berth = tweak_vessel["berco"]
                new_berth = random.choice([b for b in berths if b != old_berth])
                tweak_vessel["berco"] = new_berth
                
    # Add a brand new ship to "Esperados" to keep the loop going (25% chance)
    if random.random() < 0.35:
        # Find a ship from SHIPS_POOL that isn't currently active in the feed
        active_imos = {v["imo"] for v in active_feed}
        available_pool = [s for s in SHIPS_POOL if s["imo"] not in active_imos]
        
        if available_pool:
            new_ship = random.choice(available_pool)
            terminal = random.choice(list(TERMINALS_BERTHS.keys()))
            berco = random.choice(TERMINALS_BERTHS[terminal])
            feed.append({
                "imo": new_ship["imo"],
                "nome": new_ship["nome"],
                "agencia": new_ship["agencia"],
                "tipo": new_ship["tipo"],
                "terminal": terminal,
                "berco": berco,
                "eta": now + timedelta(days=random.randint(2, 6)),
                "ata": None,
                "atd": None,
                "situacao": "Esperado",
                "operacao": random.choice(OPERACOES)
            })
            
    return feed
