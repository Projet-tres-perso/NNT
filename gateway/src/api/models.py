"""
Modèles Pydantic pour les API REST SMS-NAT Gateway
"""
from pydantic import BaseModel, Field, validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum

# Énumérations
class AccessType(str, Enum):
    WIFI = "wifi"
    BLE = "ble"

class MessageDirection(str, Enum):
    OUTBOUND = "outbound"
    INBOUND = "inbound"

class SMSStatus(str, Enum):
    PENDING = "pending"
    SENT = "sent"
    DELIVERED = "delivered"
    FAILED = "failed"
    SNAT_PROCESSED = "snat_processed"
    DNAT_PROCESSED = "dnat_processed"

# Modèles de requête
class DeviceRegistrationRequest(BaseModel):
    """Requête d'enregistrement d'appareil"""
    device_id: str = Field(..., min_length=3, max_length=64, 
                          description="Identifiant unique de l'appareil")
    device_name: Optional[str] = Field(None, max_length=128,
                                     description="Nom convivial de l'appareil")
    access_type: AccessType = Field(..., description="Type d'accès de l'appareil")
    
    @validator('device_id')
    def validate_device_id(cls, v):
        import re
        if not re.match(r'^[a-zA-Z0-9_-]+$', v):
            raise ValueError('Device ID ne peut contenir que lettres, chiffres, _ et -')
        return v

class SMSOutboundRequest(BaseModel):
    """Requête d'envoi SMS sortant (SNAT)"""
    device_id: str = Field(..., description="Identifiant de l'appareil émetteur")
    dest_msisdn: str = Field(..., description="Numéro de destination")
    message: str = Field(..., max_length=160, description="Contenu du SMS")
    access_type: AccessType = Field(AccessType.WIFI, description="Type d'accès")
    ttl_seconds: Optional[int] = Field(300, ge=60, le=3600,
                                      description="Durée de vie de l'entrée NAT")
    
    @validator('dest_msisdn')
    def validate_msisdn(cls, v):
        import re
        if not re.match(r'^\+?[1-9]\d{6,14}$', v):
            raise ValueError('Format MSISDN invalide')
        return v

class SMSInboundRequest(BaseModel):
    """Requête de réception SMS entrant (DNAT)"""
    from_msisdn: str = Field(..., description="Numéro source")
    to_msisdn: str = Field(..., description="Numéro public de destination")
    message: str = Field(..., max_length=160, description="Contenu du SMS avec tag")
    timestamp: Optional[datetime] = Field(None, description="Timestamp de réception")
    
    @validator('from_msisdn', 'to_msisdn')
    def validate_msisdns(cls, v):
        import re
        if not re.match(r'^\+?[1-9]\d{6,14}$', v):
            raise ValueError('Format MSISDN invalide')
        return v

class AndroidSMSForwardRequest(BaseModel):
    """Requête d'envoi SMS via Android"""
    dest_msisdn: str = Field(..., description="Destinataire")
    message: str = Field(..., max_length=160, description="Message tagué")
    nat_id: str = Field(..., min_length=8, max_length=8, description="Identifiant NAT")

# Modèles de réponse
class DeviceRegistrationResponse(BaseModel):
    """Réponse d'enregistrement d'appareil"""
    success: bool
    device_id: str
    auth_token: Optional[str] = None
    message: str

class SMSOutboundResponse(BaseModel):
    """Réponse d'envoi SMS sortant"""
    success: bool
    nat_id: str
    tagged_message: str
    public_msisdn: str
    message: str

class SMSInboundResponse(BaseModel):
    """Réponse de réception SMS entrant"""
    success: bool
    device_id: Optional[str] = None
    clean_message: str
    nat_id: Optional[str] = None
    should_forward: bool = False
    message: str

class NATStatsResponse(BaseModel):
    """Réponse de statistiques NAT"""
    active_entries: int
    total_devices: int
    wifi_connections: int
    ble_connections: int
    avg_ttl_remaining: float
    timestamp: datetime

class DeviceInfo(BaseModel):
    """Information sur un appareil"""
    device_id: str
    device_name: Optional[str]
    access_type: str
    is_active: bool
    priority: int
    battery_level: Optional[int]
    last_seen: datetime
    created_at: datetime

