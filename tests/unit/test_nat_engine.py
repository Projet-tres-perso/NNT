"""
Tests unitaires pour le moteur NAT SMS-NAT
"""
import pytest
import tempfile
import os
from datetime import datetime, timedelta

# Import du code à tester
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../gateway'))

from src.database.database import DatabaseManager, NATManager
from src.database.models import NATState
from src.core.nat_engine import NATEngine, NATValidator
from src.utils.validators import (
    validate_msisdn, validate_device_id, validate_nat_id,
    ValidationError, validate_msisdn_or_raise
)

class TestValidators:
    """Tests pour les fonctions de validation"""
    
    def test_validate_msisdn_valid(self):
        """Test validation MSISDN valides"""
        valid_numbers = [
            "+33123456789",
            "33123456789", 
            "+1234567890",
            "1234567890",
            "+861234567890123"
        ]
        
        for number in valid_numbers:
            assert validate_msisdn(number), f"Numéro valide rejeté: {number}"
    
    def test_validate_msisdn_invalid(self):
        """Test validation MSISDN invalides"""
        invalid_numbers = [
            "",
            "0123456789",  # Commence par 0
            "+0123456789", # Commence par 0
            "123",         # Trop court
            "+1234567890123456789",  # Trop long
            "abc123456789",  # Caractères non numériques
            "+abc123456789"
        ]
        
        for number in invalid_numbers:
            assert not validate_msisdn(number), f"Numéro invalide accepté: {number}"
    
    def test_validate_device_id_valid(self):
        """Test validation Device ID valides"""
        valid_ids = [
            "device_001",
            "smartphone-123",
            "LAPTOP_2023",
            "test_device",
            "a" * 64  # Longueur max
        ]
        
        for device_id in valid_ids:
            assert validate_device_id(device_id), f"Device ID valide rejeté: {device_id}"
    
    def test_validate_device_id_invalid(self):
        """Test validation Device ID invalides"""
        invalid_ids = [
            "",
            "ab",  # Trop court
            "a" * 65,  # Trop long
            "device with spaces",
            "device@email.com",  # Caractères spéciaux
            "device.001"  # Point non autorisé
        ]
        
        for device_id in invalid_ids:
            assert not validate_device_id(device_id), f"Device ID invalide accepté: {device_id}"
    
    def test_validate_nat_id(self):
        """Test validation NAT ID"""
        valid_ids = ["ABCD1234", "12345678", "AAAAAAAA"]
        invalid_ids = ["abcd1234", "ABCD123", "ABCD12345", "ABCD-123"]
        
        for nat_id in valid_ids:
            assert validate_nat_id(nat_id), f"NAT ID valide rejeté: {nat_id}"
            
        for nat_id in invalid_ids:
            assert not validate_nat_id(nat_id), f"NAT ID invalide accepté: {nat_id}"
    
    def test_validation_with_exceptions(self):
        """Test validation avec exceptions"""
        with pytest.raises(ValidationError):
            validate_msisdn_or_raise("invalid")

