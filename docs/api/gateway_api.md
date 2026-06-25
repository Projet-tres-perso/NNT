# SMS-NAT Gateway — API Reference

Base URL: `http://<gateway_ip>:<port>` (port par défaut : **8080**)

## Authentification

Deux méthodes acceptées sur les endpoints protégés :

| Méthode | Header |
|---|---|
| Bearer Token (session web) | `Authorization: Bearer <token>` |
| Clé API | `X-API-Key: <api_key>` |

---

## 🔑 Auth & Utilisateurs

### Login
`POST /auth/login`

```bash
curl -X POST http://localhost:8080/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "admin"}'
```
```json
{
  "access_token": "abc123...",
  "token_type": "bearer",
  "username": "admin",
  "role": "admin"
}
```

---

### Profil courant
`GET /auth/me` 🔒

```bash
curl http://localhost:8080/auth/me \
  -H "Authorization: Bearer abc123..."
```
```json
{
  "id": 1,
  "username": "admin",
  "role": "admin",
  "is_active": true,
  "sms_limit": -1,
  "sms_sent_count": 42,
  "created_at": "2026-01-01T00:00:00"
}
```

---

### Changer le mot de passe
`POST /auth/change-password` 🔒

```bash
curl -X POST http://localhost:8080/auth/change-password \
  -H "Authorization: Bearer abc123..." \
  -H "Content-Type: application/json" \
  -d '{"old_password": "admin", "new_password": "nouveauMotDePasse"}'
```
```json
{ "success": true, "message": "Mot de passe modifié" }
```

---

### Créer un utilisateur *(admin)*
`POST /auth/register` 🔒👑

```bash
curl -X POST http://localhost:8080/auth/register \
  -H "Authorization: Bearer abc123..." \
  -H "Content-Type: application/json" \
  -d '{"username": "bob", "password": "secret", "role": "user", "sms_limit": 100}'
```
```json
{
  "id": 2,
  "username": "bob",
  "role": "user",
  "is_active": true,
  "sms_limit": 100,
  "sms_sent_count": 0,
  "created_at": "2026-03-08T17:00:00"
}
```

---

### Lister les clés API
`GET /auth/keys` 🔒

```bash
curl http://localhost:8080/auth/keys \
  -H "Authorization: Bearer abc123..."
```
```json
[
  {
    "id": 1,
    "key": "nat_AbCdEf...",
    "name": "mon-script",
    "sms_limit": -1,
    "sms_sent_count": 5,
    "created_at": "2026-03-01T10:00:00",
    "last_used": "2026-03-08T12:30:00",
    "message_format": null
  }
]
```

---

### Créer une clé API
`POST /auth/keys` 🔒

```bash
curl -X POST http://localhost:8080/auth/keys \
  -H "Authorization: Bearer abc123..." \
  -H "Content-Type: application/json" \
  -d '{"name": "mon-script", "sms_limit": -1, "message_format": null}'
```
```json
{
  "id": 2,
  "key": "nat_XyZ789...",
  "name": "mon-script",
  "sms_limit": -1,
  "sms_sent_count": 0,
  "created_at": "2026-03-08T17:00:00",
  "last_used": null,
  "message_format": null
}
```

---

### Révoquer une clé API
`DELETE /auth/keys/{key_id}` 🔒

```bash
curl -X DELETE http://localhost:8080/auth/keys/2 \
  -H "Authorization: Bearer abc123..."
```
```json
{ "success": true, "message": "Clé révoquée" }
```

---

## 👥 Administration utilisateurs *(admin)*

### Lister tous les utilisateurs
`GET /admin/users` 🔒👑

```bash
curl http://localhost:8080/admin/users \
  -H "Authorization: Bearer abc123..."
```
```json
[
  { "id": 1, "username": "admin", "role": "admin", "is_active": true, "sms_limit": -1, "sms_sent_count": 42, "created_at": "..." },
  { "id": 2, "username": "bob",   "role": "user",  "is_active": true, "sms_limit": 100, "sms_sent_count": 7, "created_at": "..." }
]
```

---

