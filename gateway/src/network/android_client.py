"""
Client HTTP pour communication avec l'application Android
"""
import asyncio
import aiohttp
import logging
from typing import Optional, Dict, Any
from datetime import datetime, timedelta

from ..api.models import AndroidSMSForwardRequest, AndroidStatusRequest, AndroidStatusResponse

logger = logging.getLogger(__name__)

class AndroidClient:
    """
    Client HTTP pour communication avec l'application Android SMS
    """
    
    def __init__(self, android_host: str = "192.168.1.100", 
                 android_port: int = 8081, timeout: int = 30,
                 retry_count: int = 3):
        self.android_host = android_host
        self.android_port = android_port
        self.timeout = timeout
        self.retry_count = retry_count
        self.base_url = f"http://{android_host}:{android_port}"
        
        self.pending_sms = []
        self.session = None
        self.is_connected = False
        self.last_ping = None
        
        logger.info(f"Client Android initialisé: {self.base_url}")

    def update_host(self, host: str, port: int = None):
        """Met à jour l'adresse de l'hôte Android dynamiquement"""
        if host != self.android_host or (port and port != self.android_port):
            self.android_host = host
            if port:
                self.android_port = port
            self.base_url = f"http://{self.android_host}:{self.android_port}"
            logger.info(f"Adresse Android mise à jour: {self.base_url}")
    
    async def _get_session(self) -> aiohttp.ClientSession:
        if self.session is None or self.session.closed:
            timeout = aiohttp.ClientTimeout(total=self.timeout)
            self.session = aiohttp.ClientSession(timeout=timeout)
        return self.session
    
    async def close(self):
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    async def _make_request(self, method: str, endpoint: str, 
                           data: Dict[str, Any] = None, 
                           target_url: str = None) -> Optional[Dict[str, Any]]:
        session = await self._get_session()
        url = f"{target_url or self.base_url}{endpoint}"
        
        for attempt in range(self.retry_count + 1):
            try:
                if method.upper() == "GET":
                    async with session.get(url) as response:
                        if response.status == 200:
                            result = await response.json()
                            self.is_connected = True
                            return result
                        else:
                            logger.warning(f"Erreur HTTP {response.status} de Android: {endpoint}")
                            
                elif method.upper() == "POST":
                    async with session.post(url, json=data) as response:
                        if response.status == 200:
                            result = await response.json()
                            self.is_connected = True
                            return result
                        else:
                            logger.warning(f"Erreur HTTP {response.status} de Android: {endpoint}")
                            
            except asyncio.TimeoutError:
                logger.warning(f"Timeout lors de la requête Android (tentative {attempt + 1}) vers {url}")
            except aiohttp.ClientError as e:
                logger.warning(f"Erreur client lors de la requête Android: {e}")
            except Exception as e:
                logger.error(f"Erreur inattendue lors de la requête Android: {e}")
            
            if attempt < self.retry_count:
                await asyncio.sleep(2 ** attempt)
        
        self.is_connected = False
        logger.error(f"Échec de toutes les tentatives de requête Android: {endpoint}")
        return None
    
    async def ping(self) -> bool:
        try:
            result = await self._make_request("GET", "/health")
            if result:
                self.last_ping = datetime.now()
                return True
        except Exception as e:
            logger.debug(f"Ping Android échoué: {e}")
        return False
    
    async def send_sms(self, sms_request: AndroidSMSForwardRequest, target_url: str = None) -> bool:
        try:
            request_data = {
                "dest_msisdn": sms_request.dest_msisdn,
                "message": sms_request.message,
                "nat_id": sms_request.nat_id
            }
            
            result = await self._make_request("POST", "/sms/send", request_data, target_url=target_url)
            
            if result and result.get("success"):
                logger.info(f"SMS envoyé avec succès via Android: {sms_request.nat_id}")
                return True
            else:
                self.pending_sms.append({
                    "request": sms_request,
                    "timestamp": datetime.now(),
                    "attempts": 1
                })
                logger.warning(f"Échec envoi SMS, ajouté à la queue: {sms_request.nat_id}")
                return False
        except Exception as e:
            logger.error(f"Erreur lors de l'envoi SMS: {e}")
            self.pending_sms.append({
                "request": sms_request,
                "timestamp": datetime.now(),
                "attempts": 1
            })
            return False
    
    async def get_android_status(self, status_request: AndroidStatusRequest) -> Optional[AndroidStatusResponse]:
        try:
            request_data = {
                "android_id": status_request.android_id,
                "public_msisdn": status_request.public_msisdn,
                "sms_capability": status_request.sms_capability,
                "battery_level": status_request.battery_level
            }
            
            result = await self._make_request("POST", "/status", request_data)
            
            if result:
                return AndroidStatusResponse(
                    success=result.get("success", False),
                    gateway_id=result.get("gateway_id", ""),
                    pending_outbound=result.get("pending_outbound", []),
                    message=result.get("message", "")
                )
        except Exception as e:
            logger.error(f"Erreur lors de la récupération du statut Android: {e}")
        return None
    
    async def process_pending_sms(self) -> int:
        processed = 0
        failed_sms = []
        
        for sms_data in self.pending_sms:
            sms_request = sms_data["request"]
            attempts = sms_data["attempts"]
            timestamp = sms_data["timestamp"]
            
            if datetime.now() - timestamp > timedelta(hours=1):
                logger.warning(f"SMS expiré retiré de la queue: {sms_request.nat_id}")
                continue
            
            if attempts >= 5:
                logger.error(f"SMS abandonné après {attempts} tentatives: {sms_request.nat_id}")
                continue
            
            success = await self.send_sms(sms_request)
            
            if success:
                processed += 1
            else:
                sms_data["attempts"] = attempts + 1
                failed_sms.append(sms_data)
        
        self.pending_sms = failed_sms
        return processed

    async def notify_inbound_sms(self, from_msisdn: str, to_msisdn: str, message: str) -> bool:
        try:
            request_data = {
                "from_msisdn": from_msisdn,
                "to_msisdn": to_msisdn,
                "message": message,
                "timestamp": datetime.now().isoformat()
            }
            result = await self._make_request("POST", "/sms/inbound", request_data)
            return result and result.get("success", False)
        except Exception as e:
            logger.error(f"Erreur lors de la notification SMS entrant: {e}")
            return False