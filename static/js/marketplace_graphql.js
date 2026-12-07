document.addEventListener("DOMContentLoaded", () => {
  const container = document.getElementById("graphql-feed");
  if (!container) return;
  const endpoint = container.dataset.graphqlEndpoint;
  if (!endpoint) {
    container.innerHTML = "<p class=\"info\">GraphQL endpoint not configured yet.</p>";
    return;
  }

  const query = `
    query TopTracks {
      tracks(first: 6, orderBy: playcount, orderDirection: desc) {
        id
        title
        artist
        playcount
        rewardEvents(first: 1, orderBy: timestamp, orderDirection: desc) {
          mccc
          fuel
          gas
        }
      }
    }
  `;

  fetch(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query }),
  })
    .then((res) => res.json())
    .then((payload) => {
      const tracks = payload?.data?.tracks || [];
      if (!tracks.length) {
        container.innerHTML = "<p>No tracks returned yet.</p>";
        return;
      }
      container.innerHTML = tracks
        .map((track) => {
          const reward = track.rewardEvents?.[0] || {};
          return `
            <article class="graphql-card">
              <header>
                <h3>${track.title}</h3>
                <span>Artist: ${track.artist}</span>
              </header>
              <div class="graphql-card__stats">
                <span>Playcount: ${track.playcount}</span>
                <span>MCCC: ${reward.mccc || 0}</span>
                <span>Fuel: ${reward.fuel || 0}</span>
                <span>Gas: ${reward.gas || 0}</span>
              </div>
            </article>
          `;
        })
        .join("");
    })
    .catch((err) => {
      console.error("GraphQL failed", err);
      container.innerHTML = `<p class="error">GraphQL request failed: ${err.message}</p>`;
    });
});
