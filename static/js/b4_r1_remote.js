// B4-R1 Fail-Closed Phone Browser Remote Controller (strict same-origin + CSRF + in-memory controller token).
export function createB4R1PhoneRemoteApp({
  fetchImpl = globalThis.fetch?.bind(globalThis),
  documentObj = typeof document !== 'undefined' ? document : null,
  locationObj = typeof location !== 'undefined' ? location : null,
  nowFn = () => Date.now(),
  onStateChange = () => {},
  idGenerator = () => `b4cmd-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`,
} = {}) {
  let controllerToken = '';
  let sessionId = '';
  let sequence = 0;
  let expiresAt = 0;
  let pairing = false;
  let generation = 0;
  let statusGeneration = 0;
  let pendingRevocation = null;
  let commandQueue = Promise.resolve();
  let remoteStatus = {available:false};
  let error = '';
  let uncertain = false;
  let operator = null;
  let authenticated = false;
  let entitledRemote = false;

  const qs = sel => documentObj?.querySelector(sel) || null;
  const getCsrf = () => qs('#b4-csrf')?.value || '';

  async function apiJson(path, { method = 'GET', body = null, bearerToken = '' } = {}) {
    const headers = { Accept: 'application/json' };
    if (body !== null) headers['Content-Type'] = 'application/json';
    const csrf = getCsrf();
    if (method !== 'GET' && csrf) headers['X-CSRFToken'] = csrf;
    if (bearerToken) headers.Authorization = `Bearer ${bearerToken}`;
    const res = await fetchImpl(path, {
      method,
      credentials: 'same-origin',
      cache: 'no-store',
      redirect: 'error',
      headers,
      body: body !== null ? JSON.stringify(body) : undefined,
    });
    const data = await res.json().catch(() => ({}));
    return { ok: res.ok, status: res.status, data };
  }

  function resetPairingState() {
    controllerToken = '';
    sessionId = '';
    sequence = 0;
    expiresAt = 0;
    remoteStatus = {available:false};
    uncertain = false;
    generation++;
    statusGeneration++;
  }

  function publicState() {
    return {authenticated, operator, entitledRemote, sessionId, revocationPending:Boolean(pendingRevocation), paired:Boolean(controllerToken && sessionId),
      sequence, expiresAt, remoteStatus, error, uncertain};
  }
  function updateView() {
    onStateChange(publicState());

    const authLabel = qs('#op-account-label');
    const claimLink = qs('#op-claim-link');
    const logoutBtn = qs('#op-logout-btn');
    const deniedView = qs('#entitlement-denied-view');
    const pairView = qs('#pair-view');
    const ctrlView = qs('#controller-view');
    const pill = qs('#connection-pill');
    const seqEl = qs('#seq-counter');

    if (claimLink) claimLink.hidden = authenticated;
    if (logoutBtn) logoutBtn.hidden = !authenticated;
    if (!authenticated) {
      if (authLabel) authLabel.textContent = 'Not signed in on phone.';
      if (deniedView) deniedView.hidden = true;
      if (pairView) pairView.hidden = true;
      if (ctrlView) ctrlView.hidden = true;
      if (pill) { pill.textContent = 'Signed out'; pill.classList.remove('connected'); }
      return;
    }

    if (!entitledRemote) {
      if (deniedView) deniedView.hidden = false;
      if (pairView) pairView.hidden = true;
      if (ctrlView) ctrlView.hidden = true;
      if (pill) { pill.textContent = 'Denied'; pill.classList.remove('connected'); }
      return;
    }

    if (deniedView) deniedView.hidden = true;
    const isPaired = Boolean(controllerToken && sessionId);
    if (pairView) pairView.hidden = isPaired;
    if (ctrlView) ctrlView.hidden = !isPaired;
    if (seqEl) seqEl.textContent = String(sequence);
    if (pill) {
      pill.textContent = isPaired ? 'Connected' : 'Not paired';
      pill.classList.toggle('connected', isPaired);
    }
  }

  async function refreshSession() {
    const authLabel = qs('#op-account-label');
    const entErr = qs('#entitlement-error');
    const expectedGeneration=generation;
    const res = await apiJson('/api/tv/op-session');
    if(expectedGeneration!==generation) return {authenticated,entitledRemote};
    if (!res.ok || !res.data?.authenticated) {
      authenticated = false;
      operator = null;
      entitledRemote = false;
      resetPairingState();
      updateView();
      return { authenticated: false, entitledRemote: false };
    }
    const nextOperator = res.data.user ? {id:String(res.data.user.id),username:String(res.data.user.username || '')} : null;
    if (operator && operator.id !== nextOperator?.id) resetPairingState();
    operator = nextOperator;
    authenticated = true;
    entitledRemote = Boolean(res.data?.features?.tv_plus_remote);
    if (authLabel) {
      authLabel.textContent = `Signed in · ${res.data.user?.username || 'synthetic'} (${res.data.user?.membership_tier || ''})`;
    }
    if (!entitledRemote) {
      resetPairingState();
      if (entErr) entErr.textContent = 'TV+ Remote entitlement is required for this account.';
    }
    updateView();
    return { authenticated, entitledRemote };
  }

  async function pair(rawCode) {
    if (pendingRevocation) {error='Revoke the previous TV session before pairing again.';updateView();return {ok:false,reason:'revocation_unconfirmed'};}
    if (pairing) return {ok:false,reason:'pairing_in_progress'};
    pairing=true;
    try { return await pairOne(rawCode); }
    catch { error='Pairing could not be completed. Check your connection.';updateView();return {ok:false,reason:'pairing_unavailable'}; }
    finally {pairing=false;}
  }
  async function pairOne(rawCode) {
    const errEl = qs('#pair-error');
    if (errEl) errEl.textContent = '';
    resetPairingState();
    const pairGeneration = generation;
    const cleaned = String(rawCode || '').replace(/[\s-]+/g, '').trim();
    if (!cleaned) {
      error='Enter a valid pairing code.'; updateView();
      if (errEl) errEl.textContent = error;
      return { ok: false, status: 400, reason: 'missing_code' };
    }
    const { ok, status, data } = await apiJson('/api/tv/remote/pair', {
      method: 'POST',
      body: { pairing_value: cleaned },
    });
    if (pairGeneration !== generation) return {ok:false,reason:'stale_session'};
    if (!ok || !data?.controller_token || !data?.session_id) {
      if (status === 401 || status === 403) {
        if (status === 403) entitledRemote = false;
        resetPairingState();
        updateView();
      }
      const msg = data?.error || `Pairing rejected (HTTP ${status}).`;
      error=msg;updateView();
      if (errEl) errEl.textContent = msg;
      return { ok: false, status, reason: msg };
    }
    error='';
    sessionId = data.session_id;
    controllerToken = data.controller_token;
    expiresAt = Number(data.expires_at || 0);
    sequence = 0;
    updateView();
    return { ok: true, sessionId, sequence };
  }

  function sendCommand(command) {
    const expectedGeneration = generation;
    const job = commandQueue.then(() => {
      if (expectedGeneration !== generation) return {ok:false,reason:'stale_session'};
      return sendOne(command);
    });
    commandQueue = job.catch(() => {});
    return job;
  }
  async function sendOne(command) {
    const errEl = qs('#remote-error');
    const stEl = qs('#remote-status');
    if (errEl) errEl.textContent = '';
    if (!controllerToken || !sessionId || uncertain) {
      updateView();
      return { ok: false, status: 401, reason: 'not_paired' };
    }
    const nextSeq = sequence + 1;
    const envelope = {
      id: idGenerator(),
      sequence: nextSeq,
      issuedAt: nowFn(),
      controller_token: controllerToken,
      command,
    };
    const expectedGeneration = generation;
    const request = () => apiJson('/api/tv/remote/command', {
      method:'POST', body:envelope, bearerToken:controllerToken,
    });
    let response;
    try { response = await request().catch(() => request()); }
    catch {
      if (expectedGeneration !== generation) return {ok:false,reason:'stale_session'};
      uncertain = true; error = 'Connection uncertain. Revoke this pairing before reconnecting.';
      updateView(); return {ok:false,reason:'connection_uncertain'};
    }
    if (expectedGeneration !== generation) return {ok:false,reason:'stale_session'};
    const {ok,status,data} = response;
    if (!ok) {
      const reason = data?.error || `Command rejected (HTTP ${status}).`;
      error = reason;
      if (errEl) errEl.textContent = reason;
      if (status === 401 || status === 403 || data?.error === 'session_unavailable') {
        if (status === 403 && data?.error === 'entitlement_required') {
          entitledRemote = false;
        }
        resetPairingState();
        updateView();
      }
      updateView();
      return { ok: false, status, reason };
    }
    sequence = Number(data.sequence || nextSeq);
    error = '';
    remoteStatus = {...remoteStatus,pendingCommandId:data.id || envelope.id};
    if (stEl) stEl.textContent = `Sent ${command.type} (#${sequence})`;
    updateView();
    return { ok: true, id: data.id, sequence };
  }

  async function revokePairing(expectedSessionId = '') {
    if (expectedSessionId && ((sessionId && sessionId!==expectedSessionId) || (pendingRevocation && pendingRevocation.sessionId!==expectedSessionId))) {
      error='TV session changed. Refresh its state before revoking.';updateView();return {ok:false,reason:'session_changed'};
    }
    const oldSession = pendingRevocation?.sessionId || expectedSessionId || sessionId;
    const oldToken = pendingRevocation?.token || (oldSession === sessionId ? controllerToken : '');
    if (oldSession) pendingRevocation = {sessionId:oldSession,token:oldToken};
    resetPairingState(); updateView();
    if (oldSession) {
      const result = await apiJson('/api/tv/remote/revoke', {
        method:'POST', body:{session_id:oldSession},bearerToken:oldToken,
      }).catch(() => ({ok:false}));
      if (!result.ok || result.data?.ok !== true) {
        error='TV revocation is unconfirmed. Reconnect and retry, or revoke from the TV.';
        updateView(); return {ok:false,reason:'revocation_unconfirmed'};
      }
      pendingRevocation=null;
    }
    error='';updateView();return {ok:true};
  }
  async function logoutOperator(expectedSessionId = '') {
    const revoked=await revokePairing(expectedSessionId);
    if (!revoked.ok) return revoked; // Keep the existing authenticated cookie for a retry.
    const signedOut=await apiJson('/tv/op-logout', {method:'POST',body:{}}).catch(() => ({ok:false}));
    if (!signedOut.ok) {error='Remote sign-out is unconfirmed. Reconnect and retry.';updateView();return {ok:false};}
    authenticated=false;entitledRemote=false;operator=null;updateView();return {ok:true};
  }
  function invalidateRemoteStatus() {
    statusGeneration++;remoteStatus={available:false};updateView();
  }

  async function refreshRemoteStatus() {
    if (!controllerToken || !sessionId) return publicState();
    const expectedGeneration = generation;
    const expectedStatusGeneration = statusGeneration;
    try {
      const res = await apiJson('/api/tv/remote/command', {method:'POST',
        body:{command:{type:'status'},read_only:true,controller_token:controllerToken},bearerToken:controllerToken});
      if (expectedGeneration !== generation || expectedStatusGeneration !== statusGeneration) return publicState();
      if (!res.ok) {
        if ([401,403].includes(res.status) || res.data?.error === 'session_unavailable') resetPairingState();
        else remoteStatus = {available:false};
        error = res.data?.error || 'TV connection unavailable';
      } else {
        const pending = remoteStatus.pendingCommandId;
        remoteStatus = res.data?.status || {available:false};
        if (pending && remoteStatus.lastResult?.id !== pending) remoteStatus.pendingCommandId = pending;
        error = remoteStatus.lastResult?.ok === false ? remoteStatus.lastResult.reason : '';
      }
    } catch { if (expectedGeneration === generation && expectedStatusGeneration === statusGeneration) { remoteStatus={available:false}; error='TV connection unavailable'; } }
    updateView(); return publicState();
  }

  function mount({refresh = true} = {}) {
    const pairForm = qs('#pair-form');
    const codeInput = qs('#code-input');
    if (pairForm) {
      pairForm.addEventListener('submit', async ev => {
        ev.preventDefault();
        await pair(codeInput?.value || '');
      });
    }
    const bindBtn = (sel, cmdFn) => {
      const btn = qs(sel);
      if (btn) btn.addEventListener('click', () => { void sendCommand(cmdFn()); });
    };
    bindBtn('#remote-prev', () => ({ type: 'previous' }));
    bindBtn('#remote-play', () => ({ type: 'play' }));
    bindBtn('#remote-pause', () => ({ type: 'pause' }));
    bindBtn('#remote-next', () => ({ type: 'next' }));
    bindBtn('#remote-rewind', () => ({type:'seek',position:Math.max(0,(remoteStatus.position || 0)-10)}));
    bindBtn('#remote-forward', () => ({type:'seek',position:Math.min(remoteStatus.duration || 0,(remoteStatus.position || 0)+10)}));
    for (const el of documentObj?.querySelectorAll('[data-smart-cmd]') || []) {
      el.addEventListener('click', () => {
        const smartType = el.getAttribute('data-smart-cmd');
        if (smartType) void sendCommand({ type: smartType });
      });
    }
    for (const el of documentObj?.querySelectorAll('[data-remote-command]') || []) {
      el.addEventListener('click', () => {
        const value = el.getAttribute('data-remote-command');
        const [type,argument] = String(value).split(':');
        if (type === 'navigate') void sendCommand({type,direction:argument});
        if (type === 'visualizer') void sendCommand({type,mode:argument});
        if (type === 'cinema') void sendCommand({type,enabled:!remoteStatus.cinema});
      });
    }
    const discBtn = qs('#disconnect-btn');
    if (discBtn) discBtn.addEventListener('click', () => { void revokePairing(); });
    const logoutBtn = qs('#op-logout-btn');
    if (logoutBtn) logoutBtn.addEventListener('click', () => { void logoutOperator(); });

    if (locationObj?.search) {
      const code = new URLSearchParams(locationObj.search).get('code');
      if (code && codeInput) codeInput.value = code.replace(/[^0-9]/g, '');
    }
    return refresh ? refreshSession() : Promise.resolve(publicState());
  }

  return {
    mount,
    publicState,
    invalidateRemoteStatus,
    refreshRemoteStatus,
    refreshSession,
    pair,
    sendCommand,
    revokePairing,
    logoutOperator,
    getState: () => ({
      authenticated,
      entitledRemote,
      paired: Boolean(controllerToken && sessionId),
      sessionId,
      sequence,
      expiresAt,
    }),
  };
}

