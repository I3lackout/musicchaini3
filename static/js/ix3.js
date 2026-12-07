let latestSnapshot = null;
let latestExchangeResult = null;
let selectedContract = null;
let postJSONRequest = null;
const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || "";
const statusEl = () => document.getElementById("ix3-console-status");
const CONTRACT_TYPE_ICONS = {
  tunnel: "🌀",
  amm: "♻️",
  oracle: "🧠",
  default: "⚙️",
};

const showStatus = (message, tone = "info") => {
  const el = statusEl();
  if (!el) return;
  el.textContent = message;
  el.classList.remove("status-info", "status-error", "status-success");
  el.classList.add(`status-${tone}`);
};

const setNodeText = (id, value, fallback = "0") => {
  const el = document.getElementById(id);
  if (el) el.textContent = value ?? fallback;
};

const getCurrentUserId = () => {
  if (window.CURRENT_USER_ID !== undefined && window.CURRENT_USER_ID !== null) {
    return window.CURRENT_USER_ID;
  }
  const el = document.getElementById("ix3-current-user-id");
  if (el && el.value) {
    const parsed = parseInt(el.value, 10);
    if (!Number.isNaN(parsed)) {
      window.CURRENT_USER_ID = parsed;
      return parsed;
    }
  }
  return null;
};

const renderExchangePreview = (preview = {}) => {
  const setText = (id, value) => {
    const el = document.getElementById(id);
    if (el) el.textContent = value ?? "0";
  };
  const pool = preview.pool || {};
  const poolPush = preview.pool_push || pool;
  setText("exchange-preview-mccc", preview.mccc_in ?? "0");
  setText("exchange-preview-itc", preview.itc_out ?? "0");
  setText("exchange-preview-fee", preview.entry_fee ?? "0");
  setText("exchange-preview-pool", poolPush.mccc ?? "0");
  setText("exchange-preview-fuel", preview.fuel_required ?? pool.fuel ?? "0");
  setText("exchange-preview-gas", preview.gas_required ?? pool.gas ?? "0");
};

const renderExchangeResult = (exchange) => {
  if (exchange) {
    latestExchangeResult = exchange;
  } else if (latestExchangeResult) {
    exchange = latestExchangeResult;
  }
  const setText = (id, value) => {
    const el = document.getElementById(id);
    if (el) el.textContent = value ?? "—";
  };
  if (!exchange) {
    ["direction", "mccc", "itc", "status", "asset", "proof"].forEach((key) =>
      setText(`exchange-last-${key}`, "—")
    );
    return;
  }
  const normalized = {
    direction: exchange.direction || exchange.action || exchange.mode || "—",
    amount_mccc:
      exchange.amount_mccc ??
      exchange.mccc ??
      exchange.amount ??
      exchange.net_amount ??
      exchange.amount_in ??
      "—",
    amount_itc:
      exchange.amount_itc ??
      exchange.itc ??
      exchange.itc_generated ??
      exchange.itc_out ??
      exchange.deliver_itc ??
      "—",
    status: exchange.status || exchange.state || "—",
    asset: exchange.asset || exchange.asset_symbol || exchange.token || "—",
    proof: exchange.proof_ref || exchange.proof || exchange.reference || "—",
  };
  setText("exchange-last-direction", normalized.direction);
  setText("exchange-last-mccc", normalized.amount_mccc);
  setText("exchange-last-itc", normalized.amount_itc);
  setText("exchange-last-status", normalized.status);
  setText("exchange-last-asset", normalized.asset);
  setText("exchange-last-proof", normalized.proof);
};

