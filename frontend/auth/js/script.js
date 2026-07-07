const container = document.getElementById('container');
const registerBtn = document.getElementById('register');
const loginBtn = document.getElementById('login');

registerBtn.addEventListener('click', () => {
    container.classList.add("active");
});

loginBtn.addEventListener('click', () => {
    container.classList.remove("active");
});

// ---------- Toast Popup System ----------
function showToast(message, type = 'error') {
    const toastContainer = document.getElementById('toast-container');
    const icons = {
        error: '❌',
        success: '✅',
        warning: '⚠️'
    };

    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.innerHTML = `
        <span class="toast-icon">${icons[type] || icons.error}</span>
        <span>${message}</span>
        <button class="toast-close" onclick="this.parentElement.classList.add('toast-hide'); setTimeout(() => this.parentElement.remove(), 300);">&times;</button>
    `;

    toastContainer.appendChild(toast);

    // Auto-dismiss after 5 seconds
    setTimeout(() => {
        if (toast.parentElement) {
            toast.classList.add('toast-hide');
            setTimeout(() => toast.remove(), 300);
        }
    }, 5000);

    // Click to dismiss
    toast.addEventListener('click', () => {
        toast.classList.add('toast-hide');
        setTimeout(() => toast.remove(), 300);
    });
}

// ---------- Sign Up Form ----------
document.getElementById('signup-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const form = e.target;
    const name = form.querySelector('[name="name"]').value.trim();
    const email = form.querySelector('[name="email"]').value.trim();
    const password = form.querySelector('[name="password"]').value;

    if (!name || !email || !password) {
        showToast('Please fill in all fields.', 'warning');
        return;
    }

    const btn = form.querySelector('button[type="submit"]');
    btn.disabled = true;
    btn.textContent = 'Creating account...';

    try {
        const res = await fetch('/signup', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name, email, password })
        });

        const data = await res.json();

        if (data.success) {
            showToast('Account created successfully! Redirecting...', 'success');
            setTimeout(() => window.location.href = data.redirect, 800);
        } else {
            showToast(data.message || 'Sign up failed. Please try again.', 'error');
        }
    } catch (err) {
        showToast('Network error. Please check your connection.', 'error');
    } finally {
        btn.disabled = false;
        btn.textContent = 'Sign Up';
    }
});

// ---------- Sign In Form ----------
document.getElementById('login-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const form = e.target;
    const email = form.querySelector('[name="email"]').value.trim();
    const password = form.querySelector('[name="password"]').value;

    if (!email || !password) {
        showToast('Please enter both email and password.', 'warning');
        return;
    }

    const btn = form.querySelector('button[type="submit"]');
    btn.disabled = true;
    btn.textContent = 'Signing in...';

    try {
        const res = await fetch('/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email, password })
        });

        const data = await res.json();

        if (data.success) {
            showToast('Welcome back! Redirecting...', 'success');
            setTimeout(() => window.location.href = data.redirect, 800);
        } else {
            showToast(data.message || 'Sign in failed. Please try again.', 'error');
        }
    } catch (err) {
        showToast('Network error. Please check your connection.', 'error');
    } finally {
        btn.disabled = false;
        btn.textContent = 'Sign In';
    }
});