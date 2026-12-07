document.addEventListener("DOMContentLoaded", () => {
  const acceptButtons = document.querySelectorAll(".js-musicchain-accept");
  acceptButtons.forEach((btn) => {
    btn.addEventListener("click", (event) => {
      if (!confirm("Are you really sure you want to accept this offer?")) {
        event.preventDefault();
      }
    });
  });
});
