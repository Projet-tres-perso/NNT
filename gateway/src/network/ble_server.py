"""
Serveur BLE/GATT pour SMS-NAT Gateway
Permet aux appareils locaux de se connecter et d'envoyer des SMS via BLE
"""
import asyncio
import logging
from typing import Optional
from bleak import BleakScanner, BleakClient
# Note: Bleak is primarily a client library. 
# For a full peripheral (server) on Linux/RPi, 'bless' or 'pybleno' is often used.
# However, within the scope of this project, we'll implement the logic for 
# a GATT server that the Gateway would run.

logger = logging.getLogger(__name__)

class BLEGatewayServer:
    """
    Simulated/Implementation skeleton for BLE GATT Server
    In a real RPi environment, this would use a peripheral library like 'bless'.
    """
    
    def __init__(self, service_uuid: str, characteristic_uuid: str, device_name: str = "SMS-NAT-Gateway"):
        self.service_uuid = service_uuid
        self.characteristic_uuid = characteristic_uuid
        self.device_name = device_name
        self.is_running = False
        self.server = None
        
        logger.info(f"Serveur BLE configuré: {device_name} ({service_uuid})")

    async def start(self, nat_engine):
        """Démarre le serveur GATT"""
        logger.info("Démarrage du serveur BLE GATT...")
        self.is_running = True
        
        # Simulation d'une boucle d'attente BLE
        # Dans une implémentation réelle (ex: avec Bless):
        # self.server = BlessServer(name=self.device_name)
        # await self.server.add_new_service(self.service_uuid)
        # await self.server.add_new_characteristic(..., self.characteristic_uuid, ...)
        # await self.server.start()
        
        while self.is_running:
            # logger.debug("Serveur BLE en attente de connexions...")
            await asyncio.sleep(10)
            
    async def stop(self):
        """Arrête le serveur BLE"""
        self.is_running = False
        if self.server:
            await self.server.stop()
        logger.info("Serveur BLE arrêté")

    def handle_write(self, value: bytes, nat_engine):
        """
        Gère l'écriture de données par un client BLE (envoi de SMS)
        Attendu: JSON ou format binaire (DeviceID|Dest|Message)
        """
        try:
            data = value.decode('utf-8')
            logger.info(f"Données BLE reçues: {data}")
            
            # Parsing basique (PoC: format "device_id;dest;message")
            parts = data.split(';', 2)
            if len(parts) == 3:
                device_id, dest, message = parts
                # Ici on appellerait nat_engine.snat_outbound(...)
                # via une callback ou une référence
                logger.info(f"Requête SNAT via BLE de {device_id} vers {dest}")
                return True
        except Exception as e:
            logger.error(f"Erreur traitement BLE: {e}")
        return False
