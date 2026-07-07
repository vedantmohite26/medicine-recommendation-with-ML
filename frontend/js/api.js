/**
 * API communication layer for MedRec AI.
 * All backend calls go through this module.
 */

const API_BASE = '';  // Same origin — Flask serves everything

const MedRecAPI = {
    /**
     * Get medicine recommendations by symptoms.
     * @param {string[]} symptoms - e.g. ["Fever", "Headache"]
     * @param {string} ageGroup - "child", "adult", "elderly", "general"
     * @param {string[]} conditions - e.g. ["Diabetes", "Hypertension"]
     * @param {string} gender
     * @param {number} page
     * @param {number} perPage
     * @returns {Promise<Object>}
     */
    async recommend(symptoms, ageGroup = 'general', conditions = [], weight = '', gender = '', page = 1, perPage = 20) {
        const res = await fetch(`${API_BASE}/api/recommend`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                symptoms,
                age_group: ageGroup,
                conditions,
                weight,
                gender,
                page,
                per_page: perPage,
            }),
        });
        if (!res.ok) {
            const err = await res.json().catch(() => ({}));
            throw new Error(err.error || `HTTP ${res.status}`);
        }
        return res.json();
    },

    /**
     * Search medicines by disease keyword.
     * @param {string} keyword
     * @param {string} ageGroup
     * @param {string} gender
     * @param {number} page
     * @param {number} perPage
     * @returns {Promise<Object>}
     */
    async search(keyword, ageGroup = 'general', weight = '', gender = '', page = 1, perPage = 20) {
        const res = await fetch(`${API_BASE}/api/search`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                keyword,
                age_group: ageGroup,
                weight,
                gender,
                page,
                per_page: perPage,
            }),
        });
        if (!res.ok) {
            const err = await res.json().catch(() => ({}));
            throw new Error(err.error || `HTTP ${res.status}`);
        }
        return res.json();
    },

    /**
     * Look up a specific medicine by name, auto-scraping if missing.
     * @param {string} keyword
     * @returns {Promise<Object>}
     */
    async medicineLookup(keyword) {
        const res = await fetch(`${API_BASE}/api/medicine_lookup`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ keyword }),
        });
        if (!res.ok) {
            const err = await res.json().catch(() => ({}));
            throw new Error(err.error || `HTTP ${res.status}`);
        }
        return res.json();
    },

    /**
     * Get full details for a medicine.
     * @param {string} medicineId
     * @returns {Promise<Object>}
     */
    async getMedicine(medicineId) {
        const res = await fetch(`${API_BASE}/api/medicine/${medicineId}`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
    },

    /**
     * Get database statistics.
     * @returns {Promise<Object>}
     */
    async getStats() {
        const res = await fetch(`${API_BASE}/api/stats`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
    },

    /**
     * Get available symptoms list.
     * @returns {Promise<Object>}
     */
    async getSymptoms() {
        const res = await fetch(`${API_BASE}/api/symptoms`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
    },
};
