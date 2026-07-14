from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime, timedelta
from .database import SessionLocal
from . import crud, models, scraper
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler()

# Global state for scheduler configuration
config = {
    "mock_mode": True,
    "sync_interval_minutes": 30,
    "last_sync": None,
    "next_sync": None,
    "status": "Aguardando",
}

def sync_job():
    logger.info("Scheduler running sync lineup job...")
    config["status"] = "Sincronizando"
    db = SessionLocal()
    try:
        # Load current vessels
        db_vessels = db.query(models.Navio).all()
        
        # Get simulated or mock data
        feed = scraper.generate_mock_feed(db_vessels)
        
        # Sync with database (includes filtering out ships older than 30 days)
        stats = crud.sync_lineup(db, feed)
        logger.info(f"Sync complete! Stats: {stats}")
        
        config["last_sync"] = datetime.now()
        config["next_sync"] = datetime.now() + timedelta(minutes=config["sync_interval_minutes"])
        config["status"] = "Sucesso"
        return stats
    except Exception as e:
        logger.error(f"Error during scheduler sync job: {str(e)}")
        config["status"] = f"Erro: {str(e)}"
        raise e
    finally:
        db.close()

def start_scheduler():
    if not scheduler.running:
        scheduler.add_job(
            sync_job,
            "interval",
            minutes=config["sync_interval_minutes"],
            id="sync_lineup_job",
            replace_existing=True
        )
        scheduler.start()
        logger.info("Scheduler started.")
        # Trigger first sync on startup to populate database if empty
        db = SessionLocal()
        try:
            count = db.query(models.Navio).count()
            if count == 0:
                logger.info("Database empty on startup. Triggering initial sync.")
                sync_job()
            else:
                config["last_sync"] = datetime.now()
                config["next_sync"] = datetime.now() + timedelta(minutes=config["sync_interval_minutes"])
                config["status"] = "Sucesso"
        finally:
            db.close()

def shutdown_scheduler():
    if scheduler.running:
        scheduler.shutdown()
        logger.info("Scheduler shut down.")

def update_interval(minutes: int):
    config["sync_interval_minutes"] = minutes
    if scheduler.running:
        scheduler.reschedule_job(
            "sync_lineup_job",
            trigger="interval",
            minutes=minutes
        )
        config["next_sync"] = datetime.now() + timedelta(minutes=minutes)
        logger.info(f"Rescheduled sync job to run every {minutes} minutes.")
