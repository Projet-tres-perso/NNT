import jwt
import datetime
from typing import Optional, Dict, Any

class JWTManager:
    """Gestionnaire pour la génération et la vérification des tokens JWT"""
    
    def __init__(self, secret_key: str, algorithm: str = "HS256", expires_delta: int = 3600):
        """
        Initialise le gestionnaire JWT
        
        Args:
            secret_key: Clé secrète pour signer les tokens
            algorithm: Algorithme de hachage (défaut: HS256)
            expires_delta: Durée de validité par défaut en secondes (défaut: 1h)
        """
        self.secret_key = secret_key
        self.algorithm = algorithm
        self.expires_delta = expires_delta

    def create_access_token(self, data: Dict[str, Any], expires_in: Optional[int] = None) -> str:
        """
        Génère un nouveau token d'accès
        
        Args:
            data: Données à inclure dans le payload (ex: {'sub': username, 'role': admin})
            expires_in: Durée de validité personnalisée en secondes
            
        Returns:
            Token JWT encodé
        """
        to_encode = data.copy()
        expire = datetime.datetime.utcnow() + datetime.timedelta(seconds=expires_in or self.expires_delta)
        to_encode.update({"exp": expire})
        
        return jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)

    def verify_token(self, token: str) -> Optional[Dict[str, Any]]:
        """
        Vérifie et décode un token JWT
        
        Args:
            token: Token à vérifier
            
        Returns:
            Payload décodé ou None si invalide/expiré
        """
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            return payload
        except jwt.ExpiredSignatureError:
            return None # Token expiré
        except jwt.PyJWTError:
            return None # Token invalide