class TestNATEngine:
    """Tests pour le moteur NAT"""
    
    @pytest.fixture
    def temp_db(self):
        """Fixture pour base de données temporaire"""
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        temp_file.close()
        
        db_manager = DatabaseManager(temp_file.name)
        yield db_manager
        
        # Cleanup
        os.unlink(temp_file.name)
    
    @pytest.fixture
    def nat_engine(self, temp_db):
        """Fixture pour moteur NAT avec DB temporaire"""
        return NATEngine(temp_db, nat_id_length=8, default_ttl=300)
    
    def test_generate_nat_id(self, nat_engine):
        """Test génération NAT ID"""
        nat_id = nat_engine.generate_nat_id()
        
        assert len(nat_id) == 8
        assert validate_nat_id(nat_id)
        
        # Test unicité
        nat_id2 = nat_engine.generate_nat_id()
        assert nat_id != nat_id2
    
    def test_create_extract_nat_tag(self, nat_engine):
        """Test création et extraction des tags NAT"""
        nat_id = "ABCD1234"
        tag = nat_engine.create_nat_tag(nat_id)
        
        assert tag == "[NAT:ABCD1234]"
        
        # Test extraction
        message = "Hello world [NAT:ABCD1234]"
        extracted_id, clean_message = nat_engine.extract_nat_tag(message)
        
        assert extracted_id == nat_id
        assert clean_message == "Hello world"
        
        # Test sans tag
        message_no_tag = "Hello world"
        extracted_id, clean_message = nat_engine.extract_nat_tag(message_no_tag)
        
        assert extracted_id is None
        assert clean_message == message_no_tag
    
    def test_snat_outbound_new_entry(self, nat_engine):
        """Test SNAT pour nouveau SMS sortant"""
        device_id = "smartphone_001"
        dest_msisdn = "+33123456789"
        public_msisdn = "+33987654321"
        message = "Test message"
        
        nat_id, tagged_message, returned_public = nat_engine.snat_outbound(
            device_id, dest_msisdn, public_msisdn, message
        )
        
        assert validate_nat_id(nat_id)
        assert f"[NAT:{nat_id}]" in tagged_message
        assert message in tagged_message
        assert returned_public == public_msisdn
        
        # Vérifier l'entrée dans la DB
        nat_entry = nat_engine.nat_manager.get_nat_entry(nat_id)
        assert nat_entry is not None
        assert nat_entry.device_id == device_id
        assert nat_entry.dest_msisdn == dest_msisdn
        assert nat_entry.public_msisdn == public_msisdn
        assert nat_entry.state == NATState.ACTIVE.value
    
    def test_snat_outbound_reuse_existing(self, nat_engine):
        """Test SNAT réutilisation d'entrée existante"""
        device_id = "smartphone_001"
        dest_msisdn = "+33123456789"
        public_msisdn = "+33987654321"
        message1 = "First message"
        message2 = "Second message"
        
        # Premier SMS
        nat_id1, _, _ = nat_engine.snat_outbound(
            device_id, dest_msisdn, public_msisdn, message1
        )
        
        # Deuxième SMS vers la même destination
        nat_id2, tagged_message2, _ = nat_engine.snat_outbound(
            device_id, dest_msisdn, public_msisdn, message2
        )
        
        # Doit réutiliser le même NAT ID
        assert nat_id1 == nat_id2
        assert message2 in tagged_message2
        assert f"[NAT:{nat_id1}]" in tagged_message2
    
    def test_dnat_inbound_success(self, nat_engine):
        """Test DNAT pour SMS entrant valide"""
        device_id = "smartphone_001"
        dest_msisdn = "+33123456789"
        public_msisdn = "+33987654321"
        
        # Créer d'abord une entrée SNAT
        nat_id, _, _ = nat_engine.snat_outbound(
            device_id, dest_msisdn, public_msisdn, "outbound test"
        )
        
        # Simuler un SMS entrant avec tag
        inbound_message = f"Reply message [NAT:{nat_id}]"
        
        result_device_id, clean_message, result_nat_id = nat_engine.dnat_inbound(
            dest_msisdn, public_msisdn, inbound_message
        )
        
        assert result_device_id == device_id
        assert clean_message == "Reply message"
        assert result_nat_id == nat_id
    
    def test_dnat_inbound_no_tag(self, nat_engine):
        """Test DNAT pour SMS sans tag"""
        from_msisdn = "+33123456789"
        to_msisdn = "+33987654321"
        message = "Message without tag"
        
        result_device_id, clean_message, nat_id = nat_engine.dnat_inbound(
            from_msisdn, to_msisdn, message
        )
        
        assert result_device_id is None
        assert clean_message == message
        assert nat_id is None
    
    def test_dnat_inbound_nonexistent_nat(self, nat_engine):
        """Test DNAT avec NAT ID inexistant"""
        from_msisdn = "+33123456789"
        to_msisdn = "+33987654321"
        message = "Message [NAT:NONEXIST]"
        
        result_device_id, clean_message, nat_id = nat_engine.dnat_inbound(
            from_msisdn, to_msisdn, message
        )
        
        assert result_device_id is None
        assert clean_message == "Message"
        assert nat_id == "NONEXIST"
    
    def test_nat_stats(self, nat_engine):
        """Test statistiques NAT"""
        # Créer quelques entrées
        nat_engine.snat_outbound("device1", "+33111111111", "+33999999999", "msg1")
        nat_engine.snat_outbound("device2", "+33222222222", "+33999999999", "msg2", "ble")
        
        stats = nat_engine.get_nat_stats()
        
        assert stats["active_entries"] == 2
        assert stats["total_devices"] == 2
        assert stats["wifi_connections"] == 1
        assert stats["ble_connections"] == 1
        assert stats["avg_ttl_remaining"] > 0
    
    def test_cleanup_expired(self, nat_engine):
        """Test nettoyage des entrées expirées"""
        device_id = "test_device"
        dest_msisdn = "+33123456789"
        public_msisdn = "+33987654321"
        
        # Créer une entrée avec TTL très court
        nat_id, _, _ = nat_engine.snat_outbound(
            device_id, dest_msisdn, public_msisdn, "test", ttl_seconds=1
        )
        
        # Vérifier qu'elle est active
        nat_entry = nat_engine.nat_manager.get_nat_entry(nat_id)
        assert nat_entry.state == NATState.ACTIVE.value
        
        # Attendre l'expiration
        import time
        time.sleep(2)
        
        # Nettoyer
        cleaned_count = nat_engine.cleanup_expired()
        assert cleaned_count == 1
        
        # Vérifier l'état
        nat_entry = nat_engine.nat_manager.get_nat_entry(nat_id)
        assert nat_entry.state == NATState.EXPIRED.value

class TestNATValidator:
    """Tests pour le validateur NAT"""
    
    def test_validate_snat_request_valid(self):
        """Test validation requête SNAT valide"""
        assert NATValidator.validate_snat_request(
            "device_001",
            "+33123456789",
            "+33987654321",
            "Test message"
        )
    
    def test_validate_snat_request_invalid(self):
        """Test validation requête SNAT invalide"""
        # Message trop long
        assert not NATValidator.validate_snat_request(
            "device_001",
            "+33123456789", 
            "+33987654321",
            "x" * 161
        )
        
        # Device ID invalide
        assert not NATValidator.validate_snat_request(
            "invalid device",
            "+33123456789",
            "+33987654321", 
            "Test"
        )
        
        # MSISDN invalide
        assert not NATValidator.validate_snat_request(
            "device_001",
            "invalid_msisdn",
            "+33987654321",
            "Test"
        )
    
    def test_validate_dnat_request(self):
        """Test validation requête DNAT"""
        assert NATValidator.validate_dnat_request(
            "+33123456789",
            "+33987654321",
            "Test message"
        )
        
        assert not NATValidator.validate_dnat_request(
            "invalid_msisdn",
            "+33987654321", 
            "Test"
        )

if __name__ == "__main__":
    pytest.main([__file__, "-v"])