// 🧱 MotorX Diagnostics Console

async function loadMessages() {
    const level = document.getElementById('level-filter').value;
    const anchor = document.getElementById('anchor-filter').value;

    let url = '/me3r/motorx-messages?';
    if (level) url += 'level=' + encodeURIComponent(level) + '&';
    if (anchor) url += 'anchor=' + encodeURIComponent(anchor);

    try {
        const res = await fetch(url, { credentials: 'include' }); // include cookies for login
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const msgs = await res.json();

        const list = document.getElementById('messages-list');
        list.innerHTML = '';

        if (!msgs || msgs.length === 0) {
            list.innerHTML = '<li>No messages found.</li>';
            return;
        }

        msgs.forEach(m => {
            const li = document.createElement('li');
            li.textContent = `[${m.level.toUpperCase()}] [${m.anchor}] ${m.message} | track ${m.track_id || ''}`;
            li.classList.add('msg', m.level.toLowerCase());
            list.appendChild(li);
        });

    } catch (err) {
        console.error('Failed to load messages:', err);
        const list = document.getElementById('messages-list');
        list.innerHTML = `<li style="color:red;">Error loading messages: ${err.message}</li>`;
    }
}

async function runSolver() {
    try {
        // Adjust CSRF token name if using Flask-WTF or custom
        const tokenMeta = document.querySelector('meta[name="csrf-token"]');
        const token = tokenMeta ? tokenMeta.getAttribute('content') : '';

        const res = await fetch('/me3r/solve', {
            method: 'POST',
            credentials: 'include',   // important for session auth
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': token   // if you have CSRF protection
            },
            body: JSON.stringify({})    // empty payload
        });

        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        alert('✅ Solver completed. Messages will auto-refresh.');
        loadMessages();
    } catch (err) {
        console.error('Solver error:', err);
        alert('❌ Failed to run solver: ' + err.message);
    }
}

// --- Live SSE Logs ---
function connectLogs(url, elemId) {
    const evtSource = new EventSource(url, { withCredentials: true });
    evtSource.onmessage = function(e) {
        const div = document.getElementById(elemId);
        if (!div) return;
        div.textContent += e.data + "\n";
        div.scrollTop = div.scrollHeight;
    };
    evtSource.onerror = (err) => {
        console.warn(`SSE connection lost for ${elemId}:`, err);
    };
}

// --- Initialization ---
document.addEventListener('DOMContentLoaded', () => {
    const refreshBtn = document.getElementById('refresh-btn');
    const solverBtn = document.getElementById('run-solver');

    if (refreshBtn) refreshBtn.addEventListener('click', loadMessages);
    if (solverBtn) solverBtn.addEventListener('click', runSolver);

    connectLogs("/me3r/stream", "all-logs");
    connectLogs("/me3r/server", "server-logs");
    connectLogs("/me3r/motorx", "motorx-logs");

    loadMessages();
    setInterval(loadMessages, 10000);
});

function connectLogs(url, elemId) {
    let evtSource;
    const connect = () => {
        evtSource = new EventSource(url, { withCredentials: true });
        evtSource.onmessage = function(e) {
            const div = document.getElementById(elemId);
            if (!div) return;
            div.textContent += e.data + "\n";
            div.scrollTop = div.scrollHeight;
        };
        evtSource.onerror = (err) => {
            console.warn(`SSE connection lost for ${elemId}:`, err);
            evtSource.close();
            setTimeout(connect, 3000); // retry after 3s
        };
    };
    connect();
}

// --- Optional Styling ---
document.querySelectorAll('.log-container').forEach(el => {
    el.style.background = '#111';
    el.style.color = '#eee';
    el.style.padding = '10px';
    el.style.height = '300px';
    el.style.overflowY = 'scroll';
    el.style.fontFamily = 'monospace';
    el.style.whiteSpace = 'pre-wrap';
});

document.addEventListener("DOMContentLoaded", function() {
  const me3rUpdateBtn = document.getElementById("run-me3r-update");

  if (me3rUpdateBtn) {
    me3rUpdateBtn.addEventListener("click", async () => {
      const csrfToken = document.querySelector('meta[name="csrf-token"]').content;
      me3rUpdateBtn.disabled = true;
      me3rUpdateBtn.textContent = "Running M³R Update...";
      appendLog("[M³R] 🚀 Starting reconciliation check...", "info");

      try {
        const res = await fetch("/me3r/update", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": csrfToken
          }
        });

        const data = await res.json();
        if (res.ok) {
          appendLog(`[M³R] ✅ Completed: ${data.checked} tracks scanned. ${data.inconsistencies.length} discrepancies found.`, "info");
          if (data.inconsistencies.length > 0) {
            data.inconsistencies.forEach(t => {
              appendLog(`[M³R] ⚠️ Track ${t.title} (${t.track_id}) — ${Object.keys(t.discrepancies).length} mismatched fields`, "warn");
            });
          }
        } else {
          appendLog(`[M³R] ❌ Failed: ${data.error}`, "error");
        }
      } catch (err) {
        appendLog(`[M³R] 🔥 Exception: ${err}`, "error");
      } finally {
        me3rUpdateBtn.disabled = false;
        me3rUpdateBtn.textContent = "Run M³R Update 🔁";
      }
    });
  }

  // Helper function to append messages into your live console
  function appendLog(msg, level = "info") {
    const logContainer = document.getElementById("all-logs");
    if (!logContainer) return;
    const el = document.createElement("div");
    el.classList.add("log-line", `log-${level}`);
    el.textContent = msg;
    logContainer.appendChild(el);
    logContainer.scrollTop = logContainer.scrollHeight;
  }
});
