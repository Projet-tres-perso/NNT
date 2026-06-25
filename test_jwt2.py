import sys
sys.path.insert(0, '/Users/macbookair/Documents/Proj/NNT/sms-nat-project')
from gateway.src.core.security import JWTManager
import jwt

jwt_manager = JWTManager("short-key")
token = jwt_manager.create_access_token({"sub": 1, "type": "user", "role": "admin"})

try:
    payload = jwt.decode(token, "short-key", algorithms=["HS256"])
    print("Success:", payload)
except Exception as e:
    print("ERROR:", type(e), e)
