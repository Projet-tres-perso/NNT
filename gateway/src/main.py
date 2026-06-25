"""
Point d'entrée principal pour SMS-NAT Gateway
"""
import os
import logging
import configparser
from fastapi import FastAPI
import uvicorn

import asyncio
from contextlib import asynccontextmanager
from .database.database import DatabaseManager
from .core.nat_engine import NATEngine
from .network.android_client import AndroidClient
from .api.endpoints import GatewayAPI


async def cleanup_task(nat_engine: NATEngine, interval: int = 60):
    """Tâche de fond pour nettoyer les entrées NAT expirées"""
    logger = logging.getLogger(__name__)
    logger.info(f"Cleanup task started (interval={interval}s)")
    while True:
        try:
            cleaned_count = nat_engine.cleanup_expired()
            if cleaned_count > 0:
                logger.info(f"Cleaned {cleaned_count} expired NAT entries")
        except Exception as e:
            logger.error(f"Error in cleanup task: {e}")
        await asyncio.sleep(interval)

def create_app(config_path="config/gateway_config.ini"):
    """Factory pour créer l'application FastAPI"""
    
    # Charger la configuration
    config = configparser.ConfigParser()
    if not os.path.exists(config_path):
        # Chercher dans un répertoire relatif si besoin
        base_dir = os.path.dirname(os.path.dirname(__file__))
        config_path = os.path.join(base_dir, config_path)
    
    config.read(config_path)
    
    # Configuration du logging
    log_level = config.get("GATEWAY", "log_level", fallback="INFO")
    logging.basicConfig(level=getattr(logging, log_level))
    logger = logging.getLogger(__name__)
    
    # Initialiser les composants
    db_path = config.get("DATABASE", "db_path", fallback="data/sms_nat.db")
    db_manager = DatabaseManager(db_path=db_path)
    
    nat_id_length = config.getint("NAT", "nat_id_length", fallback=8)
    default_ttl = config.getint("NAT", "default_ttl", fallback=300)
    nat_engine = NATEngine(db_manager=db_manager, nat_id_length=nat_id_length, default_ttl=default_ttl)
    
    android_host = config.get("ANDROID", "android_host", fallback="192.168.1.100")
    android_port = config.getint("ANDROID", "android_port", fallback=8081)
    timeout = config.getint("ANDROID", "timeout", fallback=30)
    android_client = AndroidClient(android_host=android_host, android_port=android_port, timeout=timeout)
    
    # Numéro public (à lire depuis la config ou injecter)
    public_msisdn = config.get("GATEWAY", "public_msisdn", fallback="+33100000000")
    
    # Secret pour JWT
    jwt_secret = config.get("GATEWAY", "jwt_secret", fallback="sms-nat-fallback-secret-12345")
    
    # Créer l'API Gateway
    gateway_api = GatewayAPI(
        nat_engine=nat_engine,
        db_manager=db_manager,
        android_client=android_client,
        public_msisdn=public_msisdn,
        jwt_secret=jwt_secret
    )
    
    # Configurer le cycle de vie (lifespan)
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Startup: Lancer la tâche de nettoyage
        cleanup_interval = config.getint("NAT", "cleanup_interval", fallback=60)
        task = asyncio.create_task(cleanup_task(nat_engine, cleanup_interval))
        logger.info(f"Background tasks initialized")
        yield
        # Shutdown: Arrêter la tâche
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    # Créer l'application FastAPI
    app = FastAPI(
        title="SMS-NAT Gateway API", 
        version="1.0.0",
        lifespan=lifespan
    )
    app.include_router(gateway_api.router)
    
    # Servir les fichiers statiques pour le dashboard
    from fastapi.staticfiles import StaticFiles
    from fastapi.responses import FileResponse
    
    static_dir = os.path.join(os.path.dirname(__file__), "static")
    os.makedirs(static_dir, exist_ok=True)
    
    app.mount("/static", StaticFiles(directory=static_dir), name="static")
    
    @app.get("/", include_in_schema=False)
    async def read_index():
        index_path = os.path.join(static_dir, "index.html")
        if os.path.exists(index_path):
            return FileResponse(index_path)
        return {"message": "Dashboard not found. Please create static/index.html"}

    from fastapi.responses import RedirectResponse
    @app.get("/client", include_in_schema=False)
    async def read_client():
        return RedirectResponse(url="/")
    
    return app

if __name__ == "__main__":
    app = create_app()
    uvicorn.run(app, host="0.0.0.0", port=8080)
