"""
Modèles de données pour la base SMS-NAT
"""
from sqlalchemy import Column, String, Integer, DateTime, Text, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func
from datetime import datetime, timedelta
from enum import Enum

Base = declarative_base()

class AccessType(Enum):
    """Types d'accès des appareils"""
    WIFI = "wifi"
    BLE = "ble"

class NATState(Enum):
    """États d'une entrée NAT"""
    ACTIVE = "active"
    EXPIRED = "expired"
    PENDING = "pending"

class NATEntry(Base):
    """
    Table NAT principale pour la translation des SMS
    
    Champs:
    - nat_id: Identifiant unique de la session NAT
    - device_id: Identifiant de l'appareil interne
    - access_type: Type d'accès (wifi/ble)
    - dest_msisdn: Numéro de destination externe
    - public_msisdn: Numéro public utilisé
    - state: État de l'entrée
    - expires_at: Timestamp d'expiration
    - tag: Tag injecté dans le SMS
    - created_at: Timestamp de création
    - updated_at: Timestamp de dernière mise à jour
    """
    __tablename__ = 'nat_entries'
    
    # Identifiants
    nat_id = Column(String(16), primary_key=True, nullable=False)
    device_id = Column(String(64), nullable=False)
    access_type = Column(String(10), nullable=False)
    
    # Numéros de téléphone
    dest_msisdn = Column(String(20), nullable=False)
    public_msisdn = Column(String(20), nullable=False)
    
    # État et métadonnées
    state = Column(String(20), nullable=False, default=NATState.ACTIVE.value)
    tag = Column(String(32), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, nullable=False, default=func.now())
    updated_at = Column(DateTime, nullable=False, default=func.now(), onupdate=func.now())
    expires_at = Column(DateTime, nullable=False)
    
    def __repr__(self):
        return f"<NATEntry(nat_id='{self.nat_id}', device='{self.device_id}', dest='{self.dest_msisdn}')>"
    
    def is_expired(self):
        """Vérifie si l'entrée NAT a expiré"""
        return datetime.now() > self.expires_at
    
    def extend_ttl(self, ttl_seconds: int = 300):
        """Prolonge la durée de vie de l'entrée NAT"""
        self.expires_at = datetime.now() + timedelta(seconds=ttl_seconds)
        self.updated_at = datetime.now()

class Device(Base):
    """
    Table des appareils connectés à la Gateway
    """
    __tablename__ = 'devices'
    
    device_id = Column(String(64), primary_key=True, nullable=False)
    device_name = Column(String(128), nullable=True)
    access_type = Column(String(10), nullable=False)
    auth_token = Column(String(64), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    
    # Nouvelles colonnes pour le multi-gateway
    ip_address = Column(String(45), nullable=True) # Support IPv6
    port = Column(Integer, nullable=True, default=8081)
    priority = Column(Integer, nullable=False, default=10) # Plus bas = plus prioritaire
    battery_level = Column(Integer, nullable=True)
    
    last_seen = Column(DateTime, nullable=False, default=func.now())
    created_at = Column(DateTime, nullable=False, default=func.now())
    
    def __repr__(self):
        return f"<Device(id='{self.device_id}', name='{self.device_name}', type='{self.access_type}')>"

class SMSLog(Base):
    """
    Table de logs des SMS transitant par la Gateway
    """
    __tablename__ = 'sms_logs'
    
    log_id = Column(Integer, primary_key=True, autoincrement=True)
    nat_id = Column(String(16), nullable=True)
    device_id = Column(String(64), nullable=True)
    direction = Column(String(10), nullable=False)  # 'inbound' ou 'outbound'
    from_msisdn = Column(String(20), nullable=False)
    to_msisdn = Column(String(20), nullable=False)
    message_content = Column(Text, nullable=True)
    status = Column(String(20), nullable=False)
    timestamp = Column(DateTime, nullable=False, default=func.now())
    
    def __repr__(self):
        return f"<SMSLog(id={self.log_id}, direction='{self.direction}', status='{self.status}')>"

class UserRole(Enum):
    """Rôles utilisateur"""
    ADMIN = "admin"
    USER = "user"

class User(Base):
    """
    Table des utilisateurs (Admin & API users)
    """
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), unique=True, nullable=False)
    password_hash = Column(String(128), nullable=False)
    role = Column(String(20), nullable=False, default=UserRole.USER.value)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, nullable=False, default=func.now())
    
    # Nouvelles colonnes pour les limites, stats et format
    sms_limit = Column(Integer, default=-1)  # -1 pour illimité
    sms_sent_count = Column(Integer, default=0)
    # Format du tag NAT injecté dans les SMS. Utiliser {message} et {id}.
    # Ex : "{message} [NAT:{id}]", "[{id}] {message}", "{message}" (sans tag)
    message_format = Column(String(128), nullable=True)  # None = format global par défaut
    
    # Relation avec les clés API
    api_keys = relationship("ApiKey", back_populates="user", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<User(username='{self.username}', role='{self.role}')>"

class ApiKey(Base):
    """
    Table des clés API pour l'accès programmatique
    """
    __tablename__ = 'api_keys'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    key = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(64), nullable=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, nullable=False, default=func.now())
    last_used = Column(DateTime, nullable=True)
    
    # Nouvelles colonnes pour les limites, stats et format
    sms_limit = Column(Integer, default=-1)  # -1 pour illimité
    sms_sent_count = Column(Integer, default=0)
    message_format = Column(String(64), nullable=True) # Par défaut "[NAT: {id}]"
    
    # Relation avec l'utilisateur
    user = relationship("User", back_populates="api_keys")
    
    def __repr__(self):
        return f"<ApiKey(name='{self.name}', user_id={self.user_id})>"