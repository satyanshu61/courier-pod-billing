const $ = id => document.getElementById(id);
let clients = [];
let selectedScanId = null;
let seenScanIds = new Set();

function setMessage(text, ok=false) {
  $('message').textContent = text;
  $('message').className = ok ? 'ok' : 'error';
}
function currentMonth() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}`;
}
function escapeHtml(s) {
  return String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
async function loadClients() {
  const res = await fetch('/api/clients');
  clients = await res.json();
  const options = '<option value="">Select client</option>' + clients.map(c => `<option value="${c.id}">${escapeHtml(c.client_code)} — ${escapeHtml(c.client_name)}</option>`).join('');
  $('client').innerHTML = options;
  $('exportClient').innerHTML = options;
  $('clientCount').textContent = clients.length;
}
async function loadRecords() {
  const month = $('month').value || currentMonth();
  const [res, summaryRes] = await Promise.all([fetch(`/api/shipments?month=${encodeURIComponent(month)}`), fetch(`/api/summary?month=${encodeURIComponent(month)}`)]);
  const rows = await res.json(), summary = await summaryRes.json();
  $('shipmentCount').textContent = summary.total_shipments;
  $('clientCount').textContent = summary.clients;
  $('records').innerHTML = rows.length ? rows.map(r => `<tr><td>${escapeHtml(r.docket_no)}</td><td>${escapeHtml(r.client_name)}</td><td>${escapeHtml(r.booking_date || '—')}</td><td>${r.weight == null ? '—' : Number(r.weight).toFixed(2)}</td><td>${escapeHtml(r.destination || '—')}</td><td>${r.amount == null ? '—' : '₹'+Number(r.amount).toFixed(2)}</td></tr>`).join('') : '<tr><td colspan="6">No records for this month.</td></tr>';
}
async function pollIncomingScans() {
  try {
    const res = await fetch('/api/scans/pending');
    const scans = await res.json();
    $('connectionState').textContent = scans.length ? `${scans.length} scan(s) waiting` : 'Connected — waiting for phone scans';
    $('incomingScans').innerHTML = scans.length ? scans.map(s => `<button class="scan-item ${selectedScanId === s.id ? 'selected' : ''}" data-id="${s.id}" data-docket="${escapeHtml(s.docket_no)}"><span class="scan-item-code">${escapeHtml(s.docket_no)}</span><span class="scan-item-time">${escapeHtml(s.scanned_at.replace('T',' '))}</span><span class="scan-item-action">Use this docket →</span></button>`).join('') : '<p class="empty-state">No new scans yet. Open <strong>/scan</strong> on your phone.</p>';
    document.querySelectorAll('.scan-item').forEach(btn => btn.addEventListener('click', () => {
      $('docket').value = btn.dataset.docket;
      selectedScanId = Number(btn.dataset.id);
      pollIncomingScans();
      $('client').focus();
      setMessage('Mobile scan received. Select the client and save the shipment.', true);
    }));
  } catch (e) {
    $('connectionState').textContent = 'Reconnecting…';
  }
}
async function saveShipment() {
  const payload = {
    docket_no: $('docket').value.trim(), client_id: $('client').value,
    booking_date: $('bookingDate').value, weight: $('weight').value,
    destination: $('destination').value.trim(), amount: $('amount').value,
    scan_id: selectedScanId
  };
  const res = await fetch('/api/shipments', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
  const data = await res.json();
  if (!res.ok) { setMessage(data.error || 'Could not save shipment.'); return; }
  setMessage('Shipment saved on laptop.', true);
  $('docket').value = ''; $('weight').value = ''; $('destination').value = ''; $('amount').value = '';
  $('bookingDate').value = ''; selectedScanId = null;
  await loadRecords(); await pollIncomingScans();
}
async function addClient() {
  const payload = {client_code:$('clientCode').value, client_name:$('clientName').value, aliases:$('aliases').value};
  const res = await fetch('/api/clients', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
  const data = await res.json();
  if (!res.ok) { alert(data.error || 'Could not add client.'); return; }
  $('clientCode').value = $('clientName').value = $('aliases').value = '';
  await loadClients(); alert('Client added.');
}
$('saveBtn').addEventListener('click', saveShipment);
$('addClientBtn').addEventListener('click', addClient);
$('month').addEventListener('change', loadRecords);
$('exportBtn').addEventListener('click', () => {
  if (!$('exportClient').value) { alert('Select a client first.'); return; }
  const month = $('exportMonth').value || currentMonth();
  window.location.href = `/api/export?client_id=${$('exportClient').value}&month=${encodeURIComponent(month)}`;
});
$('docket').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); $('client').focus(); } });
(async function init() {
  const month = currentMonth(); $('month').value = month; $('exportMonth').value = month;
  await loadClients(); await loadRecords(); await pollIncomingScans();
  setInterval(pollIncomingScans, 1800);
})();
