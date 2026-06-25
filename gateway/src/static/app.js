const API_BASE = ""; // Same origin

async function updateStatus() {
    try {
        const response = await fetch(`${API_BASE}/status`);
        if (!response.ok) throw new Error('API offline');
        const data = await response.json();

        document.getElementById('stat-active').textContent = data.nat_stats.active_entries;
        document.getElementById('stat-devices').textContent = data.active_devices.length;
        document.getElementById('stat-ttl').textContent = `${Math.round(data.nat_stats.avg_ttl_remaining)}s`;
        if (data.gateway_ip) {
            document.getElementById('gateway-ip').textContent = `HOST: ${data.gateway_ip}`;
        }

        // Update progress bar (max 100 sessions for visualization)
        const percent = Math.min((data.nat_stats.active_entries / 100) * 100, 100);
        document.getElementById('active-progress').style.width = `${percent}%`;

        updateNatTable();
        updateLogs();

        document.getElementById('status-badge').textContent = "ONLINE";
        document.getElementById('status-badge').style.borderColor = "#00f3ff";
    } catch (error) {
        console.error('Update failure:', error);
        document.getElementById('status-badge').textContent = "OFFLINE";
        document.getElementById('status-badge').style.borderColor = "#ff0000";
    }
}

async function updateNatTable() {
    try {
        const response = await fetch(`${API_BASE}/nat/entries`);
        const entries = await response.json();
        const tbody = document.querySelector('#nat-table tbody');
        tbody.innerHTML = '';

        entries.forEach(entry => {
            const row = document.createElement('tr');
            const expiry = Math.round((new Date(entry.expires_at) - new Date()) / 1000);

            row.innerHTML = `
                <td class="neon-text">${entry.nat_id}</td>
                <td>${entry.device_id}</td>
                <td>${entry.dest_msisdn}</td>
                <td><span class="badge">${entry.state}</span></td>
                <td>${expiry}s</td>
            `;
            tbody.appendChild(row);
        });
    } catch (e) { console.error(e); }
}

async function updateLogs() {
    try {
        const response = await fetch(`${API_BASE}/logs/sms?limit=20`);
        const logs = await response.json();
        const container = document.getElementById('sms-logs');
        container.innerHTML = '';

        logs.forEach(log => {
            const div = document.createElement('div');
            div.className = `log-entry ${log.direction}`;
            const time = new Date(log.timestamp).toLocaleTimeString();

            div.innerHTML = `
                <span class="log-time">[${time}]</span>
                <span class="log-meta">${log.direction.toUpperCase()} | ${log.nat_id || 'NO-NAT'}</span>
                <span class="log-msg">From: ${log.from_msisdn} To: ${log.to_msisdn}</span>
                <span class="badge" style="margin-top:5px; font-size:0.7rem">${log.status}</span>
            `;
            container.appendChild(div);
        });
    } catch (e) { console.error(e); }
}

// Initial pull
updateStatus();

// Refresh button
document.getElementById('refresh-nat').addEventListener('click', updateStatus);

// Auto-refresh every 5 seconds
setInterval(updateStatus, 5000);