const handleActionFeedback = (payload) => {
  if (!payload) return;
  if (payload.error) {
    showStatus(payload.error, "error");
    return;
  }
  if (payload.result) {
    if (payload.result.error) {
      showStatus(payload.result.error, "error");
      return;
    }
    if (payload.result.swap) {
      showStatus(payload.result.swap, "success");
      return;
    }
    if (payload.result.mccc_to_itc) {
      const fuel = payload.result.fuel_required ? ` • FUEL ${payload.result.fuel_required}` : "";
      const gas = payload.result.gas_required ? ` • GAS ${payload.result.gas_required}` : "";
      showStatus(
        `Converted ${payload.result.mccc_used} McCC → ${payload.result.mccc_to_itc} ITC${fuel}${gas}`,
        "success"
      );
      return;
    }
    if (payload.result.itc_to_mccc) {
      showStatus(
        `Returned ${payload.result.itc_used} ITC → ${payload.result.itc_to_mccc} McCC • +FUEL ${payload.result.fuel_credit || 0} • +GAS ${payload.result.gas_credit || 0}`,
        "success"
      );
      return;
    }
  }
  if (payload.exchange) {
    const ex = payload.exchange;
    const direction = ex.direction || ex.status || "exchange";
    showStatus(
      `${direction.toUpperCase()} request ${ex.status || "submitted"} (proof ${ex.proof || ex.proof_ref || "–"})`,
      ex.status === "error" ? "error" : "success"
    );
  }
};

const bindExchangeCancelHandlers = () => {
  document.querySelectorAll(".exchange-cancel").forEach((btn) => {
    btn.onclick = () => {
      const id = btn.dataset.id;
      if (!id || !postJSONRequest) return;
      postJSONRequest(`/ix3_sc_tunnel/exchange/${id}/cancel`);
    };
  });
};

const bindContractCancelHandlers = () => {
  document.querySelectorAll(".contract-cancel").forEach((btn) => {
    btn.onclick = (event) => {
      event.preventDefault();
      event.stopPropagation();
      const id = btn.dataset.id;
      if (!id || !postJSONRequest) return;
      if (!confirm(`Cancel contract #${id}?`)) return;
      postJSONRequest(`/ix3_sc_tunnel/contract/${id}/cancel`);
    };
  });
};

const renderValuations = (vals = {}) => {
  const setText = (id, value, fallback = "—") => {
    const el = document.getElementById(id);
    if (el) el.textContent = value ?? fallback;
  };
  setText("exchange-valuation-mccc", vals.mccc, "0");
  setText("exchange-valuation-fuel", vals.fuel, "0");
  setText("exchange-valuation-gas", vals.gas, "0");
  setText("exchange-valuation-mccc-ratio", vals.mccc_per_itc ?? vals.mccc, "0");
  setText("exchange-min-lot", vals.min_lot, "0");
};

const html = (strings, ...values) =>
  strings.reduce((acc, str, idx) => acc + str + (values[idx] ?? ""), "");

const renderAdvancedContracts = (contracts = []) => {
  const main = document.getElementById("ix3-contracts");
  const advanced = document.getElementById("ix3-contracts-advanced");
  const encodeContract = (contract) => encodeURIComponent(JSON.stringify(contract));
  const currentUserId = getCurrentUserId();
  const canCancelContract = (c) => {
    if (!currentUserId) return false;
    const ownerId = Number(c.owner_id ?? c.ownerId);
    const status = (c.status || "").toLowerCase();
    return ownerId === Number(currentUserId) && !["cancelled", "executed", "failed", "passed"].includes(status);
  };
  const actionCell = (c) =>
    canCancelContract(c)
      ? `<button type="button" class="contract-cancel" data-id="${c.id}">Cancel</button>`
      : "—";
  const buildBasicRow = (c) =>
    `<tr data-contract="${encodeContract(c)}"><td>${c.id}</td><td>${c.contract_type}</td><td>${c.pow_difficulty}</td><td>${c.status}</td><td>${c.owner_username || "n/a"}</td><td>${actionCell(c)}</td></tr>`;
  const buildAdvancedRow = (c) => {
    const icon = CONTRACT_TYPE_ICONS[c.contract_type] || CONTRACT_TYPE_ICONS.default;
    return `<tr data-contract="${encodeContract(c)}">
      <td class="contract-icon" data-type="${c.contract_type}">${icon}</td>
      <td>${c.id}</td>
      <td>${c.contract_type}</td>
      <td>${c.pow_difficulty}</td>
      <td><span class="status-pill status-${c.status}">${c.status}</span></td>
      <td>${c.owner_username || "n/a"}</td>
      <td>${actionCell(c)}</td>
    </tr>`;
  };
  if (main) {
    main.innerHTML = contracts.map(buildBasicRow).join("") || "<tr><td colspan='6'>No contracts</td></tr>";
  }
  if (advanced) {
    advanced.innerHTML = contracts.map(buildAdvancedRow).join("") || "<tr><td colspan='7'>No contracts</td></tr>";
  }
  [["#contracts-count-total", contracts.length],
   ["#contracts-count-active", contracts.filter((c) => c.status === "active").length],
   ["#contracts-count-tunnel", contracts.filter((c) => c.contract_type === "tunnel").length]
  ].forEach(([sel, val]) => {
    const el = document.querySelector(sel);
    if (el) el.textContent = val;
  });
  bindContractDetailHandlers();
  bindContractCancelHandlers();
};