### Modifier un utilisateur
`PUT /admin/users/{user_id}` 🔒👑

```bash
curl -X PUT http://localhost:8080/admin/users/2 \
  -H "Authorization: Bearer abc123..." \
  -H "Content-Type: application/json" \
  -d '{"sms_limit": 500, "is_active": false}'
```
```json
{ "id": 2, "username": "bob", "role": "user", "is_active": false, "sms_limit": 500, "sms_sent_count": 7, "created_at": "..." }
```

---

### Supprimer un utilisateur
`DELETE /admin/users/{user_id}` 🔒👑

```bash
curl -X DELETE http://localhost:8080/admin/users/2 \
  -H "Authorization: Bearer abc123..."
```
```json
{ "success": true }
```

---

## 📡 Gestion des appareils

### Enregistrer un appareil
`POST /devices/register`

```bash
curl -X POST http://localhost:8080/devices/register \
  -H "Content-Type: application/json" \
  -d '{"device_id": "client-001", "device_name": "Mon Laptop", "access_type": "wifi"}'
```
```json
{
  "success": true,
  "device_id": "client-001",
  "auth_token": "token_device_xyz..."
}
```

---

### Lister les appareils actifs
`GET /devices`

```bash
curl http://localhost:8080/devices
```
```json
[
  {
    "device_id": "client-001",
    "device_name": "Mon Laptop",
    "access_type": "wifi",
    "is_active": true,
    "last_seen": "2026-03-08T17:00:00",
    "created_at": "2026-03-01T10:00:00"
  }
]
```

---

### Récupérer les messages d'un appareil
`GET /devices/{device_id}/messages` 🔒

Récupère et **vide** la file des SMS entrants en attente.

```bash
curl http://localhost:8080/devices/client-001/messages \
  -H "Authorization: Bearer token_device_xyz..."
```
```json
[
  {
    "success": true,
    "device_id": "client-001",
    "clean_message": "Bonjour !",
    "nat_id": "AB12CD34",
    "should_forward": true,
    "message": "SMS entrant prêt pour récupération"
  }
]
```

---

## 📨 Opérations SMS

### Envoyer un SMS (SNAT)
`POST /sms/outbound` 🔒

Avec Bearer Token :
```bash
curl -X POST http://localhost:8080/sms/outbound \
  -H "Authorization: Bearer abc123..." \
  -H "Content-Type: application/json" \
  -d '{
    "device_id": "client-001",
    "dest_msisdn": "+33612345678",
    "message": "Hello World",
    "access_type": "wifi",
    "ttl_seconds": 300
  }'
```

Avec clé API :
```bash
curl -X POST http://localhost:8080/sms/outbound \
  -H "X-API-Key: nat_XyZ789..." \
  -H "Content-Type: application/json" \
  -d '{"device_id": "script-bot", "dest_msisdn": "+33612345678", "message": "Alerte système", "access_type": "wifi"}'
```
```json
{
  "success": true,
  "nat_id": "AB12CD34",
  "tagged_message": "[AB12CD34] Hello World",
  "public_msisdn": "+33700000000"
}
```

---

### SMS entrant (DNAT) — appelé par l'Android
`POST /sms/inbound`

```bash
curl -X POST http://localhost:8080/sms/inbound \
  -H "Content-Type: application/json" \
  -d '{
    "from_msisdn": "+33699999999",
    "to_msisdn": "+33700000000",
    "message": "[AB12CD34] Réponse de destination"
  }'
```
```json
{
  "success": true,
  "device_id": "client-001",
  "clean_message": "Réponse de destination",
  "nat_id": "AB12CD34",
  "should_forward": true,
  "message": "SMS entrant traité avec succès"
}
```

---

## 🔄 Intégration Android

### Heartbeat
`POST /android/heartbeat`

```bash
curl -X POST http://localhost:8080/android/heartbeat \
  -H "Content-Type: application/json" \
  -d '{"android_id": "uuid-abc", "host_ip": "192.168.1.15", "port": 8081, "battery_level": 85}'
```
```json
{ "success": true, "message": "Heartbeat reçu et hôte mis à jour", "gateway_ip": "192.168.1.15" }
```

