document.addEventListener("DOMContentLoaded", function () {
    const btn = document.getElementById("pinteraction-button");
    const container = document.getElementById("pinteraction-container");
    const select = document.getElementById("pinteraction-type");
    if (!btn || !container || !select) return;

    let isSubmitting = false;
    const defaultBtnText = btn.textContent;

    // Viewpoints cycle for navigation between Feed, Hubs, and Profile
    const FEED_VIEWPOINTS = [
        { key: "feed", name: "🔥 Feed", url: "/feed" },
        { key: "recommendation", name: "💡 Recommendation", url: "/recommendation" },
        { key: "highest_valuable", name: "💎 Highest-Valuable", url: "/highest_valuable" },
        { key: "most_wanted", name: "🎯 Most-Wanted", url: "/most_wanted" },
        { key: "top_chainers", name: "⛓️ Top-Chainers", url: "/top_chainers" },
        { key: "following_hub", name: "🔁 Following Hub", url: "/stalk/following-hub" },
        { key: "personalized", name: "🪄 Personalized Hub", url: "/personalized" }
    ];

    function getNextViewpoint() {
        try {
            const currentIdx = parseInt(sessionStorage.getItem("mc_viewpoint_cursor") || "0", 10);
            const nextIdx = (currentIdx + 1) % FEED_VIEWPOINTS.length;
            sessionStorage.setItem("mc_viewpoint_cursor", nextIdx);
            return FEED_VIEWPOINTS[nextIdx];
        } catch (e) {
            return FEED_VIEWPOINTS[6]; // Personalized Hub fallback
        }
    }

    // Dynamic UI button change when selecting "send_gift"
    select.addEventListener("change", function () {
        const val = (select.value || "").trim();
        if (val === "send_gift") {
            btn.textContent = "🎁 Go to Gift Center (Personalized Hub)";
            btn.style.background = "#ff9f1c";
            btn.style.color = "#000";
        } else {
            btn.textContent = defaultBtnText;
            btn.style.background = "";
            btn.style.color = "";
        }
    });

    function getCSRFToken() {
        const meta = document.querySelector("meta[name='csrf-token']");
        if (meta && meta.getAttribute("content")) {
            return meta.getAttribute("content");
        }
        const input = document.querySelector("input[name='csrf_token']");
        if (input && input.value) {
            return input.value;
        }
        return "";
    }

    function getFeedbackEl() {
        let el = document.getElementById("pinteraction-feedback");
        if (!el) {
            el = document.createElement("div");
            el.id = "pinteraction-feedback";
            el.className = "pinteraction-feedback-msg";
            container.appendChild(el);
        }
        return el;
    }

    async function handlePInteraction() {
        if (isSubmitting) return;

        const interactionType = (select.value || "").trim();
        const userId = container.dataset.targetUserId;
        const targetUsername = container.dataset.targetUsername || "";
        const feedback = getFeedbackEl();

        feedback.classList.remove("success-msg", "error-msg");

        if (!interactionType) {
            feedback.textContent = "⚠️ Please select an interaction.";
            feedback.classList.add("error-msg");
            select.focus();
            return;
        }

        if (!userId) {
            feedback.textContent = "❌ Target user not specified.";
            feedback.classList.add("error-msg");
            return;
        }

        // --- Bridge 2: If gift from profile, redirect to Personalized Hub Gift Center ---
        if (interactionType === "send_gift") {
            const giftUrl = `/gift/send?recipient_username=${encodeURIComponent(targetUsername)}&recipient_id=${encodeURIComponent(userId)}`;
            feedback.innerHTML = `🎁 Redirecting to Personalized Gift Center for <strong>@${targetUsername || 'creator'}</strong>...`;
            feedback.classList.add("success-msg");
            window.location.href = giftUrl;
            return;
        }

        isSubmitting = true;
        btn.disabled = true;
        const originalBtnText = btn.textContent;
        btn.textContent = "Sending...";
        feedback.textContent = "⏳ Processing interaction...";

        try {
            const token = getCSRFToken();
            const response = await fetch(`/pinteraction/${encodeURIComponent(interactionType)}/${encodeURIComponent(userId)}`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": token,
                    "Accept": "application/json"
                },
                body: JSON.stringify({
                    interaction_type: interactionType,
                    user_id: Number(userId)
                })
            });

            const contentType = response.headers.get("content-type") || "";
            let result = {};
            if (contentType.includes("application/json")) {
                result = await response.json();
            } else {
                const text = await response.text();
                if (response.status === 401 || text.includes("/login") || text.includes("Log In")) {
                    result = { error: "Please log in to send profile interactions." };
                } else {
                    result = { error: `Server error (${response.status})` };
                }
            }

            if (response.ok && result.success) {
                const nextVp = getNextViewpoint();
                select.selectedIndex = 0;
                btn.textContent = defaultBtnText;
                btn.style.background = "";
                btn.style.color = "";

                feedback.className = "pinteraction-feedback-msg success-msg";
                feedback.innerHTML = `
                    <div style="margin-top: 10px; padding: 12px; background: rgba(0, 255, 102, 0.08); border: 2px solid #00ff66; border-radius: 10px; text-align: center;">
                        <div style="font-size: 15px; font-weight: 700; color: #00ff66; margin-bottom: 6px;">
                            ${result.message || '✅ Interaction successful!'}
                        </div>
                        <div style="font-size: 12px; color: #ccc; margin-bottom: 10px;">
                            PIA saved &amp; mined into Blockchain Pentapool ⚡
                        </div>
                        <div style="display: flex; gap: 8px; justify-content: center; flex-wrap: wrap;">
                            <a href="/personalized" style="display: inline-block; padding: 7px 14px; background: #8a2be2; color: #fff; font-weight: 700; border-radius: 6px; text-decoration: none; font-size: 13px; border: 1px solid #bf7fff; box-shadow: 0 4px 10px rgba(138,43,226,0.3);">
                                🪄 Personalized Hub
                            </a>
                            <a href="${nextVp.url}" style="display: inline-block; padding: 7px 14px; background: #ff9f1c; color: #000; font-weight: 700; border-radius: 6px; text-decoration: none; font-size: 13px; border: 1px solid #ffd166; box-shadow: 0 4px 10px rgba(255,159,28,0.3);">
                                ➡️ Next Viewpoint: ${nextVp.name}
                            </a>
                        </div>
                    </div>
                `;

                // Dynamically update PIA balance counter if visible
                const piaSpan = document.querySelector(".p-c-yellow-span");
                if (piaSpan && piaSpan.textContent.includes("PIA's = '")) {
                    piaSpan.textContent = piaSpan.textContent.replace(/'(-?\d+)'/, (match, p1) => {
                        const next = Math.max(0, parseInt(p1, 10) - 1);
                        return `'${next}'`;
                    });
                }

                // If fuel or gas returned, update badges
                if (result.fuel_balance !== undefined) {
                    const fuelEls = document.querySelectorAll(".fuel-c-span");
                    fuelEls.forEach(el => {
                        if (el.textContent.includes("=")) {
                            el.textContent = el.textContent.replace(/'([^']+)'/, `'${Number(result.fuel_balance).toFixed(4)}'`);
                        }
                    });
                }
                if (result.gas_balance !== undefined) {
                    const gasEls = document.querySelectorAll(".gas-c-span");
                    gasEls.forEach(el => {
                        if (el.textContent.includes("=")) {
                            el.textContent = el.textContent.replace(/'([^']+)'/, `'${Number(result.gas_balance).toFixed(4)}'`);
                        }
                    });
                }
            } else {
                const msg = result.error || result.message || "Could not complete profile interaction.";
                feedback.textContent = `❌ ${msg}`;
                feedback.classList.add("error-msg");
            }
        } catch (err) {
            console.error("PInteraction error:", err);
            feedback.textContent = "❌ Network error. Please check your connection and try again.";
            feedback.classList.add("error-msg");
        } finally {
            isSubmitting = false;
            btn.disabled = false;
            if (select.value !== "send_gift") {
                btn.textContent = defaultBtnText;
            }
        }
    }

    btn.addEventListener("click", function (e) {
        e.preventDefault();
        handlePInteraction();
    });
});
