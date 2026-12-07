// Same-origin website authentication. Credentials never pass through the TV.
(() => {
  const status = document.querySelector('#auth-message');
  const csrf = document.querySelector('#csrf')?.value;
  const value = id => document.getElementById(id).value.trim();
  async function post(path, payload) {
    const response = await fetch(path, { method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json', 'X-CSRFToken': csrf },
      body: JSON.stringify(payload) });
    const data = await response.json();
    if (!response.ok || data.ok === false || data.success === false) throw new Error(data.message || data.error || 'Sign-in failed.');
    return data;
  }
  async function signedIn() {
    const response = await fetch('/api/check-auth', { credentials: 'same-origin', headers: { Accept: 'application/json' } });
    const data = await response.json();
    if (!data.authenticated) throw new Error('Sign-in is not complete. Check the verification code and try again.');
    location.reload(); // Refresh CSRF and explicitly ask the account holder to approve.
  }
  const email = document.querySelector('#tv-email');
  if (email) email.onsubmit = async event => {
    event.preventDefault(); const button = email.querySelector('button'); button.disabled = true; status.textContent = 'Signing in…';
    try {
      await post('/login', { identifier: value('identifier'), password: document.querySelector('#password').value,
        otp: value('otp'), email_otp: value('email-otp'), recovery_code: value('recovery') });
      await signedIn();
    } catch (error) { status.textContent = error.message; } finally { button.disabled = false; }
  };
  const phone = document.querySelector('#tv-phone');
  const send = document.querySelector('#send-code');
  if (send) send.onclick = async () => {
    send.disabled = true; status.textContent = 'Sending verification code…';
    try { const data = await post('/api/auth/phone/send-code', { phone: value('phone') }); status.textContent = data.message || 'Code sent.'; }
    catch (error) { status.textContent = error.message; } finally { send.disabled = false; }
  };
  if (phone) phone.onsubmit = async event => {
    event.preventDefault(); const button = phone.querySelector('button[type="submit"], button:not([type])'); button.disabled = true; status.textContent = 'Signing in…';
    try {
      await post('/api/auth/phone/verify-code', { phone: value('phone'), code: value('phone-code'),
        otp: value('phone-otp'), email_otp: value('phone-email-otp'), recovery_code: value('phone-recovery') });
      await signedIn();
    } catch (error) { status.textContent = error.message; } finally { button.disabled = false; }
  };
})();
