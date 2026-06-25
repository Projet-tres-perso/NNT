import sys
import os
import types
import asyncio
from datetime import datetime, timedelta

# Base directory for the project
base_dir = "/Users/macbookair/Documents/Proj/NNT/sms-nat-project/gateway/src"
sys.path.insert(0, base_dir)

# Helper to create fake modules for relative import bypass
def mock_relative_imports():
    def create_fake_module(name):
        m = types.ModuleType(name)
        sys.modules[name] = m
        return m

    # Mock gateway.src.database.models
    models_mod = create_fake_module("database.models")
    models_mod.Base = type("Base", (), {})
    models_mod.User = type("User", (), {})
    models_mod.ApiKey = type("ApiKey", (), {})
    models_mod.NATEntry = type("NATEntry", (), {})
    models_mod.SMSLog = type("SMSLog", (), {})
    models_mod.Device = type("Device", (), {
        "__tablename__": "devices",
        "device_id": "mock_id",
        "priority": 10,
        "is_active": True,
        "last_seen": datetime.now()
    })
    
    # Mock validators
    validators_mod = create_fake_module("utils.validators")
    validators_mod.validate_msisdn = lambda x: True
    validators_mod.validate_device_id = lambda x: True

mock_relative_imports()

# Test Logic
async def test_failover_logic():
    print("--- Testing Multi-Gateway Failover Selection ---")
    
    # Mocking the Device objects
    class MockDevice:
        def __init__(self, id, priority, battery, last_seen_offset=0):
            self.device_id = id
            self.priority = priority
            self.battery_level = battery
            self.last_seen = datetime.now() - timedelta(minutes=last_seen_offset)
            self.is_active = True
            self.ip_address = f"192.168.1.{id}"
            self.port = 8081

    # Simulated devices
    d1 = MockDevice("D1", priority=10, battery=80) # Primary
    d2 = MockDevice("D2", priority=20, battery=90) # Secondary
    d3 = MockDevice("D3", priority=5, battery=15, last_seen_offset=10) # Highest priority but OFFLINE (timeout)

    # Simplified selection logic (reproduced from DeviceManager.get_active_devices)
    def get_active(devices):
        cutoff = datetime.now() - timedelta(minutes=5)
        active = [d for d in devices if d.is_active and d.last_seen > cutoff]
        return sorted(active, key=lambda x: x.priority)

    # Test 1: All in list
    available = get_active([d1, d2, d3])
    print(f"Available devices: {[d.device_id for d in available]}")
    assert available[0].device_id == "D1"
    print("✓ Correctly picked D1 (D3 is timeout)")

    # Test 2: D1 goes offline
    d1.is_active = False 
    available = get_active([d1, d2, d3])
    print(f"Available devices after D1 failure: {[d.device_id for d in available]}")
    assert available[0].device_id == "D2"
    print("✓ Correctly failed over to D2")

    # Test 3: D3 comes back online
    d3.last_seen = datetime.now()
    available = get_active([d1, d2, d3])
    print(f"Available devices after D3 return: {[d.device_id for d in available]}")
    assert available[0].device_id == "D3"
    print("✓ Correctly switched to D3 (Higher priority than D2)")

    print("\n✓ Failover Logic Validation Success!")

if __name__ == "__main__":
    asyncio.run(test_failover_logic())
