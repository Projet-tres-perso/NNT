const API_URL = "";
let authToken = localStorage.getItem('admin_token');
let currentUser = null;

// Init
document.addEventListener('DOMContentLoaded', () => {
    if (authToken) {
        showDashboard();
    }
});

// Login
document.getElementById('login-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const username = document.getElementById('username').value;
    const password = document.getElementById('password').value;
    const errorMsg = document.getElementById('login-error');

    try {
        const response = await fetch(`${API_URL}/auth/login`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, password })
        });

        if (!response.ok) throw new Error('Identifiants invalides');

        const data = await response.json();
        authToken = data.access_token;
        localStorage.setItem('admin_token', authToken);
        currentUser = data.username;
        showDashboard();

    } catch (err) {
        errorMsg.textContent = err.message;
    }
});

function logout() {
    authToken = null;
    localStorage.removeItem('admin_token');
    document.getElementById('login-section').classList.remove('hidden');
    document.getElementById('dashboard-section').classList.add('hidden');
}

function showDashboard() {
    document.getElementById('login-section').classList.add('hidden');
    document.getElementById('dashboard-section').classList.remove('hidden');
    loadKeys();
    loadStats();
}

// API Keys
async function loadKeys() {
    try {
        const response = await fetch(`${API_URL}/auth/keys`, {
            headers: { 'Authorization': `Bearer ${authToken}` }
        });
        const keys = await response.json();

        const list = document.getElementById('keys-list');
        list.innerHTML = '';

        keys.forEach(key => {
            const date = new Date(key.created_at).toLocaleDateString();
            const div = document.createElement('div');
            div.className = 'key-item';
            div.innerHTML = `
                <div>
                    <strong>${key.name || 'Sans nom'}</strong><br>
                    <small>Créée le: ${date}</small><br>
                    <span class="key-code">${key.key}</span>
                </div>
                <button class="delete-btn" onclick="revokeKey(${key.id})">Révoquer</button>
            `;
            list.appendChild(div);
        });
    } catch (err) {
        console.error("Erreur chargement clés", err);
        if (err.status === 401) logout();
    }
}

async function createApiKey() {
    const nameInput = document.getElementById('new-key-name');
    const name = nameInput.value;
    if (!name) return;

    try {
        const response = await fetch(`${API_URL}/auth/keys`, {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${authToken}`,
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ name })
        });

        if (response.ok) {
            nameInput.value = '';
            loadKeys();
        }
    } catch (err) {
        alert("Erreur lors de la création");
    }
}

async function revokeKey(id) {
    if (!confirm("Voulez-vous vraiment révoquer cette clé ?")) return;

    await fetch(`${API_URL}/auth/keys/${id}`, {
        method: 'DELETE',
        headers: { 'Authorization': `Bearer ${authToken}` }
    });
    loadKeys();
}

async function loadStats() {
    const response = await fetch(`${API_URL}/status`, {
        headers: { 'Authorization': `Bearer ${authToken}` } // Optional if status is public
    });
    const data = await response.json();
    document.getElementById('stats-display').textContent = JSON.stringify(data.nat_stats, null, 2);
}
