// ==============================
// Creator Stalker – Frontend JS
// CSRF setup + enhancements
// ==============================

document.addEventListener("DOMContentLoaded", () => {

    // ---- CSRF from meta tag ----
    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content;

    if (!csrfToken) {
        console.warn("⚠ No CSRF token found in <meta name='csrf-token'>");
        return;
    }

    // ---- Inject CSRF into all POST forms ----
    document.querySelectorAll("form[method='post']").forEach(form => {

        // Skip if already exists
        if (form.querySelector("input[name='csrf_token']")) return;

        const hidden = document.createElement("input");
        hidden.type = "hidden";
        hidden.name = "csrf_token";
        hidden.value = csrfToken;

        form.appendChild(hidden);
    });

    console.log("CSRF tokens injected into all POST forms.");
});
