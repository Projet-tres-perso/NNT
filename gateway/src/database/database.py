"""
Gestionnaire de base de données pour SMS-NAT Gateway
"""
import os
import logging
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.exc import SQLAlchemyError
from contextlib import contextmanager
from typing import List, Optional, Generator
from datetime import datetime, timedelta

from .models import Base, NATEntry, Device, SMSLog, AccessType, NATState, User, ApiKey
import hashlib
import secrets

logger = logging.getLogger(__name__)

class DatabaseManager:
    """Gestionnaire principal de la base de données"""
    
    def __init__(self, db_path: str = "data/sms_nat.db"):
        """
        Initialise le gestionnaire de base de données
        
        Args:
            db_path: Chemin vers le fichier SQLite
        """
        self.db_path = db_path
        self.engine = None
        self.SessionLocal = None
        self._init_database()
    
    def _init_database(self):
        """Initialise la base de données et crée les tables"""
        try:
            # Créer le répertoire si nécessaire
            os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
            
            # Créer le moteur SQLAlchemy
            self.engine = create_engine(
                f"sqlite:///{self.db_path}",
                echo=False,
                connect_args={"check_same_thread": False}
            )
            
            # Créer les tables
            Base.metadata.create_all(bind=self.engine)
            
            # Créer la factory de sessions
            self.SessionLocal = sessionmaker(
                autocommit=False,
                autoflush=False,
                expire_on_commit=False,
                bind=self.engine
            )
            
            logger.info(f"Base de données initialisée: {self.db_path}")
            
        except Exception as e:
            logger.error(f"Erreur lors de l'initialisation de la DB: {e}")
            raise
    
    @contextmanager
    def get_session(self) -> Generator[Session, None, None]:
        """Context manager pour obtenir une session de base de données"""
        session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Erreur de session DB: {e}")
            raise
        finally:
            session.close()

class NATManager:
    """Gestionnaire des opérations NAT"""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def create_nat_entry(self, nat_id: str, device_id: str, access_type: str,
                        dest_msisdn: str, public_msisdn: str, 
                        ttl_seconds: int = 300, tag: str = None) -> NATEntry:
        """
        Crée une nouvelle entrée NAT
        
        Args:
            nat_id: Identifiant NAT unique
            device_id: ID de l'appareil interne
            access_type: Type d'accès (wifi/ble)
            dest_msisdn: Numéro de destination
            public_msisdn: Numéro public
            ttl_seconds: Durée de vie en secondes
            tag: Tag optionnel
            
        Returns:
            NATEntry créée
        """
        with self.db.get_session() as session:
            expires_at = datetime.now() + timedelta(seconds=ttl_seconds)
            
            nat_entry = NATEntry(
                nat_id=nat_id,
                device_id=device_id,
                access_type=access_type,
                dest_msisdn=dest_msisdn,
                public_msisdn=public_msisdn,
                expires_at=expires_at,
                tag=tag,
                state=NATState.ACTIVE.value
            )
            
            session.add(nat_entry)
            session.commit()
            session.refresh(nat_entry)
            
            logger.info(f"Entrée NAT créée: {nat_id} pour device {device_id}")
            return nat_entry
    
    def get_nat_entry(self, nat_id: str) -> Optional[NATEntry]:
        """Récupère une entrée NAT par son ID"""
        with self.db.get_session() as session:
            return session.query(NATEntry).filter(
                NATEntry.nat_id == nat_id
            ).first()
    
    def find_nat_by_destination(self, device_id: str, dest_msisdn: str) -> Optional[NATEntry]:
        """Trouve une entrée NAT active pour un device et une destination"""
        with self.db.get_session() as session:
            return session.query(NATEntry).filter(
                NATEntry.device_id == device_id,
                NATEntry.dest_msisdn == dest_msisdn,
                NATEntry.state == NATState.ACTIVE.value,
                NATEntry.expires_at > datetime.now()
            ).first()
    
    def update_nat_state(self, nat_id: str, state: NATState) -> bool:
        """Met à jour l'état d'une entrée NAT"""
        with self.db.get_session() as session:
            nat_entry = session.query(NATEntry).filter(
                NATEntry.nat_id == nat_id
            ).first()
            
            if nat_entry:
                nat_entry.state = state.value
                nat_entry.updated_at = datetime.now()
                session.commit()
                return True
            return False
    
    def extend_nat_ttl(self, nat_id: str, ttl_seconds: int = 300) -> bool:
        """Prolonge la durée de vie d'une entrée NAT"""
        with self.db.get_session() as session:
            nat_entry = session.query(NATEntry).filter(
                NATEntry.nat_id == nat_id
            ).first()
            
            if nat_entry:
                nat_entry.extend_ttl(ttl_seconds)
                session.commit()
                return True
            return False
    
    def cleanup_expired_entries(self) -> int:
        """Nettoie les entrées NAT expirées"""
        with self.db.get_session() as session:
            expired_count = session.query(NATEntry).filter(
                NATEntry.expires_at <= datetime.now()
            ).update({
                NATEntry.state: NATState.EXPIRED.value,
                NATEntry.updated_at: datetime.now()
            })
            session.commit()
            
            if expired_count > 0:
                logger.info(f"Nettoyage: {expired_count} entrées NAT expirées")
            
            return expired_count
    
    def get_active_entries(self) -> List[NATEntry]:
        """Récupère toutes les entrées NAT actives"""
        with self.db.get_session() as session:
            return session.query(NATEntry).filter(
                NATEntry.state == NATState.ACTIVE.value,
                NATEntry.expires_at > datetime.now()
            ).all()

