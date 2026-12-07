// Define LOGIN_URL with fallback
try {
    // External JS files can't process Flask templates, so use hardcoded path
    var LOGIN_URL = "/login";
    console.log("LOGIN_URL defined:", LOGIN_URL);
} catch (e) {
    console.warn("Failed to define LOGIN_URL:", e);
    var LOGIN_URL = "/login";
}

// Check if LOGIN_URL is defined, if not use fallback
if (typeof LOGIN_URL === "undefined") {
    console.warn("LOGIN_URL not defined — falling back to /login");
    var LOGIN_URL = "/login";
} else {
    console.log("Using LOGIN_URL:", LOGIN_URL);
}

document.addEventListener("DOMContentLoaded", function () {
    // --- Login Logic ---
    const loginForm = document.getElementById('login-form');
    const messageEl = document.getElementById('message');

    if (!loginForm) return;

    loginForm.addEventListener('submit', async function (e) {
        e.preventDefault();
        messageEl.style.display = "none";
        messageEl.innerText = "";

        const csrfInput = loginForm.querySelector('input[name="csrf_token"]')
            || document.querySelector('meta[name="csrf-token"]');
        const csrfToken = csrfInput?.value
            || document.querySelector('meta[name="csrf-token"]')?.getAttribute('content')
            || '';

        const data = {
            email: document.getElementById('email').value,
            password: document.getElementById('password').value,
            otp: document.getElementById('otp').value
        };

        try {
            const response = await fetch(LOGIN_URL, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "X-CSRFToken": csrfToken,
                    "X-Requested-With": "XMLHttpRequest"
                },
                credentials: 'same-origin',
                redirect: 'manual',
                body: JSON.stringify(data)
            });

            // Server returned redirect instead of JSON — auth cookie is already set
            if (response.status >= 300 && response.status < 400) {
                messageEl.innerText = "Login successful";
                messageEl.style.color = "rgb(0, 255, 0)";
                messageEl.style.display = "block";
                const dest = response.headers.get("Location") || "/dashboard";
                setTimeout(() => { window.location.href = dest; }, 800);
                return;
            }

            const contentType = response.headers.get("content-type") || "";
            const text = await response.text();
            let result = {};
            const trimmed = text.trim();
            const lower = trimmed.toLowerCase();

            if (contentType.includes("application/json") || trimmed.startsWith("{")) {
                try {
                    result = trimmed ? JSON.parse(trimmed) : {};
                } catch (parseErr) {
                    result = { message: "Invalid JSON from server." };
                }
            } else if (response.status === 400 && (lower.includes("csrf") || lower.includes("token"))) {
                result = { message: "CSRF token missing or invalid. Please refresh the page and try again." };
            } else if (response.status >= 500) {
                result = { message: "Server error (" + response.status + "). Please try again later." };
            } else if (response.ok) {
                result = { message: "Login successful", redirect: "/dashboard" };
            } else if (lower.includes("<!doctype") || lower.includes("<html")) {
                result = { message: "Unexpected HTML response from server. Please refresh and try again." };
            } else {
                result = { message: trimmed.slice(0, 200) || "Unexpected response from server (HTTP " + response.status + ")." };
            }

            const msg = result.message || result.error || "";
            const success = response.ok && msg.toLowerCase().includes("success");
            messageEl.innerText = msg || (success ? "Login successful" : "Login failed");
            messageEl.style.color = success ? "rgb(0, 255, 0)" : "red";
            messageEl.style.display = "block";

            if (success) {
                const dest = result.redirect || "/dashboard";
                setTimeout(() => { window.location.href = dest; }, 800);
            }
        } catch (err) {
            messageEl.innerText = "Network error: " + err.message;
            messageEl.style.color = "red";
            messageEl.style.display = "block";
        }
    });
});
