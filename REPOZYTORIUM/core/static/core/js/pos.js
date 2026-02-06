document.addEventListener('DOMContentLoaded', function() {
    
    // --- STAN POS ---
    let state = {
        date: document.getElementById('pos-date').value || new Date().toISOString().split('T')[0],
        time: null,
        zone: null,
        tariff: null,
        duration: null,
        currentPrice: 0,
        activeDiscount: 0,
        activePromoCode: null // 'AUTO' lub kod ręczny
    };

    let cart = [];

    // --- ELEMENTY DOM ---
    const dom = {
        dateInput: document.getElementById('pos-date'),
        timeSelect: document.getElementById('pos-time'),
        clientEmailInput: document.getElementById('pos-client-email'),
        zoneBtns: document.querySelectorAll('.pos-btn-zone'),
        tariffContainer: document.getElementById('tariff-container'),
        durationContainer: document.getElementById('duration-container'),
        priceDisplay: document.getElementById('current-price'),
        addBtn: document.getElementById('add-btn'),
        cartList: document.getElementById('cart-list'),
        cartTotal: document.getElementById('cart-total'),
        promoInput: document.getElementById('promo-code'),
        promoBtn: document.getElementById('apply-promo-btn'),
        promoStatus: document.getElementById('promo-status'),
        form: document.getElementById('pos-form'),
        hiddenInput: document.getElementById('cart-data-input'),
        hiddenEmailInput: document.getElementById('client-email-hidden'),
        finalizeBtn: document.getElementById('finalize-btn'),
        clearCartBtn: document.getElementById('clear-cart-btn'),
        
        // --- NOWE ELEMENTY MODALA ---
        modal: document.getElementById('payment-modal'),
        modalTotalDisplay: document.getElementById('modal-total-display'),
        modalConfirmCheckbox: document.getElementById('payment-confirmed-checkbox'),
        btnModalConfirm: document.getElementById('btn-confirm-transaction'),
        btnModalCancel: document.getElementById('btn-cancel-modal')
    };

    // --- INICJALIZACJA ---
    console.log("Inicjalizacja JS POS...");
    generateTimeSlots();
    checkAutomaticPromos(); 

    // --- EVENT LISTENERS ---
    dom.dateInput.addEventListener('change', (e) => {
        state.date = e.target.value;
        state.zone = null; 
        resetSelection();
        generateTimeSlots();
        checkAutomaticPromos();
    });

    dom.timeSelect.addEventListener('change', (e) => {
        state.time = e.target.value;
        checkReady();
    });

    dom.zoneBtns.forEach(btn => {
        btn.addEventListener('click', function() {
            const zoneId = this.getAttribute('data-zone');
            dom.zoneBtns.forEach(b => b.classList.remove('selected'));
            this.classList.add('selected');
            state.zone = zoneId;
            renderTariffs();
        });
    });

    dom.addBtn.addEventListener('click', addToCart);
    dom.promoBtn.addEventListener('click', applyManualPromoCode);
    dom.clearCartBtn.addEventListener('click', clearCart);

    // WAŻNE: Zmiana zdarzenia dla przycisku ZATWIERDŹ
    dom.finalizeBtn.addEventListener('click', openPaymentModal);

    // Obsługa Modala
    if(dom.btnModalCancel) {
        dom.btnModalCancel.addEventListener('click', closePaymentModal);
    }
    if(dom.btnModalConfirm) {
        dom.btnModalConfirm.addEventListener('click', submitTransaction);
    }
    if(dom.modalConfirmCheckbox) {
        dom.modalConfirmCheckbox.addEventListener('change', function() {
            dom.btnModalConfirm.disabled = !this.checked;
        });
    }

    document.addEventListener('keydown', (e) => {
        // Skrót F10 otwiera modal
        if(e.key === 'F10') { 
            e.preventDefault(); 
            openPaymentModal(); 
        }
        if(e.key === 'Enter' && !dom.addBtn.disabled && document.activeElement !== dom.promoInput) {
            e.preventDefault(); addToCart();
        }
    });

    // --- LOGIKA BIZNESOWA ---

    function checkAutomaticPromos() {
        state.activeDiscount = 0;
        state.activePromoCode = null;
        dom.promoStatus.innerText = "";
        dom.promoStatus.className = "promo-status";
        
        const autoPromos = PROMOS.filter(p => 
            (!p.code || p.code.trim() === "") && 
            state.date >= p.start_date && 
            state.date <= p.end_date
        );

        if (autoPromos.length > 0) {
            const bestPromo = autoPromos.reduce((prev, current) => 
                (prev.discount_percentage > current.discount_percentage) ? prev : current
            );

            state.activeDiscount = bestPromo.discount_percentage / 100;
            state.activePromoCode = 'AUTO';
            
            dom.promoStatus.innerText = `Promocja automatyczna: ${bestPromo.name} (-${bestPromo.discount_percentage}%)`;
            dom.promoStatus.className = 'promo-status success';
        }
        recalculateCart();
    }

    function applyManualPromoCode() {
        const codeInput = dom.promoInput.value.trim();
        
        if (!codeInput) {
            checkAutomaticPromos();
            return;
        }
        
        const code = codeInput.toUpperCase();
        
        const promo = PROMOS.find(p => 
            p.code && 
            p.code.toUpperCase() === code && 
            state.date >= p.start_date && 
            state.date <= p.end_date
        );

        if (promo) {
            const newDiscount = promo.discount_percentage / 100;
            if (newDiscount >= state.activeDiscount) {
                state.activeDiscount = newDiscount;
                state.activePromoCode = promo.code;
                
                dom.promoStatus.innerText = `Kod aktywny: ${promo.code} (-${promo.discount_percentage}%)`;
                dom.promoStatus.className = 'promo-status success';
            } else {
                dom.promoStatus.innerText = `Twój kod daje mniej (-${promo.discount_percentage}%) niż automat (-${state.activeDiscount*100}%). Zostawiamy lepszą ofertę.`;
                dom.promoStatus.className = 'promo-status';
            }
        } else {
            dom.promoStatus.innerText = "Kod nieprawidłowy lub nieaktywny.";
            dom.promoStatus.className = 'promo-status error';
        }
        recalculateCart();
    }

    function renderTariffs() {
        const relevantPrices = getPricesForCurrentConfig();
        if (relevantPrices.length === 0) {
            dom.tariffContainer.innerHTML = '<div class="empty-state" style="color:red">Brak cennika!</div>';
            return;
        }

        const types = [...new Set(relevantPrices.map(p => p.ticket_type))].sort(sortTypes);
        const labels = { 'normal': 'Normalny', 'reduced': 'Ulgowy', 'child': 'Dziecięcy' };

        dom.tariffContainer.innerHTML = '';
        types.forEach((type, idx) => {
            const btn = document.createElement('div');
            btn.className = 'pos-btn-pill';
            btn.innerText = labels[type] || type;
            btn.onclick = () => {
                document.querySelectorAll('#tariff-container .pos-btn-pill').forEach(b => b.classList.remove('selected'));
                btn.classList.add('selected');
                state.tariff = type;
                renderDurations();
            };
            dom.tariffContainer.appendChild(btn);
            if(idx === 0) btn.click();
        });
    }

    function renderDurations() {
        const relevantPrices = getPricesForCurrentConfig();
        const matching = relevantPrices.filter(p => p.ticket_type === state.tariff);
        const durations = [...new Set(matching.map(p => p.duration))].sort(sortDurations);

        dom.durationContainer.innerHTML = '';
        durations.forEach((dur, idx) => {
            const btn = document.createElement('div');
            btn.className = 'pos-btn-pill';
            btn.innerText = dur;
            btn.onclick = () => {
                document.querySelectorAll('#duration-container .pos-btn-pill').forEach(b => b.classList.remove('selected'));
                btn.classList.add('selected');
                state.duration = dur;
                calculateCurrentItemPrice();
            };
            dom.durationContainer.appendChild(btn);
            if(idx === 0) btn.click();
        });
    }

    function getPricesForCurrentConfig() {
        const d = new Date(state.date);
        const day = d.getDay();
        const isWeekend = (day === 0 || day === 6);
        const dayType = isWeekend ? 'weekend' : 'weekday';

        return PRICES.filter(p => p.zone === state.zone && p.day_type === dayType);
    }

    function calculateCurrentItemPrice() {
        const prices = getPricesForCurrentConfig();
        const match = prices.find(p => p.ticket_type === state.tariff && p.duration === state.duration);

        if (match) {
            state.currentPrice = parseFloat(match.price);
            dom.priceDisplay.innerText = state.currentPrice.toFixed(2);
            checkReady();
        } else {
            state.currentPrice = 0;
            dom.priceDisplay.innerText = "---";
            dom.addBtn.disabled = true;
        }
    }

    function checkReady() {
        const isReady = state.date && state.time && state.zone && state.tariff && state.duration && state.currentPrice > 0;
        dom.addBtn.disabled = !isReady;
    }

    // --- KOSZYK ---

    function addToCart() {
        const finalPrice = state.currentPrice * (1 - state.activeDiscount);

        cart.push({
            id: Date.now(),
            name: formatItemName(),
            details: `${state.date} | ${state.time} | ${formatType(state.tariff)}`,
            basePrice: state.currentPrice, 
            finalPrice: finalPrice,
            isDiscounted: state.activeDiscount > 0
        });

        renderCart();
    }

    function recalculateCart() {
        cart.forEach(item => {
            item.finalPrice = item.basePrice * (1 - state.activeDiscount);
            item.isDiscounted = state.activeDiscount > 0;
        });
        renderCart();
    }

    function renderCart() {
        dom.cartList.innerHTML = '';
        let total = 0;

        if (cart.length === 0) dom.cartList.innerHTML = '<div class="empty-cart">Koszyk jest pusty</div>';

        cart.forEach(item => {
            total += item.finalPrice;
            
            const div = document.createElement('div');
            div.className = 'cart-item-pos';
            div.innerHTML = `
                <div class="item-info">
                    <b>${item.name}</b>
                    <span style="color:#666;">${item.details}</span>
                    ${item.isDiscounted ? '<span style="color:green; font-weight:bold; font-size:11px;">(RABAT)</span>' : ''}
                </div>
                <div style="display:flex; align-items:center;">
                    <div class="item-price">
                        ${item.isDiscounted ? `<s style="color:#ccc; font-size:12px;">${item.basePrice.toFixed(2)}</s><br>` : ''}
                        ${item.finalPrice.toFixed(2)}
                    </div>
                    <div class="btn-del" data-id="${item.id}">✕</div>
                </div>
            `;
            div.querySelector('.btn-del').addEventListener('click', () => removeFromCart(item.id));
            dom.cartList.appendChild(div);
        });

        let totalText = total.toFixed(2) + ' PLN';
        dom.cartTotal.innerText = totalText;
        dom.hiddenInput.value = JSON.stringify(cart);
        
        // Aktualizacja kwoty w modalu
        if(dom.modalTotalDisplay) {
            dom.modalTotalDisplay.innerText = totalText;
        }
    }

    function removeFromCart(id) {
        cart = cart.filter(i => i.id !== id);
        renderCart();
    }

    function clearCart() {
        if(confirm("Wyczyścić?")) {
            cart = [];
            checkAutomaticPromos();
            dom.promoInput.value = '';
            renderCart();
        }
    }

    // --- NOWA FUNKCJA OBSŁUGI MODALA ---
    function openPaymentModal() {
        if(cart.length === 0) {
            alert("Koszyk pusty");
            return;
        }
        
        // Przepisujemy e-mail do ukrytego pola
        dom.hiddenEmailInput.value = dom.clientEmailInput.value.trim();
        
        // Resetujemy stan modala
        dom.modalConfirmCheckbox.checked = false;
        dom.btnModalConfirm.disabled = true;
        
        // Otwieramy modal (zmiana display na flex)
        dom.modal.style.display = 'flex';
    }

    function closePaymentModal() {
        dom.modal.style.display = 'none';
    }

    function submitTransaction() {
        // To jest moment faktycznego wysłania formularza
        dom.form.submit();
    }

    // --- HELPERY ---
    function generateTimeSlots() {
        let closeHour = 22;
        if (typeof CLOSING_HOUR !== 'undefined' && CLOSING_HOUR) {
            closeHour = parseInt(CLOSING_HOUR.split(':')[0]);
        }
        let html = '';
        for(let h=8; h<closeHour; h++) {
            let t = `${h.toString().padStart(2,'0')}:00`;
            html += `<option value="${t}">${t}</option>`;
        }
        dom.timeSelect.innerHTML = html;
        if(html) state.time = dom.timeSelect.value;
    }

    function formatItemName() {
        const zones = { 'pool':'Basen', 'sauna':'Saunarium', 'spa':'SPA' };
        return `${zones[state.zone] || state.zone} (${state.duration})`;
    }
    
    function formatType(typeKey) {
        const labels = { 'normal': 'Normalny', 'reduced': 'Ulgowy', 'child': 'Dziecięcy' };
        return labels[typeKey] || typeKey;
    }

    function resetSelection() {
        dom.tariffContainer.innerHTML = '<div class="empty-state">Wybierz strefę...</div>';
        dom.durationContainer.innerHTML = '<div class="empty-state">...</div>';
        dom.zoneBtns.forEach(b => b.classList.remove('selected'));
        state.currentPrice = 0;
        dom.priceDisplay.innerText = "0.00";
        checkReady();
    }

    const typeOrder = ['normal', 'reduced', 'child'];
    const sortTypes = (a,b) => typeOrder.indexOf(a) - typeOrder.indexOf(b);
    const durOrder = ['30min', '1h', '2h', '3h', 'Cały dzień', 'Zabieg'];
    const sortDurations = (a,b) => durOrder.indexOf(a) - durOrder.indexOf(b);
});