/**
 * Admin Dashboard Logic
 * - Analytics tab: stats + charts
 * - Medicine Database tab: fetch, search, paginate, detail modal, add/edit/delete
 * - Users tab: fetch, search, paginate, delete
 */

(function () {
    'use strict';

    // ====================== State ======================
    let currentMedPage = 1;
    let currentUserPage = 1;
    const perPage = 20;
    let searchTimeout = null;
    let userSearchTimeout = null;
    let allMedicines = [];
    let allUsers = [];
    let usersLoaded = false;
    let confirmCallback = null;

    // ====================== DOM Ready ======================
    document.addEventListener("DOMContentLoaded", () => {
        initTabs();
        loadAnalytics();
        loadMedicines();
        initSearch();
        initModal();
        initFormModal();
        initConfirmDialog();
    });

    // ====================== TABS ======================
    function initTabs() {
        const tabs = document.querySelectorAll('.admin-tab');
        tabs.forEach(tab => {
            tab.addEventListener('click', () => {
                tabs.forEach(t => t.classList.remove('active'));
                tab.classList.add('active');

                document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
                const panel = document.getElementById(`tab-${tab.dataset.tab}`);
                if (panel) panel.classList.add('active');

                if (tab.dataset.tab === 'database' && allMedicines.length === 0) {
                    loadMedicines();
                }
                if (tab.dataset.tab === 'users' && !usersLoaded) {
                    loadUsers();
                }
            });
        });
    }

    // ====================== TOAST ======================
    function showToast(message, type = 'success') {
        const container = document.getElementById('toast-container');
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.textContent = message;
        container.appendChild(toast);
        setTimeout(() => toast.remove(), 3000);
    }

    // ====================== CONFIRM DIALOG ======================
    function initConfirmDialog() {
        document.getElementById('confirm-cancel').addEventListener('click', () => {
            document.getElementById('confirm-dialog').classList.remove('open');
            confirmCallback = null;
        });
        document.getElementById('confirm-yes').addEventListener('click', () => {
            document.getElementById('confirm-dialog').classList.remove('open');
            if (confirmCallback) confirmCallback();
            confirmCallback = null;
        });
    }

    function showConfirm(title, message, callback) {
        document.getElementById('confirm-title').textContent = title;
        document.getElementById('confirm-message').textContent = message;
        confirmCallback = callback;
        document.getElementById('confirm-dialog').classList.add('open');
    }

    // ====================== ANALYTICS ======================
    async function loadAnalytics() {
        const $loading = document.getElementById("admin-loading");
        const $content = document.getElementById("admin-content");

        try {
            const res = await fetch('/api/admin/stats');
            if (res.status === 401) {
                window.location.href = "/";
                return;
            }
            if (!res.ok) throw new Error("Failed to load stats");

            const data = await res.json();

            document.getElementById("stat-users").textContent = data.total_users;
            document.getElementById("stat-searches").textContent = data.total_searches;

            $loading.style.display = "none";
            $content.style.display = "block";

            renderSymptomsChart(data.top_symptoms);
            renderAgeChart(data.age_groups);

        } catch (err) {
            $loading.innerHTML = `<p style="color: var(--danger);">Error: ${err.message}</p>`;
        }
    }

    function renderSymptomsChart(symptoms) {
        const ctx = document.getElementById('symptomsChart').getContext('2d');
        const labels = symptoms.map(s => s.symptom);
        const data = symptoms.map(s => s.count);

        new Chart(ctx, {
            type: 'bar',
            data: {
                labels,
                datasets: [{
                    label: 'Search Frequency',
                    data,
                    backgroundColor: [
                        'rgba(13, 148, 136, 0.7)',
                        'rgba(59, 130, 246, 0.7)',
                        'rgba(245, 158, 11, 0.7)',
                        'rgba(239, 68, 68, 0.7)',
                        'rgba(139, 92, 246, 0.7)',
                    ],
                    borderRadius: 8,
                    borderSkipped: false,
                }]
            },
            options: {
                responsive: true,
                plugins: { legend: { display: false } },
                scales: {
                    y: { beginAtZero: true, grid: { color: 'rgba(0,0,0,0.04)' } },
                    x: { grid: { display: false } }
                }
            }
        });
    }

    function renderAgeChart(ageGroups) {
        const ctx = document.getElementById('ageGroupChart').getContext('2d');
        const labels = Object.keys(ageGroups);
        const data = Object.values(ageGroups);
        const colors = ['#0d9488', '#3b82f6', '#f59e0b', '#ef4444', '#8b5cf6'];

        new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels,
                datasets: [{
                    data,
                    backgroundColor: colors.slice(0, labels.length),
                    hoverOffset: 8,
                    borderWidth: 2,
                    borderColor: '#fff',
                }]
            },
            options: {
                responsive: true,
                cutout: '65%',
                plugins: { legend: { position: 'bottom' } }
            }
        });
    }

    // ====================== MEDICINE DATABASE ======================
    async function loadMedicines(query = '', page = 1) {
        currentMedPage = page;
        const container = document.getElementById('med-table-container');
        container.innerHTML = `<div style="text-align:center; padding: 40px;"><div class="spinner" style="margin: 0 auto;"></div><p>Loading medicines...</p></div>`;

        try {
            const url = `/api/admin/medicines?page=${page}&per_page=${perPage}&q=${encodeURIComponent(query)}`;
            const res = await fetch(url);
            if (res.status === 401) {
                window.location.href = "/";
                return;
            }
            if (!res.ok) throw new Error("Failed to load medicines");

            const data = await res.json();
            allMedicines = data.medicines;

            const badge = document.getElementById('db-count');
            badge.textContent = `${data.total} medicine${data.total !== 1 ? 's' : ''} found`;

            const statEl = document.getElementById('stat-medicines');
            if (statEl) statEl.textContent = data.total;

            if (data.medicines.length === 0) {
                container.innerHTML = `
                    <div class="db-empty">
                        <div class="empty-icon">💊</div>
                        <h3>No medicines found</h3>
                        <p>Try a different search term.</p>
                    </div>`;
                return;
            }

            renderMedTable(data.medicines, data);
        } catch (err) {
            container.innerHTML = `<p style="color: var(--danger); text-align:center; padding: 40px;">Error: ${err.message}</p>`;
        }
    }

    function renderMedTable(medicines, pageData) {
        const container = document.getElementById('med-table-container');

        let rows = medicines.map((med, i) => {
            const symptoms = (med.common_symptoms || []).slice(0, 3).join(', ');
            const delay = i * 0.03;
            return `
                <tr style="animation: fadeInUp 0.3s ease ${delay}s both;" onclick="window.__showMedDetail(${i})">
                    <td class="med-name-cell">${escapeHtml(med.name || 'N/A')}</td>
                    <td>${escapeHtml(med.brand_name || 'N/A')}</td>
                    <td><span class="med-type-badge">${escapeHtml(med.medicine_type || 'N/A')}</span></td>
                    <td>${escapeHtml(symptoms || 'N/A')}</td>
                    <td>${escapeHtml(med.age_group || 'N/A')}</td>
                    <td onclick="event.stopPropagation()">
                        <button class="action-btn edit" onclick="window.__editMedicine(${i})" title="Edit">✏️ Edit</button>
                        <button class="action-btn delete" onclick="window.__deleteMedicine('${med._id}', '${escapeHtml(med.name)}')" title="Delete">🗑️</button>
                    </td>
                </tr>`;
        }).join('');

        container.innerHTML = `
            <div class="med-table-wrapper">
                <table class="med-table">
                    <thead>
                        <tr>
                            <th>Medicine Name</th>
                            <th>Brand</th>
                            <th>Type</th>
                            <th>Symptoms</th>
                            <th>Age Group</th>
                            <th>Actions</th>
                        </tr>
                    </thead>
                    <tbody>${rows}</tbody>
                </table>
            </div>
            ${renderPagination(pageData, 'med')}
        `;
    }

    function renderPagination(data, type = 'med') {
        if (data.total_pages <= 1) return '';

        let loadFn = 'window.__loadMedPage';
        if (type === 'user') loadFn = 'window.__loadUserPage';
        else if (type === 'history') loadFn = 'window.__loadHistoryPage';

        let buttons = '';

        buttons += `<button class="page-btn" ${data.page <= 1 ? 'disabled' : ''} onclick="${loadFn}(${data.page - 1})">← Prev</button>`;

        const maxVisible = 5;
        let start = Math.max(1, data.page - Math.floor(maxVisible / 2));
        let end = Math.min(data.total_pages, start + maxVisible - 1);
        if (end - start < maxVisible - 1) {
            start = Math.max(1, end - maxVisible + 1);
        }

        if (start > 1) {
            buttons += `<button class="page-btn" onclick="${loadFn}(1)">1</button>`;
            if (start > 2) buttons += `<span class="page-info">…</span>`;
        }

        for (let p = start; p <= end; p++) {
            buttons += `<button class="page-btn ${p === data.page ? 'active' : ''}" onclick="${loadFn}(${p})">${p}</button>`;
        }

        if (end < data.total_pages) {
            if (end < data.total_pages - 1) buttons += `<span class="page-info">…</span>`;
            buttons += `<button class="page-btn" onclick="${loadFn}(${data.total_pages})">${data.total_pages}</button>`;
        }

        buttons += `<button class="page-btn" ${data.page >= data.total_pages ? 'disabled' : ''} onclick="${loadFn}(${data.page + 1})">Next →</button>`;

        return `<div class="pagination">${buttons}</div>`;
    }

    // ====================== MEDICINE CRUD ======================
    function initFormModal() {
        const overlay = document.getElementById('med-form-modal');
        const closeBtn = document.getElementById('form-modal-close');
        const cancelBtn = document.getElementById('form-cancel');
        const form = document.getElementById('medicine-form');
        const addBtn = document.getElementById('btn-add-medicine');

        if (addBtn) {
            addBtn.addEventListener('click', () => openMedicineForm());
        }

        closeBtn.addEventListener('click', () => overlay.classList.remove('open'));
        cancelBtn.addEventListener('click', () => overlay.classList.remove('open'));
        overlay.addEventListener('click', (e) => {
            if (e.target === overlay) overlay.classList.remove('open');
        });

        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            await saveMedicine();
        });
    }

    function openMedicineForm(med = null) {
        const modal = document.getElementById('med-form-modal');
        const title = document.getElementById('form-modal-title');

        document.getElementById('form-med-id').value = med ? med._id : '';
        document.getElementById('form-name').value = med ? med.name || '' : '';
        document.getElementById('form-brand').value = med ? med.brand_name || '' : '';
        document.getElementById('form-type').value = med ? med.medicine_type || '' : '';
        document.getElementById('form-age').value = med ? med.age_group || '' : '';
        document.getElementById('form-indication').value = med ? med.indication || '' : '';
        document.getElementById('form-side-effects').value = med ? (med.side_effects || []).join(', ') : '';
        document.getElementById('form-disease-keywords').value = med ? (med.disease_keywords || []).join(', ') : '';

        title.textContent = med ? `Edit: ${med.name}` : 'Add Medicine';
        modal.classList.add('open');
    }

    async function saveMedicine() {
        const id = document.getElementById('form-med-id').value;
        const sideEffectsRaw = document.getElementById('form-side-effects').value;
        const diseaseKeywordsRaw = document.getElementById('form-disease-keywords').value;

        const data = {
            name: document.getElementById('form-name').value.trim(),
            brand_name: document.getElementById('form-brand').value.trim(),
            medicine_type: document.getElementById('form-type').value.trim(),
            age_group: document.getElementById('form-age').value.trim(),
            indication: document.getElementById('form-indication').value.trim(),
            side_effects: sideEffectsRaw ? sideEffectsRaw.split(',').map(s => s.trim()).filter(Boolean) : [],
            disease_keywords: diseaseKeywordsRaw ? diseaseKeywordsRaw.split(',').map(s => s.trim()).filter(Boolean) : [],
        };

        if (!data.name) {
            showToast('Medicine name is required', 'error');
            return;
        }

        try {
            const url = id ? `/api/admin/medicines/${id}` : '/api/admin/medicines';
            const method = id ? 'PUT' : 'POST';
            const res = await fetch(url, {
                method,
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data)
            });
            const result = await res.json();
            if (!res.ok) throw new Error(result.error || 'Failed to save');

            document.getElementById('med-form-modal').classList.remove('open');
            showToast(id ? 'Medicine updated!' : 'Medicine added!');
            const q = document.getElementById('med-search')?.value?.trim() || '';
            loadMedicines(q, currentMedPage);
        } catch (err) {
            showToast(`Error: ${err.message}`, 'error');
        }
    }

    async function deleteMedicine(medId, medName) {
        showConfirm(
            'Delete Medicine',
            `Are you sure you want to delete "${medName}"? This cannot be undone.`,
            async () => {
                try {
                    const res = await fetch(`/api/admin/medicines/${medId}`, { method: 'DELETE' });
                    const result = await res.json();
                    if (!res.ok) throw new Error(result.error || 'Failed to delete');
                    showToast('Medicine deleted!');
                    const q = document.getElementById('med-search')?.value?.trim() || '';
                    loadMedicines(q, currentMedPage);
                } catch (err) {
                    showToast(`Error: ${err.message}`, 'error');
                }
            }
        );
    }

    // ====================== USERS ======================
    async function loadUsers(query = '', page = 1) {
        currentUserPage = page;
        usersLoaded = true;
        const container = document.getElementById('user-table-container');
        container.innerHTML = `<div style="text-align:center; padding: 40px;"><div class="spinner" style="margin: 0 auto;"></div><p>Loading users...</p></div>`;

        try {
            const url = `/api/admin/users?page=${page}&per_page=${perPage}&q=${encodeURIComponent(query)}`;
            const res = await fetch(url);
            if (!res.ok) throw new Error('Failed to load users');

            const data = await res.json();
            allUsers = data.users;

            const badge = document.getElementById('user-count');
            badge.textContent = `${data.total} user${data.total !== 1 ? 's' : ''} found`;

            if (data.users.length === 0) {
                container.innerHTML = `
                    <div class="db-empty">
                        <div class="empty-icon">👥</div>
                        <h3>No users found</h3>
                        <p>Try a different search term.</p>
                    </div>`;
                return;
            }

            renderUsersTable(data.users, data);
        } catch (err) {
            container.innerHTML = `<p style="color: var(--danger); text-align:center; padding: 40px;">Error: ${err.message}</p>`;
        }
    }

    function renderUsersTable(users, pageData) {
        const container = document.getElementById('user-table-container');

        let rows = users.map((user, i) => {
            const delay = i * 0.03;
            const name = user.name || user.full_name || 'N/A';
            const email = user.email || 'N/A';
            const age = user.age || 'N/A';
            const gender = user.gender || 'N/A';
            const createdAt = user.created_at ? new Date(user.created_at).toLocaleDateString() : 'N/A';
            return `
                <tr style="animation: fadeInUp 0.3s ease ${delay}s both;">
                    <td class="user-email">${escapeHtml(email)}</td>
                    <td>${escapeHtml(name)}</td>
                    <td>${escapeHtml(String(age))}</td>
                    <td>${escapeHtml(gender)}</td>
                    <td>${createdAt}</td>
                    <td>
                        <button class="action-btn delete" onclick="window.__deleteUser('${user._id}', '${escapeHtml(email)}')" title="Delete User">🗑️ Delete</button>
                    </td>
                </tr>`;
        }).join('');

        container.innerHTML = `
            <div class="med-table-wrapper">
                <table class="users-table">
                    <thead>
                        <tr>
                            <th>Email</th>
                            <th>Name</th>
                            <th>Age</th>
                            <th>Gender</th>
                            <th>Joined</th>
                            <th>Actions</th>
                        </tr>
                    </thead>
                    <tbody>${rows}</tbody>
                </table>
            </div>
            ${renderPagination(pageData, 'user')}
        `;
    }

    async function deleteUser(userId, userEmail) {
        showConfirm(
            'Delete User',
            `Are you sure you want to delete user "${userEmail}"? This cannot be undone.`,
            async () => {
                try {
                    const res = await fetch(`/api/admin/users/${userId}`, { method: 'DELETE' });
                    const result = await res.json();
                    if (!res.ok) throw new Error(result.error || 'Failed to delete');
                    showToast('User deleted!');
                    const q = document.getElementById('user-search')?.value?.trim() || '';
                    loadUsers(q, currentUserPage);
                } catch (err) {
                    showToast(`Error: ${err.message}`, 'error');
                }
            }
        );
    }

    // ====================== SEARCH ======================
    function initSearch() {
        const medInput = document.getElementById('med-search');
        if (medInput) {
            medInput.addEventListener('input', () => {
                clearTimeout(searchTimeout);
                searchTimeout = setTimeout(() => {
                    loadMedicines(medInput.value.trim(), 1);
                }, 350);
            });
        }

        const userInput = document.getElementById('user-search');
        if (userInput) {
            userInput.addEventListener('input', () => {
                clearTimeout(userSearchTimeout);
                userSearchTimeout = setTimeout(() => {
                    loadUsers(userInput.value.trim(), 1);
                }, 350);
            });
        }

        const historyInput = document.getElementById('history-search');
        if (historyInput) {
            historyInput.addEventListener('input', () => {
                clearTimeout(historySearchTimeout);
                historySearchTimeout = setTimeout(() => {
                    loadHistory(historyInput.value.trim(), 1);
                }, 350);
            });
        }
    }

    // ====================== HISTORY ======================
    let currentHistoryPage = 1;
    let historySearchTimeout = null;
    let historyLoaded = false;
    let allHistory = [];

    // Modify initTabs to load history on demand
    const originalInitTabs = initTabs;
    initTabs = function() {
        const tabs = document.querySelectorAll('.admin-tab');
        tabs.forEach(tab => {
            tab.addEventListener('click', () => {
                tabs.forEach(t => t.classList.remove('active'));
                tab.classList.add('active');

                document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
                const panel = document.getElementById(`tab-${tab.dataset.tab}`);
                if (panel) panel.classList.add('active');

                if (tab.dataset.tab === 'database' && allMedicines.length === 0) {
                    loadMedicines();
                }
                if (tab.dataset.tab === 'users' && !usersLoaded) {
                    loadUsers();
                }
                if (tab.dataset.tab === 'history' && !historyLoaded) {
                    loadHistory();
                }
            });
        });
    };

    async function loadHistory(query = '', page = 1) {
        currentHistoryPage = page;
        historyLoaded = true;
        const container = document.getElementById('history-table-container');
        container.innerHTML = `<div style="text-align:center; padding: 40px;"><div class="spinner" style="margin: 0 auto;"></div><p>Loading history...</p></div>`;

        try {
            const url = `/api/admin/history?page=${page}&per_page=${perPage}&q=${encodeURIComponent(query)}`;
            const res = await fetch(url);
            if (!res.ok) throw new Error('Failed to load history');

            const data = await res.json();
            allHistory = data.records;

            const badge = document.getElementById('history-count');
            badge.textContent = `${data.total} record${data.total !== 1 ? 's' : ''} found`;

            if (data.records.length === 0) {
                container.innerHTML = `
                    <div class="db-empty">
                        <div class="empty-icon">🕰️</div>
                        <h3>No history found</h3>
                        <p>Try a different search term.</p>
                    </div>`;
                return;
            }

            renderHistoryTable(data.records, data);
        } catch (err) {
            container.innerHTML = `<p style="color: var(--danger); text-align:center; padding: 40px;">Error: ${err.message}</p>`;
        }
    }

    function renderHistoryTable(records, pageData) {
        const container = document.getElementById('history-table-container');

        let rows = records.map((record, i) => {
            const delay = i * 0.03;
            const email = record.user_email || 'Anonymous';
            const type = record.type || 'N/A';
            const createdAt = record.timestamp ? new Date(record.timestamp).toLocaleString() : 'N/A';
            let details = '';
            
            if (type === 'symptom_recommendation') {
                details = (record.symptoms || []).join(', ');
            } else if (type === 'medicine_lookup') {
                details = record.query || 'N/A';
            } else if (type === 'interaction_check') {
                details = (record.medicines || []).join(' + ');
            } else if (type === 'compare') {
                details = (record.medicines || []).join(' vs ');
            }

            return `
                <tr style="animation: fadeInUp 0.3s ease ${delay}s both;">
                    <td class="user-email">${escapeHtml(email)}</td>
                    <td><span class="med-type-badge">${escapeHtml(type.replace('_', ' '))}</span></td>
                    <td style="max-width: 300px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">${escapeHtml(details)}</td>
                    <td>${createdAt}</td>
                </tr>`;
        }).join('');

        container.innerHTML = `
            <div class="med-table-wrapper">
                <table class="users-table">
                    <thead>
                        <tr>
                            <th>User Email</th>
                            <th>Action Type</th>
                            <th>Details</th>
                            <th>Date / Time</th>
                        </tr>
                    </thead>
                    <tbody>${rows}</tbody>
                </table>
            </div>
            ${renderPagination(pageData, 'history')}
        `;
    }

    // ====================== DETAIL MODAL ======================
    function initModal() {
        const overlay = document.getElementById('med-modal');
        const closeBtn = document.getElementById('modal-close');

        closeBtn.addEventListener('click', () => overlay.classList.remove('open'));
        overlay.addEventListener('click', (e) => {
            if (e.target === overlay) overlay.classList.remove('open');
        });
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') {
                overlay.classList.remove('open');
                document.getElementById('med-form-modal').classList.remove('open');
                document.getElementById('confirm-dialog').classList.remove('open');
            }
        });
    }

    function showMedDetail(index) {
        const med = allMedicines[index];
        if (!med) return;

        document.getElementById('modal-title').textContent = med.name || 'Medicine Details';

        const body = document.getElementById('modal-body');
        body.innerHTML = `
            <div class="detail-grid">
                ${detailBlock('Brand Name', med.brand_name)}
                ${detailBlock('Medicine Type', med.medicine_type)}
                ${detailBlock('Age Group', med.age_group)}
                ${detailBlock('Weight Range', med.weight_range)}
                ${detailBlock('Gender Notes', med.gender_notes)}
                ${detailBlock('Medicine ID', med.medicine_id)}
                ${detailBlock('Indication', med.indication, true)}
                ${detailBlock('Common Symptoms', renderTags(med.common_symptoms), true)}
                ${detailBlock('Disease Keywords', renderTags(med.disease_keywords), true)}
                ${detailBlock('Side Effects', renderList(med.side_effects || med.side_effects_raw), true)}
                ${detailBlock('Diseases Treated', med.disease_treated_raw || 'N/A', true)}
                ${detailBlock('Condition Warnings', renderList(med.conditions_warnings), true)}
                ${detailBlock('Drug Interactions', renderList(med.drug_interactions), true)}
            </div>
        `;

        document.getElementById('med-modal').classList.add('open');
    }

    function detailBlock(label, value, fullWidth = false) {
        const val = value || 'N/A';
        return `
            <div class="detail-block ${fullWidth ? 'full-width' : ''}">
                <div class="detail-label">${label}</div>
                <div class="detail-value">${val}</div>
            </div>`;
    }

    function renderTags(arr) {
        if (!arr || !arr.length) return 'N/A';
        return arr.map(t => `<span class="tag">${escapeHtml(t)}</span>`).join('');
    }

    function renderList(arr) {
        if (!arr || !arr.length) return 'N/A';
        if (typeof arr === 'string') return escapeHtml(arr);
        return arr.map(item => `• ${escapeHtml(item)}`).join('<br>');
    }

    // ====================== UTILITIES ======================
    function escapeHtml(str) {
        if (!str) return '';
        if (typeof str !== 'string') return String(str);
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    }

    // ====================== GLOBAL HANDLERS ======================
    window.__showMedDetail = showMedDetail;
    window.__loadMedPage = (page) => {
        const q = document.getElementById('med-search')?.value?.trim() || '';
        loadMedicines(q, page);
    };
    window.__loadUserPage = (page) => {
        const q = document.getElementById('user-search')?.value?.trim() || '';
        loadUsers(q, page);
    };
    window.__loadHistoryPage = (page) => {
        const q = document.getElementById('history-search')?.value?.trim() || '';
        loadHistory(q, page);
    };
    window.__editMedicine = (index) => {
        const med = allMedicines[index];
        if (med) openMedicineForm(med);
    };
    window.__deleteMedicine = deleteMedicine;
    window.__deleteUser = deleteUser;

})();
