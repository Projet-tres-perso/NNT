const API_URL = "";
let authToken = localStorage.getItem('sms_nat_token');
let currentUser = null;

// === INIT & AUTH ===
document.addEventListener('DOMContentLoaded', () => {
    // Attach login form handler
    document.getElementById('login-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        const username = document.getElementById('username').value;
        const password = document.getElementById('password').value;

        try {
            const res = await fetch(`${API_URL}/auth/login`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username, password })
            });

            if (!res.ok) throw new Error("Login failed");

            const data = await res.json();
            authToken = data.access_token;
            localStorage.setItem('sms_nat_token', authToken);
            localStorage.setItem('sms_nat_user_role', data.role);
            localStorage.setItem('sms_nat_username', data.username);

            await initApp();
        } catch (err) {
            document.getElementById('login-error').style.display = 'block';
        }
    });

    // Attach send SMS handler
    const msgInput = document.getElementById('msg-input');
    if (msgInput) {
        msgInput.addEventListener('input', () => {
            document.getElementById('char-count').textContent = msgInput.value.length;
        });
    }

    const sendBtn = document.getElementById('send-sms-btn');
    if (sendBtn) {
        sendBtn.addEventListener('click', async () => {
            const dest = document.getElementById('dest-input').value;
            const msg = msgInput.value;
            const btn = document.getElementById('send-sms-btn');

            if (!dest || !msg) return alert("Fill all fields");

            btn.textContent = "SENDING...";
            try {
                const res = await fetch(`${API_URL}/sms/outbound`, {
                    method: 'POST',
                    headers: {
                        'Authorization': `Bearer ${authToken}`,
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({
                        device_id: `web-${currentUser.username}`,
                        dest_msisdn: dest,
                        message: msg,
                        access_type: 'wifi'
                    })
                });

                const data = await res.json();

                if (res.ok) {
                    alert(`SMS Sent via NAT: ${data.nat_id}`);
                    msgInput.value = '';
                } else {
                    if (res.status === 403 && data.detail.includes("Device ID")) {
                        await registerVirtualDevice();
                        document.getElementById('send-sms-btn').click();
                    } else {
                        alert(`Error: ${data.detail}`);
                    }
                }
            } catch (e) { alert("Network Error"); }
            finally { btn.textContent = "SEND SMS"; }
        });
    }

    // Attach refresh button handler
    const refreshBtn = document.getElementById('refresh-data');
    if (refreshBtn) {
        refreshBtn.addEventListener('click', refreshDashboard);
    }

    // Attach create user form handler
    const createUserForm = document.getElementById('create-user-form');
    if (createUserForm) {
        createUserForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const username = document.getElementById('new-user-name').value;
            const password = document.getElementById('new-user-pass').value;
            const sms_limit = parseInt(document.getElementById('new-user-limit').value);

            try {
                const res = await fetch(`${API_URL}/auth/register`, {
                    method: 'POST',
                    headers: {
                        'Authorization': `Bearer ${authToken}`,
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({ username, password, sms_limit, role: 'user' })
                });
                if (res.ok) {
                    alert("User created successfully");
                    e.target.reset();
                } else {
                    const data = await res.json();
                    alert(`Error: ${data.detail}`);
                }
            } catch (e) { alert("Error creating user"); }
        });
    }

    // Attach change password form handler
    const changePassForm = document.getElementById('change-pass-form');
    if (changePassForm) {
        changePassForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const old_password = document.getElementById('old-pass').value;
            const new_password = document.getElementById('new-pass').value;
            const confirm = document.getElementById('new-pass-confirm').value;

            if (new_password !== confirm) return alert("Passwords do not match");

            try {
                const res = await fetch(`${API_URL}/auth/change-password`, {
                    method: 'POST',
                    headers: {
                        'Authorization': `Bearer ${authToken}`,
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({ old_password, new_password })
                });
                if (res.ok) {
                    alert("Password updated successfully");
                    e.target.reset();
                } else {
                    const data = await res.json();
                    alert(`Error: ${data.detail}`);
                }
            } catch (e) { alert("Error updating password"); }
        });
    }

    // Boot the app
    if (authToken) {
        initApp();
    } else {
        showLogin();
    }
});