if (typeof document !== 'undefined' && document.querySelector('#b4-csrf')) {
  const native = globalThis.ReactNativeWebView;
  let suspended=false;
  let bridgeEpoch='';
  const app = createB4R1PhoneRemoteApp({onStateChange(state) {
    native?.postMessage(JSON.stringify({type:'i3tv-state',epoch:bridgeEpoch,state}));
    const label = document.querySelector('#experience-state');
    if (label) label.textContent = state.error || (state.remoteStatus.available
      ? `${state.remoteStatus.visualizer === 'SPECTRUM' ? 'I3 Spectrum' : 'I3 Wave'} · Cinema ${state.remoteStatus.cinema ? 'on' : 'off'}`
      : 'Waiting for television state…');
    const caps = state.remoteStatus.capabilities || {};
    for (const id of ['remote-prev','remote-play','remote-pause','remote-next','remote-rewind','remote-forward','smart-playback','smart-visual']) {
      const button = document.getElementById(id);
      if (button) button.disabled = !state.paired || !state.remoteStatus.available || state.uncertain
        || ((id === 'remote-rewind' || id === 'remote-forward') && !caps.seek)
        || (id.startsWith('smart-') && !caps.smartclick) || (id === 'smart-visual' && !caps.presentation);
    }
    for (const button of document.querySelectorAll('[data-remote-command]')) {
      const [type,argument] = button.getAttribute('data-remote-command').split(':');
      button.disabled = !state.paired || !state.remoteStatus.available || state.uncertain
        || (type === 'visualizer' && !caps.visualizers?.includes(argument))
        || (type === 'cinema' && !caps.cinema) || (type === 'navigate' && !caps.navigation);
      if (type === 'visualizer') button.setAttribute('aria-pressed',String(state.remoteStatus.visualizer === argument));
    }
  }});
  globalThis.__I3TVRemoteBridge = Object.freeze({async receive(message) {
    if (!native || !message || typeof message !== 'object') return;
    if (message.type === 'refresh') {
      if(typeof message.epoch!=='string' || !message.epoch || message.epoch.length>96) return;
      bridgeEpoch=message.epoch;suspended=false;app.invalidateRemoteStatus();
    } else if(!bridgeEpoch || message.epoch!==bridgeEpoch) return;
    try {
      if (message.type === 'pair' && typeof message.code === 'string') await app.pair(message.code);
      if (message.type === 'command') await app.sendCommand(message.command);
      if (message.type === 'revoke' || message.type === 'logout') {
        if(typeof message.requestId!=='string' || message.requestId.length>96 || typeof message.sessionId!=='string' || message.sessionId.length>96) return;
        const requestEpoch=bridgeEpoch;
        const result=message.type==='logout' ? await app.logoutOperator(message.sessionId) : await app.revokePairing(message.sessionId);
        native.postMessage(JSON.stringify({type:'i3tv-revoked',epoch:requestEpoch,requestId:message.requestId,confirmed:result.ok===true}));
      }
      if (message.type === 'suspend') suspended=true;
      if (message.type === 'refresh') { suspended=false; await app.refreshSession(); await app.refreshRemoteStatus(); }
    } catch { native.postMessage(JSON.stringify({type:'i3tv-error',epoch:bridgeEpoch,message:'Remote request failed. Check your connection.'})); }
  }});
  void app.mount({refresh:!native});
  if (native) document.body.classList.add('native-remote-shell');
  const timer = setInterval(() => { if (!document.hidden && !suspended) void app.refreshRemoteStatus(); },1500);
  addEventListener('pagehide', () => clearInterval(timer),{once:true});
}
