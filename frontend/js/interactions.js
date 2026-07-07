/**
 * Medicine Lookup Logic
 * API call to /api/medicine_lookup and rendering results.
 */

(function () {
    'use strict';

    const $input = document.getElementById('med-input');
    const $btnSearch = document.getElementById('btn-search-medicine');
    const $results = document.getElementById('medicine-results');
    const $content = document.getElementById('medicine-content');

    // Handle Enter key
    $input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
            e.preventDefault();
            performSearch();
        }
    });

    $btnSearch.addEventListener('click', () => {
        performSearch();
    });

    async function performSearch() {
        const keyword = $input.value.trim();
        if (!keyword || keyword.length < 2) {
            alert("Please enter a medicine name (at least 2 characters).");
            return;
        }

        $results.style.display = 'block';
        $content.innerHTML = '<div class="spinner" style="margin:0 auto;"></div><p style="text-align:center;margin-top:10px;">Looking up medicine info...</p>';
        $btnSearch.disabled = true;

        $results.scrollIntoView({ behavior: 'smooth', block: 'start' });

        try {
            const res = await fetch('/api/medicine_lookup', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ keyword: keyword })
            });

            const data = await res.json();
            if (data.error) throw new Error(data.error);

            if (!data.results || data.results.length === 0) {
                throw new Error("Medicine not found and could not be retrieved.");
            }

            const med = data.results[0];
            renderMedicineInfo(med);

        } catch (err) {
            $content.innerHTML = `<p style="color:var(--danger);text-align:center;padding: 20px;">Error: ${escapeHtml(err.message)}</p>`;
        } finally {
            $btnSearch.disabled = false;
        }
    }

    function renderMedicineInfo(med) {
        // Format the information nicely
        let html = `
            <h2 style="margin-top:0; color:var(--primary); font-size: 1.8rem; margin-bottom: 8px;">${escapeHtml(med.name || 'Unknown')}</h2>
            <div style="display:flex; gap: 8px; flex-wrap: wrap; margin-bottom: 24px;">
                ${med.medicine_type ? `<span class="risk-badge" style="background:#eef2ff;color:var(--primary);">${escapeHtml(med.medicine_type)}</span>` : ''}
                ${med.brand_name && med.brand_name !== "N/A" ? `<span class="risk-badge" style="background:#f1f5f9;color:var(--text);">${escapeHtml(med.brand_name)}</span>` : ''}
                ${med.source === 'external_enrichment' || med.source === 'auto-gathered-google' ? '<span class="risk-badge risk-low">✨ AI Enriched</span>' : ''}
            </div>
            
            <div style="display: grid; grid-template-columns: 1fr; gap: 20px;">
                <div>
                    <h4 style="margin:0 0 8px 0; color:var(--text-secondary); border-bottom: 1px solid var(--border); padding-bottom:4px;">Indication / Uses</h4>
                    <p style="margin:0; line-height:1.5;">${escapeHtml(med.indication || med.disease_treated_raw || 'Not specified.')}</p>
                </div>
                
                <div>
                    <h4 style="margin:0 0 8px 0; color:var(--text-secondary); border-bottom: 1px solid var(--border); padding-bottom:4px;">Dosage Information</h4>
                    <p style="margin:0; line-height:1.5;">${escapeHtml(med.dosage_short || med.dosage_raw || 'Consult a healthcare provider.')}</p>
                </div>
                
                <div>
                    <h4 style="margin:0 0 8px 0; color:var(--text-secondary); border-bottom: 1px solid var(--border); padding-bottom:4px;">Common Side Effects</h4>
                    <p style="margin:0; line-height:1.5;">${escapeHtml(med.side_effects_raw || (med.common_symptoms && med.common_symptoms.length ? med.common_symptoms.join(', ') : 'Not specified.'))}</p>
                </div>
                
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 16px;">
                    <div style="background: #fff8f8; padding: 12px; border-radius: 8px; border: 1px solid #ffeded;">
                        <h4 style="margin:0 0 8px 0; color:var(--danger); font-size:0.9rem;">Warnings / Precautions</h4>
                        <ul style="margin:0; padding-left: 20px; font-size: 0.95rem;">
                            ${renderList(med.conditions_warnings, 'None specified')}
                        </ul>
                    </div>
                    <div style="background: #fff8f8; padding: 12px; border-radius: 8px; border: 1px solid #ffeded;">
                        <h4 style="margin:0 0 8px 0; color:var(--danger); font-size:0.9rem;">Drug Interactions</h4>
                        <ul style="margin:0; padding-left: 20px; font-size: 0.95rem;">
                            ${renderList(med.drug_interactions, 'None specified')}
                        </ul>
                    </div>
                </div>
                
                <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 16px; background: #f8fafc; padding: 12px; border-radius: 8px;">
                    <div>
                        <strong style="display:block; font-size:0.8rem; color:var(--text-muted); text-transform:uppercase;">Target Age Group</strong>
                        <span>${escapeHtml(med.age_group || 'General')}</span>
                    </div>
                    <div>
                        <strong style="display:block; font-size:0.8rem; color:var(--text-muted); text-transform:uppercase;">Weight Range</strong>
                        <span>${escapeHtml(med.weight_range || 'N/A')}</span>
                    </div>
                    <div>
                        <strong style="display:block; font-size:0.8rem; color:var(--text-muted); text-transform:uppercase;">Gender Notes</strong>
                        <span>${escapeHtml(med.gender_notes || 'N/A')}</span>
                    </div>
                </div>
            </div>
        `;
        
        $content.innerHTML = html;
    }

    function renderList(items, fallback) {
        if (!items || !items.length) return `<li>${fallback}</li>`;
        if (typeof items === 'string') return `<li>${escapeHtml(items)}</li>`;
        return items.map(item => `<li>${escapeHtml(item)}</li>`).join('');
    }

    function escapeHtml(str) {
        if (!str) return '';
        if (typeof str !== 'string') str = String(str);
        return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }

})();
