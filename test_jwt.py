import sys
sys.path.insert(0, '/Users/macbookair/Documents/Proj/NNT/sms-nat-project')
from gateway.src.core.security import JWTManager
from gateway.src.database.database import DatabaseManager
from gateway.src.database.models import User

# Check user ID in DB
db = DatabaseManager('/Users/macbookair/Documents/Proj/NNT/sms-nat-project/data/sms_nat.db')
with db.get_session() as session:
    user = session.query(User).filter(User.username=="admin").first()
    print("User ID:", user.id, type(user.id))

jwt_manager = JWTManager("sms-nat-fallback-secret-12345")
token = jwt_manager.create_access_token({"sub": user.id, "type": "user", "role": user.role})
print("Token:", token)
payload = jwt_manager.verify_token(token)
print("Payload:", payload)
