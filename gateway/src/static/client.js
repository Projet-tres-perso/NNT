const API_BASE = "";

// Generate or retrieve persistent Device ID
let DEVICE_ID = localStorage.getItem('sms_nat_device_id');
if (!DEVICE_ID) {
    DEVICE_ID = 'web-client-' + Math.random().toString(36).substr(2, 6);
    localStorage.setItem('sms_nat_device_id', DEVICE_ID);
}
document.getElementById('device-id-display').textContent = `ID: ${DEVICE_ID}`;

// DOM Elements
const destInput = document.getElementById('dest-input');
const msgInput = document.getElementById('msg-input');
const sendBtn = document.getElementById('send-btn');
const charCount = document.getElementById('char-count');
const historyFeed = document.getElementById('history-feed');
const statusBadge = document.getElementById('status-badge');

// Message Counter
msgInput.addEventListener('input', () => {
    charCount.textContent = msgInput.value.length;
});

// Check Status
// Check Status & Register
async function checkStatus() {
    try {
        const res = await fetch(`${API_BASE}/status`);
        if (res.ok) {
            statusBadge.textContent = "ONLINE";
            statusBadge.style.borderColor = "#00f3ff";

            // Check if registered, if not try to register
            if (!localStorage.getItem('sms_nat_token')) {
                await registerDevice();
            }
        } else {
            throw new Error('Offline');
        }
    } catch (e) {
        statusBadge.textContent = "OFFLINE";
        statusBadge.style.borderColor = "#ff0000";
    }
}

async function registerDevice() {
    try {
        const res = await fetch(`${API_BASE}/devices/register`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                device_id: DEVICE_ID,
                device_name: "Web Client",
                access_type: "wifi"
            })
        });
        const data = await res.json();

        if (res.ok && data.success) {
            localStorage.setItem('sms_nat_token', data.auth_token);
            console.log("Device registered successfully with token");
        } else {
            console.error("Registration failed", data);
        }
    } catch (e) {
        console.error("Registration error", e);
    }
}

setInterval(checkStatus, 5000);
checkStatus();

// Send SMS
sendBtn.addEventListener('click', async () => {
    const dest = destInput.value.trim();
    const msg = msgInput.value.trim();

    if (!dest || !msg) {
        alert("Please fill all fields");
        return;
    }

    sendBtn.disabled = true;
    sendBtn.textContent = "SENDING...";

    try {
        const token = localStorage.getItem('sms_nat_token');
        if (!token) {
            alert("Device not authenticated. Trying to register...");
            await registerDevice();
        }

        const payload = {
            device_id: DEVICE_ID,
            dest_msisdn: dest,
            message: msg,
            access_type: "wifi"
        };

        const headers = {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${token}`
        };

        const res = await fetch(`${API_BASE}/sms/outbound`, {
            method: 'POST',
            headers: headers,
            body: JSON.stringify(payload)
        });

        const data = await res.json();

        if (data.success) {
            addToHistory(dest, msg, data.nat_id, "SENT");
            msgInput.value = "";
            charCount.textContent = "0";
            alert(`SMS Sent! NAT ID: ${data.nat_id}`);
        } else {
            alert("Error: " + (data.detail || "Unknown error"));
            if (res.status === 401 || res.status === 403) {
                localStorage.removeItem('sms_nat_token');
            }
        }

    } catch (e) {
        console.error(e);
        alert("Network Error");
    } finally {
        sendBtn.disabled = false;
        sendBtn.textContent = "SEND SMS";
    }
});

// History Management
function loadHistory() {
    const history = JSON.parse(localStorage.getItem('sms_history') || '[]');
    historyFeed.innerHTML = '';
    history.reverse().forEach(item => {
        const div = document.createElement('div');
        div.className = 'history-item';
        div.innerHTML = `
            <div style="display:flex; justify-content:space-between; margin-bottom:4px;">
                <span style="color:var(--neon-cyan); font-weight:bold;">TO: ${item.dest}</span>
                <span style="color:var(--text-secondary); font-size:0.8rem;">${new Date(item.ts).toLocaleString()}</span>
            </div>
            <div style="color:var(--text-primary);">${item.msg}</div>
            <div style="margin-top:4px; font-size:0.8rem; color:var(--neon-magenta);">NAT ID: ${item.natId}</div>
        `;
        historyFeed.appendChild(div);
    });
}

function addToHistory(dest, msg, natId, status) {
    const history = JSON.parse(localStorage.getItem('sms_history') || '[]');
    history.push({
        ts: new Date().toISOString(),
        dest, msg, natId, status
    });
    // Keep last 50
    if (history.length > 50) history.shift();
    localStorage.setItem('sms_history', JSON.stringify(history));
    loadHistory();
}

document.getElementById('clear-history').addEventListener('click', () => {
    if (confirm("Clear history?")) {
        localStorage.removeItem('sms_history');
        loadHistory();
    }
});

loadHistory();
