"""
Tests d'intégration pour SMS-NAT Gateway API
"""
import pytest
import os
import sys
import time
from fastapi.testclient import TestClient

# Path setup
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../gateway'))

from src.main import create_app
from src.database.database import DatabaseManager

@pytest.fixture
def client(monkeypatch):
    """Fixture pour le client de test FastAPI"""
    db_path = "data/test_gateway.db"
    if os.path.exists(db_path):
        os.remove(db_path)
    
    # Créer le répertoire data si besoin
    os.makedirs("data", exist_ok=True)
    
    # Forcer la config à utiliser la DB de test
    import configparser
    config = configparser.ConfigParser()
    config_file = "gateway/config/gateway_config.ini"
    if not os.path.exists(config_file):
        # Fallback for different working directories
        config_file = os.path.join(os.path.dirname(__file__), "../../gateway/config/gateway_config.ini")
    
    config.read(config_file)
    if not config.has_section("DATABASE"):
        # This is a critical error if it happens
        raise RuntimeError(f"Could not read config from {config_file}")
        
    config.set("DATABASE", "db_path", db_path)
    
    test_config = "gateway/config/test_config.ini"
    with open(test_config, "w") as f:
        config.write(f)
        
    app = create_app(config_path=test_config)
    
    # Mocking AndroidClient to avoid 2-minute timeouts
    from unittest.mock import AsyncMock
    # On récupère l'instance android_client depuis l'API router
    # gateway_api est stocké dans l'app d'une manière ou d'une autre? 
    # Non, on va monkeypatcher le client dans l'objet GatewayAPI si possible, 
    # mais GatewayAPI est instancié à l'intérieur de create_app.
    # On va monkeypatcher la classe AndroidClient.send_sms avant create_app
    from src.network.android_client import AndroidClient
    monkeypatch.setattr(AndroidClient, "send_sms", AsyncMock(return_value=True))
    
    with TestClient(app) as test_client:
        yield test_client
        
    # Cleanup
    if os.path.exists(db_path):
        os.remove(db_path)
    if os.path.exists("config/test_config.ini"):
        os.remove("config/test_config.ini")

def test_full_sms_flow(client):
    """Test du flux complet: Registration -> SNAT -> Inbound (DNAT) -> Inbound Fetch"""
    
    device_id = "test_device_001"
    dest_msisdn = "+33123456789"
    public_msisdn = "+33987654321" # Le numéro configuré dans la gateway
    
    # 1. Registration
    resp = client.post("/devices/register", json={
        "device_id": device_id,
        "device_name": "Integration Test Device",
        "access_type": "wifi"
    })
    if resp.status_code != 200:
        with open("debug_resp.json", "w") as f:
            f.write(resp.text)
    assert resp.status_code == 200
    reg_data = resp.json()
    assert reg_data["success"] is True
    auth_token = reg_data["auth_token"]
    
    headers = {"Authorization": f"Bearer {auth_token}"}
    
    # 2. Outbound SMS (SNAT)
    outbound_payload = {
        "device_id": device_id,
        "dest_msisdn": dest_msisdn,
        "message": "Hello from internal device",
        "access_type": "wifi"
    }
    resp = client.post("/sms/outbound", json=outbound_payload, headers=headers)
    if resp.status_code != 200:
        with open("debug_resp_outbound.json", "w") as f:
            f.write(resp.text)
    assert resp.status_code == 200
    outbound_data = resp.json()
    assert outbound_data["success"] is True
    nat_id = outbound_data["nat_id"]
    tagged_message = outbound_data["tagged_message"]
    assert f"[NAT:{nat_id}]" in tagged_message
    
    # 3. Inbound SMS (DNAT) - Simulé comme venant d'Android
    # Le message contient le tag NAT
    public_msisdn = outbound_data["public_msisdn"]
    inbound_message = f"Reply from external [NAT:{nat_id}]"
    inbound_payload = {
        "from_msisdn": dest_msisdn,
        "to_msisdn": public_msisdn,
        "message": inbound_message
    }
    resp = client.post("/sms/inbound", json=inbound_payload)
    assert resp.status_code == 200
    inbound_data = resp.json()
    if inbound_data["device_id"] != device_id:
        print(f"DEBUG DNAT FAILED: {inbound_data}")
    assert inbound_data["success"] is True
    assert inbound_data["device_id"] == device_id
    assert inbound_data["should_forward"] is True
    
    # 4. Fetch inbound messages for device
    resp = client.get(f"/devices/{device_id}/messages", headers=headers)
    assert resp.status_code == 200
    messages = resp.json()
    assert len(messages) == 1
    assert messages[0]["clean_message"] == "Reply from external"
    assert messages[0]["nat_id"] == nat_id
    
    # 5. Delivery Report
    delivery_report = {
        "nat_id": nat_id,
        "status": "delivered"
    }
    resp = client.post("/android/delivery-report", json=delivery_report)
    assert resp.status_code == 200
    assert resp.json()["success"] is True
    
    # 6. Verify Logs
    resp = client.get("/logs/sms", params={"device_id": device_id})
    assert resp.status_code == 200
    logs = resp.json()
    # On devrait avoir au moins 2 logs (outbound et inbound)
    assert len(logs) >= 2
    
    # Vérifier que le statut du log outbound est mis à jour
    outbound_log = next(l for l in logs if l["direction"] == "outbound")
    assert outbound_log["status"] == "delivered"

def test_config_update(client):
    """Test de la mise à jour de configuration"""
    new_ttl = 600
    resp = client.put("/config", json={"nat_default_ttl": new_ttl})
    assert resp.status_code == 200
    assert resp.json()["success"] is True
    
    # Vérifier que c'est pris en compte (via le moteur NAT si on avait un moyen facile de vérifier)
    # Pour le PoC on vérifie juste que l'endpoint répond OK