class DeviceManager:
    """Gestionnaire des appareils connectés"""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def register_device(self, device_id: str, device_name: str,
                       access_type: str, auth_token: str = None,
                       ip_address: str = None, port: int = 8081,
                       priority: int = 10, battery_level: int = None) -> Device:
        """Enregistre ou met à jour un appareil avec ses métadonnées réseaux et santé"""
        with self.db.get_session() as session:
            # Vérifier si l'appareil existe déjà
            existing = session.query(Device).filter(
                Device.device_id == device_id
            ).first()
            
            if existing:
                # Mettre à jour les informations
                existing.device_name = device_name
                existing.access_type = access_type
                if auth_token: existing.auth_token = auth_token
                existing.is_active = True
                existing.ip_address = ip_address
                existing.port = port
                existing.priority = priority
                existing.battery_level = battery_level
                existing.last_seen = datetime.now()
                session.commit()
                return existing
            else:
                # Créer un nouveau device
                device = Device(
                    device_id=device_id,
                    device_name=device_name,
                    access_type=access_type,
                    auth_token=auth_token,
                    ip_address=ip_address,
                    port=port,
                    priority=priority,
                    battery_level=battery_level,
                    is_active=True
                )
                session.add(device)
                session.commit()
                session.refresh(device)
                return device
    
    def update_device_status(self, device_id: str, battery_level: int = None, 
                             ip_address: str = None, port: int = None):
        """Met à jour l'état de santé et la localisation réseau d'un device"""
        with self.db.get_session() as session:
            device = session.query(Device).filter(Device.device_id == device_id).first()
            if device:
                device.last_seen = datetime.now()
                device.is_active = True
                if battery_level is not None: device.battery_level = battery_level
                if ip_address: device.ip_address = ip_address
                if port: device.port = port
                session.commit()
    
    def get_active_devices(self) -> List[Device]:
        """Récupère tous les appareils actifs (vus il y a moins de 5 minutes)"""
        cutoff = datetime.now() - timedelta(minutes=5)
        with self.db.get_session() as session:
            return session.query(Device).filter(
                Device.is_active == True,
                Device.last_seen > cutoff
            ).order_by(Device.priority.asc()).all()

    def get_best_available_device(self) -> Optional[Device]:
        """Sélectionne le meilleur gateway disponible (priorité + santé)"""
        devices = self.get_active_devices()
        if not devices:
            return None
        # Le premier est le plus prioritaire grâce au order_by(priority.asc())
        return devices[0]

class SMSLogManager:
    """Gestionnaire des logs SMS"""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def log_sms(self, nat_id: str = None, device_id: str = None,
                direction: str = None, from_msisdn: str = None,
                to_msisdn: str = None, message_content: str = None,
                status: str = "pending") -> SMSLog:
        """Enregistre un log SMS"""
        with self.db.get_session() as session:
            sms_log = SMSLog(
                nat_id=nat_id,
                device_id=device_id,
                direction=direction,
                from_msisdn=from_msisdn,
                to_msisdn=to_msisdn,
                message_content=message_content,
                status=status
            )
            session.add(sms_log)
            session.commit()
            session.refresh(sms_log)
            return sms_log

    def get_logs(self, limit: int = 100, device_id: Optional[str] = None, 
                 direction: Optional[str] = None) -> List[SMSLog]:
        """Récupère les logs SMS avec filtres"""
        with self.db.get_session() as session:
            query = session.query(SMSLog)
            if device_id:
                query = query.filter(SMSLog.device_id == device_id)
            if direction:
                query = query.filter(SMSLog.direction == direction)
            
            return query.order_by(SMSLog.timestamp.desc()).limit(limit).all()

    def update_log_status(self, nat_id: str, status: str) -> bool:
        """Met à jour le statut d'un log SMS via son nat_id"""
        with self.db.get_session() as session:
            log_entry = session.query(SMSLog).filter(
                SMSLog.nat_id == nat_id,
                SMSLog.direction == "outbound"
            ).order_by(SMSLog.timestamp.desc()).first()
            
            if log_entry:
                log_entry.status = status
                session.commit()
                return True
            return False