function logout() {
    localStorage.removeItem('sms_nat_token');
    location.reload();
}

async function initApp() {
    try {
        const res = await fetch(`${API_URL}/auth/me`, {
            headers: { 'Authorization': `Bearer ${authToken}` }
        });
        if (!res.ok) {
            logout();
            return;
        }
        currentUser = await res.json();
    } catch (e) {
        console.error("Failed to fetch user profile:", e);
        logout();
        return;
    }

    document.getElementById('login-screen').classList.add('hidden');
    document.getElementById('app-container').classList.remove('hidden');

    document.getElementById('current-user-display').textContent = `USER: ${currentUser.username.toUpperCase()}`;
    document.getElementById('profile-username').textContent = currentUser.username;
    document.getElementById('profile-role').textContent = currentUser.role;
    document.getElementById('profile-role').style.borderColor = currentUser.role === 'admin' ? 'var(--neon-magenta)' : 'var(--neon-cyan)';

    if (currentUser.role !== 'admin') {
        document.getElementById('admin-tab-btn').classList.add('hidden');
    }

    initFormatSettings();

    refreshDashboard();
    setInterval(refreshDashboard, 5000);
}

function showLogin() {
    document.getElementById('login-screen').classList.remove('hidden');
    document.getElementById('app-container').classList.add('hidden');
}

function initFormatSettings() {
    const SAMPLE_MSG = 'Bonjour !';
    const SAMPLE_ID = 'AB12CD34';
    const preset = document.getElementById('format-preset');
    const custom = document.getElementById('format-custom');
    const wrap = document.getElementById('format-custom-wrap');
    const preview = document.getElementById('format-preview');
    const saveBtn = document.getElementById('save-format-btn');
    const saveMsg = document.getElementById('format-save-msg');

    // Seed UI with saved format
    const saved = currentUser.message_format;
    const presetValues = Array.from(preset.options).map(o => o.value);
    if (saved && !presetValues.includes(saved)) {
        preset.value = 'custom';
        custom.value = saved;
        wrap.style.display = 'block';
    } else if (saved) {
        preset.value = saved;
    }
    updatePreview();

    function getFormat() {
        return preset.value === 'custom' ? custom.value : preset.value;
    }

    function updatePreview() {
        const fmt = getFormat();
        if (!fmt) { preview.textContent = '(format vide)'; return; }
        if (fmt === 'invisible') {
            preview.innerHTML = `${SAMPLE_MSG}<span style="color:var(--neon-magenta); font-size:0.7rem; margin-left:10px;">[TAG INVISIBLE INJECTION]</span>`;
            return;
        }
        try {
            preview.textContent = fmt
                .replace('{message}', SAMPLE_MSG)
                .replace('{id}', SAMPLE_ID);
        } catch (e) { preview.textContent = '(format invalide)'; }
    }

    preset.addEventListener('change', () => {
        wrap.style.display = preset.value === 'custom' ? 'block' : 'none';
        updatePreview();
    });
    custom.addEventListener('input', updatePreview);

    saveBtn.addEventListener('click', async () => {
        const fmt = getFormat() || null;
        try {
            const res = await fetch(`${API_URL}/admin/users/${currentUser.id}`, {
                method: 'PUT',
                headers: {
                    'Authorization': `Bearer ${authToken}`,
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ message_format: fmt })
            });
            if (res.ok) {
                currentUser.message_format = fmt;
                saveMsg.style.display = 'block';
                setTimeout(() => saveMsg.style.display = 'none', 2500);
            } else {
                const d = await res.json();
                alert(`Erreur: ${d.detail}`);
            }
        } catch (e) { alert('Erreur réseau'); }
    });
}

// === TABS ===
window.switchTab = (tabName) => {
    document.querySelectorAll('.nav-tab').forEach(b => b.classList.remove('active'));
    event.target.classList.add('active');

    document.querySelectorAll('main').forEach(m => m.classList.add('hidden'));
    document.getElementById(`tab-${tabName}`).classList.remove('hidden');

    if (tabName === 'admin') loadAdminData();
    if (tabName === 'stats') loadStats();
};

