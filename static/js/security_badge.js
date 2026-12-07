// Security Badge Script - moved from base.html inline
document.addEventListener("DOMContentLoaded", () => {
  const badge = document.getElementById("sec-alert-badge");
  if (!badge) return;
  async function refreshBadge() {
    try {
      const res = await fetch("/admin/security/unread-count", {
        headers: {"X-Requested-With": "XMLHttpRequest"}
      });
      if (!res.ok) return;
      const data = await res.json();
      if (data.unread > 0) {
        badge.textContent = data.unread;
        badge.style.display = "inline-block";
      } else {
        badge.style.display = "none";
      }
    } catch (err) {
      console.warn("Security badge error", err);
    }
  }
  refreshBadge();
  setInterval(refreshBadge, 30000);
});