---

### Statut Android
`POST /android/status`

```bash
curl -X POST http://localhost:8080/android/status \
  -H "Content-Type: application/json" \
  -d '{"android_id": "uuid-abc", "public_msisdn": "+33700000000", "sms_capability": true, "battery_level": 80}'
```
```json
{
  "success": true,
  "gateway_id": "sms-nat-gateway-001",
  "pending_outbound": [],
  "message": "Statut récupéré avec succès"
}
```

---

### Rapport de livraison
`POST /android/delivery-report`

```bash
curl -X POST http://localhost:8080/android/delivery-report \
  -H "Content-Type: application/json" \
  -d '{"nat_id": "AB12CD34", "status": "delivered", "delivered_at": "2026-03-08T17:05:00"}'
```
```json
{ "success": true, "message": "Rapport de livraison enregistré" }
```

---

## 🛠 Système & Monitoring

### Santé
`GET /health`

```bash
curl http://localhost:8080/health
```
```json
{ "status": "healthy", "timestamp": "2026-03-08T17:00:00" }
```

---

### Statut Gateway
`GET /status`

Sans auth (infos de base) :
```bash
curl http://localhost:8080/status
```
```json
{ "gateway_id": "sms-nat-gateway-001", "version": "1.0.0", "uptime_seconds": 3600 }
```

Avec auth (infos complètes) :
```bash
curl http://localhost:8080/status \
  -H "Authorization: Bearer abc123..."
```
```json
{
  "gateway_id": "sms-nat-gateway-001",
  "gateway_ip": "192.168.1.10",
  "version": "1.0.0",
  "uptime_seconds": 3600,
  "nat_stats": {
    "active_entries": 5,
    "total_devices": 3,
    "wifi_connections": 2,
    "ble_connections": 1,
    "avg_ttl_remaining": 187.4,
    "timestamp": "2026-03-08T17:00:00"
  },
  "active_devices": [...]
}
```

---

### Entrées NAT actives
`GET /nat/entries?limit=100` 🔒

```bash
curl "http://localhost:8080/nat/entries?limit=10" \
  -H "Authorization: Bearer abc123..."
```
```json
[
  {
    "nat_id": "AB12CD34",
    "device_id": "client-001",
    "access_type": "wifi",
    "dest_msisdn": "+33612345678",
    "public_msisdn": "+33700000000",
    "state": "active",
    "created_at": "2026-03-08T17:00:00",
    "expires_at": "2026-03-08T17:05:00"
  }
]
```

---

### Nettoyage NAT
`POST /nat/cleanup`

```bash
curl -X POST http://localhost:8080/nat/cleanup
```
```json
{ "success": true, "cleaned_entries": 3, "message": "3 entrées NAT nettoyées" }
```

---

### Logs SMS
`GET /logs/sms?limit=100&device_id=<optional>` 🔒

```bash
# Tous les logs
curl "http://localhost:8080/logs/sms?limit=20" \
  -H "Authorization: Bearer abc123..."

# Filtrer par appareil
curl "http://localhost:8080/logs/sms?limit=20&device_id=client-001" \
  -H "Authorization: Bearer abc123..."
```
```json
[
  {
    "log_id": 12,
    "nat_id": "AB12CD34",
    "device_id": "client-001",
    "direction": "outbound",
    "from_msisdn": "+33700000000",
    "to_msisdn": "+33612345678",
    "status": "delivered",
    "timestamp": "2026-03-08T17:00:00"
  }
]
```

---

### Mettre à jour la configuration
`PUT /config` 🔒👑

```bash
curl -X PUT http://localhost:8080/config \
  -H "Authorization: Bearer abc123..." \
  -H "Content-Type: application/json" \
  -d '{"nat_default_ttl": 600, "android_timeout": 30}'
```
```json
{ "success": true, "message": "Configuration mise à jour" }
```

---

## Légende

| Icône | Signification |
|---|---|
| 🔒 | Authentification requise (Bearer Token ou X-API-Key) |
| 👑 | Rôle `admin` requis |