// === DASHBOARD ===
async function refreshDashboard() {
    if (document.getElementById('tab-dashboard').classList.contains('hidden')) return;

    try {
        const headers = { 'Authorization': `Bearer ${authToken}` };

        // 1. Status
        const statusRes = await fetch(`${API_URL}/status`, { headers });
        if (statusRes.ok) {
            const data = await statusRes.json();
            if (data.gateway_ip) {
                document.getElementById('platform-ip-display').textContent = `IP: ${data.gateway_ip}`;
            }
            document.getElementById('stat-active').textContent = data.nat_stats.active_entries;
            document.getElementById('stat-devices').textContent = data.active_devices.length;
            document.getElementById('stat-ttl').textContent = `${Math.round(data.nat_stats.avg_ttl_remaining)}s`;

            const pct = Math.min((data.nat_stats.active_entries / 100) * 100, 100);
            document.getElementById('active-progress').style.width = `${pct}%`;

            // Populate Gateways Table
            const gTbody = document.querySelector('#gateways-table tbody');
            if (gTbody) {
                gTbody.innerHTML = '';
                data.active_devices.forEach(d => {
                    const tr = document.createElement('tr');
                    const batColor = d.battery_level < 20 ? '#ff4444' : (d.battery_level < 50 ? '#ffbb33' : '#00C851');
                    tr.innerHTML = `
                        <td class="neon-text">${d.device_id.substring(0, 12)}...</td>
                        <td><span class="badge" style="background:rgba(0,243,255,0.1)">PRIO ${d.priority}</span></td>
                        <td style="color:${batColor}">${d.battery_level || '??'}%</td>
                        <td>${new Date(d.last_seen).toLocaleTimeString()}</td>
                        <td><span class="badge" style="background:#00C851">ONLINE</span></td>
                    `;
                    gTbody.appendChild(tr);
                });
            }
        } else if (statusRes.status === 401) logout();

        // 2. NAT Entries
        const natRes = await fetch(`${API_URL}/nat/entries`, { headers });
        if (natRes.ok) {
            const entries = await natRes.json();
            const tbody = document.querySelector('#nat-table tbody');
            tbody.innerHTML = '';
            entries.forEach(e => {
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td class="neon-text">${e.nat_id}</td>
                    <td>${e.device_id}</td>
                    <td>${e.dest_msisdn}</td>
                    <td><span class="badge">${e.state}</span></td>
                    <td>${Math.round((new Date(e.expires_at) - new Date()) / 1000)}s</td>
                `;
                tbody.appendChild(tr);
            });
        }

        // 3. Logs
        const logsRes = await fetch(`${API_URL}/logs/sms?limit=10`, { headers });
        if (logsRes.ok) {
            const logs = await logsRes.json();
            const div = document.getElementById('sms-logs');
            div.innerHTML = '';
            logs.forEach(l => {
                const el = document.createElement('div');
                el.className = `log-entry ${l.direction}`;
                el.innerHTML = `
                    <span class="log-time">[${new Date(l.timestamp).toLocaleTimeString()}]</span>
                    <span class="log-meta">${l.direction.toUpperCase()}</span>
                    <span>${l.from_msisdn} ➜ ${l.to_msisdn}</span>
                    <span class="badge" style="font-size:0.7rem">${l.status}</span>
                `;
                div.appendChild(el);
            });
        }
    } catch (e) { console.error("Refresh error", e); }
}

// === ADMIN & USERS ===
async function loadAdminData() {
    if (currentUser.role !== 'admin') return;
    loadAdminKeys();
    loadAdminUsers();
}

async function loadAdminUsers() {
    try {
        const res = await fetch(`${API_URL}/admin/users`, {
            headers: { 'Authorization': `Bearer ${authToken}` }
        });
        const users = await res.json();
        const tbodyStats = document.querySelector('#user-stats-table tbody');
        const tbodyAdmin = document.querySelector('#admin-users-table tbody');

        if (tbodyStats) tbodyStats.innerHTML = '';
        if (tbodyAdmin) tbodyAdmin.innerHTML = '';

        let totalSent = 0;
        users.forEach(u => {
            totalSent += u.sms_sent_count;

            if (tbodyStats) {
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td>${u.username}</td>
                    <td><span class="badge" style="border-color:${u.role === 'admin' ? 'var(--neon-magenta)' : 'var(--neon-cyan)'}">${u.role}</span></td>
                    <td class="neon-text">${u.sms_sent_count}</td>
                    <td>${u.sms_limit === -1 ? '∞' : u.sms_limit}</td>
                    <td>${u.is_active ? '✅ ACTIVE' : '❌ INACTIVE'}</td>
                `;
                tbodyStats.appendChild(tr);
            }

            if (tbodyAdmin) {
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td>${u.username}</td>
                    <td><span class="badge" style="border-color:${u.role === 'admin' ? 'var(--neon-magenta)' : 'var(--neon-cyan)'}">${u.role}</span></td>
                    <td class="neon-text">${u.sms_sent_count}</td>
                    <td>${u.sms_limit === -1 ? '∞' : u.sms_limit}</td>
                    <td>
                        ${u.is_active ? '✅ ACTIVE' : '❌ INACTIVE'}
                        ${u.username !== 'admin' ? `<button class="neon-btn" style="padding:2px 5px; margin-left:10px; border-color:#ff4444; color:#ff4444;" onclick="deleteUser(${u.id})">DEL</button>` : ''}
                    </td>
                `;
                tbodyAdmin.appendChild(tr);
            }
        });
        const totalEl = document.getElementById('total-sms-sent');
        if (totalEl) totalEl.textContent = totalSent;
    } catch (e) { console.error(e); }
}

window.deleteUser = async (id) => {
    if (!confirm("Confirm user deletion?")) return;
    try {
        const res = await fetch(`${API_URL}/admin/users/${id}`, {
            method: 'DELETE',
            headers: { 'Authorization': `Bearer ${authToken}` }
        });
        if (res.ok) {
            loadAdminUsers();
        }
    } catch (e) { console.error(e); }
};

async function loadStats() {
    loadAdminUsers();
}

async function registerVirtualDevice() {
    await fetch(`${API_URL}/devices/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            device_id: `web-${currentUser.username}`,
            device_name: `Web User ${currentUser.username}`,
            access_type: 'wifi'
        })
    });
}

