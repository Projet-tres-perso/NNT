"""
Moteur NAT central pour SMS-NAT Gateway
Implémente les algorithmes SNAT/DNAT et la gestion des NAT_ID
"""
import secrets
import string
import logging
import re
from typing import Optional, Tuple, Dict
from datetime import datetime, timedelta

from ..database.database import DatabaseManager, NATManager, SMSLogManager
from ..database.models import User, ApiKey
from ..database.models import NATEntry, NATState
from ..utils.validators import validate_msisdn, validate_device_id

logger = logging.getLogger(__name__)

class NATEngine:
    """
    Moteur principal de translation NAT pour SMS
    
    Responsabilités:
    - Génération d'identifiants NAT uniques
    - Algorithmes SNAT (Source NAT) pour SMS sortants
    - Algorithmes DNAT (Destination NAT) pour SMS entrants
    - Gestion des tags et de leur injection/extraction
    - Maintenance des tables NAT
    """
    
    def __init__(self, db_manager: DatabaseManager, 
                 nat_id_length: int = 8, default_ttl: int = 300):
        """
        Initialise le moteur NAT
        
        Args:
            db_manager: Gestionnaire de base de données
            nat_id_length: Longueur des identifiants NAT
            default_ttl: TTL par défaut des entrées NAT (secondes)
        """
        self.db_manager = db_manager
        self.nat_manager = NATManager(db_manager)
        self.sms_log_manager = SMSLogManager(db_manager)
        self.nat_id_length = nat_id_length
        self.default_ttl = default_ttl
        
        # Pattern pour extraction des tags classiques [NAT:XXXXXXXX]
        self.tag_pattern = re.compile(r'\[NAT:([A-Z0-9]+)\]')
        
        # Caractères invisibles pour le "Stealth Tagging"
        # \u200b = 0, \u200c = 1, \u200d = délimiteur
        self.ZW_ZERO = "\u200b"
        self.ZW_ONE = "\u200c"
        self.ZW_MARKER = "\u200d"
        self.stealth_pattern = re.compile(f"{self.ZW_MARKER}([{self.ZW_ZERO}{self.ZW_ONE}]+){self.ZW_MARKER}")
        
        logger.info(f"Moteur NAT initialisé (NAT_ID len={nat_id_length}, TTL={default_ttl}s)")
    
    def generate_nat_id(self) -> str:
        """
        Génère un identifiant NAT unique
        
        Returns:
            Chaîne alphanumérique majuscule de longueur nat_id_length
        """
        # Utiliser secrets pour cryptographiquement sécurisé
        alphabet = string.ascii_uppercase + string.digits
        nat_id = ''.join(secrets.choice(alphabet) for _ in range(self.nat_id_length))
        
        # Vérifier l'unicité (très improbable de collision mais on vérifie)
        existing = self.nat_manager.get_nat_entry(nat_id)
        if existing:
            # Récursion en cas de collision (très rare)
            return self.generate_nat_id()
        
        return nat_id
    
    async def _encode_invisible_tag(self, nat_id: str) -> str:
        """Encode un NAT_ID en caractères invisibles"""
        # Convertir chaque caractère en sa valeur binaire (8 bits)
        binary = "".join(format(ord(c), "08b") for c in nat_id)
        # Mapper les bits aux caractères zero-width
        encoded = binary.replace("0", self.ZW_ZERO).replace("1", self.ZW_ONE)
        return f"{self.ZW_MARKER}{encoded}{self.ZW_MARKER}"

    def _decode_invisible_tag(self, message: str) -> Tuple[Optional[str], str]:
        """Extrait un tag invisible d'un message"""
        match = self.stealth_pattern.search(message)
        if match:
            encoded = match.group(1)
            # Supprimer le tag du message
            clean_message = self.stealth_pattern.sub("", message)
            
            # Reconvertir les caractères ZW en binaire
            binary = encoded.replace(self.ZW_ZERO, "0").replace(self.ZW_ONE, "1")
            
            # Reconvertir le binaire en texte
            try:
                nat_id = ""
                for i in range(0, len(binary), 8):
                    byte = binary[i:i+8]
                    nat_id += chr(int(byte, 2))
                return nat_id, clean_message
            except Exception:
                return None, message
        return None, message

    def create_nat_tag(self, nat_id: str, invisible: bool = False) -> str:
        """
        Crée un tag NAT (classique ou invisible)
        """
        if invisible:
            # Note: C'est asynchrone dans le plan mais peut être synchrone en réalité
            # On va le laisser synchrone ici pour simplifier les appels existants
            binary = "".join(format(ord(c), "08b") for c in nat_id)
            encoded = binary.replace("0", self.ZW_ZERO).replace("1", self.ZW_ONE)
            return f"{self.ZW_MARKER}{encoded}{self.ZW_MARKER}"
            
        return f"[NAT:{nat_id}]"
    
    def extract_nat_tag(self, message: str) -> Tuple[Optional[str], str]:
        """
        Extrait le tag NAT (essaie invisible puis classique)
        """
        # 1. Tenter l'extraction du tag invisible
        nat_id, clean_msg = self._decode_invisible_tag(message)
        if nat_id:
            return nat_id, clean_msg
            
        # 2. Tenter l'extraction du tag classique
        match = self.tag_pattern.search(message)
        if match:
            nat_id = match.group(1)
            clean_message = self.tag_pattern.sub('', message).strip()
            return nat_id, clean_message
        
        return None, message
    
    def snat_outbound(self, device_id: str, dest_msisdn: str, 
                     public_msisdn: str, message: str,
                     access_type: str = "wifi", ttl_seconds: int = None,
                     user: Optional[User] = None, api_key: Optional[ApiKey] = None) -> Tuple[str, str, str]:
        """
        Algorithme SNAT pour SMS sortant
        
        Args:
            device_id: Identifiant de l'appareil interne
            dest_msisdn: Numéro de destination externe
            public_msisdn: Numéro public à utiliser
            message: Contenu du SMS original
            access_type: Type d'accès (wifi/ble)
            ttl_seconds: TTL personnalisé
            
        Returns:
            Tuple (nat_id, tagged_message, public_msisdn)
        """
        if not validate_device_id(device_id):
            raise ValueError(f"Device ID invalide: {device_id}")
        
        if not validate_msisdn(dest_msisdn):
            raise ValueError(f"MSISDN destination invalide: {dest_msisdn}")
        
        if not validate_msisdn(public_msisdn):
            raise ValueError(f"MSISDN public invalide: {public_msisdn}")
        
        # 1. Vérifier les limites de messages
        with self.db_manager.get_session() as session:
            if user:
                # Re-fetch user in current session to avoid detached instance issues
                db_user = session.query(User).get(user.id)
                if db_user.sms_limit != -1 and db_user.sms_sent_count >= db_user.sms_limit:
                    raise ValueError(f"Limite de SMS atteinte pour l'utilisateur {db_user.username}")
                db_user.sms_sent_count += 1
            
            if api_key:
                # Re-fetch api_key
                db_key = session.query(ApiKey).get(api_key.id)
                if db_key.sms_limit != -1 and db_key.sms_sent_count >= db_key.sms_limit:
                    raise ValueError(f"Limite de SMS atteinte pour la clé API {db_key.name}")
                db_key.sms_sent_count += 1
            
            session.commit()

        ttl = ttl_seconds or self.default_ttl
        
        # Vérifier s'il existe déjà une entrée NAT active pour cette destination
        existing_nat = self.nat_manager.find_nat_by_destination(device_id, dest_msisdn)
        
        if existing_nat and not existing_nat.is_expired():
            # Réutiliser l'entrée existante et prolonger son TTL
            nat_id = existing_nat.nat_id
            self.nat_manager.extend_nat_ttl(nat_id, ttl)
            logger.info(f"Réutilisation NAT existant: {nat_id}")
        else:
            # Créer une nouvelle entrée NAT
            nat_id = self.generate_nat_id()
            tag = self.create_nat_tag(nat_id)
            
            nat_entry = self.nat_manager.create_nat_entry(
                nat_id=nat_id,
                device_id=device_id,
                access_type=access_type,
                dest_msisdn=dest_msisdn,
                public_msisdn=public_msisdn,
                ttl_seconds=ttl,
                tag=tag
            )
            
            logger.info(f"Nouvelle entrée SNAT: {nat_id} | {device_id} -> {dest_msisdn}")
        
        # Injecter le tag dans le message
        # Priorité : format de la clé API > format de l'utilisateur > défaut global
        fmt = None
        if api_key and api_key.message_format:
            fmt = api_key.message_format
        elif user and hasattr(user, 'message_format') and user.message_format:
            fmt = user.message_format
        
        if fmt == "invisible":
            # Mode furtif : injecter le tag invisible à la fin du message
            stealth_tag = self.create_nat_tag(nat_id, invisible=True)
            tagged_message = f"{message}{stealth_tag}"
        elif fmt:
            try:
                tagged_message = fmt.format(message=message, id=nat_id)
            except Exception:
                tagged_message = f"{message} [NAT:{nat_id}]"
        else:
            tagged_message = f"{message} [NAT:{nat_id}]"
        
        # Logger l'opération SMS
        self.sms_log_manager.log_sms(
            nat_id=nat_id,
            device_id=device_id,
            direction="outbound",
            from_msisdn=public_msisdn,  # Numéro public utilisé
            to_msisdn=dest_msisdn,
            message_content=message[:100],  # Tronquer pour logs
            status="snat_processed"
        )
        
        return nat_id, tagged_message, public_msisdn
    
    def dnat_inbound(self, from_msisdn: str, to_msisdn: str, 
                    message: str) -> Tuple[Optional[str], str, str]:
        """
        Algorithme DNAT pour SMS entrant
        
        Args:
            from_msisdn: Numéro source du SMS
            to_msisdn: Numéro public de destination
            message: Contenu du SMS avec tag
            
        Returns:
            Tuple (device_id, clean_message, nat_id) ou (None, message, None) si pas de NAT
        """
        if not validate_msisdn(from_msisdn):
            raise ValueError(f"MSISDN source invalide: {from_msisdn}")
        
        if not validate_msisdn(to_msisdn):
            raise ValueError(f"MSISDN public invalide: {to_msisdn}")
        
        # Extraire le tag NAT du message
        nat_id, clean_message = self.extract_nat_tag(message)
        
        if not nat_id:
            logger.warning(f"SMS entrant sans tag NAT de {from_msisdn}")
            return None, message, None
        
        # Lookup de l'entrée NAT
        nat_entry = self.nat_manager.get_nat_entry(nat_id)
        
        if not nat_entry:
            logger.error(f"Entrée NAT introuvable: {nat_id}")
            return None, clean_message, nat_id
        
        if nat_entry.is_expired():
            logger.warning(f"Entrée NAT expirée: {nat_id}")
            self.nat_manager.update_nat_state(nat_id, NATState.EXPIRED)
            return None, clean_message, nat_id
        
        # Vérifier la cohérence
        if nat_entry.dest_msisdn != from_msisdn:
            logger.error(f"Incohérence NAT: attendu {nat_entry.dest_msisdn}, reçu {from_msisdn}")
            return None, clean_message, nat_id
        
        if nat_entry.public_msisdn != to_msisdn:
            logger.error(f"Incohérence NAT public: attendu {nat_entry.public_msisdn}, reçu {to_msisdn}")
            return None, clean_message, nat_id
        
        # Prolonger le TTL de l'entrée NAT
        self.nat_manager.extend_nat_ttl(nat_id, self.default_ttl)
        
        # Logger l'opération SMS
        self.sms_log_manager.log_sms(
            nat_id=nat_id,
            device_id=nat_entry.device_id,
            direction="inbound",
            from_msisdn=from_msisdn,
            to_msisdn=nat_entry.device_id,  # Device interne comme destination
            message_content=clean_message[:100],
            status="dnat_processed"
        )
        
        logger.info(f"DNAT réussi: {nat_id} | {from_msisdn} -> {nat_entry.device_id}")
        
        return nat_entry.device_id, clean_message, nat_id
    
    def get_nat_stats(self) -> Dict:
        """
        Récupère les statistiques du moteur NAT
        
        Returns:
            Dictionnaire avec les statistiques
        """
        active_entries = self.nat_manager.get_active_entries()
        
        stats = {
            "active_entries": len(active_entries),
            "total_devices": len(set(entry.device_id for entry in active_entries)),
            "wifi_connections": len([e for e in active_entries if e.access_type == "wifi"]),
            "ble_connections": len([e for e in active_entries if e.access_type == "ble"]),
            "avg_ttl_remaining": 0
        }
        
        if active_entries:
            now = datetime.now()
            ttl_remaining = [
                (entry.expires_at - now).total_seconds() 
                for entry in active_entries if entry.expires_at > now
            ]
            if ttl_remaining:
                stats["avg_ttl_remaining"] = sum(ttl_remaining) / len(ttl_remaining)
        
        return stats
    
    def cleanup_expired(self) -> int:
        """
        Nettoie les entrées NAT expirées
        
        Returns:
            Nombre d'entrées nettoyées
        """
        return self.nat_manager.cleanup_expired_entries()

class NATValidator:
    """Validateur pour les opérations NAT"""
    
    @staticmethod
    def validate_snat_request(device_id: str, dest_msisdn: str, 
                            public_msisdn: str, message: str) -> bool:
        """Valide une requête SNAT"""
        return (
            validate_device_id(device_id) and
            validate_msisdn(dest_msisdn) and
            validate_msisdn(public_msisdn) and
            len(message) <= 160  # Limite SMS standard
        )
    
    @staticmethod
    def validate_dnat_request(from_msisdn: str, to_msisdn: str, message: str) -> bool:
        """Valide une requête DNAT"""
        return (
            validate_msisdn(from_msisdn) and
            validate_msisdn(to_msisdn) and
            len(message) <= 160
        )