const setContractDetail = (contract) => {
  selectedContract = contract;
  const detailMap = {
    "#contract-detail-id": contract.id,
    "#contract-detail-owner": contract.owner_username || contract.owner_id || "—",
    "#contract-detail-type": contract.contract_type || "—",
    "#contract-detail-difficulty": contract.pow_difficulty ?? "—",
    "#contract-detail-pos": contract.pos_requirement ?? "—",
    "#contract-detail-status": contract.status || "—",
    "#contract-detail-meta": JSON.stringify(contract.contract_meta || contract.meta || {}, null, 2),
  };
  Object.entries(detailMap).forEach(([selector, value]) => {
    const el = document.querySelector(selector);
    if (el) el.textContent = value ?? "—";
  });
};

const bindContractDetailHandlers = () => {
  const rows = document.querySelectorAll("#ix3-contracts tr, #ix3-contracts-advanced tr");
  rows.forEach((row) => {
    row.onclick = () => {
      let payload = null;
      if (row.dataset.contract) {
        try {
          payload = JSON.parse(row.dataset.contract);
        } catch (err) {
          try {
            payload = JSON.parse(decodeURIComponent(row.dataset.contract));
          } catch (_) {
            payload = null;
          }
        }
      }
      if (payload) {
        setContractDetail(payload);
        showStatus(`Contract #${payload.id} loaded`, "info");
      }
    };
  });
};

const wireDetailButtons = () => {
  const map = [
    ["#detail-pow-btn", "#pow-form"],
    ["#detail-pos-btn", "#pos-form"],
    ["#detail-reward-btn", "#reward-form"],
  ];
  map.forEach(([buttonSel, formSel]) => {
    const button = document.querySelector(buttonSel);
    button?.addEventListener("click", () => {
      if (!selectedContract) {
        showStatus("Select a contract first", "error");
        return;
      }
      const form = document.querySelector(formSel);
      const input = form?.querySelector("input[name='contract_id']");
      if (input) {
        input.value = selectedContract.id;
        showStatus(`Contract ${selectedContract.id} applied to ${formSel}`, "info");
      }
    });
  });
};

const renderValidatorLists = (validators = []) => {
  const markup =
    validators
      .map(
        (v) =>
          `<li><strong>#${v.id}</strong> • ${v.mode?.toUpperCase()} • work=${v.work_submitted} • stake=${v.stake_amount}</li>`
      )
      .join("") || "<li>No validators yet</li>";
  ["#ix3-validators", "#ix3-validators-advanced"].forEach((sel) => {
    const el = document.querySelector(sel);
    if (el) el.innerHTML = markup;
  });
  setNodeText("flow-nodes-online", validators.length || "0", "0");
};

const renderExchangeLists = (exchanges = []) => {
  const viewerId = getCurrentUserId();
  const htmlItems =
    exchanges
      .map((e) => {
        const cancel =
          viewerId &&
          e.user_id === viewerId &&
          ["pending", "requested"].includes((e.status || "").toLowerCase())
            ? `<button class="exchange-cancel" data-id="${e.id}">Cancel</button>`
            : "";
        const mcPart = e.mc_generated ? ` • ${e.mc_generated} MC` : "";
        return `<li>${e.direction} • ${e.user || e.user_id || "user"} • ${e.amount_itc || "0"} ITC${mcPart} • ${e.asset || ""} • ${e.status} • ${e.proof_ref || "—"} ${cancel}</li>`;
      })
      .join("") || "<li>No exchanges recorded</li>";
  ["#ix3-exchanges", "#ix3-exchanges-advanced"].forEach((sel) => {
    const el = document.querySelector(sel);
    if (el) el.innerHTML = htmlItems;
  });
  bindExchangeCancelHandlers();
};

