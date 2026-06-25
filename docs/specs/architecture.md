# SMS-NAT Architecture Technical Specification

## Overview
SMS-NAT is a Gateway-based translation system for SMS, analogous to Network Address Translation (NAT) in IP networking. It allows multiple internal devices to share a single public SIM card for outgoing and incoming communication.

## System Components

```mermaid
graph TD
    subgraph "Internal Network"
        D1["Device 1 (Client)"]
        D2["Device 2 (Client)"]
    end

    subgraph "SMS-NAT Gateway (Raspberry Pi)"
        API["FastAPI Entrypoint"]
        NE["NAT Engine"]
        DB[(SQLite DB)]
        AC["Android Client"]
    end

    subgraph "Mobile Network Interface"
        AA["Android App (SMS Gateway)"]
        SIM["SIM Card"]
    end

    D1 -- HTTP/JSON --> API
    D2 -- HTTP/JSON --> API
    API -- Logic --> NE
    NE -- State --> DB
    NE -- Forward --> AC
    AC -- HTTP/JSON --> AA
    AA -- SMS --> SIM
```

## NAT Engine Logic

### SNAT (Source NAT) - Outbound
1. **Request**: Device ID and Destination Number.
2. **Identification**: Engine checks for an existing active NAT entry for the (DeviceID, DestNumber) pair.
3. **Allocation**: If none exists, a new 8-char `NAT_ID` is generated.
4. **Tagging**: The message is appended with `[NAT:ID]`.
5. **Persistence**: Entry is saved in SQLite with a TTL (default 300s).

### DNAT (Destination NAT) - Inbound
1. **Reception**: Android receives an SMS.
2. **Extraction**: Gateway extracts the `[NAT:ID]` tag from the message body.
3. **Lookup**: Engine queries the DB for the `NAT_ID`.
4. **Forwarding**: If found AND not expired, the message (minus the tag) is queued for the associated `DeviceID`.
5. **TTL Refresh**: Successful DNAT refreshes the entry's expiration timer.

## Data Models

### NATEntry
- `nat_id`: Unique 8-char primary key.
- `device_id`: Associated internal device.
- `dest_msisdn`: External recipient.
- `expires_at`: Expiration timestamp.

### SMSLog
- Audit trail of all translated messages with status (sent, delivered, failed).

## Scalability and Limitations
- **Throughput**: Limited by SMS network delivery speeds (~1 SMS/3-5s).
- **Concurrency**: Handled by FastAPI's async nature.
- **Persistence**: SQLite provides simple, robust storage for PoC requirements.
