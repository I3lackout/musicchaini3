// static/js/frontpage.js
function smoothScroll(target) {
    const element = document.querySelector(target);
    if (element) {
        element.scrollIntoView({ behavior: 'smooth' });
    }
}

document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("button[data-scroll]").forEach(button => {
        button.addEventListener("click", () => {
            const target = button.getAttribute("data-scroll");
            smoothScroll(target);
        });
    });

    const iframe = document.getElementById("frontpage-i3lackout-iframe");
    if (iframe) {
        const triggerIframePreview = () => {
            try {
                iframe.contentWindow?.postMessage({ type: "i3-start-preview" }, "https://i3lackout.com");
            } catch (_) {}
        };
        iframe.addEventListener("load", triggerIframePreview);
        window.addEventListener("pointerdown", triggerIframePreview, { once: true, passive: true });
        window.addEventListener("keydown", triggerIframePreview, { once: true, passive: true });
    }
});
