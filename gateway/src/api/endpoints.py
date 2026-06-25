"""
Endpoints FastAPI pour SMS-NAT Gateway
"""
import logging
import secrets
import socket
from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Depends, Header, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from .models import *
from ..core.nat_engine import NATEngine
from ..core.security import JWTManager
from ..database.database import DatabaseManager, DeviceManager, SMSLogManager, UserManager
from ..database.models import User, ApiKey, UserRole
from ..utils.validators import ValidationError
from ..network.android_client import AndroidClient

logger = logging.getLogger(__name__)

# Sécurité HTTP Bearer
security = HTTPBearer(auto_error=False)

class GatewayAPI:
    """API principale de la SMS-NAT Gateway"""
    
    def __init__(self, nat_engine: NATEngine, db_manager: DatabaseManager, 
                 android_client: AndroidClient, public_msisdn: str,
                 jwt_secret: str = "sms-nat-fallback-secret"):
        self.nat_engine = nat_engine
        self.db_manager = db_manager
        self.device_manager = DeviceManager(db_manager)
        self.sms_log_manager = SMSLogManager(db_manager)
        self.user_manager = UserManager(db_manager)
        self.android_client = android_client
        self.public_msisdn = public_msisdn
        
        # Initialisation du manager JWT (Persistance des sessions)
        self.jwt_manager = JWTManager(secret_key=jwt_secret)
        
        # Création du compte admin par défaut si inexistant
        try:
            self.user_manager.create_user("admin", "admin", "admin")
            logger.info("Compte admin par défaut créé (admin/admin)")
        except ValueError:
            pass # Déjà existant
        
        # Files d'attente pour SMS entrants (DNAT)
        self.inbound_queues = {}
        
        # Router principal
        self.router = APIRouter()
        self._setup_routes()
        
        logger.info("API Gateway initialisée")
    
    def _setup_routes(self):
        """Configure tous les endpoints avec des wrappers pour éviter l'injection de 'self'"""
        
        def get_admin(current_user: User = Depends(self.get_current_user)) -> User:
            if current_user.role != "admin":
                raise HTTPException(status_code=403, detail="Privilèges administrateur requis")
            return current_user

        @self.router.get("/health")
        async def health_check():
            return await self.health_check()
            
        @self.router.get("/status")
        async def gateway_status(current_user: Optional[User] = Depends(self.get_optional_current_user)):
            return await self.gateway_status(current_user)
            
        @self.router.post("/devices/register")
        async def register_device(request: DeviceRegistrationRequest):
            return await self.register_device(request)
            
        @self.router.get("/devices")
        async def list_devices(device_id: str = Depends(lambda: None)):
            return await self.list_devices(device_id)
            
        @self.router.get("/devices/{device_id}/messages")
        async def get_device_messages(device_id: str, auth_device_id: str = Depends(self.verify_auth_token)):
            return await self.get_device_messages(device_id, auth_device_id)
            
        @self.router.post("/sms/outbound")
        async def sms_outbound(request: SMSOutboundRequest, 
                               credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
                               api_key_header: Optional[str] = Header(None, alias="X-API-Key")):
            # Résoudre l'utilisateur ou la clé API manuellement car on a besoin des deux objets
            user = None
            api_key = None
            
            if api_key_header:
                with self.db_manager.get_session() as session:
                    api_key = session.query(ApiKey).filter(ApiKey.key == api_key_header).first()
                    if api_key:
                        user = api_key.user
            
            if not user and credentials:
                payload = self.jwt_manager.verify_token(credentials.credentials)
                if payload and payload.get("type") == "user":
                    user_id = payload.get("sub")
                    with self.db_manager.get_session() as session:
                        user = session.query(User).get(user_id)
            
            if not user:
                raise HTTPException(status_code=401, detail="Authentification requise")
                
            return await self.sms_outbound_impl(request, user, api_key)
            
        @self.router.post("/sms/inbound")
        async def sms_inbound(request: SMSInboundRequest):
            return await self.sms_inbound(request)
            
        @self.router.get("/nat/stats")
        async def nat_stats(current_user: User = Depends(self.get_current_user)):
            return await self.nat_stats()
            
        @self.router.get("/nat/entries")
        async def nat_entries(limit: int = 100, current_user: User = Depends(self.get_current_user)):
            return await self.nat_entries(limit)
            
        @self.router.post("/nat/cleanup")
        async def nat_cleanup():
            return await self.nat_cleanup()
            
        @self.router.post("/android/status")
        async def android_status(request: AndroidStatusRequest):
            return await self.android_status(request)
            
        @self.router.post("/android/delivery-report")
        async def android_delivery_report(report: AndroidSMSDeliveryReport):
            return await self.android_delivery_report(report)

        @self.router.post("/android/heartbeat")
        async def android_heartbeat(request: AndroidHeartbeatRequest):
            return await self.android_heartbeat(request)
            
        @self.router.get("/logs/sms")
        async def sms_logs(limit: int = 100, device_id: Optional[str] = None, current_user: User = Depends(self.get_current_user)):
            return await self.sms_logs(limit, device_id)
            
        @self.router.put("/config")
        async def update_config(config: GatewayConfigUpdate, current_admin: User = Depends(get_admin)):
            return await self.update_config_impl(config)

        @self.router.get("/client", include_in_schema=False)
        async def read_client(token: Optional[str] = None):
            if not token or token not in self.user_sessions:
                return FileResponse(os.path.join(os.path.dirname(__file__), "../static/index.html"))
            client_path = os.path.join(os.path.dirname(__file__), "../static/client.html")
            if os.path.exists(client_path):
                return FileResponse(client_path)
            return {"message": "Client not found."}

        # === AUTH & ADMIN ENDPOINTS ===
        
        @self.router.post("/auth/login", response_model=TokenResponse)
        async def login(request: AuthRequest):
            return await self.login_user(request)

        @self.router.post("/auth/register", response_model=UserResponse)
        async def register(request: RegisterRequest, current_user: User = Depends(get_admin)):
            return await self.register_user(request)

        @self.router.post("/auth/keys", response_model=ApiKeyResponse)
        async def create_key(request: ApiKeyCreateRequest, current_user: User = Depends(self.get_current_user)):
            return await self.create_api_key_extended(request, current_user)

        @self.router.get("/auth/keys", response_model=List[ApiKeyResponse])
        async def list_keys(current_user: User = Depends(self.get_current_user)):
            return await self.list_api_keys(current_user)

        @self.router.delete("/auth/keys/{key_id}")
        async def revoke_key(key_id: int, current_user: User = Depends(self.get_current_user)):
            return await self.revoke_api_key(key_id, current_user)

        # --- GESTION UTILISATEURS (ADMIN) ---
        
        @self.router.get("/admin/users", response_model=List[UserResponse])
        async def list_users(current_admin: User = Depends(get_admin)):
            return self.user_manager.get_user_stats() # Utilise la méthode de stats qui retourne les infos User

        @self.router.put("/admin/users/{user_id}", response_model=UserResponse)
        async def update_user(user_id: int, request: UserUpdateRequest, current_admin: User = Depends(get_admin)):
            updated = self.user_manager.update_user(user_id, **request.dict(exclude_unset=True))
            if not updated:
                raise HTTPException(status_code=404, detail="Utilisateur introuvable")
            return updated

        @self.router.delete("/admin/users/{user_id}")
        async def delete_user(user_id: int, current_admin: User = Depends(get_admin)):
            if not self.user_manager.delete_user(user_id):
                raise HTTPException(status_code=404, detail="Utilisateur introuvable")
            return {"success": True}

        # --- PROFIL & STATS ---

        @self.router.post("/auth/change-password")
        async def change_password(request: ChangePasswordRequest, current_user: User = Depends(self.get_current_user)):
            if not self.user_manager.change_password(current_user.id, request.old_password, request.new_password):
                raise HTTPException(status_code=400, detail="Ancien mot de passe incorrect")
            return {"success": True, "message": "Mot de passe modifié"}

        @self.router.get("/auth/me", response_model=UserResponse)
        async def get_me(current_user: User = Depends(self.get_current_user)):
            return current_user
    
    def verify_auth_token(self, credentials: HTTPAuthorizationCredentials = Depends(security)) -> str:
        """Vérifie le token d'authentification pour les DEVICES (Legacy flow)"""
        token = credentials.credentials
        
        if token in self.auth_tokens:
            device_id = self.auth_tokens[token]
            self.device_manager.update_device_last_seen(device_id)
            return device_id
            
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token d'appareil invalide"
        )
    
    def get_current_user(self, 
                        credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
                        api_key_header: Optional[str] = Header(None, alias="X-API-Key")) -> User:
        """Dépendance pour récupérer l'utilisateur courant (via JWT ou Clé API)"""
        
        # 1. Vérifier API Key
        if api_key_header:
            user = self.user_manager.verify_api_key(api_key_header)
            if user:
                return user
        
        # 2. Vérifier JWT (Session Web/Dashboard)
        if credentials:
            payload = self.jwt_manager.verify_token(credentials.credentials)
            if payload and payload.get("type") == "user":
                user_id = payload.get("sub")
                with self.db_manager.get_session() as session:
                    user = session.query(User).get(user_id)
                    if user and user.is_active:
                        return user
        
        # 3. Echec
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentification requise (JWT ou X-API-Key)"
        )

    def get_optional_current_user(self, 
                        credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
                        api_key_header: Optional[str] = Header(None, alias="X-API-Key")) -> Optional[User]:
        """Dépendance pour récupérer conditionnellement l'utilisateur"""
        # 1. Vérifier API Key
        if api_key_header:
            user = self.user_manager.verify_api_key(api_key_header)
            if user: return user
            
        # 2. Vérifier JWT
        if credentials:
            payload = self.jwt_manager.verify_token(credentials.credentials)
            if payload and payload.get("type") == "user":
                user_id = payload.get("sub")
                with self.db_manager.get_session() as session:
                    user = session.query(User).get(user_id)
                    if user and user.is_active:
                        return user
                
        return None

    def generate_auth_token(self, device_id: str) -> str:
        """Génère un JWT pour un appareil (Legacy device flow)"""
        return self.jwt_manager.create_access_token(
            data={"sub": device_id, "type": "device"},
            expires_in=86400 * 365 # Tokens appareils longue durée (1 an)
        )
    
    # === ENDPOINTS ===
    
    async def health_check(self):
        """Vérification de santé de la Gateway"""
        return {"status": "healthy", "timestamp": datetime.now()}
    
    async def gateway_status(self, current_user: Optional[User] = None):
        """Statut détaillé de la Gateway (statistiques omettes si non-authentifié)"""
        try:
            # Récupérer l'IP locale
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect(('8.8.8.8', 80))
                local_ip = s.getsockname()[0]
                s.close()
            except Exception:
                local_ip = "127.0.0.1"

            # Infos de base publiques (ex: ping Android)
            uptime = int((datetime.now() - datetime.now().replace(hour=0, minute=0, second=0)).total_seconds())
            response_args = {
                "gateway_id": "sms-nat-gateway-001",
                "version": "1.0.0",
                "uptime_seconds": uptime
            }
            
            # Si authentifié, ajouter les informations sensibles
            if current_user:
                nat_stats = self.nat_engine.get_nat_stats()
                active_devices = self.device_manager.get_active_devices()
                recent_logs = []  # Simplifié pour le PoC
                
                response_args.update({
                    "gateway_ip": local_ip,
                    "nat_stats": NATStatsResponse(timestamp=datetime.now(), **nat_stats),
                    "active_devices": [
                        DeviceInfo(
                            device_id=d.device_id,
                            device_name=d.device_name,
                            access_type=d.access_type,
                            is_active=d.is_active,
                            priority=d.priority,
                            battery_level=d.battery_level,
                            last_seen=d.last_seen,
                            created_at=d.created_at
                        ) for d in active_devices
                    ],
                    "recent_sms_logs": recent_logs
                })

            return GatewayStatusResponse(**response_args)
            
        except Exception as e:
            logger.error(f"Erreur lors de la récupération du statut: {e}")
            raise HTTPException(status_code=500, detail="Erreur interne du serveur")
    
    async def register_device(self, request: DeviceRegistrationRequest):
        """Enregistrement d'un nouvel appareil"""
        try:
            # Vérifier si l'appareil existe déjà
            device = self.device_manager.register_device(
                device_id=request.device_id,
                device_name=request.device_name or request.device_id,
                access_type=request.access_type.value
            )
            
            # Générer un token d'authentification
            auth_token = self.generate_auth_token(request.device_id)
            
            # Initialiser la file d'attente
            if request.device_id not in self.inbound_queues:
                self.inbound_queues[request.device_id] = []
            
            logger.info(f"Appareil enregistré: {request.device_id}")
            
            return DeviceRegistrationResponse(
                success=True,
                device_id=request.device_id,
                auth_token=auth_token,
                message="Appareil enregistré avec succès"
            )
            
        except ValidationError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            logger.error(f"Erreur lors de l'enregistrement: {e}")
            raise HTTPException(status_code=500, detail="Erreur lors de l'enregistrement")
    
    async def list_devices(self, device_id: str = Depends(lambda: None)):  # Auth optionnelle pour admin
        """Liste des appareils actifs"""
        try:
            devices = self.device_manager.get_active_devices()
            return [DeviceInfo(
                device_id=d.device_id,
                device_name=d.device_name,
                access_type=d.access_type,
                is_active=d.is_active,
                last_seen=d.last_seen,
                created_at=d.created_at
            ) for d in devices]
            
        except Exception as e:
            logger.error(f"Erreur lors de la récupération des appareils: {e}")
            raise HTTPException(status_code=500, detail="Erreur interne du serveur")
    
    async def sms_outbound_impl(self, request: SMSOutboundRequest, 
                               user: User, api_key: Optional[ApiKey] = None):
        """Traitement SMS sortant (SNAT) avec vérification de limites"""
        try:
            # Exécuter la translation SNAT
            nat_id, tagged_message, public_msisdn = self.nat_engine.snat_outbound(
                device_id=request.device_id,
                dest_msisdn=request.dest_msisdn,
                public_msisdn=self.public_msisdn,
                message=request.message,
                access_type=request.access_type.value,
                ttl_seconds=request.ttl_seconds,
                user=user,
                api_key=api_key
            )
            
            # Sélectionner le meilleur gateway disponible
            best_gateway = self.device_manager.get_best_available_device()
            if not best_gateway:
                logger.error("Aucun gateway Android disponible")
                raise HTTPException(status_code=503, detail="Aucun gateway Android disponible pour l'envoi")
            
            target_url = f"http://{best_gateway.ip_address}:{best_gateway.port}"
            
            # Envoyer le SMS via le meilleur gateway
            android_request = AndroidSMSForwardRequest(
                dest_msisdn=request.dest_msisdn,
                message=tagged_message,
                nat_id=nat_id
            )
            
            android_success = await self.android_client.send_sms(
                android_request, 
                target_url=target_url
            )
            
            if not android_success:
                logger.warning(f"Échec envoi Android pour NAT {nat_id}")
            
            return SMSOutboundResponse(
                success=True,
                nat_id=nat_id,
                tagged_message=tagged_message,
                public_msisdn=public_msisdn,
                message="SMS traité et envoyé avec succès"
            )
            
        except ValidationError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            logger.error(f"Erreur lors du traitement SNAT: {e}")
            raise HTTPException(status_code=500, detail="Erreur lors du traitement SMS")
    
    async def sms_inbound(self, request: SMSInboundRequest):
        """Traitement SMS entrant (DNAT)"""
        try:
            # Exécuter la translation DNAT
            device_id, clean_message, nat_id = self.nat_engine.dnat_inbound(
                from_msisdn=request.from_msisdn,
                to_msisdn=request.to_msisdn,
                message=request.message
            )
            
            should_forward = device_id is not None
            
            if should_forward:
                # Ajouter à la file d'attente de l'appareil
                if device_id not in self.inbound_queues:
                    self.inbound_queues[device_id] = []
                
                inbound_resp = SMSInboundResponse(
                    success=True,
                    device_id=device_id,
                    clean_message=clean_message,
                    nat_id=nat_id,
                    should_forward=True,
                    message="SMS entrant prêt pour récupération"
                )
                self.inbound_queues[device_id].append(inbound_resp)
                logger.info(f"SMS ajouté à la queue pour {device_id}")
            
            return SMSInboundResponse(
                success=True,
                device_id=device_id,
                clean_message=clean_message,
                nat_id=nat_id,
                should_forward=should_forward,
                message="SMS entrant traité avec succès"
            )
            
        except ValidationError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            logger.error(f"Erreur lors du traitement DNAT: {e}")
            raise HTTPException(status_code=500, detail="Erreur lors du traitement SMS")
    
    async def nat_stats(self):
        """Statistiques NAT"""
        try:
            stats = self.nat_engine.get_nat_stats()
            return NATStatsResponse(
                timestamp=datetime.now(),
                **stats
            )
        except Exception as e:
            logger.error(f"Erreur lors de la récupération des stats: {e}")
            raise HTTPException(status_code=500, detail="Erreur interne du serveur")
    
    async def nat_entries(self, limit: int = 100):
        """Liste des entrées NAT actives"""
        try:
            entries = self.nat_engine.nat_manager.get_active_entries()
            
            result = [NATEntryInfo(
                nat_id=entry.nat_id,
                device_id=entry.device_id,
                access_type=entry.access_type,
                dest_msisdn=entry.dest_msisdn,
                public_msisdn=entry.public_msisdn,
                state=entry.state,
                created_at=entry.created_at,
                expires_at=entry.expires_at
            ) for entry in entries[:limit]]
            
            return result
            
        except Exception as e:
            logger.error(f"Erreur lors de la récupération des entrées NAT: {e}")
            raise HTTPException(status_code=500, detail="Erreur interne du serveur")
    
    async def nat_cleanup(self):
        """Nettoyage manuel des entrées NAT expirées"""
        try:
            cleaned_count = self.nat_engine.cleanup_expired()
            return {
                "success": True,
                "cleaned_entries": cleaned_count,
                "message": f"{cleaned_count} entrées NAT nettoyées"
            }
        except Exception as e:
            logger.error(f"Erreur lors du nettoyage NAT: {e}")
            raise HTTPException(status_code=500, detail="Erreur lors du nettoyage")
    
    async def android_status(self, request: AndroidStatusRequest):
        """Endpoint pour le statut Android"""
        try:
            # Récupérer les SMS en attente d'envoi depuis le client
            pending_sms = [s["request"] for s in self.android_client.pending_sms]
            
            return AndroidStatusResponse(
                success=True,
                gateway_id="sms-nat-gateway-001",
                pending_outbound=pending_sms,
                message="Statut récupéré avec succès"
            )
            
        except Exception as e:
            logger.error(f"Erreur lors du traitement du statut Android: {e}")
            raise HTTPException(status_code=500, detail="Erreur interne du serveur")
    
    async def android_delivery_report(self, report: AndroidSMSDeliveryReport):
        """Rapport de livraison SMS Android"""
        try:
            # Mettre à jour le statut dans les logs
            updated = self.sms_log_manager.update_log_status(
                nat_id=report.nat_id,
                status=report.status.value
            )
            
            if updated:
                logger.info(f"Rapport de livraison enregistré: {report.nat_id} - {report.status}")
                return {"success": True, "message": "Rapport de livraison enregistré"}
            else:
                logger.warning(f"Log introuvable pour delivery report: {report.nat_id}")
                return {"success": False, "message": "Log introuvable"}
            
        except Exception as e:
            logger.error(f"Erreur lors du traitement du rapport: {e}")
            raise HTTPException(status_code=500, detail="Erreur interne du serveur")

    async def android_heartbeat(self, request: AndroidHeartbeatRequest):
        """Traitement du heartbeat Android - Enregistre et met à jour les gateways"""
        try:
            # Enregistrer ou mettre à jour les infos du device dynamiquement
            self.device_manager.register_device(
                device_id=request.android_id,
                device_name=f"Android Gateway ({request.android_id[:4]})",
                access_type="wifi",
                ip_address=request.host_ip,
                port=request.port,
                battery_level=request.battery_level
            )
            
            # Note: on garde une compatibilité avec android_client pour le PoC mono-device
            # mais snat_outbound_impl utilise désormais get_best_available_device
            self.android_client.update_host(request.host_ip, request.port)
            
            return {
                "success": True, 
                "message": "Heartbeat reçu, gateway enregistrée",
                "gateway_ip": request.host_ip
            }
        except Exception as e:
            logger.error(f"Erreur heartbeat: {e}")
            raise HTTPException(status_code=500, detail="Erreur serveur")
    
    async def sms_logs(self, limit: int = 100, device_id: Optional[str] = None):
        """Logs SMS récents"""
        try:
            logs = self.sms_log_manager.get_logs(limit=limit, device_id=device_id)
            return [SMSLogInfo(
                log_id=l.log_id,
                nat_id=l.nat_id,
                device_id=l.device_id,
                direction=l.direction,
                from_msisdn=l.from_msisdn,
                to_msisdn=l.to_msisdn,
                status=l.status,
                timestamp=l.timestamp
            ) for l in logs]
            
        except Exception as e:
            logger.error(f"Erreur lors de la récupération des logs: {e}")
            raise HTTPException(status_code=500, detail="Erreur interne du serveur")
    
    async def update_config_impl(self, config: GatewayConfigUpdate):
        """Mise à jour de la configuration (Impl)"""
        try:
            if config.nat_default_ttl:
                self.nat_engine.default_ttl = config.nat_default_ttl
            if config.android_timeout:
                self.android_client.timeout = config.android_timeout
            
            return {"success": True, "message": "Configuration mise à jour"}
            
        except Exception as e:
            logger.error(f"Erreur lors de la mise à jour de la config: {e}")
            raise HTTPException(status_code=500, detail="Erreur interne du serveur")

    async def get_device_messages(self, device_id: str, auth_device_id: str):
        """Récupère les messages en attente pour un appareil"""
        if device_id != auth_device_id:
            raise HTTPException(status_code=403, detail="Accès refusé")
        messages = self.inbound_queues.get(device_id, [])
        self.inbound_queues[device_id] = []  # Vider la queue après récupération
        return messages

    # === IMPLÉMENTATION AUTH ===

    async def login_user(self, request: AuthRequest):
        """Authentifie un utilisateur et retourne un token JWT"""
        user = self.user_manager.authenticate_user(request.username, request.password)
        if not user:
            raise HTTPException(status_code=401, detail="Identifiants invalides")
        
        # Générer un token JWT persistant
        token = self.jwt_manager.create_access_token(
            data={"sub": str(user.id), "type": "user", "role": user.role}
        )
        
        return TokenResponse(
            access_token=token,
            token_type="bearer",
            username=user.username,
            role=user.role
        )

    async def register_user(self, request: RegisterRequest):
        """Enregistre un nouvel utilisateur"""
        try:
            return self.user_manager.create_user(
                request.username, request.password,
                request.role, request.sms_limit,
                getattr(request, 'message_format', None)
            )
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    async def create_api_key_extended(self, request: ApiKeyCreateRequest, user: User):
        """Génère une clé API avec des paramètres étendus"""
        with self.db_manager.get_session() as session:
            key_string = f"nat_{secrets.token_urlsafe(24)}"
            api_key = ApiKey(
                key=key_string,
                name=request.name,
                user_id=user.id,
                sms_limit=request.sms_limit or -1,
                message_format=request.message_format
            )
            session.add(api_key)
            session.commit()
            session.refresh(api_key)
            return api_key

    async def list_api_keys(self, user: User):
        """Liste les clés API de l'utilisateur"""
        return self.user_manager.get_user_keys(user.id)

    async def revoke_api_key(self, key_id: int, user: User):
        """Révoque une clé API"""
        success = self.user_manager.revoke_api_key(key_id, user.id)
        if not success:
            raise HTTPException(status_code=404, detail="Clé introuvable")
        return {"success": True, "message": "Clé révoquée"}
