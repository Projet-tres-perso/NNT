import sys
import os

# Base directory for the project
base_dir = "/Users/macbookair/Documents/Proj/NNT/sms-nat-project/gateway/src"
sys.path.insert(0, base_dir)

# Mocking the imports that cause relative import errors
import types

# Create mock modules to satisfy the relative imports in nat_engine.py
# This is a hacky but quick way to test the logic without refactoring the whole package structure for a test
def mock_relative_imports():
    # Helper to create a fake module
    def create_fake_module(name):
        m = types.ModuleType(name)
        sys.modules[name] = m
        return m

    # Mock gateway.src.database.database
    db_mod = create_fake_module("database.database")
    db_mod.DatabaseManager = type("DatabaseManager", (), {"__init__": lambda *args, **kwargs: None})
    db_mod.NATManager = type("NATManager", (), {"__init__": lambda *args, **kwargs: None})
    db_mod.SMSLogManager = type("SMSLogManager", (), {"__init__": lambda *args, **kwargs: None})
    
    # Mock gateway.src.database.models
    models_mod = create_fake_module("database.models")
    models_mod.User = type("User", (), {})
    models_mod.ApiKey = type("ApiKey", (), {})
    models_mod.NATEntry = type("NATEntry", (), {})
    models_mod.NATState = type("NATState", (), {"ACTIVE": type("A", (), {"value": "active"})})
    
    # Mock gateway.src.utils.validators
    validators_mod = create_fake_module("utils.validators")
    validators_mod.validate_msisdn = lambda x: True
    validators_mod.validate_device_id = lambda x: True

mock_relative_imports()

# Now we can import NATEngine
try:
    from core.nat_engine import NATEngine
except ImportError as e:
    print(f"Import Error: {e}")
    sys.exit(1)

def test_stealth_tagging():
    print("--- Testing Stealth Tagging ---")
    engine = NATEngine(db_manager=None)
    
    original_msg = "Hello World!"
    nat_id = "ABCD1234"
    
    # 1. Create stealth tag
    tag = engine.create_nat_tag(nat_id, invisible=True)
    tagged_msg = f"{original_msg}{tag}"
    
    print(f"Original: '{original_msg}'")
    # Note: printing tagged_msg might show nothing extra visually, which is the point
    print(f"Tagged content: {repr(tagged_msg)}")
    print(f"Lengths: Original={len(original_msg)}, Tagged={len(tagged_msg)}")
    
    if len(tagged_msg) <= len(original_msg):
         raise ValueError("Tagged message should be longer than original")
    
    # 2. Extract tag
    extracted_id, clean_msg = engine.extract_nat_tag(tagged_msg)
    
    print(f"Extracted ID: {extracted_id}")
    print(f"Clean Message: '{clean_msg}'")
    
    if extracted_id != nat_id:
        raise ValueError(f"Extracted ID {extracted_id} does not match {nat_id}")
    
    if clean_msg != original_msg:
        raise ValueError(f"Clean message '{clean_msg}' match original '{original_msg}'")
        
    print("✓ Stealth Tagging Success!")

if __name__ == "__main__":
    test_stealth_tagging()