class UserManager:
    """Gestionnaire des utilisateurs et de l'authentification"""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager

    def _hash_password(self, password: str) -> str:
        """Hachage simple du mot de passe (SHA-256)"""
        # Note: En prod, utiliser bcrypt ou argon2 via passlib
        # Ici on utilise hashlib pour éviter les dépendances externes dans ce POC
        salt = "sms-nat-salt" # A changer via variable d'env
        return hashlib.sha256((password + salt).encode()).hexdigest()

    def create_user(self, username: str, password: str, role: str = "user", sms_limit: int = -1, message_format: str = None) -> User:
        """Crée un nouvel utilisateur"""
        with self.db.get_session() as session:
            if session.query(User).filter(User.username == username).first():
                raise ValueError("Nom d'utilisateur déjà pris")
            
            user = User(
                username=username,
                password_hash=self._hash_password(password),
                role=role,
                sms_limit=sms_limit,
                message_format=message_format
            )
            session.add(user)
            session.commit()
            session.refresh(user)
            return user

    def update_user(self, user_id: int, **kwargs) -> Optional[User]:
        """Met à jour un utilisateur"""
        with self.db.get_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                return None
            
            for key, value in kwargs.items():
                if key == 'password':
                    setattr(user, 'password_hash', self._hash_password(value))
                elif hasattr(user, key):
                    setattr(user, key, value)
            
            session.commit()
            session.refresh(user)
            return user

    def delete_user(self, user_id: int) -> bool:
        """Supprime un utilisateur"""
        with self.db.get_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            if user:
                session.delete(user)
                session.commit()
                return True
            return False

    def change_password(self, user_id: int, old_password: str, new_password: str) -> bool:
        """Change le mot de passe d'un utilisateur"""
        with self.db.get_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            if user and user.password_hash == self._hash_password(old_password):
                user.password_hash = self._hash_password(new_password)
                session.commit()
                return True
            return False

    def get_user_stats(self) -> List[dict]:
        """Récupère les statistiques d'utilisation par utilisateur"""
        with self.db.get_session() as session:
            users = session.query(User).all()
            return [
                {
                    "id": u.id,
                    "username": u.username,
                    "sms_sent_count": u.sms_sent_count,
                    "sms_limit": u.sms_limit,
                    "is_active": u.is_active,
                    "role": u.role,
                    "created_at": u.created_at
                } for u in users
            ]

    def authenticate_user(self, username: str, password: str) -> Optional[User]:
        """Authentifie un utilisateur"""
        with self.db.get_session() as session:
            user = session.query(User).filter(User.username == username).first()
            if user and user.password_hash == self._hash_password(password):
                return user
            return None

    def create_api_key(self, user_id: int, name: str) -> ApiKey:
        """Crée une clé API pour un utilisateur"""
        with self.db.get_session() as session:
            # Format: nat_ + 24 random chars
            key_string = f"nat_{secrets.token_urlsafe(24)}"
            
            api_key = ApiKey(
                key=key_string,
                name=name,
                user_id=user_id
            )
            session.add(api_key)
            session.commit()
            session.refresh(api_key)
            return api_key

    def verify_api_key(self, key: str) -> Optional[User]:
        """Vérifie une clé API et retourne l'utilisateur associé"""
        with self.db.get_session() as session:
            api_key = session.query(ApiKey).filter(ApiKey.key == key).first()
            if api_key and api_key.is_active:
                # Mettre à jour last_used
                api_key.last_used = datetime.now()
                session.commit()
                return api_key.user
            return None
            
    def get_user_keys(self, user_id: int) -> List[ApiKey]:
        """Récupère les clés API d'un utilisateur"""
        with self.db.get_session() as session:
            return session.query(ApiKey).filter(ApiKey.user_id == user_id).all()
            
    def revoke_api_key(self, key_id: int, user_id: int) -> bool:
        """Révoque (supprime) une clé API"""
        with self.db.get_session() as session:
            api_key = session.query(ApiKey).filter(
                ApiKey.id == key_id,
                ApiKey.user_id == user_id
            ).first()
            
            if api_key:
                session.delete(api_key)
                session.commit()
                return True
            return False