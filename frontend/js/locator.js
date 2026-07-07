/**
 * Clinic & Pharmacy Finder Logic
 * Uses Leaflet.js with OpenStreetMap and Overpass API.
 * Supports filtering by Pharmacy, Hospital, and Clinic with color-coded markers.
 */

(function () {
    'use strict';

    let map;
    let markers = [];
    let userMarker;
    let userLat = null;
    let userLon = null;

    const $btnLocate = document.getElementById('btn-locate');
    const $mapStatus = document.getElementById('map-status');
    const filterBtns = document.querySelectorAll('.filter-btn');

    // Marker color config
    const FACILITY_CONFIG = {
        pharmacy: { color: '#10b981', label: '💊 Pharmacy' },
        hospital: { color: '#ef4444', label: '🏥 Hospital' },
        clinic:   { color: '#3b82f6', label: '🩺 Clinic' }
    };

    // Create a pin-pointer SVG icon for a given color
    function createPinIcon(color) {
        const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="28" height="42" viewBox="0 0 28 42">
            <defs><filter id="s" x="-20%" y="-10%" width="140%" height="130%"><feDropShadow dx="0" dy="1" stdDeviation="1.5" flood-opacity="0.3"/></filter></defs>
            <path d="M14 0C6.268 0 0 6.268 0 14c0 10.5 14 28 14 28s14-17.5 14-28C28 6.268 21.732 0 14 0z" fill="${color}" filter="url(#s)"/>
            <circle cx="14" cy="14" r="6" fill="white"/>
        </svg>`;
        return L.icon({
            iconUrl: 'data:image/svg+xml;base64,' + btoa(svg),
            iconSize: [28, 42],
            iconAnchor: [14, 42],
            popupAnchor: [0, -36]
        });
    }

    function createUserPinIcon() {
        const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="32" height="46" viewBox="0 0 32 46">
            <defs><filter id="s" x="-20%" y="-10%" width="140%" height="130%"><feDropShadow dx="0" dy="1" stdDeviation="1.5" flood-opacity="0.35"/></filter></defs>
            <path d="M16 0C7.163 0 0 7.163 0 16c0 12 16 30 16 30s16-18 16-30C32 7.163 24.837 0 16 0z" fill="#1ed760" filter="url(#s)"/>
            <circle cx="16" cy="16" r="7" fill="white"/>
            <circle cx="16" cy="16" r="4" fill="#1ed760"/>
        </svg>`;
        return L.icon({
            iconUrl: 'data:image/svg+xml;base64,' + btoa(svg),
            iconSize: [32, 46],
            iconAnchor: [16, 46],
            popupAnchor: [0, -40]
        });
    }

    // Initialize Map
    function initMap(lat = 20.5937, lng = 78.9629, zoom = 5) {
        if (!map) {
            map = L.map('map').setView([lat, lng], zoom);
            L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
                attribution: '&copy; OpenStreetMap contributors'
            }).addTo(map);
        } else {
            map.setView([lat, lng], zoom);
        }
    }

    // Get active filter types
    function getActiveFilters() {
        const active = [];
        filterBtns.forEach(btn => {
            if (btn.classList.contains('active')) {
                active.push(btn.dataset.type);
            }
        });
        return active;
    }

    // Determine if a facility is currently open based on opening_hours tag
    function isOpenNow(openingHoursStr) {
        if (!openingHoursStr) return null; // unknown
        const lower = openingHoursStr.toLowerCase().trim();
        if (lower === '24/7') return true;
        // Simple heuristic: try to match "Mo-Fr 09:00-18:00" style
        // For production, use a proper parser. Here we return null for complex formats.
        return null;
    }

    // Generic high-quality images from Unsplash for our facility types
    const facilityImages = {
        pharmacy: 'https://images.unsplash.com/photo-1587854692152-cbe660dbde88?auto=format&fit=crop&q=80&w=300&h=150',
        hospital: 'https://images.unsplash.com/photo-1519494026892-80bbd2d6fd0d?auto=format&fit=crop&q=80&w=300&h=150',
        clinic: 'https://images.unsplash.com/photo-1586773860418-d37222d8fce3?auto=format&fit=crop&q=80&w=300&h=150'
    };

    // Create a pin-pointer marker
    function createMarker(lat, lon, facility) {
        const config = FACILITY_CONFIG[facility.type] || FACILITY_CONFIG.pharmacy;
        const name = facility.name || config.label;
        const hours = facility.opening_hours || '';
        const address = facility.address || '';
        const phone = facility.phone || '';
        const website = facility.website || '';
        const imageUrl = facilityImages[facility.type] || facilityImages.pharmacy;
        
        const openStatus = isOpenNow(hours);
        let openBadge = '';
        if (hours) {
            if (openStatus === true) {
                openBadge = '<span style="background:#dcfce7;color:#166534;padding:3px 8px;border-radius:12px;font-size:0.7rem;font-weight:700;">Open Now</span>';
            } else if (openStatus === false) {
                openBadge = '<span style="background:#fee2e2;color:#991b1b;padding:3px 8px;border-radius:12px;font-size:0.7rem;font-weight:700;">Closed</span>';
            }
        }

        const hoursLine = hours ? `<div style="margin-top: 6px; font-size: 0.85rem; color: #4b5563;">🕒 ${hours}</div>` : '';
        const addressLine = address ? `<div style="margin-top: 6px; font-size: 0.85rem; color: #4b5563; line-height: 1.3;">📍 ${address}</div>` : '';
        const phoneLine = phone ? `<div style="margin-top: 6px; font-size: 0.85rem; color: #4b5563;">📞 <a href="tel:${phone}" style="color: #0d9488; text-decoration: none;">${phone}</a></div>` : '';
        const websiteLine = website ? `<div style="margin-top: 6px; font-size: 0.85rem; color: #4b5563;">🌐 <a href="${website}" target="_blank" rel="noopener" style="color: #0d9488; text-decoration: none;">Visit Website</a></div>` : '';
        
        const directionsUrl = `https://www.google.com/maps/dir/?api=1&origin=${userLat},${userLon}&destination=${lat},${lon}`;

        const popupContent = `
            <div style="min-width:220px; max-width:260px; font-family: 'Inter', sans-serif; overflow: hidden; border-radius: 8px;">
                <div style="width: 100%; height: 120px; background: url('${imageUrl}') center/cover no-repeat; margin: -14px -20px 10px -20px; width: calc(100% + 40px); border-radius: 12px 12px 0 0;"></div>
                <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 8px;">
                    <b style="font-size:1rem; color: #111827; line-height: 1.2;">${name}</b>
                    ${openBadge}
                </div>
                ${addressLine}
                ${hoursLine}
                ${phoneLine}
                ${websiteLine}
                <div style="margin-top: 14px; margin-bottom: 4px;">
                    <a href="${directionsUrl}" target="_blank" rel="noopener" 
                       style="display:flex;justify-content:center;align-items:center;gap:6px;padding:8px 14px;background:linear-gradient(135deg,#0d9488,#14b8a6);color:#fff;border-radius:8px;font-size:0.85rem;font-weight:600;text-decoration:none; transition: opacity 0.2s;">
                        🧭 Get Directions
                    </a>
                </div>
            </div>
        `;

        const marker = L.marker([lat, lon], {
            icon: createPinIcon(config.color)
        }).addTo(map).bindPopup(popupContent, { minWidth: 240, className: 'custom-card-popup' });

        markers.push(marker);
    }


    // Fetch facilities from Geoapify via backend proxy
    async function fetchFacilities(lat, lon, radius = 5000) {
        const activeTypes = getActiveFilters();
        if (activeTypes.length === 0) {
            $mapStatus.textContent = 'Please select at least one facility type.';
            return;
        }

        $mapStatus.innerHTML = '<span class="spinner" style="width:16px;height:16px;display:inline-block;vertical-align:middle;margin-right:8px;border-width:2px;"></span> Searching nearby facilities...';

        // Map UI filters to Geoapify categories
        let geoapifyCategories = [];
        if (activeTypes.includes('pharmacy')) geoapifyCategories.push('commercial.health_and_beauty.pharmacy');
        if (activeTypes.includes('hospital')) geoapifyCategories.push('healthcare.hospital');
        if (activeTypes.includes('clinic')) geoapifyCategories.push('healthcare.clinic_or_praxis');
        
        const categoriesStr = geoapifyCategories.join(',');
        
        // Geoapify filter uses a circle for 'around' searches: circle:lon,lat,radiusMeters
        const filterStr = `circle:${lon},${lat},${radius}`;

        try {
            const res = await fetch(`/api/places?categories=${categoriesStr}&filter=${filterStr}&limit=50`);
            const data = await res.json();

            // Clear existing markers (keep user marker)
            markers.forEach(m => map.removeLayer(m));
            markers = [];

            if (!data.features || data.features.length === 0) {
                $mapStatus.textContent = `No facilities found within ${radius / 1000}km.`;
                return;
            }

            let counts = { pharmacy: 0, hospital: 0, clinic: 0 };

            data.features.forEach(feature => {
                const props = feature.properties;
                const pLat = props.lat;
                const pLon = props.lon;
                if (!pLat || !pLon) return;
                
                // Determine our UI type from Geoapify categories
                let uiType = 'pharmacy';
                if (props.categories) {
                    if (props.categories.includes('healthcare.hospital')) uiType = 'hospital';
                    else if (props.categories.includes('healthcare.clinic_or_praxis')) uiType = 'clinic';
                }

                createMarker(pLat, pLon, {
                    type: uiType,
                    name: props.name || props.address_line1 || 'Unknown Facility',
                    opening_hours: props.opening_hours || '',
                    address: props.formatted || props.address_line2 || '',
                    phone: (props.datasource && props.datasource.raw && props.datasource.raw.phone) || (props.contact && props.contact.phone) || '',
                    website: (props.datasource && props.datasource.raw && props.datasource.raw.website) || props.website || ''
                });

                if (counts[uiType] !== undefined) counts[uiType]++;
            });

            const parts = [];
            if (counts.pharmacy > 0) parts.push(`${counts.pharmacy} pharmacies`);
            if (counts.hospital > 0) parts.push(`${counts.hospital} hospitals`);
            if (counts.clinic > 0) parts.push(`${counts.clinic} clinics`);
            $mapStatus.textContent = `Found ${parts.join(', ')} nearby!`;

        } catch (error) {
            console.error('API error:', error);
            $mapStatus.textContent = 'Failed to load facilities. Try again later.';
        }
    }

    // Filter button toggle handler
    filterBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            btn.classList.toggle('active');
            // Re-fetch if we already have user location
            if (userLat && userLon) {
                fetchFacilities(userLat, userLon, 5000);
            }
        });
    });

    // Geolocation handler
    $btnLocate.addEventListener('click', () => {
        $mapStatus.innerHTML = '<span class="spinner" style="width:16px;height:16px;display:inline-block;vertical-align:middle;margin-right:8px;border-width:2px;"></span> Locating you...';
        $btnLocate.disabled = true;

        if (!navigator.geolocation) {
            $mapStatus.textContent = 'Geolocation is not supported by your browser.';
            $btnLocate.disabled = false;
            return;
        }

        navigator.geolocation.getCurrentPosition(
            (position) => {
                userLat = position.coords.latitude;
                userLon = position.coords.longitude;

                initMap(userLat, userLon, 14);

                // Add user marker
                if (userMarker) map.removeLayer(userMarker);
                userMarker = L.marker([userLat, userLon], {
                    icon: createUserPinIcon()
                }).addTo(map).bindPopup('<b>📍 You are here</b>').openPopup();

                fetchFacilities(userLat, userLon, 5000);
                $btnLocate.disabled = false;
            },
            (error) => {
                $btnLocate.disabled = false;
                const msgs = {
                    1: 'Location access denied. Please allow location permissions.',
                    2: 'Location information is unavailable.',
                    3: 'The request to get user location timed out.'
                };
                $mapStatus.textContent = msgs[error.code] || 'An unknown error occurred.';
            }
        );
    });

    // Initialize an empty map
    initMap();

})();
