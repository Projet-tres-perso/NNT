# SMS-NAT Installation Guide

This guide provides step-by-step instructions for setting up the SMS-NAT Gateway on a Raspberry Pi and the Android SMS Interface.

## Prerequisites
- **Gateway**: Raspberry Pi 3/4/5 with Raspberry Pi OS (Lite recommended).
- **Python**: 3.9 or higher.
- **Android**: Smartphone with a SIM card (Android 8.0+).
- **Network**: Both devices must be on the same local network (Wi-Fi).

## 1. Gateway Setup (Raspberry Pi)

### 1.1 Clone and Prepare Environment
```bash
git clone <repository_url> sms-nat
cd sms-nat/gateway
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 1.2 Configuration
Edit `config/gateway_config.ini` to set your local parameters:
- `db_path`: Location for the SQLite database.
- `public_msisdn`: The phone number of the SIM in the Android phone.
- `android_host`: The local IP address of the Android phone.

### 1.3 Running the Gateway
```bash
cd gateway
python3 -m src.main
```
The API will be available at `http://<pi_ip>:8080`.

## 2. Android Setup

### 2.1 Installation
1. Open the `android/` project in Android Studio.
2. Connect your Android phone via USB.
3. Build and run the app on the device.

### 2.2 Permissions
Grant the following permissions when prompted:
- `SEND_SMS`
- `RECEIVE_SMS`
- `INTERNET` (for communication with the Gateway)

### 2.3 Configuration in App
Enter the Gateway IP address (e.g., `http://192.168.1.50:8080`) in the app's settings screen.

## 3. Verification

### 3.1 Health Check
Verify the gateway is running:
```bash
curl http://localhost:8080/health
```

### 3.2 System Status
Check connected devices and NAT stats:
```bash
curl http://localhost:8080/status
```
