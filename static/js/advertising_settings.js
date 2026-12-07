document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("advertiserForm");
  if (!form) return;

  form.addEventListener("submit", async (e) => {
    e.preventDefault();

    const formData = new FormData(form);
    const csrfToken = formData.get("csrf_token");
    const data = Object.fromEntries(formData.entries());
    delete data.csrf_token;

    let statusBox = document.getElementById("advertiser-status");
    if (!statusBox) {
      statusBox = document.createElement("div");
      statusBox.id = "advertiser-status";
      statusBox.style.marginTop = "1rem";
      form.appendChild(statusBox);
    }

    statusBox.textContent = "⏳ Saving...";

    try {
      const response = await fetch(form.action, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken
        },
        body: JSON.stringify(data),
        credentials: "include"
      });

      // 🔍 Try parsing JSON only if Content-Type looks right
      const contentType = response.headers.get("content-type") || "";
      let result = {};
      if (contentType.includes("application/json")) {
        result = await response.json();
      } else {
        throw new Error("Non-JSON response");
      }

      if (response.ok) {
        statusBox.textContent = result.message || "✅ Settings saved successfully!";
        statusBox.className = "status-success";
      } else {
        statusBox.textContent = result.error || "❌ Error saving settings.";
        statusBox.className = "status-error";
      }
    } catch (err) {
      console.error("Error submitting advertiser form:", err);
      statusBox.textContent = "❌ Something went wrong. Please try again.";
      statusBox.className = "status-error";
    }
  });
});
