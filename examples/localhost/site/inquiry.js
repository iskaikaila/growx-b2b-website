const form = document.querySelector('#inquiry');
const product = new URLSearchParams(location.search).get('product');
if ([...form.elements.product.options].some(option => option.value === product)) form.elements.product.value = product;

const STORAGE_KEY = 'growx.inquiry.pending.v1';
const uuidPattern = /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i;
const digestPattern = /^[a-f0-9]{64}$/i;
const button = form.querySelector('button');
const feedback = document.querySelector('#feedback');
let pending = null;
let submitting = false;

function readPending() {
  try {
    const stored = JSON.parse(sessionStorage.getItem(STORAGE_KEY));
    return stored && uuidPattern.test(stored.id) && uuidPattern.test(stored.salt) && digestPattern.test(stored.fingerprint)
      ? {id: stored.id, salt: stored.salt, fingerprint: stored.fingerprint} : null;
  } catch { return null; }
}
function setPending(record) {
  pending = record;
  try {
    if (record) sessionStorage.setItem(STORAGE_KEY, JSON.stringify(record));
    else sessionStorage.removeItem(STORAGE_KEY);
  } catch { /* storage can be unavailable; retain the reference in memory */ }
}
async function fingerprint(data, salt) {
  // Store only salted digest and synthetic UUIDs, never form text or contact details.
  const input = new TextEncoder().encode(JSON.stringify({salt, ...data}));
  return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', input)), b => b.toString(16).padStart(2, '0')).join('');
}
pending = readPending();
if (pending) feedback.textContent = 'An earlier inquiry may be pending. Re-enter the same details to retry using its original reference.';

form.addEventListener('submit', async event => {
  event.preventDefault();
  if (submitting) return;
  submitting = true;
  button.disabled = true;
  try {
    const fields = new FormData(form);
    const data = {name: fields.get('name'), email: fields.get('email'), product: fields.get('product'), message: fields.get('message')};
    if (pending && pending.fingerprint !== await fingerprint(data, pending.salt)) {
      // Different details are a new intent. Do not quietly create a new reference
      // after an earlier ambiguous outcome.
      if (!confirm('These details differ from the pending inquiry. Starting a new inquiry will not cancel the previous one. Continue?')) {
        feedback.textContent = 'Re-enter the earlier details to retry its original reference.';
        return;
      }
      setPending(null);
    }
    if (!pending) {
      const salt = crypto.randomUUID();
      setPending({id: crypto.randomUUID(), salt, fingerprint: await fingerprint(data, salt)});
    }
    const submissionId = pending.id;

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 15000);
    let response;
    let receipt;
    try {
      response = await fetch('/api/inquiries', {
        method: 'POST',
        credentials: 'same-origin',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({...data, id: submissionId}),
        signal: controller.signal
      });
      if (response.status === 200 || response.status === 201) {
        receipt = await response.json();
        if (!receipt || receipt.id !== submissionId) throw new Error('Unconfirmed receipt');
      }
    } finally { clearTimeout(timer); }

    if (response.status === 200 || response.status === 201) {
      feedback.textContent = 'Inquiry received. Reference: ' + receipt.id;
      form.reset();
      setPending(null);
    } else if (response.status === 409) {
      // The server definitively rejected this reference for different data.
      setPending(null);
      feedback.textContent = 'This inquiry reference conflicts with another submission. Review your details and submit again to start a new inquiry.';
    } else if (response.status === 400 || response.status === 413) {
      feedback.textContent = 'The service rejected the inquiry details. Check required fields, email, product and message length before submitting again.';
    } else if (response.status === 401 || response.status === 403) {
      feedback.textContent = 'The service denied submission. Check your access or contact the site operator. Your reference is retained.';
    } else if (response.status === 404) {
      feedback.textContent = 'The inquiry service is not available at this address. Please contact the site operator.';
    } else {
      feedback.textContent = 'Submission could not be confirmed. Retry the same details to keep the original reference.';
    }
  } catch {
    // A failed connection, timeout, or invalid receipt does not establish
    // whether the server actually committed the submission.
    feedback.textContent = pending
      ? 'Submission could not be confirmed. Retry the same details to keep the original reference.'
      : 'The inquiry could not be prepared safely. Please use a supported secure browser and try again.';
  } finally {
    submitting = false;
    button.disabled = false;
  }
});
