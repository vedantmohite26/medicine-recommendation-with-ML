/**
 * Medicine Comparison Logic
 */

(function () {
    'use strict';

    window.selectedMedObjects = {};
    // Temporary storage for search results to avoid inline JSON in onclick
    window._compareResults = {};

    window.searchMedicine = async function(colNum) {
        const keyword = document.getElementById(`search-${colNum}`).value.trim();
        const resultsDiv = document.getElementById(`results-${colNum}`);
        
        if (!keyword || keyword.length < 2) {
            resultsDiv.innerHTML = '<p style="color:red;">Enter at least 2 characters.</p>';
            return;
        }

        resultsDiv.innerHTML = '<div class="spinner" style="margin: 0 auto;"></div><p style="text-align:center;">Searching...</p>';

        try {
            const data = await MedRecAPI.medicineLookup(keyword);
            
            if (!data.results || data.results.length === 0) {
                resultsDiv.innerHTML = '<p>No medicines found.</p>';
                return;
            }

            // Store results in temp array so we can reference by index
            const results = data.results.slice(0, 5);
            window._compareResults[colNum] = results;

            let html = '<p style="font-size:0.85rem; color:#666;">Select a medicine to compare:</p>';
            
            results.forEach((med, idx) => {
                const medClass = med.medicine_type ? med.medicine_type : 'Unknown Class';
                
                html += `
                    <div class="compare-card" style="cursor:pointer;" onclick="selectMedicine(${colNum}, ${idx})">
                        <h4>${escapeHtml(med.name)} <span style="font-size:0.8rem; font-weight:normal; color:#666;">${escapeHtml(med.brand_name || '')}</span></h4>
                        <p style="font-size:0.85rem; margin:0;">${escapeHtml(medClass)}</p>
                    </div>
                `;
            });
            
            resultsDiv.innerHTML = html;

        } catch (err) {
            resultsDiv.innerHTML = `<p style="color:red;">Error: ${err.message}</p>`;
        }
    };

    // Helper: safely convert any value to a displayable string
    function toStr(val) {
        if (val === null || val === undefined) return '';
        if (Array.isArray(val)) return val.join(', ');
        if (typeof val === 'object') return JSON.stringify(val);
        return String(val);
    }

    // Helper: format a field that might be a string or array into readable HTML
    function formatField(val, fallback) {
        if (!val) return escapeHtml(fallback);
        if (Array.isArray(val)) {
            if (val.length === 0) return escapeHtml(fallback);
            return '• ' + val.map(v => escapeHtml(String(v))).join('<br>• ');
        }
        return escapeHtml(String(val));
    }

    function escapeHtml(str) {
        if (!str) return '';
        if (typeof str !== 'string') str = String(str);
        return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }

    window.selectMedicine = function(colNum, idx) {
        const med = window._compareResults[colNum][idx];
        const resultsDiv = document.getElementById(`results-${colNum}`);
        
        // Track selection
        window.selectedMedObjects[colNum] = med;
        window.checkAnalyzeButton();

        const warnings = formatField(med.conditions_warnings, 'None specified');
        const sideEffects = formatField(med.side_effects_raw || med.common_symptoms, 'Not listed');
        const dosage = formatField(med.dosage_raw || med.dosage_short, 'See label');
        const indication = formatField(med.disease_treated_raw || med.indication, 'Not listed');
        const ageGroup = escapeHtml(toStr(med.age_group) || 'General/Unspecified');
        const brandName = escapeHtml(toStr(med.brand_name) || 'Generic');
        const medType = escapeHtml(toStr(med.medicine_type) || '');

        resultsDiv.innerHTML = `
            <div class="compare-card" style="border-top: 4px solid var(--primary);">
                <h3>${escapeHtml(toStr(med.name))}</h3>
                <p style="color: var(--text-secondary); margin-top:-5px; margin-bottom: 15px;">${brandName} — ${medType}</p>
                
                <div class="compare-attr">
                    <strong>Target Age Group</strong>
                    ${ageGroup}
                </div>
                
                <div class="compare-attr">
                    <strong>Indication / Uses</strong>
                    ${indication}
                </div>

                <div class="compare-attr">
                    <strong>Dosage Information</strong>
                    ${dosage}
                </div>

                <div class="compare-attr">
                    <strong>Side Effects</strong>
                    ${sideEffects}
                </div>

                <div class="compare-attr">
                    <strong>Warning / Precautions</strong>
                    ${warnings}
                </div>
                
                <button class="btn btn-secondary btn-sm" style="margin-top: 15px;" onclick="resetSearch(${colNum})">Change Medicine</button>
            </div>
        `;
    };

    window.resetSearch = function(colNum) {
        document.getElementById(`search-${colNum}`).value = '';
        document.getElementById(`results-${colNum}`).innerHTML = '';
        delete window.selectedMedObjects[colNum];
        window.checkAnalyzeButton();
    };

    window.checkAnalyzeButton = function() {
        const btn = document.getElementById('btn-analyze');
        if (btn) {
            if (window.selectedMedObjects[1] && window.selectedMedObjects[2]) {
                btn.style.display = 'inline-block';
            } else {
                btn.style.display = 'none';
                document.getElementById('ai-comparison-result').style.display = 'none';
            }
        }
    };

    window.generateAIComparison = async function() {
        const med1 = window.selectedMedObjects[1];
        const med2 = window.selectedMedObjects[2];
        
        document.getElementById('ai-comparison-result').style.display = 'block';
        const contentBox = document.getElementById('ai-comparison-content');
        contentBox.innerHTML = '<div class="spinner" style="margin: 0 auto;"></div><p style="text-align:center;">Analyzing differences based on clinical data...</p>';
        
        try {
            const res = await fetch('/api/compare_analysis', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({medicines: [med1, med2]})
            });
            const data = await res.json();
            if (data.error) throw new Error(data.error);
            
            contentBox.innerHTML = marked.parse(data.analysis);
        } catch(err) {
            contentBox.innerHTML = `<p style="color:red; text-align:center;">Error: ${err.message}</p>`;
        }
    };

})();
