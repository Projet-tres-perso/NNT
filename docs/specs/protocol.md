# SMS-NAT Protocol Specification

This document defines the communication protocols between the three main components of the SMS-NAT system:
1. **Internal Devices (Clients)**
2. **SMS-NAT Gateway**
3. **Android SMS App (Public Interface)**

## 1. Client <-> Gateway Communication (HTTP)

Clients interact with the Gateway API to register and send/receive SMS.

### 1.1 Device Registration
**Endpoint:** `POST /devices/register`
**Description:** Register an internal device to get an authentication token.

**Request Body:**
```json
{
  "device_id": "string (min 3 chars)",
  "device_name": "string (optional)",
  "access_type": "wifi" | "ble"
}
```

**Response (200 OK):**
```json
{
  "success": true,
  "device_id": "string",
  "auth_token": "string (JWT or Bearer)",
  "message": "string"
}
```

### 1.2 Outbound SMS (SNAT)
**Endpoint:** `POST /sms/outbound`
**Description:** Send a message from an internal device.

**Headers:**
`Authorization: Bearer <auth_token>`

**Request Body:**
```json
{
  "device_id": "string",
  "dest_msisdn": "string (+MSISDN)",
  "message": "string (max 160 chars)",
  "access_type": "wifi",
  "ttl_seconds": 300
}
```

### 1.3 Inbound SMS Fetch (Polling)
**Endpoint:** `GET /devices/{device_id}/messages`
**Description:** Fetch pending messages translated via DNAT for this device.

**Headers:**
`Authorization: Bearer <auth_token>`

**Response (200 OK):**
```json
[
  {
    "clean_message": "string",
    "nat_id": "string (8 chars)",
    "from_msisdn": "string"
  }
]
```

## 2. Gateway <-> Android Communication (HTTP)

The Android app acts as the SMS modem.

### 2.1 Forward to Android
**Endpoint:** `POST /sms/send` (on Android)
**Description:** Gateway instructs Android to send an SMS.

**Request Body:**
```json
{
  "dest_msisdn": "string",
  "message": "string (includes [NAT:ID] tag)",
  "nat_id": "string"
}
```

### 2.2 Inbound Notification
**Endpoint:** `POST /sms/inbound` (on Gateway)
**Description:** Android notifies Gateway of an incoming SMS.

**Request Body:**
```json
{
  "from_msisdn": "string",
  "to_msisdn": "string (public number)",
  "message": "string (includes [NAT:ID] tag)"
}
```

### 2.3 Status Report
**Endpoint:** `POST /android/status` (on Gateway)
**Description:** Android reports its battery/signal health.

## 3. Tagging format
All NAT sessions ARE tracked via a unique 8-character alphanumeric ID injected at the end of the SMS:
`Message content [NAT:A1B2C3D4]`