const renderTransactionLists = (transactions = []) => {
  const markup =
    transactions
      .map(
        (tx) =>
          `<li>${tx.direction} • ${tx.user} • ${tx.mccc_used} McCC → ${tx.itc_generated} ITC${tx.mc_generated ? ` • ${tx.mc_generated} MC` : ""} • ${tx.created_at || ""}</li>`
      )
      .join("") || "<li>No bridge transactions</li>";
  ["#ix3-transactions", "#ix3-transactions-advanced"].forEach((sel) => {
    const el = document.querySelector(sel);
    if (el) el.innerHTML = markup;
  });
};

const FLOW_HISTORY_MAX = 20;
const flowHistory = [];

const recordFlowSample = (ascendCount, returnCount) => {
  flowHistory.push({ ascend: ascendCount, ret: returnCount });
  if (flowHistory.length > FLOW_HISTORY_MAX) flowHistory.shift();
};

const ensureCanvasResolution = (canvas) => {
  const ratio = window.devicePixelRatio || 1;
  const desiredWidth = Math.floor((canvas.clientWidth || canvas.width) * ratio);
  const desiredHeight = Math.floor((canvas.clientHeight || canvas.height) * ratio);
  if (canvas.width !== desiredWidth || canvas.height !== desiredHeight) {
    canvas.width = desiredWidth;
    canvas.height = desiredHeight;
  }
};

const drawFlowChart = () => {
  const canvas = document.getElementById("flow-chart");
  if (!canvas || !canvas.getContext) return;
  const ctx = canvas.getContext("2d");
  ensureCanvasResolution(canvas);
  const width = canvas.width;
  const height = canvas.height;
  ctx.clearRect(0, 0, width, height);

  ctx.strokeStyle = "rgba(255,255,255,0.1)";
  ctx.lineWidth = 1;
  const gridLines = 4;
  for (let i = 0; i <= gridLines; i += 1) {
    const y = (height / gridLines) * i;
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(width, y);
    ctx.stroke();
  }

  const maxValue =
    flowHistory.reduce((max, sample) => Math.max(max, sample.ascend, sample.ret), 1) || 1;
  const padding = 10;
  const plotWidth = width - padding * 2;
  const plotHeight = height - padding * 2;

  const drawLine = (key, color) => {
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.beginPath();
    flowHistory.forEach((sample, index) => {
      const x =
        padding +
        (plotWidth * (index / Math.max(1, flowHistory.length - 1)));
      const value = sample[key];
      const y = padding + plotHeight - (value / maxValue) * plotHeight;
      if (index === 0) {
        ctx.moveTo(x, y);
      } else {
        ctx.lineTo(x, y);
      }
    });
    ctx.stroke();
  };

  drawLine("ascend", "rgba(0,255,229,0.9)");
  drawLine("ret", "rgba(255,120,255,0.9)");
};

const updateFlowChart = (ascendCount, returnCount) => {
  recordFlowSample(ascendCount, returnCount);
  drawFlowChart();
};

const updateMeter = (id, fraction) => {
  const el = document.getElementById(id);
  if (el) {
    const pct = Math.max(3, Math.min(100, Math.round((fraction || 0) * 100)));
    el.style.width = `${pct}%`;
  }
};

