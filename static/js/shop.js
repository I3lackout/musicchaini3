document.querySelectorAll(".buy").forEach(button => {
    button.addEventListener("click", async () => {
        const bundleName = button.getAttribute("data-name");
        const price = parseFloat(button.getAttribute("data-price"));
        const csrfToken = document.getElementById("csrf_token").value;

        const response = await fetch("/shop/buy", {
            method: "POST",
            headers: { "Content-Type": "application/x-www-form-urlencoded" },
            body: `bundle_name=${encodeURIComponent(bundleName)}&csrf_token=${encodeURIComponent(csrfToken)}`
        });

        const result = await response.json();

        if (response.ok) {
            alert(result.message);
            location.reload(); // Update balance and buttons
        } else {
            alert(result.error || "An error occurred.");
        }
    });
});