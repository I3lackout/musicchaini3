window.addEventListener("DOMContentLoaded", function () {
    // Traffic light
    const light = document.getElementById("traffic-light");
    if (light && light.classList.contains("orange-light")) {
        setTimeout(() => {
            light.classList.remove("orange-light");
            light.classList.add("green-light");
        }, 800);
    }

    // Burger toggle
    const burgerBtn = document.getElementById("burger-toggle");
    const mobileMenu = document.getElementById("mobile-menu");
    if (burgerBtn && mobileMenu) {
        burgerBtn.addEventListener("click", () => {
            mobileMenu.style.display = mobileMenu.style.display === "block" ? "none" : "block";
        });
    }

    // Menu toggle
    const menuToggle = document.getElementById("menu-toggle");
    if (menuToggle && mobileMenu) {
        menuToggle.addEventListener("click", () => {
            mobileMenu.classList.toggle("hidden");
        });
    }

    // Periodic CSRF refresh is handled by static/js/csrf_utils.js (window.MCCsrf).

});

