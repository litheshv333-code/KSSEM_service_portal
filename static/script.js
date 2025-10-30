/* static/script.js - frontend glue for KSSEM Service Portal */

/* API base: change if backend runs elsewhere */
const API_BASE = location.hostname === 'localhost' ? 'http://localhost:5000' : (location.protocol + '//' + location.hostname + ':5000');

/* small helpers */
function qp(name) { return new URLSearchParams(window.location.search).get(name); }
function el(id) { return document.getElementById(id); }
function genRef(){ return 'KSSEM-' + Date.now().toString(36).toUpperCase().slice(-6); }
function escapeHtml(s){ if (!s) return ''; return s.replace(/[&<>"']/g, (m)=> ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[m]); }

/* ---------- offline queue using localStorage ---------- */
const QUEUE_KEY = 'kssem_offline_queue';
function enqueue(obj){ const q = JSON.parse(localStorage.getItem(QUEUE_KEY) || '[]'); q.push(obj); localStorage.setItem(QUEUE_KEY, JSON.stringify(q)); }
async function flushQueue(){
  const q = JSON.parse(localStorage.getItem(QUEUE_KEY) || '[]');
  if (!q.length) return;
  for (const item of q.slice()) {
    try {
      const form = new FormData();
      form.append('title', item.title);
      form.append('description', item.description);
      form.append('category', item.category);
      form.append('subcategory', item.subcategory || '');
      form.append('location', item.location || '');
      form.append('contact', item.contact || '');
      if (item.image_base64) form.append('image_base64', item.image_base64);
      const res = await fetch(`${API_BASE}/api/complaints`, { method:'POST', body: form });
      if (res.ok){
        const arr = JSON.parse(localStorage.getItem(QUEUE_KEY) || '[]');
        arr.shift();
        localStorage.setItem(QUEUE_KEY, JSON.stringify(arr));
      } else { break; }
    } catch(e){ break; }
  }
}

window.addEventListener('online', ()=>flushQueue());
if (navigator.onLine) flushQueue();

/* ---------- complaint form page ---------- */
if (el('complaintForm')) {
  const category = qp('category') || 'General';
  const sub = qp('sub') || '';
  el('formTitle').textContent = 'Raise Complaint';
  el('formSub').textContent = sub ? `${category} › ${sub}` : category;

  let lastBase64 = null;
  const fileInput = el('imageFile');
  const preview = el('imgPreview');
  fileInput.addEventListener('change', (e)=>{
    const f = e.target.files[0];
    if (!f){ preview.style.display='none'; lastBase64=null; return; }
    const reader = new FileReader();
    reader.onload = function(ev){ preview.src = ev.target.result; preview.style.display='block'; lastBase64 = ev.target.result; };
    reader.readAsDataURL(f);
  });

  el('complaintForm').addEventListener('submit', async (ev)=>{
    ev.preventDefault();
    const title = el('compTitle').value.trim();
    const description = el('description').value.trim();
    const location = el('location').value.trim();
    const contact = el('contact').value.trim();
    if (!title || !description){ alert('Title & Description required'); return; }

    const payload = { title, description, category, subcategory: sub, location, contact, image_base64: lastBase64 };

    // try send to server
    try {
      const form = new FormData();
      form.append('title', title);
      form.append('description', description);
      form.append('category', category);
      form.append('subcategory', sub);
      form.append('location', location);
      form.append('contact', contact);
      if (lastBase64) form.append('image_base64', lastBase64);

      const res = await fetch(`${API_BASE}/api/complaints`, { method:'POST', body: form });
      if (res.ok) {
        const data = await res.json();
        el('ref').textContent = data.tracking_id || genRef();
        el('complaintForm').style.display='none';
        el('success').style.display='block';
      } else {
        // server rejected (maybe campus-only): queue locally
        enqueue(payload);
        el('offlineMsg').style.display='block';
        alert('Saved locally (will sync when online). Server responded: ' + await res.text());
      }
    } catch(e) {
      enqueue(payload);
      el('offlineMsg').style.display='block';
      alert('No connection — saved locally and will sync when online.');
    }
  });
}

/* ---------- complaints page (search) ---------- */
if (el('searchBtn')) {
  el('searchBtn').addEventListener('click', async ()=>{
    const q = el('searchInput').value.trim();
    const list = el('complaintsList');
    list.innerHTML = '';
    // try to fetch server list (no filtering endpoint for all; so show only local queue + server? For demo, show local queue)
    const local = JSON.parse(localStorage.getItem(QUEUE_KEY) || '[]').slice().reverse();
    if (!q && !local.length) { list.innerHTML = '<p>No complaints (demo).</p>'; return; }
    if (q) {
      // show any local item with fake tracking id match
      const found = local.filter(x => (x.tracking_id && x.tracking_id.toLowerCase()===q.toLowerCase()));
      if (found.length) {
        found.forEach(renderLocal);
      } else {
        list.innerHTML = '<p>No matching complaint in local demo queue.</p>';
      }
    } else {
      local.forEach(renderLocal);
    }
  });

  function renderLocal(c){
    const d = document.createElement('div');
    d.className = 'card';
    d.innerHTML = `<h3>${escapeHtml(c.title)}</h3><div class="meta">${escapeHtml(c.category)}${c.subcategory?(' › '+escapeHtml(c.subcategory)):''}</div><div>${escapeHtml(c.description)}</div><div style="margin-top:8px"><span class="status-badge">Queued</span></div>`;
    el('complaintsList').appendChild(d);
  }
}

/* ---------- admin login ---------- */
if (el('adminLoginForm')){
  el('adminLoginForm').addEventListener('submit', async (ev)=>{
    ev.preventDefault();
    const selection = el('adminSelector').value;
    const password = el('adminPassword').value;
    try {
      const res = await fetch(`${API_BASE}/api/admin/login`, { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({selection, password}) });
      if (res.ok){
        const data = await res.json();
        localStorage.setItem('kssem_admin_selection', selection);
        window.location.href = `/admin-dashboard?admin=${encodeURIComponent(selection)}`;
      } else {
        const j = await res.json();
        el('adminMsg').style.display='block';
        el('adminMsg').textContent = j.error || 'Invalid credentials';
      }
    } catch(e) {
      el('adminMsg').style.display='block';
      el('adminMsg').textContent = 'Could not contact server';
    }
  });
}

/* ---------- admin dashboard ---------- */
if (el('adminTable')){
  const admin = qp('admin') || localStorage.getItem('kssem_admin_selection') || '';
  el('adminTitle').textContent = admin ? `${admin} — Admin Dashboard` : 'Admin Dashboard';
  async function loadList(){
    const q = el('q').value.trim();
    const status = el('statusFilter').value;
    const sort = el('sort').value;
    const url = new URL(`${API_BASE}/api/admin/complaints`);
    url.searchParams.set('selection', admin);
    if (q) url.searchParams.set('q', q);
    if (status) url.searchParams.set('status', status);
    if (sort) url.searchParams.set('sort', sort);
    try {
      const res = await fetch(url.toString());
      if (!res.ok) { alert('Failed to load'); return; }
      const list = await res.json();
      const tbody = document.querySelector('#adminTable tbody');
      tbody.innerHTML = '';
      for (const c of list) {
        const tr = document.createElement('tr');
        tr.innerHTML = `<td>${c.tracking_id}</td><td>${escapeHtml(c.title)}</td><td>${escapeHtml(c.category)}${c.subcategory?(' › '+escapeHtml(c.subcategory)) : ''}</td><td>${new Date(c.created_at).toLocaleString()}</td><td><span class="status-badge">${escapeHtml(c.status)}</span></td><td>${c.image_url?('<a target="_blank" href="'+API_BASE + c.image_url+'">View</a>'):''}</td><td><button class="small-btn primary" data-id="${c.id}" data-action="update">Update</button> <button class="small-btn" data-id="${c.id}" data-action="delete">Delete</button></td>`;
        tbody.appendChild(tr);
      }
    } catch(e) { alert('Failed to fetch admin list'); }
  }

  el('refresh').addEventListener('click', loadList);
  el('q').addEventListener('keyup', (e)=>{ if (e.key==='Enter') loadList(); });
  el('statusFilter').addEventListener('change', loadList);
  el('sort').addEventListener('change', loadList);

  document.querySelector('#adminTable tbody').addEventListener('click', async (ev)=>{
    const btn = ev.target.closest('button'); if (!btn) return;
    const id = btn.dataset.id; const action = btn.dataset.action;
    if (action === 'delete') {
      if (!confirm('Delete complaint?')) return;
      const res = await fetch(`${API_BASE}/api/admin/complaints/${id}`, { method:'DELETE' });
      if (res.ok) loadList(); else alert('Failed to delete');
    } else if (action === 'update') {
      const newStatus = prompt('Enter new status (In Progress, Resolved):','Resolved'); if (!newStatus) return;
      const res = await fetch(`${API_BASE}/api/admin/complaints/${id}`, { method:'PATCH', headers:{'Content-Type':'application/json'}, body: JSON.stringify({status: newStatus}) });
      if (res.ok) loadList(); else alert('Failed to update');
    }
  });

  el('exportCsv').addEventListener('click', ()=> {
    const url = new URL(`${API_BASE}/api/admin/export.csv`); url.searchParams.set('selection', admin); window.open(url.toString(), '_blank');
  });

  loadList();
}