// === ADMIN KEYS ===
async function loadAdminKeys() {
    if (currentUser.role !== 'admin') return;

    try {
        const res = await fetch(`${API_URL}/auth/keys`, {
            headers: { 'Authorization': `Bearer ${authToken}` }
        });
        const keys = await res.json();
        const list = document.getElementById('keys-list');
        list.innerHTML = '';

        keys.forEach(k => {
            const div = document.createElement('div');
            div.className = 'key-item';
            div.innerHTML = `
                <div>
                    <strong>${k.name}</strong>
                    <div class="key-code">${k.key}</div>
                </div>
                <button class="neon-btn" style="border-color: #ff4444; color: #ff4444;" onclick="revokeKey(${k.id})">REVOKE</button>
            `;
            list.appendChild(div);
        });
    } catch (e) { console.error(e); }
}

window.createApiKey = async () => {
    const name = document.getElementById('new-key-name').value;
    if (!name) return;

    await fetch(`${API_URL}/auth/keys`, {
        method: 'POST',
        headers: {
            'Authorization': `Bearer ${authToken}`,
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({
            name,
            sms_limit: -1,
            message_format: null
        })
    });
    document.getElementById('new-key-name').value = '';
    loadAdminKeys();
};

window.revokeKey = async (id) => {
    if (!confirm("Revoke this key?")) return;
    await fetch(`${API_URL}/auth/keys/${id}`, {
        method: 'DELETE',
        headers: { 'Authorization': `Bearer ${authToken}` }
    });
    loadAdminKeys();
};
