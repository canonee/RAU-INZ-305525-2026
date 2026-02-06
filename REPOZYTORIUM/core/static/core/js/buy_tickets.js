document.addEventListener('DOMContentLoaded', function() {
    
    // --- STAN APLIKACJI ---
    let state = {
        date: null,
        zone: null,
        type: null,
        duration: null,
        time: null,
        basePrice: 0,
        discount: 0,
        activePromoName: null,
        finalPrice: 0
    };

    let cart = [];

    // --- ELEMENTY DOM ---
    const dom = {
        dateInput: document.getElementById('date-picker'),
        step2: document.getElementById('step-2'),
        zonesGrid: document.getElementById('zones-grid'),
        step3: document.getElementById('step-3'),
        tariffSelector: document.getElementById('tariff-selector'),
        durationSelect: document.getElementById('duration-select'),
        timeSelect: document.getElementById('time-select'),
        promoInput: document.getElementById('promo-code-input'),
        checkPromoBtn: document.getElementById('check-promo-btn'),
        promoMsg: document.getElementById('promo-message'),
        priceDisplay: document.getElementById('single-ticket-price'),
        oldPriceDisplay: document.getElementById('old-price'),
        addBtn: document.getElementById('add-to-cart-btn'),
        summaryBox: document.getElementById('order-summary-box'),
        cartList: document.getElementById('cart-items-list'),
        finalTotal: document.getElementById('final-total-price'),
        hiddenInput: document.getElementById('tickets-data-input')
    };

    // --- INIT ---
    dom.dateInput.setAttribute('min', new Date().toISOString().split('T')[0]);

    // 1. Sprawdzenie, czy mamy przywrócony koszyk (powrót ze strony płatności)
    if (typeof PENDING_ORDER !== 'undefined' && PENDING_ORDER.length > 0) {
        cart = PENDING_ORDER;
        renderCart(); // Wyświetl koszyk od razu
        
        // Przywróć stan daty z pierwszego biletu w koszyku (żeby formularz nie był pusty)
        if (cart[0] && cart[0].date) {
            state.date = cart[0].date;
            dom.dateInput.value = state.date;
            dom.step2.classList.remove('hidden');
            renderZones();
            
            // Sprawdź auto-promocje dla tej daty
            checkAutomaticPromos();
        }
    }

    // --- EVENT LISTENERS ---
    dom.dateInput.addEventListener('change', function() {
        state.date = this.value;
        state.zone = null;
        resetStep3();
        
        if (!state.date) {
            dom.step2.classList.add('hidden');
            return;
        }

        if (typeof HOLIDAYS !== 'undefined' && HOLIDAYS.includes(state.date)) {
            alert("W tym dniu Aquapark jest nieczynny (Święto).");
            this.value = '';
            dom.step2.classList.add('hidden');
            return;
        }

        checkAutomaticPromos(); 
        renderZones();
        dom.step2.classList.remove('hidden');
    });

    dom.durationSelect.addEventListener('change', function() {
        state.duration = this.value;
        updatePriceAndButton();
    });

    dom.timeSelect.addEventListener('change', function() {
        state.time = this.value;
        updatePriceAndButton();
    });

    dom.checkPromoBtn.addEventListener('click', checkManualPromoCode);
    dom.addBtn.addEventListener('click', addToCart);

    // --- LOGIKA ---

    function checkAutomaticPromos() {
        state.discount = 0;
        state.activePromoName = null;
        dom.promoMsg.innerText = "";
        dom.promoMsg.className = "promo-msg";
        dom.promoInput.value = ""; 

        const autoPromos = PROMOS.filter(p => 
            !p.code && 
            state.date >= p.start && 
            state.date <= p.end
        );

        if (autoPromos.length > 0) {
            const bestPromo = autoPromos.reduce((prev, current) => 
                (prev.discount > current.discount) ? prev : current
            );

            state.discount = bestPromo.discount / 100;
            state.activePromoName = bestPromo.name;
            
            dom.promoMsg.innerText = `Promocja automatyczna: ${bestPromo.name} (-${bestPromo.discount}%)`;
            dom.promoMsg.className = 'promo-msg promo-success';
        }
        recalculateCart();
    }

    function checkManualPromoCode() {
        const code = dom.promoInput.value.trim().toUpperCase();
        if (!code) {
            checkAutomaticPromos();
            return;
        }

        const promo = PROMOS.find(p => 
            p.code && 
            p.code.toUpperCase() === code && 
            state.date >= p.start && 
            state.date <= p.end
        );

        if (promo) {
            if ((promo.discount / 100) >= state.discount) {
                state.discount = promo.discount / 100;
                state.activePromoName = promo.name;
                dom.promoMsg.innerText = `Kod aktywny: ${promo.code} (-${promo.discount}%)`;
                dom.promoMsg.className = 'promo-msg promo-success';
            } else {
                dom.promoMsg.innerText = `Twój kod daje mniejszy rabat niż aktywna promocja automatyczna (-${state.discount*100}%). Zostawiamy lepszą ofertę!`;
                dom.promoMsg.className = 'promo-msg promo-info';
            }
        } else {
            dom.promoMsg.innerText = "Kod nieprawidłowy lub nieaktywny w tej dacie.";
            dom.promoMsg.className = 'promo-msg promo-error';
        }

        updatePriceAndButton(); 
        recalculateCart();
    }

    function renderZones() {
        const zones = [
            { id: 'pool', name: 'Basen', icon: '🏊' },
            { id: 'sauna', name: 'Saunarium', icon: '🔥' },
            { id: 'spa', name: 'SPA', icon: '💆‍♀️' }
        ];

        dom.zonesGrid.innerHTML = '';
        zones.forEach(z => {
            const isMaintenance = (typeof MAINTENANCES !== 'undefined') && MAINTENANCES.some(m => 
                m.zone === z.id && state.date >= m.start && state.date <= m.end
            );

            const div = document.createElement('div');
            div.className = `zone-card ${isMaintenance ? 'disabled' : ''}`;
            div.innerHTML = `
                <span class="zone-icon">${z.icon}</span>
                <span class="zone-name">${z.name}</span>
                ${isMaintenance ? '<div style="color:red; font-size:12px; margin-top:5px;">Przerwa techniczna</div>' : ''}
            `;
            if(!isMaintenance) {
                div.onclick = () => selectZone(z.id, div);
            }
            dom.zonesGrid.appendChild(div);
        });
    }

    function selectZone(zoneId, cardElement) {
        document.querySelectorAll('.zone-card').forEach(c => c.classList.remove('selected'));
        cardElement.classList.add('selected');
        state.zone = zoneId;
        dom.step3.classList.remove('hidden');
        renderConfigurator();
    }

    function renderConfigurator() {
        const dateObj = new Date(state.date);
        const day = dateObj.getDay();
        const isWeekend = (day === 0 || day === 6);
        const currentDayType = isWeekend ? 'weekend' : 'weekday';

        const filteredPrices = PRICES.filter(p => 
            p.zone === state.zone && 
            p.day_type === currentDayType
        );

        const labels = { 'normal': 'Normalny', 'reduced': 'Ulgowy', 'child': 'Dziecięcy' };
        const order = ['normal', 'reduced', 'child'];
        const availableTypes = [...new Set(filteredPrices.map(p => p.type))];
        const sortedTypes = availableTypes.sort((a, b) => order.indexOf(a) - order.indexOf(b));

        dom.tariffSelector.innerHTML = '';
        sortedTypes.forEach((type, index) => {
            const div = document.createElement('div');
            div.className = 'pill-option';
            div.innerText = labels[type] || type;
            
            div.onclick = () => {
                document.querySelectorAll('.pill-option').forEach(p => p.classList.remove('selected'));
                div.classList.add('selected');
                state.type = type;
                updateDurations(filteredPrices); 
            };
            
            dom.tariffSelector.appendChild(div);
            if (index === 0) div.click();
        });
        
        if (sortedTypes.length === 0) {
            dom.durationSelect.innerHTML = '<option>Brak cennika</option>';
        }

        renderTimeSlots();
    }

    function updateDurations(filteredPrices) {
        const matching = filteredPrices.filter(p => p.type === state.type);
        const durationOrder = ['30min', '1h', '2h', '3h', 'Cały dzień', 'Zabieg'];
        
        const durations = [...new Set(matching.map(p => p.duration))].sort((a, b) => {
            return durationOrder.indexOf(a) - durationOrder.indexOf(b);
        });

        dom.durationSelect.innerHTML = '';
        durations.forEach(dur => {
            const opt = document.createElement('option');
            opt.value = dur;
            opt.innerText = dur;
            dom.durationSelect.appendChild(opt);
        });

        if(durations.length > 0) {
            state.duration = durations[0];
            dom.durationSelect.value = state.duration;
            updatePriceAndButton(matching);
        } else {
            state.duration = null;
            updatePriceAndButton();
        }
    }

    function renderTimeSlots() {
        let closeHour = 22;
        if(typeof CLOSING_HOUR !== 'undefined' && CLOSING_HOUR) {
            closeHour = parseInt(CLOSING_HOUR.split(':')[0]);
        }

        let html = '';
        const now = new Date();
        const isToday = state.date === now.toISOString().split('T')[0];
        const currentHour = now.getHours();

        for (let h = 8; h < closeHour; h++) {
            if (isToday && h <= currentHour) continue;
            
            const timeStr = `${h.toString().padStart(2, '0')}:00`;
            html += `<option value="${timeStr}">${timeStr}</option>`;
        }
        
        dom.timeSelect.innerHTML = html || '<option value="">Brak terminów na dziś</option>';
        if(dom.timeSelect.options.length > 0 && dom.timeSelect.value !== "") {
            state.time = dom.timeSelect.options[0].value;
            dom.timeSelect.value = state.time;
        } else {
            state.time = null;
        }
        
        updatePriceAndButton();
    }

    function recalculateCart() {
        // Przeliczamy ceny w koszyku jeśli zmienił się rabat
        cart.forEach(item => {
            item.price = item.basePrice * (1 - state.discount);
            item.discountApplied = state.discount > 0;
        });
        renderCart();
    }

    function updatePriceAndButton(preFilteredPrices = null) {
        if (!state.zone || !state.type || !state.duration) {
            dom.priceDisplay.innerText = "---";
            dom.addBtn.disabled = true;
            return;
        }

        let searchPool = preFilteredPrices;
        if (!searchPool) {
            const dateObj = new Date(state.date);
            const day = dateObj.getDay();
            const isWeekend = (day === 0 || day === 6);
            const currentDayType = isWeekend ? 'weekend' : 'weekday';
            searchPool = PRICES.filter(p => p.day_type === currentDayType);
        }

        const match = searchPool.find(p => 
            p.zone === state.zone && 
            p.type === state.type && 
            p.duration === state.duration
        );

        if (match) {
            state.basePrice = match.price;
            state.finalPrice = state.basePrice * (1 - state.discount);
            
            if (state.discount > 0) {
                dom.oldPriceDisplay.style.display = 'inline';
                dom.oldPriceDisplay.innerText = state.basePrice.toFixed(2) + ' zł';
            } else {
                dom.oldPriceDisplay.style.display = 'none';
            }
            
            dom.priceDisplay.innerText = state.finalPrice.toFixed(2);
            dom.addBtn.disabled = !state.time;
        } else {
            dom.priceDisplay.innerText = "---";
            dom.addBtn.disabled = true;
        }
    }

    function addToCart() {
        const currentFinalPrice = state.basePrice * (1 - state.discount);

        cart.push({
            date: state.date,
            zone: state.zone,
            type: state.type,
            duration: state.duration,
            start_time: state.time,
            basePrice: state.basePrice,
            price: currentFinalPrice,
            discountApplied: state.discount > 0
        });

        renderCart();
        dom.summaryBox.scrollIntoView({ behavior: 'smooth' });
    }

    function renderCart() {
        if (cart.length > 0) {
            dom.summaryBox.classList.remove('hidden');
        } else {
            dom.summaryBox.classList.add('hidden');
        }

        dom.cartList.innerHTML = '';
        let total = 0;

        const zoneNames = { 'pool': 'Basen', 'sauna': 'Saunarium', 'spa': 'SPA' };
        const typeNames = { 'normal': 'Normalny', 'reduced': 'Ulgowy', 'child': 'Dziecięcy' };

        cart.forEach((item, idx) => {
            total += item.price;
            
            const zoneDisplay = zoneNames[item.zone] || item.zone;
            const typeDisplay = typeNames[item.type] || item.type;

            const div = document.createElement('div');
            div.className = 'cart-item';
            div.innerHTML = `
                <div>
                    <strong>${zoneDisplay}</strong> (${item.duration}) ${item.discountApplied ? '<span style="color:green; font-size:10px;">(Rabat)</span>' : ''}<br>
                    <small>${item.date} | ${item.start_time} | ${typeDisplay}</small>
                </div>
                <div style="display:flex; align-items:center; gap:15px;">
                    <div style="text-align:right">
                        ${item.discountApplied ? `<s style="color:#999; font-size:11px;">${item.basePrice.toFixed(2)}</s><br>` : ''}
                        <strong>${item.price.toFixed(2)} zł</strong>
                    </div>
                    <span class="cart-remove" onclick="removeCartItem(${idx})">✕</span>
                </div>
            `;
            dom.cartList.appendChild(div);
        });

        dom.finalTotal.innerText = total.toFixed(2);
        dom.hiddenInput.value = JSON.stringify(cart);
    }

    function resetStep3() {
        dom.step3.classList.add('hidden');
        dom.addBtn.disabled = true;
        state.type = null;
        state.duration = null;
    }

    window.removeCartItem = function(index) {
        cart.splice(index, 1);
        renderCart();
    };

});