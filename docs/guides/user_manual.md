# SMS-NAT User Manual

## 📱 Android Application

The SMS-NAT Android application acts as the physical gateway to the cellular network.

### 1. Installation & Setup
1.  **Install the APK** on your Android device.
2.  **Permissions**: On first launch, grant the following permissions when prompted:
    *   **SMS**: To send and receive messages.
    *   **Phone State**: To read SIM card information.
    *   **Default SMS App**: **Crucial!** You must accept the prompt to make SMS-NAT the default SMS app. This ensures reliable background operation.
3.  **Gateway Configuration**:
    *   Enter the IP address of your Gateway server (e.g., `http://192.168.1.50:8081`).
    *   Click **SAVE**.
4.  **Connection**:
    *   Click **CONNECT** to test the link.
    *   **Status Indicators**:
        *   🟢 **CONNECTED**: The app is online and communicating with the Gateway.
        *   🔴 **DISCONNECTED**: Connection lost. The app will auto-retry.

### 2. Features
*   **Heartbeat**: The app automatically sends a "heartbeat" every 30 seconds to update its IP address on the Gateway.
*   **Dual SIM**: Use the dropdown menu to select which SIM card to use for sending SMS.
*   **Background Service**: A persistent notification ("SMS Gateway Active") ensures the app runs 24/7 without being killed by Android.

---

## 💻 Web Client (Client.html)

The Web Client allows devices on your local network to send SMS messages via the Gateway.

### 1. Access
Open `client.html` in your web browser.

### 2. Registration
*   On first load, the client automatically generates a **Device ID** and registers with the Gateway.
*   Status Badge:
    *   **ONLINE (Cyan)**: Connected to Gateway.
    *   **OFFLINE (Red)**: Gateway unreachable.

### 3. Sending SMS
1.  **Destination**: Enter the phone number (e.g., `+33612345678`).
2.  **Message**: Type your text.
3.  **Send**: Click **SEND SMS**.
4.  **Feedback**: You will receive a confirmation alert with the **NAT ID** (e.g., `ABC12345`).

### 4. History
*   The client keeps a local history of sent messages.
*   Each sent message shows the status and assigned NAT ID.
