/**
 * User History Logic
 */

(function () {
    'use strict';

    document.addEventListener("DOMContentLoaded", async () => {
        const $loading = document.getElementById("history-loading");
        const $empty = document.getElementById("history-empty");
        const $list = document.getElementById("history-list");

        try {
            const res = await fetch('/api/history');
            if (!res.ok) {
                if (res.status === 401) {
                    window.location.href = "/";
                    return;
                }
                throw new Error("Failed to load history.");
            }

            const data = await res.json();
            $loading.style.display = "none";

            if (!data.history || data.history.length === 0) {
                $empty.style.display = "block";
                return;
            }

            let html = "";
            data.history.forEach(item => {
                const isSymptoms = item.type === "symptom_recommendation";
                const typeLabel = isSymptoms ? "Symptom Check" : "Disease Search";
                
                // Format relative time (basic)
                const date = new Date(item.timestamp);
                const timeStr = date.toLocaleString();

                let detailsHtml = "";
                if (isSymptoms) {
                    detailsHtml += `<p><strong>Symptoms:</strong> ${item.symptoms.join(", ")}</p>`;
                    if (item.conditions && item.conditions.length) {
                        detailsHtml += `<p><strong>Conditions:</strong> ${item.conditions.join(", ")}</p>`;
                    }
                } else {
                    detailsHtml += `<p><strong>Keyword:</strong> ${item.keyword}</p>`;
                }

                detailsHtml += `<p style="color:#666; font-size:0.85rem;">Age Group: ${item.age_group} | Weight: ${item.weight || 'N/A'} | Gender: ${item.gender || 'Any'}</p>`;

                html += `
                    <div class="history-item">
                        <div class="history-item-header">
                            <span class="history-type">${typeLabel}</span>
                            <span class="history-time">${timeStr}</span>
                        </div>
                        <div class="history-details">
                            ${detailsHtml}
                        </div>
                    </div>
                `;
            });

            $list.innerHTML = html;

        } catch (err) {
            $loading.innerHTML = `<p style="color:red;">Error: ${err.message}</p>`;
        }
    });

})();
