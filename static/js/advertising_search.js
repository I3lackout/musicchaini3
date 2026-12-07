document.addEventListener("DOMContentLoaded", () => {
  const searchInput = document.getElementById("adSearchInput");
  if (!searchInput) {
    return;
  }

  const normalize = (value) => (value || "").toLowerCase();

  const cards = () => Array.from(document.querySelectorAll("[data-ad-card]"));

  const filterCards = () => {
    const query = normalize(searchInput.value.trim());
    let visible = 0;
    cards().forEach((card) => {
      const advertiser = normalize(card.dataset.advertiser);
      const brandName = normalize(card.dataset.brandName);
      const title = normalize(card.dataset.title);
      const created = normalize(card.dataset.created);
      const genre = normalize(card.dataset.genre);
      const subgenre = normalize(card.dataset.subgenre);
      const haystack = [advertiser, brandName, title, created, genre, subgenre].join(" ");
      const match = !query || haystack.includes(query);
      card.style.display = match ? "" : "none";
      if (match) {
        visible += 1;
      }
    });

    const emptyState = document.getElementById("advertisingSearchEmpty");
    if (emptyState) {
      emptyState.hidden = !(query && visible === 0);
    }
  };

  searchInput.addEventListener("input", filterCards);
  searchInput.addEventListener("search", filterCards);
  filterCards();
});
