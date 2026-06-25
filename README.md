# 📱 SMS-NAT — Passerelle de Translation NAT pour SMS

[![Python](https://img.shields.io/badge/Python-3.9%2B-blue?logo=python)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104-teal?logo=fastapi)](https://fastapi.tiangolo.com)
[![Android](https://img.shields.io/badge/Android-Kotlin-green?logo=android)](https://developer.android.com)
[![Licence](https://img.shields.io/badge/Licence-Projet%20Académique-lightgrey)](./LICENSE)

> **Système de communication d'urgence par SMS avec traversée NAT (Network Address Translation).**
>
> Permet à plusieurs appareils internes de partager un unique numéro SMS public, inspiré du NAT IP. Conçu pour les environnements à connectivité limitée et les situations de crise.

---

## 📑 Table des matières

- [🎯 Présentation](#-présentation)
- [🏗️ Architecture](#️-architecture)
- [✨ Fonctionnalités](#-fonctionnalités)
- [🛠️ Technologies](#️-technologies)
- [📁 Structure du projet](#-structure-du-projet)
- [⚙️ Prérequis](#️-prérequis)
- [🚀 Installation](#-installation)
  - [Gateway (Python)](#1-gateway-python)
  - [Client Android](#2-client-android)
- [🔧 Configuration](#-configuration)
- [📡 API Endpoints](#-api-endpoints)
- [🧪 Tests](#-tests)
- [📚 Documentation](#-documentation)
- [🗺️ Roadmap](#️-roadmap)
- [📄 Licence](#-licence)

---

## 🎯 Présentation

**SMS-NAT** est une plateforme de communication d'urgence qui implémente un mécanisme de **translation d'adresses réseau (NAT) pour les SMS**. Le principe est analogue au NAT IP :

| NAT IP | NAT SMS |
|--------|---------|
| Plusieurs machines partagent une IP publique | Plusieurs devices partagent un numéro SMS public |
| La gateway traduit `IP:port` ↔ `IP:port` | La gateway traduit `DeviceID` ↔ `NAT_ID` |
| Tables de correspondance avec TTL | Tables de correspondance avec TTL |

### Cas d'usage

- 🆘 **Services d'urgence** : maintien des communications lors de catastrophes naturelles
- 🏥 **Aide humanitaire** : coordination des équipes terrain en zones de crise
- ⛏️ **Industrie minière/pétrolière** : sites isolés sans couverture réseau fiable
- 🛡️ **Défense & sécurité** : communications discrètes et résilientes
- 📡 **Télécommunications rurales** : extension de la couverture SMS aux zones blanches

---

## 🏗️ Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                     COUCHE PRÉSENTATION                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐       │
│  │  Client Web  │  │  Dashboard   │  │   API REST       │       │
│  │  (HTML/JS)   │  │  Admin       │  │   (FastAPI)      │       │
│  └──────────────┘  └──────────────┘  └──────────────────┘       │
├──────────────────────────────────────────────────────────────────┤
│                     COUCHE MÉTIER                                │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐       │
│  │  NAT Engine  │  │  File        │  │  Sécurité        │       │
│  │  (SNAT/DNAT) │  │  d'attente   │  │  (JWT + API Key) │       │
│  └──────────────┘  └──────────────┘  └──────────────────┘       │
├──────────────────────────────────────────────────────────────────┤
│                     COUCHE RÉSEAU                                │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐       │
│  │  Android     │  │  BLE         │  │  WebSocket       │       │
│  │  Client Mgr  │  │  Server      │  │  Server          │       │
│  └──────────────┘  └──────────────┘  └──────────────────┘       │
├──────────────────────────────────────────────────────────────────┤
│                     COUCHE DONNÉES                               │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐       │
│  │  SQLite DB   │  │  File Queue  │  │  Cache           │       │
│  │  (SQLAlchemy)│  │  System      │  │  (Redis-ready)   │       │
│  └──────────────┘  └──────────────┘  └──────────────────┘       │
└──────────────────────────────────────────────────────────────────┘
```

### Flux de communication

```
┌─────────┐      HTTP/JSON      ┌──────────────┐      HTTP/JSON     ┌──────────────┐      SMS       ┌─────┐
│  Device │ ──────────────────> │   Gateway    │ ─────────────────> │   Android    │ ──────────────> │ SIM │
│  Interne│ <────────────────── │  (Python)    │ <───────────────── │   App (Kotlin)│ <────────────── │     │
└─────────┘                     └──────────────┘                    └──────────────┘                 └─────┘
     │                                │                                   │
     │  Device ID + MSG               │  SNAT: DeviceID → NAT_ID          │  SMS vers opérateur
     │  + Numéro destination          │  Tag: `[NAT:XXXXXXXX]`            │
     │                                │                                   │
     │  Clean message                 │  DNAT: NAT_ID → DeviceID          │  SMS reçu + tag NAT
     │                                │  Extraction du tag                │
```

### Algorithmes NAT

#### 🔼 SNAT (Source NAT) — Message sortant
1. Réception de la requête : `DeviceID` + `Numéro destination` + `Message`
2. Vérification de l'existence d'une entrée NAT active pour le couple `(DeviceID, Destination)`
3. Si aucune entrée → génération d'un `NAT_ID` alphanumérique de 8 caractères
4. Injection du tag `[NAT:XXXXXXXX]` dans le message (classique ou invisible)
5. Persistance en base SQLite avec TTL (300s par défaut)
6. Renvoi du message taggé au client Android pour envoi SMS

#### 🔽 DNAT (Destination NAT) — Message entrant
1. Réception d'un SMS entrant sur le numéro public
2. Extraction du tag `[NAT:XXXXXXXX]` (classique ou stéganographique)
3. Recherche de l'entrée NAT correspondante en base
4. Si trouvée et non expirée → transmission du message propre au `DeviceID` associé
5. Rafraîchissement du TTL de l'entrée NAT

---

## ✨ Fonctionnalités

### Fonctionnalités principales
- ✅ **Translation SNAT/DNAT** — Routage bidirectionnel des SMS
- ✅ **Communication Wi‑Fi / HTTP** — API REST pour les devices internes
- ✅ **Table NAT persistante** — Stockage SQLite avec SQLAlchemy ORM
- ✅ **Nettoyage automatique** — Expiration et suppression des entrées NAT obsolètes
- ✅ **Interface web** — Dashboard d'administration et client de messagerie
- ✅ **Communication BLE** — Support Bluetooth Low Energy (squelette GATT)
- ✅ **Authentification** — JWT + clés API avec limites configurables

### Fonctionnalités avancées
- 🔐 **Stealth Tagging** — Marquage invisible des messages via caractères Unicode de largeur nulle (`\u200b`, `\u200c`, `\u200d`)
- 🔄 **Multi‑Gateway** — Pool de passerelles avec basculement automatique (failover)
- 📊 **Statistiques en temps réel** — Entrées actives, TTL moyen, connexions par type
- 📝 **Audit Trail** — Journalisation complète des opérations SMS
- 🎚️ **Limites configurables** — Quotas SMS par utilisateur et par clé API

---

## 🛠️ Technologies

| Couche | Technologies |
|--------|-------------|
| **Backend API** | Python 3.9+, FastAPI, Uvicorn, Gunicorn |
| **Base de données** | SQLAlchemy ORM, SQLite (migration PostgreSQL possible) |
| **Authentification** | JWT (JSON Web Tokens), bcrypt, API Keys |
| **Temps réel** | WebSockets, Webhooks |
| **BLE** | Bleak (Linux), PySerial |
| **Frontend** | HTML5, CSS3, Vanilla JavaScript, WebSocket Client |
| **Mobile** | Kotlin, Android SDK, Android SMS API, Bluetooth LE |
| **Tests** | Pytest, Pytest-asyncio, HTTPx |

---

## 📁 Structure du projet

```
sms-nat-project/
├── gateway/                        # Passerelle centrale (Python)
│   ├── src/                        # Code source
│   │   ├── main.py                 # Point d'entrée FastAPI
│   │   ├── api/                    # Endpoints REST
│   │   │   ├── endpoints.py        # Routes API (SNAT, DNAT, stats)
│   │   │   └── models.py           # Modèles Pydantic
│   │   ├── core/                   # Moteur métier
│   │   │   ├── nat_engine.py       # Algorithmes SNAT/DNAT
│   │   │   └── security.py         # JWT, API keys, bcrypt
│   │   ├── database/               # Persistance
│   │   │   ├── database.py         # Gestionnaire SQLAlchemy
│   │   │   └── models.py           # ORM (NATEntry, User, ApiKey)
│   │   ├── network/                # Communication externe
│   │   │   ├── android_client.py   # Client HTTP vers l'app Android
│   │   │   └── ble_server.py       # Serveur BLE GATT
│   │   ├── static/                 # Interface web
│   │   │   ├── index.html          # Dashboard admin
│   │   │   ├── admin.html/js       # Panneau d'administration
│   │   │   ├── client.html/js      # Client de messagerie
│   │   │   ├── app.js, main.js     # Logique applicative
│   │   │   └── style.css           # Styles
│   │   └── utils/                  # Utilitaires
│   │       └── validators.py       # Validation (MSISDN, device ID)
│   ├── config/                     # Fichiers de configuration
│   │   ├── gateway_config.ini      # Configuration principale
│   │   └── test_config.ini         # Configuration de test
│   ├── data/                       # Base de données locale
│   │   └── sms_nat.db
│   ├── logs/                       # Logs applicatifs
│   ├── scripts/                    # Scripts utilitaires
│   ├── tests/                      # Tests spécifiques gateway
│   └── requirements.txt            # Dépendances Python
├── android/                        # Application Android (Kotlin)
│   ├── app/
│   │   └── src/main/java/com/smsnat/gateway/
│   │       ├── MainActivity.kt     # Activité principale
│   │       ├── SmsRelayService.kt  # Service relais SMS
│   │       ├── BleServer.kt        # Serveur BLE embarqué
│   │       └── WebSocketClient.kt  # Client WebSocket
│   ├── build.gradle                # Configuration Gradle
│   └── gradle/                     # Wrapper Gradle
├── docs/                           # Documentation
│   ├── specs/
│   │   ├── architecture.md         # Spécification technique
│   │   └── protocol.md             # Protocole de communication
│   ├── guides/
│   │   ├── installation.md         # Guide d'installation
│   │   └── user_manual.md          # Manuel utilisateur
│   └── api/
│       └── gateway_api.md          # Documentation API
├── scripts/                        # Scripts de maintenance
│   ├── migrate_db.py               # Migration de base de données
│   └── migrate_multi_gateway.py    # Migration multi-gateway
├── tests/                          # Tests unitaires & intégration
│   ├── unit/
│   │   └── test_nat_engine.py      # Tests du moteur NAT
│   └── integration/
│       └── test_gateway_api.py     # Tests de l'API Gateway
├── COMMERCIAL_VISION.md            # Vision commerciale & roadmap
├── README.md                       # Ce fichier
└── .gitignore                      # Fichiers exclus du versionnement
```

---

## ⚙️ Prérequis

- **Python** 3.9 ou supérieur
- **pip** (gestionnaire de paquets Python)
- **Android Studio** (pour le client mobile)
- **SQLite** 3.x (inclus avec Python)
- **Git** (pour le clonage)

---

## 🚀 Installation

### 1. Gateway (Python)

```bash
# Cloner le dépôt
git clone https://github.com/projet-tres-perso/NNT.git
cd sms-nat/gateway

# Créer un environnement virtuel
python3 -m venv venv
source venv/bin/activate    # macOS/Linux
# ou
venv\Scripts\activate       # Windows

# Installer les dépendances
pip install -r requirements.txt

# Lancer la gateway
python3 -m src.main
# Ou directement :
uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload
```

L'API est accessible sur `http://localhost:8000` et la documentation Swagger sur `http://localhost:8000/docs`.

### 2. Client Android

```bash
cd sms-nat/android

# Ouvrir avec Android Studio
# File > Open > sélectionner le dossier android/

# Compiler et déployer sur un appareil Android
# Build > Build APK(s)
```

---

## 🔧 Configuration

### Fichier principal : `gateway/config/gateway_config.ini`

```ini
[GATEWAY]
public_msisdn = +33100000000       # Numéro SMS public
log_level = INFO

[DATABASE]
db_path = data/sms_nat.db

[NAT]
nat_id_length = 8                  # Longueur des identifiants NAT
default_ttl = 300                  # TTL par défaut (secondes)
cleanup_interval = 60              # Intervalle de nettoyage (secondes)

[ANDROID]
android_host = 192.168.1.100       # IP de l'appareil Android
android_port = 8081
timeout = 30
```

### Variables d'environnement

Utilisez un fichier `.env` à la racine de `gateway/` pour les secrets :

```bash
JWT_SECRET=votre-secret-jwt
ADMIN_PASSWORD=votre-mot-de-passe-admin
```

> ⚠️ **Ne commitez jamais** le fichier `.env` — il est inclus dans le `.gitignore`.

---

## 📡 API Endpoints

### Documentation interactive

Une fois la gateway lancée, la documentation Swagger est disponible à :
```
http://localhost:8000/docs
```

### Résumé des endpoints

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| `POST` | `/api/v1/message/send` | Envoi d'un SMS (SNAT) |
| `POST` | `/api/v1/message/receive` | Réception d'un SMS (DNAT) |
| `GET` | `/api/v1/status` | Statut de la gateway |
| `GET` | `/api/v1/stats` | Statistiques NAT |
| `POST` | `/api/v1/auth/register` | Inscription utilisateur |
| `POST` | `/api/v1/auth/login` | Connexion (JWT) |
| `POST` | `/api/v1/keys/create` | Création de clé API |

### Exemple d'envoi de SMS

```bash
curl -X POST http://localhost:8000/api/v1/message/send \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -d '{
    "device_id": "device-001",
    "dest_msisdn": "+33612345678",
    "message": "Message de test"
  }'
```

### Exemple de réponse

```json
{
  "nat_id": "A1B2C3D4",
  "tagged_message": "Message de test [NAT:A1B2C3D4]",
  "public_msisdn": "+33100000000",
  "status": "snat_processed"
}
```

---

## 🧪 Tests

```bash
# Depuis la racine du projet
cd sms-nat-project

# Tests unitaires (moteur NAT)
pytest tests/unit/ -v

# Tests d'intégration (API Gateway)
pytest tests/integration/ -v

# Tous les tests
pytest tests/ -v

# Avec couverture
pytest tests/ --cov=gateway --cov-report=html
```

---

## 📚 Documentation

- 📘 [Spécification du protocole](docs/specs/protocol.md)
- 🏛️ [Architecture technique](docs/specs/architecture.md)
- 📦 [Guide d'installation](docs/guides/installation.md)
- 📖 [Manuel utilisateur](docs/guides/user_manual.md)
- 🔌 [Documentation API](docs/api/gateway_api.md)
- 💡 [Vision commerciale & Stratégie](COMMERCIAL_VISION.md)

---



---

## ⚠️ Limitations actuelles

| Limitation | Impact |
|------------|--------|
| Point de panne unique (Gateway) | Perte de service si la gateway est hors ligne |
| Monoposte Android | Un seul relais SMS supporté actuellement |
| Débit SMS limité | Environ 1 SMS / 3-5 secondes (contrainte réseau mobile) |
| SQLite | Stockage local non adapté au multi-instances |
| Sécurité de base (PoC) | Chiffrement bout-en-bout non implémenté |

---

## 📄 Licence

Projet de recherche académique — Usage éducationnel et recherche uniquement.

© Université — 2024

---

<p align="center">
  <sub>Développé dans le cadre d'un projet de recherche académique sur les systèmes de communication résilients.</sub>
</p>
