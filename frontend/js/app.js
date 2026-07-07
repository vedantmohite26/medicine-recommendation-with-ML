/**
 * MedRec AI — Main Application Logic
 * Handles symptom selection, search, profile, and results rendering.
 */

(function () {
    'use strict';

    // ---- State ----
    const state = {
        selectedSymptoms: new Set(),
        currentPage: 1,
        lastMode: null,  // 'symptoms' or 'search'
        lastKeyword: '',
        isLoading: false,
        lastData: null,
    };

    // ---- DOM Elements ----
    const $chips = document.querySelectorAll('.symptom-chip');
    const $diseaseSearch = document.getElementById('disease-search');
    const $ageGroup = document.getElementById('age-group');
    const $btnRecommend = document.getElementById('btn-recommend');
    const $btnClear = document.getElementById('btn-clear');
    const $btnLoadMore = document.getElementById('btn-load-more');
    const $resultsHeader = document.getElementById('results-header');
    const $resultsCount = document.getElementById('results-count');
    const $emptyState = document.getElementById('empty-state');
    const $loadingState = document.getElementById('loading-state');
    const $medicineCards = document.getElementById('medicine-cards');
    const $loadMoreWrapper = document.getElementById('load-more-wrapper');



    // ---- Symptom Chip Toggles ----
    $chips.forEach(chip => {
        chip.addEventListener('click', () => {
            const symptom = chip.dataset.symptom;
            if (state.selectedSymptoms.has(symptom)) {
                state.selectedSymptoms.delete(symptom);
                chip.classList.remove('active');
            } else {
                state.selectedSymptoms.add(symptom);
                chip.classList.add('active');
            }
            // Clear disease search when using symptoms
            $diseaseSearch.value = '';
        });
    });

    // ---- Get Selected Conditions ----
    function getSelectedConditions() {
        const checks = document.querySelectorAll('#condition-checks input:checked');
        return Array.from(checks).map(el => el.value);
    }

    // ---- Show/Hide States ----
    function showLoading() {
        state.isLoading = true;
        $emptyState.style.display = 'none';
        $loadingState.style.display = 'block';
        $resultsHeader.style.display = 'none';
        if (document.getElementById('predicted-diseases-wrapper')) {
            document.getElementById('predicted-diseases-wrapper').style.display = 'none';
        }
        $loadMoreWrapper.style.display = 'none';
        $btnRecommend.disabled = true;
        $btnRecommend.textContent = '⏳ Searching...';
    }

    function hideLoading() {
        state.isLoading = false;
        $loadingState.style.display = 'none';
        $btnRecommend.disabled = false;
        $btnRecommend.textContent = '🔍 Find Medicines';
    }

    function showEmpty(title, description) {
        $emptyState.querySelector('h3').textContent = title || 'Select symptoms to get started';
        $emptyState.querySelector('p').textContent = description || 'Choose one or more symptoms from the left panel.';
        $emptyState.style.display = 'block';
        $resultsHeader.style.display = 'none';
        if (document.getElementById('predicted-diseases-wrapper')) {
            document.getElementById('predicted-diseases-wrapper').style.display = 'none';
        }
        $loadMoreWrapper.style.display = 'none';
    }

    // ---- Render Medicine Card ----
    function renderMedicineCard(med, index) {
        const score = med.match_score || 0;
        const scoreClass = score >= 80 ? 'high' : score >= 50 ? 'medium' : 'low';
        const scoreLabel = score >= 80 ? '★ High Match' : score >= 50 ? '● Medium' : '○ Low';

        // Matched symptoms tags
        const matchedTags = (med.matched_symptoms || [])
            .map(s => `<span class="meta-tag symptom">${s}</span>`)
            .join('');

        // Drug class tag
        const typeTag = med.medicine_type
            ? `<span class="meta-tag">${truncate(med.medicine_type, 40)}</span>`
            : '';

        // Age group tag
        const ageTag = med.age_group
            ? `<span class="meta-tag">👤 ${med.age_group}</span>`
            : '';

        // Warnings
        const warningsHtml = (med.warnings || [])
            .map(w => `<div class="warning-badge"><span class="warn-icon">⚠️</span> ${escapeHtml(w)}</div>`)
            .join('');

        // Dosage and indication
        const dosage = med.dosage_short || 'See label';
        const indication = med.indication || '';

        const cardId = `card-${med.medicine_id || index}`;

        return `
        <div class="medicine-card ${med.google_recommended ? 'google-recommended' : ''}" style="animation-delay: ${index * 0.05}s">
            ${med.google_recommended ? '<div class="google-recommended-badge">⭐ Popular Choice</div>' : ''}
            <div class="medicine-card-header">
                <div>
                    <div class="med-name">${escapeHtml(med.name || 'Unknown')}</div>
                    <div class="med-brand">${escapeHtml(med.brand_name || '')}</div>
                </div>
                ${score > 0 ? `<span class="match-score ${scoreClass}">${scoreLabel} · ${score}%</span>` : ''}
            </div>

            <div class="medicine-meta">
                ${matchedTags}
                ${typeTag}
                ${ageTag}
                ${med.disease_keywords && med.disease_keywords.length ? `<span class="meta-tag" style="background:var(--primary);color:white;">🎯 Actual Target: ${escapeHtml(med.disease_keywords.join(', '))}</span>` : ''}
            </div>

            ${indication ? `<p style="font-size:0.85rem; color:var(--text-secondary); margin-bottom:8px;line-height:1.5;"><strong>Indication:</strong> ${escapeHtml(truncate(indication, 200))}</p>` : ''}

            <div class="medicine-info">
                <div class="info-block">
                    <label>Dosage</label>
                    <p>${escapeHtml(truncate(dosage, 150))}</p>
                </div>
                <div class="info-block">
                    <label>Weight</label>
                    <p>${escapeHtml(med.weight_range || 'Standard dosing')}</p>
                </div>
            </div>

            ${warningsHtml}

            <button class="details-toggle" onclick="toggleDetails('${cardId}')">
                📋 View Full Details ▸
            </button>
            <div class="medicine-details" id="${cardId}">
                ${med.disease_treated_raw ? `<p><strong>Full Indication:</strong> ${escapeHtml(truncate(med.disease_treated_raw, 500))}</p><br>` : ''}
                ${med.dosage_raw ? `<p><strong>Full Dosage:</strong> ${escapeHtml(truncate(med.dosage_raw, 500))}</p><br>` : ''}
                ${med.side_effects_raw ? `<p><strong>Side Effects:</strong> ${escapeHtml(truncate(med.side_effects_raw, 500))}</p><br>` : ''}
                ${med.gender_notes && med.gender_notes !== 'General/Unspecified' ? `<p><strong>Gender Notes:</strong> ${escapeHtml(med.gender_notes)}</p><br>` : ''}
                ${med.conditions_warnings && med.conditions_warnings.length ? `<p><strong>Condition Warnings:</strong> ${escapeHtml(med.conditions_warnings.join(', '))}</p>` : ''}
            </div>
        </div>`;
    }

    // ---- Render Results ----
    function renderResults(data, append = false) {
        hideLoading();

        const results = data.results || [];
        
        if (!append) {
            state.lastData = data;
        } else if (state.lastData && state.lastData.results) {
            state.lastData.results = state.lastData.results.concat(results);
        }

        const $btnPdf = document.getElementById('btn-download-pdf');

        if (results.length === 0 && !append) {
            $medicineCards.innerHTML = '';
            if (document.getElementById('predicted-diseases-wrapper')) {
                document.getElementById('predicted-diseases-wrapper').style.display = 'none';
            }
            if ($btnPdf) $btnPdf.style.display = 'none';
            showEmpty('No medicines found', 'Try different symptoms or a broader search term.');
            return;
        }

        $emptyState.style.display = 'none';
        $resultsHeader.style.display = 'flex';
        $resultsCount.textContent = `${data.total} found`;
        
        if ($btnPdf) $btnPdf.style.display = 'inline-block';

        // Render Predicted Diseases if not appending
        if (!append) {
            const $predWrapper = document.getElementById('predicted-diseases-wrapper');
            const $predList = document.getElementById('predicted-diseases-list');
            if ($predWrapper && $predList) {
                if (data.predicted_diseases && data.predicted_diseases.length > 0) {
                    $predList.innerHTML = data.predicted_diseases.map(d => 
                        `<span style="background: white; color: var(--text); padding: 4px 10px; border-radius: 12px; font-weight: 500; font-size: 0.9rem; border: 1px solid rgba(0,0,0,0.1); box-shadow: 0 1px 2px rgba(0,0,0,0.05);">${escapeHtml(d)}</span>`
                    ).join('');
                    
                    // Render ML metrics if present
                    const $metricsContainer = document.getElementById('ml-metrics-container');
                    const $metricsBody = document.getElementById('ml-metrics-body');
                    if (data.ml_metrics && data.ml_metrics.length > 0) {
                        $metricsBody.innerHTML = data.ml_metrics.map(m => `
                            <tr>
                                <td style="padding: 8px; border-bottom: 1px solid #eee; font-weight: 600;">${escapeHtml(m.name)}</td>
                                <td style="padding: 8px; border-bottom: 1px solid #eee;">${escapeHtml(m.accuracy)}</td>
                                <td style="padding: 8px; border-bottom: 1px solid #eee;">${escapeHtml(m.precision)}</td>
                                <td style="padding: 8px; border-bottom: 1px solid #eee;">${escapeHtml(m.recall)}</td>
                                <td style="padding: 8px; border-bottom: 1px solid #eee; color: var(--primary); font-weight: bold;">${escapeHtml(m.f1_score)}</td>
                            </tr>
                        `).join('');
                        $metricsContainer.style.display = 'block';
                    } else if ($metricsContainer) {
                        $metricsContainer.style.display = 'none';
                    }

                    $predWrapper.style.display = 'block';
                } else {
                    $predWrapper.style.display = 'none';
                }
            }
        }

        const html = results.map((med, i) => renderMedicineCard(med, i)).join('');

        if (append) {
            $medicineCards.insertAdjacentHTML('beforeend', html);
        } else {
            $medicineCards.innerHTML = html;
        }

        // Show/hide load more
        const shown = $medicineCards.children.length;
        if (shown < data.total) {
            $loadMoreWrapper.style.display = 'block';
        } else {
            $loadMoreWrapper.style.display = 'none';
        }
    }

    // ---- Main Actions ----
    async function doSymptomSearch(page = 1, append = false) {
        const symptoms = Array.from(state.selectedSymptoms);
        if (symptoms.length === 0) {
            showEmpty('No symptoms selected', 'Click on at least one symptom chip above.');
            return;
        }

        const weight = document.getElementById('weight').value;
        const gender = document.getElementById('gender').value;

        state.lastMode = 'symptoms';
        state.currentPage = page;
        if (!append) showLoading();

        try {
            const data = await MedRecAPI.recommend(
                symptoms,
                $ageGroup.value,
                getSelectedConditions(),
                weight,
                gender,
                page,
            );
            renderResults(data, append);
        } catch (err) {
            hideLoading();
            showEmpty('Error', err.message || 'Failed to fetch recommendations.');
        }
    }

    async function doDiseaseSearch(keyword, page = 1, append = false) {
        if (!keyword || keyword.trim().length < 2) {
            showEmpty('Enter a keyword', 'Type at least 2 characters to search by disease.');
            return;
        }

        const weight = document.getElementById('weight').value;
        const gender = document.getElementById('gender').value;

        state.lastMode = 'search';
        state.lastKeyword = keyword.trim();
        state.currentPage = page;
        if (!append) showLoading();

        try {
            const data = await MedRecAPI.search(
                keyword.trim(),
                $ageGroup.value,
                weight,
                gender,
                page,
            );
            renderResults(data, append);
        } catch (err) {
            hideLoading();
            showEmpty('Error', err.message || 'Failed to search.');
        }
    }

    // ---- Event Listeners ----

    // Find Medicines button
    $btnRecommend.addEventListener('click', () => {
        if (state.isLoading) return;
        const keyword = $diseaseSearch.value.trim();
        if (keyword.length >= 2) {
            doDiseaseSearch(keyword);
        } else {
            doSymptomSearch();
        }
    });

    // Disease search on Enter
    $diseaseSearch.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
            e.preventDefault();
            // Deselect symptoms when searching by disease
            state.selectedSymptoms.clear();
            $chips.forEach(c => c.classList.remove('active'));
            doDiseaseSearch($diseaseSearch.value);
        }
    });

    // Clear all
    $btnClear.addEventListener('click', () => {
        state.selectedSymptoms.clear();
        $chips.forEach(c => c.classList.remove('active'));
        $diseaseSearch.value = '';
        $ageGroup.value = 'adult';
        document.getElementById('weight').value = '';
        document.getElementById('gender').value = '';
        document.querySelectorAll('#condition-checks input').forEach(el => el.checked = false);
        $medicineCards.innerHTML = '';
        $resultsHeader.style.display = 'none';
        $loadMoreWrapper.style.display = 'none';
        showEmpty('Select symptoms to get started', 'Choose one or more symptoms from the left panel, then click "Find Medicines".');
    });

    // Load more
    $btnLoadMore.addEventListener('click', () => {
        state.currentPage++;
        if (state.lastMode === 'symptoms') {
            doSymptomSearch(state.currentPage, true);
        } else {
            doDiseaseSearch(state.lastKeyword, state.currentPage, true);
        }
    });

    // ---- Helpers ----
    function escapeHtml(str) {
        if (!str) return '';
        return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }

    function truncate(str, max) {
        if (!str) return '';
        return str.length > max ? str.substring(0, max) + '...' : str;
    }

    // Global toggle function for details
    window.toggleDetails = function (id) {
        const el = document.getElementById(id);
        if (el) {
            el.classList.toggle('open');
            const btn = el.previousElementSibling;
            if (btn && btn.classList.contains('details-toggle')) {
                btn.textContent = el.classList.contains('open')
                    ? '📋 Hide Details ▾'
                    : '📋 View Full Details ▸';
            }
        }
    };

    // ---- PDF Generation ----
    const $btnDownloadPdf = document.getElementById('btn-download-pdf');
    if ($btnDownloadPdf) {
        $btnDownloadPdf.addEventListener('click', () => {
            if (!state.lastData) return;

            const patientName = document.getElementById('patient-name')?.value || 'Not provided';
            const ageGroupEl = document.getElementById('age-group');
            const ageGroup = ageGroupEl ? ageGroupEl.options[ageGroupEl.selectedIndex].text : 'Unknown';
            const genderEl = document.getElementById('gender');
            const gender = genderEl ? genderEl.options[genderEl.selectedIndex].text : 'Not specified';
            const weightVal = document.getElementById('weight')?.value;
            const weight = weightVal ? weightVal + ' kg' : 'Not specified';
            
            const symptoms = Array.from(state.selectedSymptoms).join(', ') || state.lastKeyword || 'None specified';
            const conditionsList = [];
            document.querySelectorAll('#condition-checks input:checked').forEach(el => conditionsList.push(el.value));
            const conditions = conditionsList.join(', ') || 'None';
            
            const predictedDisease = (state.lastData.predicted_diseases && state.lastData.predicted_diseases.length > 0) 
                                        ? state.lastData.predicted_diseases.join(', ') 
                                        : 'Unknown / Direct Search';

            let medicinesHtml = '';
            const topMeds = state.lastData.results.slice(0, 5);
            topMeds.forEach(med => {
                const dosage = med.dosage_short || 'See label';
                medicinesHtml += `
                    <li style="margin-bottom: 12px; font-size: 0.95rem;">
                        <strong style="font-size: 1.05rem;">${escapeHtml(med.name)}</strong><br>
                        <em>Dosage:</em> ${escapeHtml(dosage)}
                    </li>
                `;
            });

            const elementHTML = `
            <div style="padding: 30px; font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; color: #333; max-width: 800px; margin: 0 auto;">
                <div style="text-align: center; border-bottom: 3px solid #2b5c8f; padding-bottom: 15px; margin-bottom: 30px;">
                    <h1 style="color: #2b5c8f; margin: 0 0 8px 0; font-size: 26px;">AI Medicine Recommendation Report</h1>
                    <p style="margin: 0; color: #666; font-size: 14px;"><strong>MedRec AI Symptom Checker</strong> &middot; ${new Date().toLocaleDateString()}</p>
                </div>
                
                <div style="margin-bottom: 25px; display: flex; justify-content: space-between;">
                    <div style="flex: 1;">
                        <h3 style="color: #333; border-bottom: 1px solid #ddd; padding-bottom: 5px; margin-top: 0;">Patient Details:</h3>
                        <p style="margin: 5px 0;"><strong>Name:</strong> ${escapeHtml(patientName)}</p>
                        <p style="margin: 5px 0;"><strong>Age Group:</strong> ${escapeHtml(ageGroup)}</p>
                        <p style="margin: 5px 0;"><strong>Gender:</strong> ${escapeHtml(gender)}</p>
                        <p style="margin: 5px 0;"><strong>Weight:</strong> ${escapeHtml(weight)}</p>
                    </div>
                    <div style="flex: 1; padding-left: 20px;">
                        <h3 style="color: #333; border-bottom: 1px solid #ddd; padding-bottom: 5px; margin-top: 0;">Health Profile:</h3>
                        <p style="margin: 5px 0;"><strong>Symptoms:</strong> ${escapeHtml(symptoms)}</p>
                        <p style="margin: 5px 0;"><strong>Previous Conditions:</strong> ${escapeHtml(conditions)}</p>
                    </div>
                </div>

                <div style="margin-bottom: 25px; background-color: #f1f8f5; padding: 15px; border-left: 4px solid #2b8a3e; border-radius: 4px;">
                    <h3 style="color: #1e602b; margin: 0 0 10px 0;">Predicted Disease / Condition:</h3>
                    <p style="margin: 0; font-size: 18px; font-weight: bold; color: #2b8a3e;">${escapeHtml(predictedDisease)}</p>
                </div>

                <div style="margin-bottom: 30px;">
                    <h3 style="color: #333; border-bottom: 1px solid #ddd; padding-bottom: 5px;">Recommended Medicines:</h3>
                    <ul style="padding-left: 20px; margin-top: 15px; line-height: 1.5;">
                        ${medicinesHtml}
                    </ul>
                </div>
                
                <div style="margin-top: 50px; border-top: 1px solid #ccc; padding-top: 15px; text-align: center; color: #666; font-size: 12px; line-height: 1.4;">
                    <strong>*Consult a doctor if symptoms persist*</strong><br>
                    This report is strictly for educational and informational purposes. It is not a substitute for professional medical advice, diagnosis, or treatment. Do not disregard professional medical advice based on this generalized recommendation tool.
                </div>
            </div>
            `;

            const opt = {
                margin:       [0.5, 0.5, 0.5, 0.5],
                filename:     'MedRec_Health_Report.pdf',
                image:        { type: 'jpeg', quality: 0.98 },
                html2canvas:  { scale: 2, useCORS: true },
                jsPDF:        { unit: 'in', format: 'letter', orientation: 'portrait' }
            };

            const tempDiv = document.createElement('div');
            tempDiv.innerHTML = elementHTML;
            
            const originalText = $btnDownloadPdf.textContent;
            $btnDownloadPdf.textContent = '⏳ Generating PDF...';
            $btnDownloadPdf.disabled = true;

            try {
                html2pdf().from(tempDiv).set(opt).save().then(() => {
                    $btnDownloadPdf.textContent = originalText;
                    $btnDownloadPdf.disabled = false;
                }).catch(err => {
                    console.error("PDF generation failed inside promise", err);
                    $btnDownloadPdf.textContent = '❌ Generation Failed';
                    setTimeout(() => {
                        $btnDownloadPdf.textContent = originalText;
                        $btnDownloadPdf.disabled = false;
                    }, 3000);
                });
            } catch (err) {
                console.error("PDF generation threw synchronous error (likely CSP script block):", err);
                $btnDownloadPdf.textContent = '❌ Script Blocked (Hard Refresh needed)';
                setTimeout(() => {
                    $btnDownloadPdf.textContent = originalText;
                    $btnDownloadPdf.disabled = false;
                }, 5000);
            }
        });
    }

})();
