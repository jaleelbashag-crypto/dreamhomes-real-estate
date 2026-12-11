let authMode = 'login';

// ===== Property Search, Budget Filter & Sorting =====
function searchProperties() {
    const locationInput = document.getElementById('location').value.toLowerCase().trim();
    const typeInput = document.getElementById('propertyType').value;
    const purposeInput = document.getElementById('purpose').value;
    const priceRangeInput = document.getElementById('priceRange').value;
    const sortOrder = document.getElementById('sortOrder').value;

    const container = document.getElementById('propertyContainer');
    const cards = Array.from(container.querySelectorAll('.property-card'));

    // 1. Sort cards if requested
    if (sortOrder === 'low-to-high') {
        cards.sort((a, b) => Number(a.dataset.price) - Number(b.dataset.price));
    } else if (sortOrder === 'high-to-low') {
        cards.sort((a, b) => Number(b.dataset.price) - Number(a.dataset.price));
    }
    cards.forEach(card => container.appendChild(card));

    // 2. Parse min/max budget if selected
    let minPrice = 0;
    let maxPrice = Infinity;
    if (priceRangeInput) {
        const [min, max] = priceRangeInput.split('-').map(Number);
        minPrice = min;
        maxPrice = max;
    }

    // 3. Filter cards
    let visibleCount = 0;
    cards.forEach(card => {
        const cardLocation = card.dataset.location.toLowerCase();
        const cardType = card.dataset.type;
        const cardPurpose = card.dataset.purpose;
        const cardPrice = Number(card.dataset.price);

        const matchesLocation = !locationInput || cardLocation.includes(locationInput);
        const matchesType = !typeInput || cardType === typeInput;
        const matchesPurpose = !purposeInput || cardPurpose === purposeInput;
        const matchesPrice = cardPrice >= minPrice && cardPrice <= maxPrice;

        if (matchesLocation && matchesType && matchesPurpose && matchesPrice) {
            card.style.display = 'flex';
            visibleCount++;
        } else {
            card.style.display = 'none';
        }
    });

    // 4. Update results count & empty message
    document.getElementById('resultsCount').textContent =
        `Showing ${visibleCount} ${visibleCount === 1 ? 'property' : 'properties'}`;
    document.getElementById('noResults').hidden = visibleCount > 0;
}

function resetSearch() {
    document.getElementById('location').value = '';
    document.getElementById('propertyType').value = '';
    document.getElementById('purpose').value = '';
    document.getElementById('priceRange').value = '';
    document.getElementById('sortOrder').value = 'default';
    searchProperties();
}

function quickFilter(purpose) {
    document.getElementById('purpose').value = purpose;
    searchProperties();
}

function viewProperty(title, price, location) {
    alert(`Property: ${title}\nLocation: ${location}\nPrice: ${price}\n\nContact info@dreamhomes.com to schedule a visit.`);
}

// ===== Login / Sign-Up Modal Functions =====
function openLoginModal() {
    document.getElementById('loginModal').hidden = false;
}

function closeLoginModal() {
    document.getElementById('loginModal').hidden = true;
}

function switchAuthTab(mode) {
    authMode = mode;
    const isSignup = mode === 'signup';

    document.getElementById('tabLogin').classList.toggle('active', !isSignup);
    document.getElementById('tabSignup').classList.toggle('active', isSignup);
    document.getElementById('nameField').hidden = !isSignup;
    document.getElementById('userName').required = isSignup;
    document.getElementById('authSubmitBtn').textContent = isSignup
        ? 'Create Account'
        : 'Login to DreamHomes';
}

function handleAuthSubmit(event) {
    event.preventDefault();

    const email = document.getElementById('userEmail').value.trim();
    const enteredName = document.getElementById('userName').value.trim();
    const displayName = enteredName || email.split('@')[0];

    // Update Navbar to show logged-in user
    document.getElementById('authArea').innerHTML = `
        <div class="user-badge">
            <span class="user-greeting">Hi, ${displayName}</span>
            <button class="logout-btn" onclick="logoutUser()">Logout</button>
        </div>
    `;

    document.getElementById('authForm').reset();
    closeLoginModal();
}

function logoutUser() {
    document.getElementById('authArea').innerHTML = `
        <button class="login-btn" onclick="openLoginModal()">Login</button>
    `;
}
