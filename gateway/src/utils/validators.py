"""
Utilitaires de validation pour SMS-NAT Gateway
"""
import re
from typing import Optional

# Patterns de validation
MSISDN_PATTERN = re.compile(r'^\+?[1-9]\d{6,14}$')
DEVICE_ID_PATTERN = re.compile(r'^[a-zA-Z0-9_-]{3,64}$')
NAT_ID_PATTERN = re.compile(r'^[A-Z0-9]{8}$')

def validate_msisdn(msisdn: str) -> bool:
    """
    Valide un numéro MSISDN (Mobile Station International Subscriber Directory Number)
    
    Args:
        msisdn: Numéro de téléphone à valider
        
    Returns:
        True si valide, False sinon
        
    Format accepté:
    - Avec ou sans préfixe '+'
    - Entre 7 et 15 chiffres
    - Ne commence pas par 0
    """
    if not isinstance(msisdn, str):
        return False
    
    # Nettoyer le numéro
    clean_msisdn = msisdn.strip()
    
    if not clean_msisdn:
        return False
    
    return bool(MSISDN_PATTERN.match(clean_msisdn))

def validate_device_id(device_id: str) -> bool:
    """
    Valide un identifiant d'appareil
    
    Args:
        device_id: Identifiant à valider
        
    Returns:
        True si valide, False sinon
        
    Format accepté:
    - Caractères alphanumériques, tirets et underscores
    - Entre 3 et 64 caractères
    """
    if not isinstance(device_id, str):
        return False
    
    clean_device_id = device_id.strip()
    
    if not clean_device_id:
        return False
    
    return bool(DEVICE_ID_PATTERN.match(clean_device_id))

def validate_nat_id(nat_id: str) -> bool:
    """
    Valide un identifiant NAT
    
    Args:
        nat_id: Identifiant NAT à valider
        
    Returns:
        True si valide, False sinon
        
    Format accepté:
    - Exactement 8 caractères
    - Majuscules et chiffres uniquement
    """
    if not isinstance(nat_id, str):
        return False
    
    return bool(NAT_ID_PATTERN.match(nat_id.strip()))

def normalize_msisdn(msisdn: str) -> Optional[str]:
    """
    Normalise un numéro MSISDN
    
    Args:
        msisdn: Numéro à normaliser
        
    Returns:
        Numéro normalisé ou None si invalide
    """
    if not validate_msisdn(msisdn):
        return None
    
    clean = msisdn.strip()
    
    # Ajouter le + si absent
    if not clean.startswith('+'):
        clean = '+' + clean
    
    return clean

def validate_sms_content(content: str, max_length: int = 160) -> bool:
    """
    Valide le contenu d'un SMS
    
    Args:
        content: Contenu à valider
        max_length: Longueur maximale autorisée
        
    Returns:
        True si valide, False sinon
    """
    if not isinstance(content, str):
        return False
    
    if len(content) == 0:
        return False
    
    if len(content) > max_length:
        return False
    
    # Vérifier les caractères autorisés (GSM 7-bit basic character set)
    # Pour simplifier, on accepte tous les caractères imprimables
    return content.isprintable() or content.isspace()

def validate_access_type(access_type: str) -> bool:
    """
    Valide un type d'accès
    
    Args:
        access_type: Type d'accès à valider
        
    Returns:
        True si valide, False sinon
    """
    valid_types = {'wifi', 'ble', 'http', 'bluetooth'}
    
    if not isinstance(access_type, str):
        return False
    
    return access_type.lower().strip() in valid_types

def validate_auth_token(token: str) -> bool:
    """
    Valide un token d'authentification
    
    Args:
        token: Token à valider
        
    Returns:
        True si valide, False sinon
    """
    if not isinstance(token, str):
        return False
    
    token = token.strip()
    
    # Token doit faire au moins 16 caractères
    if len(token) < 16:
        return False
    
    # Token ne doit contenir que des caractères alphanumériques
    return token.isalnum()

class ValidationError(Exception):
    """Exception pour les erreurs de validation"""
    pass

def validate_or_raise(validator_func, value, field_name: str):
    """
    Valide une valeur ou lève une exception
    
    Args:
        validator_func: Fonction de validation
        value: Valeur à valider
        field_name: Nom du champ pour l'erreur
        
    Raises:
        ValidationError: Si la validation échoue
    """
    if not validator_func(value):
        raise ValidationError(f"Valeur invalide pour {field_name}: {value}")

# Fonctions de validation avec exceptions
def validate_msisdn_or_raise(msisdn: str):
    """Valide MSISDN ou lève ValidationError"""
    validate_or_raise(validate_msisdn, msisdn, "MSISDN")

def validate_device_id_or_raise(device_id: str):
    """Valide Device ID ou lève ValidationError"""
    validate_or_raise(validate_device_id, device_id, "Device ID")

def validate_nat_id_or_raise(nat_id: str):
    """Valide NAT ID ou lève ValidationError"""
    validate_or_raise(validate_nat_id, nat_id, "NAT ID")

def validate_sms_content_or_raise(content: str):
    """Valide contenu SMS ou lève ValidationError"""
    validate_or_raise(validate_sms_content, content, "SMS content")