const updateFlowMonitor = (data) => {
  const state = data.state || {};
  const pool = data.resource_pool || {};
  const logs = data.logs || [];
  const txs = data.recent_transactions || [];
  const progress = data.main_block_progress || {};
  const tokenSupply = data.token_supply || {};
  const sum = (vals) => vals.reduce((acc, val) => acc + (parseFloat(val) || 0), 0);
  const offResources = ["mccc", "fuel", "gas", "itc", "mc"];
  const onchainEntries = [
    { key: "McCC", id: "mccc", value: pool.McCC },
    { key: "FUEL", id: "fuel", value: pool.FUEL },
    { key: "GAS", id: "gas", value: pool.GAS },
    { key: "treasury_itc", id: "itc", value: tokenSupply.treasury_itc },
    { key: "mc_supply", id: "mc", value: tokenSupply.mc_supply },
  ];
  const offTotal = sum(offResources.map((res) => state[res])) || 1;
  const onTotal = sum(onchainEntries.map((entry) => entry.value)) || 1;

  setNodeText("flow-treasury-itc", tokenSupply.treasury_itc ?? "0");
  setNodeText("flow-offchain-itc-mirror", tokenSupply.offchain_itc ?? tokenSupply.offchain_balances?.itc ?? "0");
  setNodeText("flow-mc-supply", tokenSupply.mc_supply ?? "0");
  setNodeText("flow-swap-velocity", tokenSupply.swap_velocity ?? "0");

  offResources.forEach((res) => {
    setNodeText(`flow-offchain-${res}`, state[res] ?? "0");
    updateMeter(`flow-meter-offchain-${res}`, (parseFloat(state[res]) || 0) / offTotal);
  });
  onchainEntries.forEach(({ id, value }) => {
    setNodeText(`flow-onchain-${id}`, value ?? "0");
    updateMeter(`flow-meter-onchain-${id}`, (parseFloat(value) || 0) / onTotal);
  });

  const ascendCount = txs.filter((tx) => tx.direction === "ascend").length;
  const returnCount = txs.filter((tx) => tx.direction === "return").length;
  setNodeText("flow-rate-itc", `${ascendCount + returnCount} ops`, "—");
  setNodeText("flow-ascend-rate", `${ascendCount} asc`, "—");
  setNodeText("flow-return-rate", `${returnCount} ret`, "—");
  setNodeText("flow-queue", progress.available ?? "0", "0");
  const percent = parseFloat(progress.percent ?? 0);
  const efficiencyText = percent && !Number.isNaN(percent) ? `${percent}% ready` : "—";
  setNodeText("flow-efficiency", efficiencyText, "—");
  updateFlowChart(ascendCount, returnCount);

  const flowEvents = document.getElementById("flow-event-list");
  if (flowEvents) {
    flowEvents.innerHTML =
      logs.slice(0, 5).map((entry) => `<li><span>${entry.timestamp}</span><span>${entry.event}</span></li>`).join("") ||
      "<li>No events yet</li>";
  }
  const swapFeed = document.getElementById("swap-feed");
  if (swapFeed) {
    const swaps = data.swap_logs || [];
    swapFeed.innerHTML =
      swaps
        .slice(0, 6)
        .map(
          (swap) =>
            `<li><span>${swap.created_at || ""}</span><span>${swap.user || "—"}</span><span>${
              swap.amount_in
            } ${swap.from} → ${swap.amount_out} ${swap.to}</span></li>`
        )
        .join("") || "<li>No swaps recorded.</li>";
  }
};

