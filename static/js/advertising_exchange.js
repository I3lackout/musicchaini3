document.addEventListener("DOMContentLoaded", () => {
  // Grab the CSRF token from meta tag
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute("content");

  async function exchangeAIA(role) {
    try {
      const res = await fetch("/aia/exchange", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken  // ✅ send token
        },
        body: JSON.stringify({ role })
      });

      const data = await res.json();
      if (res.ok) {
        alert(`✅ ${data.message}`);
        location.reload();
      } else {
        alert(`❌ ${data.error || "Exchange failed"}`);
      }
    } catch (err) {
      alert(`❌ Network error: ${err}`);
    }
  }

  document.getElementById("exchange-viewer")?.addEventListener("click", () => exchangeAIA("viewer"));
  document.getElementById("exchange-creator")?.addEventListener("click", () => exchangeAIA("creator"));
});