class NATEntryInfo(BaseModel):
    """Information sur une entrée NAT"""
    nat_id: str
    device_id: str
    access_type: str
    dest_msisdn: str
    public_msisdn: str
    state: str
    created_at: datetime
    expires_at: datetime

class SMSLogInfo(BaseModel):
    """Information sur un log SMS"""
    log_id: int
    nat_id: Optional[str]
    device_id: Optional[str]
    direction: str
    from_msisdn: str
    to_msisdn: str
    status: str
    timestamp: datetime

# Modèles de réponse complexes
class GatewayStatusResponse(BaseModel):
    """Statut général de la Gateway"""
    gateway_id: str
    gateway_ip: Optional[str] = None
    version: str
    uptime_seconds: int
    nat_stats: Optional[NATStatsResponse] = None
    active_devices: Optional[List[DeviceInfo]] = None
    recent_sms_logs: Optional[List[SMSLogInfo]] = None

class ErrorResponse(BaseModel):
    """Réponse d'erreur standardisée"""
    error: bool = True
    error_code: str
    error_message: str
    details: Optional[Dict[str, Any]] = None

# Modèles pour Android
class AndroidStatusRequest(BaseModel):
    """Requête de statut Android"""
    android_id: str
    public_msisdn: str
    sms_capability: bool = True
    battery_level: Optional[int] = None

class AndroidStatusResponse(BaseModel):
    """Réponse de statut Android"""
    success: bool
    gateway_id: str
    pending_outbound: List[AndroidSMSForwardRequest]
    message: str

class AndroidSMSDeliveryReport(BaseModel):
    """Rapport de livraison SMS Android"""
    nat_id: str
    status: SMSStatus
    delivered_at: Optional[datetime] = None
    error_message: Optional[str] = None

class AndroidHeartbeatRequest(BaseModel):
    """Requête de battement de coeur Android"""
    android_id: str
    host_ip: str
    port: int = 8081
    battery_level: Optional[int] = None

# Modèles de configuration
class GatewayConfigUpdate(BaseModel):
    """Mise à jour de configuration Gateway"""
    nat_default_ttl: Optional[int] = Field(None, ge=60, le=3600)
    cleanup_interval: Optional[int] = Field(None, ge=30, le=600)
    max_nat_entries: Optional[int] = Field(None, ge=100, le=10000)
    android_timeout: Optional[int] = Field(None, ge=5, le=120)

# Modèles d'authentification
class AuthRequest(BaseModel):
    """Requête de login"""
    username: str
    password: str

class RegisterRequest(BaseModel):
    """Requête d'inscription (Admin seulement)"""
    username: str = Field(..., min_length=3, max_length=20)
    password: str = Field(..., min_length=6)
    role: str = "user"
    sms_limit: int = -1

class ChangePasswordRequest(BaseModel):
    """Requête de changement de mot de passe"""
    old_password: str
    new_password: str

class UserUpdateRequest(BaseModel):
    """Requête de mise à jour d'utilisateur"""
    username: Optional[str] = None
    password: Optional[str] = None
    role: Optional[str] = None
    sms_limit: Optional[int] = None
    is_active: Optional[bool] = None

class TokenResponse(BaseModel):
    """Réponse de login (JWT access token)"""
    access_token: str
    token_type: str
    username: str
    role: str

class UserResponse(BaseModel):
    """Réponse d'info utilisateur"""
    id: int
    username: str
    role: str
    is_active: bool
    created_at: datetime
    sms_limit: int
    sms_sent_count: int
    
    class Config:
        from_attributes = True

class ApiKeyCreateRequest(BaseModel):
    """Requête de création de clé API"""
    name: str
    sms_limit: Optional[int] = -1
    message_format: Optional[str] = None

class ApiKeyResponse(BaseModel):
    """Réponse de clé API"""
    id: int
    key: str
    name: Optional[str]
    created_at: datetime
    last_used: Optional[datetime]
    sms_limit: int
    sms_sent_count: int
    message_format: Optional[str]

# Modèles pour WebSocket (optionnel)
class WebSocketMessage(BaseModel):
    """Message WebSocket générique"""
    type: str
    payload: Dict[str, Any]
    timestamp: datetime = Field(default_factory=datetime.now)

class SMSNotification(BaseModel):
    """Notification SMS en temps réel"""
    nat_id: str
    device_id: str
    direction: MessageDirection
    status: SMSStatus
    timestamp: datetime