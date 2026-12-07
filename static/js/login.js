// Check if LOGIN_URL is defined, if not use fallback
if (typeof LOGIN_URL === "undefined") {
    console.warn("LOGIN_URL not defined — falling back to /login");
    var LOGIN_URL = "/login";
} else {
    console.log("Using LOGIN_URL:", LOGIN_URL);
}

document.addEventListener("DOMContentLoaded", function () {
    // --- Cookie Consent ---
    const banner = document.getElementById("cookie-consent-banner");
    const settings = document.getElementById("cookie-settings");
    const manageBtn = document.getElementById("manage-cookies");
    const acceptAllBtn = document.getElementById("accept-all");
    const saveBtn = document.getElementById("save-cookies");
    const closeBtn = document.getElementById("close-settings");

    if (banner && settings) {
        const savedPrefs = JSON.parse(localStorage.getItem("cookiePrefs"));
        if (savedPrefs) {
            banner.style.display = "none";
            document.getElementById("functional").checked = savedPrefs.functional;
            document.getElementById("analytics").checked = savedPrefs.analytics;
            document.getElementById("social").checked = savedPrefs.social;
        }

        acceptAllBtn?.addEventListener("click", () => {
            const prefs = { functional: true, analytics: true, social: true };
            localStorage.setItem("cookiePrefs", JSON.stringify(prefs));
            banner.style.display = "none";
        });

        manageBtn?.addEventListener("click", () => settings.style.display = "block");
        saveBtn?.addEventListener("click", () => {
            const prefs = {
                functional: document.getElementById("functional").checked,
                analytics: document.getElementById("analytics").checked,
                social: document.getElementById("social").checked
            };
            localStorage.setItem("cookiePrefs", JSON.stringify(prefs));
            settings.style.display = "none";
            banner.style.display = "none";
        });
        closeBtn?.addEventListener("click", () => settings.style.display = "none");
    }

    // --- Login Logic ---
    const loginForm = document.getElementById('login-form');
    const messageEl = document.getElementById('message');

    if (!loginForm) return;

    loginForm.addEventListener('submit', async function (e) {
        e.preventDefault();
        messageEl.style.display = "none";
        messageEl.innerText = "";

        const csrfToken = document.querySelector('input[name="csrf_token"]').value;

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
                    "X-CSRFToken": csrfToken
                },
                credentials: 'same-origin',
                body: JSON.stringify(data)
            });

            const result = await response.json();

            messageEl.innerText = result.message || "Login failed";
            messageEl.style.color = response.ok ? "rgb(0, 255, 0)" : "red";
            messageEl.style.display = "block";

            if (response.ok) {
                setTimeout(() => window.location.href = "/dashboard", 1000);
            }
        } catch (err) {
            messageEl.innerText = "Network error: " + err.message;
            messageEl.style.color = "red";
            messageEl.style.display = "block";
        }
    });
});