document.addEventListener("DOMContentLoaded", () => {
  const $ = (selector) => document.querySelector(selector);

  const updateText = (id, value) => {
    const el = document.getElementById(id);
    if (el) el.textContent = value ?? "0";
  };

  const setTextContent = (selector, value, fallback = "0") => {
    const el = $(selector);
    if (el) el.textContent = value ?? fallback;
  };

  const bindClick = (selector, handler) => {
    const el = $(selector);
    if (el) el.addEventListener("click", handler);
  };

  const renderList = (selector, items, formatter) => {
    const root = $(selector);
    if (!root) return;
    root.innerHTML = "";
    items.forEach((item) => {
      const li = document.createElement(root.tagName === "UL" ? "li" : "tr");
      li.innerHTML = formatter(item);
      root.appendChild(li);
    });
  };

  const applySnapshot = (payload) => {
    const data = payload?.snapshot || payload;
    if (!data) return;
    latestSnapshot = data;

    if (data.current_user_id !== undefined) {
      window.CURRENT_USER_ID = data.current_user_id;
    }
    const currentUserId = getCurrentUserId();

    if (data.state) {
      updateText("mccc-value", data.state.mccc || "0");
      updateText("itc-value", data.state.itc || "0");
      updateText("mc-value", data.state.mc || "0");
      updateText("fuel-value", data.state.fuel || "0");
      updateText("gas-value", data.state.gas || "0");
    }

    if (data.metrics) {
      setTextContent("#pow-hashrate", data.metrics.pow_hashrate ?? 0, "0");
      setTextContent("#pos-stake", data.metrics.pos_stake ?? "0", "0");
    }

    if (data.resource_pool) {
      updateText("pool-mccc", data.resource_pool.McCC || "0");
      updateText("pool-fuel", data.resource_pool.FUEL || "0");
      updateText("pool-gas", data.resource_pool.GAS || "0");
    }

    if (data.exchange_preview) {
      renderExchangePreview(data.exchange_preview);
    }

    if (data.requirements) {
      const sub = data.requirements.subblock || {};
      const i3 = data.requirements.i3_block || {};
      updateText("req-sub-mccc", sub.McCC ?? sub.mccc ?? "0");
      updateText("req-sub-fuel", sub.FUEL ?? sub.fuel ?? "0");
      updateText("req-sub-gas", sub.GAS ?? sub.gas ?? "0");
      updateText("req-itc-subblocks", data.requirements.itc_subblocks_per_block ?? 30);
      updateText("req-main-blocks", data.requirements.itc_blocks_per_main ?? 13);
      updateText("req-i3-mccc", i3.McCC ?? i3.mccc ?? "0");
      updateText("req-i3-fuel", i3.FUEL ?? i3.fuel ?? "0");
      updateText("req-i3-gas", i3.GAS ?? i3.gas ?? "0");
    }

    renderExchangeResult(data.last_exchange || latestExchangeResult);
    if (data.valuations) {
      renderValuations(data.valuations);
    }

    if (data.contracts) {
      renderAdvancedContracts(data.contracts);
    }

    if (data.validators) {
      renderValidatorLists(data.validators);
    }

    if (data.exchanges) {
      renderExchangeLists(data.exchanges);
    }

    if (data.chunks) {
      updateText("chunk-activist-current", data.chunks.activist?.current ?? 0);
      updateText("chunk-activist-target", data.chunks.activist?.target ?? 0);
      updateText("chunk-artist-current", data.chunks.artist?.current ?? 0);
      updateText("chunk-artist-target", data.chunks.artist?.target ?? 0);
      updateText("chunk-chain-current", data.chunks.musicchain?.current ?? 0);
      updateText("chunk-chain-target", data.chunks.musicchain?.target ?? 0);
    }
    if (data.user_chunks) {
      const activist = data.user_chunks.activist || {};
      const artist = data.user_chunks.artist || {};
      const chain = data.user_chunks.musicchain || {};
      updateText("chunk-user-activist-total", activist.current_total ?? 0);
      updateText("chunk-user-activist-target", activist.target ?? 0);
      updateText("chunk-user-activist-buffer", activist.buffer ?? 0);
      updateText("chunk-user-activist-completed", activist.chunks_completed ?? 0);
      updateText("chunk-user-activist-percent", activist.percent ?? 0);
      updateText("chunk-user-activist-events", Object.keys(activist.event_types || {}).length);

      updateText("chunk-user-artist-total", artist.current_total ?? 0);
      updateText("chunk-user-artist-target", artist.target ?? 0);
      updateText("chunk-user-artist-buffer", artist.buffer ?? 0);
      updateText("chunk-user-artist-completed", artist.chunks_completed ?? 0);

      updateText("chunk-user-musicchain-total", chain.current_total ?? 0);
      updateText("chunk-user-musicchain-target", chain.target ?? 0);
      updateText("chunk-user-musicchain-buffer", chain.buffer ?? 0);
      updateText("chunk-user-musicchain-completed", chain.chunks_completed ?? 0);
    }
    if (data.main_block_progress) {
      updateText("mb-available", data.main_block_progress.available ?? 0);
      updateText("mb-required", data.main_block_progress.required ?? 13);
      updateText("mb-percent", data.main_block_progress.percent ?? 0);
      updateText("mb-remaining", data.main_block_progress.remaining ?? 0);
    }
    if (data.pending_chunk_blocks !== undefined) {
      updateText("chunk-backfill-pending", data.pending_chunk_blocks);
    }

    if (data.recent_transactions) {
      renderTransactionLists(data.recent_transactions);
    }

    if (data.logs) {
      renderList("#ix3-log-list", data.logs, (entry) => `
        <span class="log-time">${entry.timestamp}</span>
        <span class="log-event">${entry.event}</span>
        <span class="log-details">${JSON.stringify(entry.details || {})}</span>
      `);
    }

    updateFlowMonitor(data);
  };

  const fetchSnapshot = () =>
    fetch("/ix3_sc_tunnel/state")
      .then((res) => res.json())
      .then(applySnapshot);

  const postJSON = (url, body) =>
    fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrfToken,
        "X-Requested-With": "XMLHttpRequest",
      },
      credentials: "same-origin",
      body: body === undefined || body === null ? undefined : JSON.stringify(body),
    })
      .then((res) => res.json())
      .then((payload) => {
        if (payload.error) {
          alert(payload.error);
          return payload;
        }
        applySnapshot(payload);
        handleActionFeedback(payload);
        if (payload.exchange) {
          renderExchangeResult(payload.exchange);
        }
        return payload;
      });
  postJSONRequest = postJSON;

  bindClick("#btn-convert", () => {
    const amount = prompt("McCC to convert (min 7)", "7");
    if (!amount) return;
    postJSON("/ix3_sc_tunnel/convert/mccc_to_itc", { amount });
  });
  bindClick("#btn-return", () => {
    const amount = prompt("ITC to return", "1");
    if (!amount) return;
    postJSON("/ix3_sc_tunnel/convert/itc_to_mccc", { amount });
  });
  bindClick("#btn-swap", () => {
    const amount = prompt("Swap amount (ITC → MC) default 5", "5");
    if (!amount) return;
    const confirmed = confirm(`Swap ${amount} ITC into MC tokens?`);
    if (!confirmed) return;
    postJSON("/ix3_sc_tunnel/swap", {from: "ITC", to: "MC", amount});
  });
  bindClick("#btn-replay-chunks", () => {
    if (!confirm("Replay pending blockchain chunks? This may take a moment.")) return;
    postJSON("/ix3_sc_tunnel/chunks/replay", {limit: 50}).then((payload) => {
      if (payload?.processed !== undefined) {
        showStatus(`Replayed ${payload.processed} blocks`, "success");
      }
    });
  });

  $("#contract-form")?.addEventListener("submit", (evt) => {
    evt.preventDefault();
    const data = Object.fromEntries(new FormData(evt.target).entries());
    postJSON("/ix3_sc_tunnel/contract/deploy", data);
  });

  $("#pow-form")?.addEventListener("submit", (evt) => {
    evt.preventDefault();
    const data = Object.fromEntries(new FormData(evt.target).entries());
    postJSON("/ix3_sc_tunnel/consensus/pow", data);
  });

  $("#pos-form")?.addEventListener("submit", (evt) => {
    evt.preventDefault();
    const data = Object.fromEntries(new FormData(evt.target).entries());
    postJSON("/ix3_sc_tunnel/consensus/pos", data);
  });

  $("#exchange-form")?.addEventListener("submit", (evt) => {
    evt.preventDefault();
    const formData = new FormData(evt.target);
    const payload = Object.fromEntries(formData.entries());
    postJSON("/ix3_sc_tunnel/exchange", payload);
  });

  $("#reward-form")?.addEventListener("submit", (evt) => {
    evt.preventDefault();
    const data = Object.fromEntries(new FormData(evt.target).entries());
    postJSON("/ix3_sc_tunnel/consensus/reward", data);
  });

  $("#swap-form")?.addEventListener("submit", (evt) => {
    evt.preventDefault();
    const data = Object.fromEntries(new FormData(evt.target).entries());
    if (!data.amount) return;
    if (data.from === data.to) {
      alert("Choose two different tokens to swap.");
      return;
    }
    postJSON("/ix3_sc_tunnel/swap", data);
  });

  bindContractCancelHandlers();
  bindExchangeCancelHandlers();
  wireDetailButtons();
  fetchSnapshot();
  setInterval(fetchSnapshot, 6000);
});

// === Energy Meter Simulation ===
let energy = 0;
setInterval(() => {
  const logs = latestSnapshot?.logs || [];
  const recent = logs.length > 0 ? logs[0].event : "";
  if (recent.includes("convert") || recent.includes("swap")) {
    energy = Math.min(100, energy + 15);
  } else {
    energy = Math.max(0, energy - 5);
  }
  const percentEl = document.getElementById("hud-percent");
  const fillEl = document.getElementById("hud-fill");
  if (percentEl && fillEl) {
    percentEl.textContent = `${energy.toFixed(0)}%`;
    fillEl.style.width = `${energy}%`;
  }
}, 3000);
