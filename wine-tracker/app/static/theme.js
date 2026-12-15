// Theme system: named themes × light/dark mode
var THEME_MODES = ['system', 'dark', 'light'];

// Theme definitions with preview colors [bg-dark, accent, gold]
var THEMES = [
  { key: 'noir',      colors: ['#110a0c', '#fb7185', '#f5b14c'] },
  { key: 'homeassistant', colors: ['#111111', '#0080a6', '#ff9800'] },
  { key: 'classic',   colors: ['#1a0a0f', '#c0392b', '#d4a843'] },
  { key: 'vineyard',  colors: ['#0f1a12', '#3a863d', '#c9a84c'] },
  { key: 'champagne', colors: ['#1a1508', '#8c722a', '#d4a843'] },
  { key: 'slate',     colors: ['#12151c', '#4368f9', '#c9a84c'] },
  { key: 'burgundy',  colors: ['#180a1c', '#ab47bc', '#d4a843'] }
];

function getSystemPreference() {
  return window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
}

function applyTheme(mode) {
  var effective = mode === 'system' ? getSystemPreference() : mode;
  document.documentElement.classList.toggle('light', effective === 'light');
  if (typeof window._onThemeApplied === 'function') window._onThemeApplied();
}

function applyThemeName(name) {
  if (!name || name === 'classic') {
    document.documentElement.removeAttribute('data-theme');
  } else {
    document.documentElement.setAttribute('data-theme', name);
  }
}

function setThemeName(name) {
  localStorage.setItem('wine-theme-name', name);
  applyThemeName(name);
  updateThemeDropdown();
}

function setThemeMode(mode) {
  localStorage.setItem('wine-theme', mode);
  applyTheme(mode);
  updateThemeSegmented();
}

function cycleTheme() {
  var current = localStorage.getItem('wine-theme') || 'system';
  var idx = THEME_MODES.indexOf(current);
  var next = THEME_MODES[(idx + 1) % THEME_MODES.length];
  setThemeMode(next);
}

function updateThemeSegmented() {
  var current = localStorage.getItem('wine-theme') || 'system';
  document.querySelectorAll('input[name="themeMode"]').forEach(function(r) {
    r.checked = (r.value === current);
  });
}

function updateThemeDropdown() {
  var current = localStorage.getItem('wine-theme-name') || 'noir';
  // Update button display
  var btn = document.querySelector('.theme-dropdown-btn');
  if (btn) {
    var t = THEMES.find(function(t) { return t.key === current; }) || THEMES[0];
    var label = btn.querySelector('.dd-label');
    var dots = btn.querySelector('.theme-dots');
    if (label) label.textContent = getThemeLabel(current);
    if (dots) dots.innerHTML = t.colors.map(function(c) {
      return '<span class="theme-dot" style="background:' + c + '"></span>';
    }).join('');
  }
  // Update list items
  document.querySelectorAll('.theme-dropdown-item').forEach(function(item) {
    var isActive = item.dataset.theme === current;
    item.classList.toggle('active', isActive);
    var check = item.querySelector('.dd-check');
    if (check) check.style.display = isActive ? '' : 'none';
  });
}

function getThemeLabel(key) {
  // Try to get translated label from DOM data attribute, fallback to capitalized key
  var el = document.querySelector('[data-theme-labels]');
  if (el) {
    try {
      var labels = JSON.parse(el.dataset.themeLabels);
      if (labels[key]) return labels[key];
    } catch(e) {}
  }
  return key.charAt(0).toUpperCase() + key.slice(1);
}

function toggleThemeDropdown(e) {
  if (e) e.stopPropagation();
  var dd = document.querySelector('.theme-dropdown');
  if (!dd) return;
  dd.classList.toggle('open');
  if (dd.classList.contains('open')) {
    var btn = dd.querySelector('.theme-dropdown-btn');
    var list = dd.querySelector('.theme-dropdown-list');
    if (btn && list) {
      var r = btn.getBoundingClientRect();
      list.style.top = (r.bottom + 4) + 'px';
      list.style.left = r.left + 'px';
      list.style.width = r.width + 'px';
    }
  }
}

// Close dropdown when clicking outside
document.addEventListener('click', function(e) {
  var dd = document.querySelector('.theme-dropdown');
  if (dd && !dd.contains(e.target)) dd.classList.remove('open');
});

// ── Chat recording toggle ────────────────────────────────────────────────────
function toggleChatRecording(enabled) {
  localStorage.setItem('chatRecording', enabled ? '1' : '0');
}

function initChatRecordingToggle() {
  var el = document.getElementById('chatRecordingToggle');
  if (el) el.checked = localStorage.getItem('chatRecording') !== '0'; // default ON
  var el2 = document.getElementById('chatEditWinesToggle');
  if (el2) el2.checked = localStorage.getItem('chatEditWines') === '1'; // default OFF
}

function toggleChatEditWines(enabled) {
  localStorage.setItem('chatEditWines', enabled ? '1' : '0');
}

// ── Sommelier context (settings modal) ───────────────────────────────────────
function _chatContextStatus(msg, kind) {
  var el = document.getElementById('chatContextStatus');
  el.textContent = msg;
  el.className = 'ai-status' + (kind ? ' ' + kind : '');
}

function _chatContextApply(data) {
  var input = document.getElementById('chatInstructionsInput');
  input.value = data.instructions;
  input.maxLength = data.max_length;
  document.getElementById('chatWineFields').innerHTML = data.wine_field_options.map(function(option) {
    var checked = data.wine_fields.indexOf(option.key) !== -1 ? ' checked' : '';
    return '<label class="chat-wine-field"><input type="checkbox" value="' + option.key + '"' + checked + '> '
      + escapeHtml(option.label) + '</label>';
  }).join('');
  document.getElementById('chatContextResetBtn').disabled = !data.custom;
  document.getElementById('chatContextPreview').textContent = data.system_prompt;
  document.getElementById('chatContextEditPreview').textContent = data.edit_mode_prompt;
}

function chatContextLoad() {
  if (!document.getElementById('chatInstructionsInput')) return;
  fetch(_apiBase() + '/api/chat/context')
    .then(function(r) { return r.json(); })
    .then(function(data) { if (data.ok) _chatContextApply(data); });
}

function _chatContextPost(payload) {
  _chatContextStatus('…');
  fetch(_apiBase() + '/api/chat/context', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
    body: JSON.stringify(payload)
  })
    .then(function(r) { return r.json(); })
    .then(function(data) {
      if (!data.ok) { _chatContextStatus(T.ai_save_failed, 'error'); return; }
      _chatContextApply(data);
      _chatContextStatus(T.ai_saved, 'ok');
    })
    .catch(function() { _chatContextStatus(T.ai_save_failed, 'error'); });
}

function chatContextSave() {
  var checked = document.querySelectorAll('#chatWineFields input:checked');
  _chatContextPost({
    instructions: document.getElementById('chatInstructionsInput').value,
    wine_fields: Array.prototype.map.call(checked, function(box) { return box.value; })
  });
}

function chatContextReset() {
  appConfirm(T.settings_chat_reset_confirm, { okLabel: T.btn_reset_default }).then(function(ok) {
    if (ok) _chatContextPost({ instructions: null, wine_fields: null });
  });
}

// ── Settings controls (shared) ───────────────────────────────────────────────
// Base handlers persist the preference and sync the control states.
// index.html overrides setViewMode/setShowEmptyDefault with versions
// that also re-render the wine grid.
function _syncViewModeRadios(mode) {
  document.querySelectorAll('.view-mode-radio input[name="viewMode"]').forEach(function(r) {
    r.checked = (r.value === mode);
  });
}

function initSettingsControls() {
  _syncViewModeRadios(localStorage.getItem('wineViewMode') || 'cards');
  var adv = document.getElementById('advancedFilterDefaultToggle');
  if (adv) adv.checked = localStorage.getItem('wine-advanced-filter-default') === '1';
  var se = document.getElementById('showEmptyDefaultToggle');
  if (se) se.checked = localStorage.getItem('wine-show-empty') === '1';
  initChatRecordingToggle();
}

function setViewMode(mode) {
  localStorage.setItem('wineViewMode', mode);
  _syncViewModeRadios(mode);
}

function setAdvancedFilterDefault(enabled) {
  if (enabled) localStorage.setItem('wine-advanced-filter-default', '1');
  else localStorage.removeItem('wine-advanced-filter-default');
}

function setShowEmptyDefault(enabled) {
  if (enabled) localStorage.setItem('wine-show-empty', '1');
  else localStorage.removeItem('wine-show-empty');
}

document.addEventListener('DOMContentLoaded', initSettingsControls);

// ── Shared page chrome: nav menu, modals, lightbox ───────────────────────────
function toggleNavMenu(e) {
  if (e) e.stopPropagation();
  var menu = document.getElementById('navMenu');
  menu.classList.toggle('open');
}
document.addEventListener('click', function(e) {
  var menu = document.getElementById('navMenu');
  if (menu && menu.classList.contains('open') && !e.target.closest('.nav-hamburger') && !e.target.closest('.nav-menu')) {
    menu.classList.remove('open');
  }
});

function openModal(id) {
  document.getElementById(id).classList.add('open');
  if (id === 'settingsModal') {
    updateThemeSegmented();
    updateThemeDropdown();
    initSettingsControls();
    chatContextLoad();
    aiBackfillLoad();
  }
}
function closeModal(id) {
  document.getElementById(id).classList.remove('open');
}

function escapeHtml(s) {
  if (!s) return '';
  var d = document.createElement('div');
  d.appendChild(document.createTextNode(s));
  return d.innerHTML;
}

function openLightbox(src) {
  document.getElementById('lightboxImg').src = src;
  document.getElementById('lightbox').classList.add('open');
}
function closeLightbox() {
  document.getElementById('lightbox').classList.remove('open');
  document.getElementById('lightboxImg').src = '';
}

// ── Wine photos (shared by the view and edit modal) ──────────────────────────
function photoUrl(file) {
  return _apiBase() + '/uploads/' + encodeURIComponent(file);
}

function winePhotosOf(w) {
  return w.images || (w.image ? [{ file: w.image, kind: 'generic' }] : []);
}

// Thumbnail buttons that call window[onSelect](index); the cover has a star.
function photoStripHtml(images, activeFile, coverFile, onSelect) {
  return images.map(function(p, i) {
    var label = escapeHtml(T['photo_kind_' + p.kind]);
    return '<button type="button" class="photo-thumb' + (p.file === activeFile ? ' active' : '') + '"'
         + ' title="' + label + '" aria-label="' + label + '" aria-pressed="' + (p.file === activeFile) + '"'
         + ' onclick="' + onSelect + '(' + i + ')">'
         + '<img src="' + photoUrl(p.file) + '" alt="">'
         + (p.file === coverFile ? '<i class="lucide lucide-star-filled"></i>' : '')
         + '</button>';
  }).join('');
}

function showViewPhoto(index) {
  var w = window._viewWineData;
  var images = winePhotosOf(w);
  var photo = images[index];
  var panel = document.querySelector('#viewModalBody .view-photo-panel');
  panel.classList.toggle('is-bottle', photo.kind === 'bottle');
  panel.querySelector('img').src = photoUrl(photo.file);
  panel.querySelector('.photo-kind').textContent = T['photo_kind_' + photo.kind];
  document.getElementById('viewPhotoStrip').innerHTML = photoStripHtml(images, photo.file, w.image, 'showViewPhoto');
}

// ── Wine view modal (shared across pages) ────────────────────────────────────
var BOTTLE_FORMATS = {
  0.1875: 'Piccolo (0.1875 l)', 0.375: 'Demi (0.375 l)', 0.75: 'Standard (0.75 l)',
  1.5: 'Magnum (1.5 l)', 3: 'Double Magnum (3 l)', 4.5: 'Jéroboam (4.5 l)',
  6: 'Impérial (6 l)', 9: 'Salmanazar (9 l)', 12: 'Balthazar (12 l)',
  15: 'Nebukadnezar (15 l)'
};

function viewRow(icon, label, value) {
  return '<div class="view-row"><i class="lucide ' + icon + '"></i>'
       + '<span class="view-label">' + escapeHtml(label) + '</span>'
       + '<span class="view-value">' + escapeHtml(String(value)) + '</span></div>';
}

function openViewModal(id, wine) {
  var w = wine || {};
  window._viewWineId = id;
  window._viewWineData = w;

  document.getElementById('viewModalTitle').textContent = T.modal_view_title || 'Wine details';

  var html = '';

  var ribbonHtml = '';
  if (w.type) {
    var typeLabel = T['wine_type_' + w.type] || w.type;
    ribbonHtml = '<span class="ribbon ribbon-' + escapeHtml(w.type.toLowerCase().replace(/[éö]/g, function(c){return c==='é'?'e':'oe';})) + '">' + escapeHtml(typeLabel) + '</span>';
  }
  var photos = winePhotosOf(w);
  var coverIndex = Math.max(0, photos.findIndex(function(p) { return p.file === w.image; }));
  if (photos.length) {
    html += '<div class="view-photos">'
          + '<div class="view-photo-panel" tabindex="0" role="button" onclick="openLightbox(this.querySelector(\'img\').src)">'
          + ribbonHtml
          + '<img src="" alt="' + escapeHtml(w.name) + '">'
          + '<span class="photo-kind"' + (photos.length > 1 ? '' : ' hidden') + '></span>'
          + '</div>'
          + '<div class="photo-strip" id="viewPhotoStrip"' + (photos.length > 1 ? '' : ' hidden') + '></div>'
          + '</div>';
  } else if (ribbonHtml) {
    html += '<div class="view-photo-panel view-no-image">' + ribbonHtml + '</div>';
  }

  html += '<div class="view-fields-panel">';
  html += '<div class="view-name">' + escapeHtml(w.name) + '</div>';

  var meta = [];
  if (w.year) meta.push('<span>' + w.year + '</span>');
  if (w.region) meta.push('<span>' + escapeHtml(w.region) + '</span>');
  if (meta.length) html += '<div class="view-meta">' + meta.join('') + '</div>';

  if (w.rating && w.rating > 0) {
    var stars = '';
    for (var i = 0; i < 5; i++) stars += '<i class="lucide ' + (i < w.rating ? 'lucide-star-filled' : 'lucide-star') + '"></i>';
    html += '<div class="view-stars">' + stars + '</div>';
  }

  var details = '';
  if (w.producer) details += viewRow('lucide-building-2', T.label_producer || 'Producer', w.producer);
  details += viewRow('lucide-bottle-wine', T.label_quantity || 'Quantity', w.quantity);
  if (w.bottle_format && parseFloat(w.bottle_format) !== 0.75) {
    var fmt = BOTTLE_FORMATS[parseFloat(w.bottle_format)] || w.bottle_format + ' l';
    details += viewRow('lucide-ruler', T.label_bottle_format || 'Format', fmt);
  }
  if (w.grape) details += viewRow('lucide-grape', T.label_grape || 'Grape', w.grape);
  if (w.alcohol_pct) details += viewRow('lucide-percent', T.label_alcohol_pct || 'Alcohol', w.alcohol_pct + '% vol');
  if (w.purchased_at) details += viewRow('lucide-shopping-cart', T.label_purchased_at || 'Purchased at', w.purchased_at);
  if (w.price) {
    details += viewRow('lucide-banknote', T.label_price || 'Price', CURRENCY + ' ' + Number(w.price).toFixed(2));
  }
  if (w.drink_from || w.drink_until) {
    var window_str = (w.drink_from || '?') + ' - ' + (w.drink_until || '?');
    details += viewRow('lucide-calendar-range', T.view_drink_window || 'Drink window', window_str);
  }
  if (w.location) details += viewRow('lucide-map-pin', T.label_location || 'Location', w.location);
  if (w.vivino_id) {
    details += '<div class="view-row"><i class="lucide lucide-external-link"></i>'
             + '<span class="view-label">Vivino</span>'
             + '<a href="https://www.vivino.com/w/' + w.vivino_id + '" target="_blank" rel="noopener" class="view-vivino-link view-value">vivino.com</a></div>';
  }
  if (details) html += '<div class="view-details">' + details + '</div>';

  if (w.notes) html += '<div class="view-notes">' + escapeHtml(w.notes) + '</div>';

  if (typeof buildWineExtrasHtml === 'function') {
    html += buildWineExtrasHtml(w);
  }

  html += '<div class="view-actions">';
  if (!AUTH_READONLY) {
    html += '<button class="btn-submit" onclick="editFromView()">' + (T.btn_edit || 'Edit') + '</button>';
  }
  html += '</div>';
  html += '</div>';

  document.getElementById('viewModalBody').innerHTML = html;
  if (photos.length) showViewPhoto(coverIndex);
  openModal('viewModal');
}

function editFromView() {
  closeModal('viewModal');
  openWineModal(window._viewWineId, window._viewWineData);
}

function openWineById(id) {
  fetch(_apiBase() + '/api/wine/' + encodeURIComponent(id))
    .then(function(r) { return r.json(); })
    .then(function(data) {
      if (data.ok) openViewModal(data.wine.id, data.wine);
    });
}

// ── Info tips (settings labels) ──────────────────────────────────────────────
function positionInfoTip(tip) {
  var text = tip.querySelector('.info-tip-text');
  var r = tip.getBoundingClientRect();
  var top = r.bottom + 4;
  if (top + text.offsetHeight > window.innerHeight - 8) top = r.top - text.offsetHeight - 4;
  text.style.top = top + 'px';
  text.style.left = Math.max(8, Math.min(r.left, window.innerWidth - text.offsetWidth - 8)) + 'px';
}

['mouseover', 'focusin'].forEach(function(type) {
  document.addEventListener(type, function(e) {
    var tip = e.target.closest('.info-tip');
    if (tip) positionInfoTip(tip);
  });
});

function titleClippedText(el) {
  var clipped = el.scrollWidth > el.clientWidth;
  var ownTitle = 'clipTitle' in el.dataset;
  if (clipped && (ownTitle || !el.title)) {
    el.title = el.textContent.replace(/\s+/g, ' ').trim();
    el.dataset.clipTitle = '';
  } else if (!clipped && ownTitle) {
    el.removeAttribute('title');
    delete el.dataset.clipTitle;
  }
}

document.addEventListener('mouseover', function(e) {
  for (var el = e.target; el instanceof Element; el = el.parentElement) {
    if (getComputedStyle(el).textOverflow === 'ellipsis') return titleClippedText(el);
  }
});

// ── Settings modal tabs ──────────────────────────────────────────────────────

function switchSettingsTab(name) {
  document.querySelectorAll('#settingsModal .settings-tab').forEach(function(btn) {
    btn.classList.toggle('active', btn.dataset.tab === name);
  });
  document.querySelectorAll('#settingsModal .settings-section[data-settings-tab]').forEach(function(sec) {
    sec.style.display = sec.dataset.settingsTab === name ? '' : 'none';
  });
  try { localStorage.setItem('wineSettingsTab', name); } catch (e) {}
}

function initSettingsTabs() {
  var tabs = document.querySelectorAll('#settingsModal .settings-tab');
  if (!tabs.length) return;
  var saved = null;
  try { saved = localStorage.getItem('wineSettingsTab'); } catch (e) {}
  var valid = Array.prototype.some.call(tabs, function(b) { return b.dataset.tab === saved; });
  switchSettingsTab(valid ? saved : tabs[0].dataset.tab);
}

// ── AI settings (settings modal) ─────────────────────────────────────────────

var _aiSettings = null;

function _apiBase() {
  return window.INGRESS !== undefined ? window.INGRESS : _ingressPrefix();
}

function _aiStatus(msg, kind) {
  var el = document.getElementById('aiSettingsStatus');
  if (!el) return;
  el.textContent = msg || '';
  el.className = 'ai-status' + (kind ? ' ' + kind : '');
}

function _aiBusy(busy) {
  ['aiTestBtn', 'aiSaveBtn'].forEach(function(id) {
    var el = document.getElementById(id);
    if (el) el.disabled = busy;
  });
}

function aiSettingsLoad() {
  fetch(_apiBase() + '/api/ai-settings')
    .then(function(r) { return r.json(); })
    .then(function(data) {
      if (!data.ok) return;
      _aiSettings = data;
      document.getElementById('aiProviderSelect').value = data.settings.ai_provider || 'none';
      document.getElementById('aiChatModelInput').value = data.settings.chat_model || '';
      document.getElementById('aiHostInput').value = data.settings.ollama_host || '';
      document.getElementById('aiBaseUrlInput').value = data.settings.openai_compatible_base_url || '';
      aiSettingsProviderChanged();
    })
    .catch(function() {});
}

function aiSettingsProviderChanged() {
  var p = document.getElementById('aiProviderSelect').value;
  document.getElementById('aiProviderFields').style.display = p === 'none' ? 'none' : '';
  document.getElementById('aiTestBtn').style.display = p === 'none' ? 'none' : '';
  if (p === 'none' || !_aiSettings) return;
  document.getElementById('aiKeyRow').style.display = p === 'ollama' ? 'none' : '';
  document.getElementById('aiHostRow').style.display = p === 'ollama' ? '' : 'none';
  document.getElementById('aiBaseUrlRow').style.display = p === 'openai_compatible' ? '' : 'none';
  document.getElementById('aiModelInput').value = _aiSettings.settings[p + '_model'] || '';
  var keyInput = document.getElementById('aiApiKeyInput');
  keyInput.value = '';
  keyInput.placeholder = _aiSettings.keys[p + '_api_key'] ? T.ai_key_stored : T.ai_key_placeholder;
  _aiLoadModelList(p);
}

var _aiModelCache = {};
var _modelDdTarget = null;

function _aiSetModelButtons(hasModels) {
  ['aiModelDdBtn', 'aiChatModelDdBtn'].forEach(function(id) {
    var b = document.getElementById(id);
    if (b) b.style.display = hasModels ? '' : 'none';
  });
  ['aiModelInput', 'aiChatModelInput'].forEach(function(id) {
    var input = document.getElementById(id);
    if (input) input.readOnly = hasModels;
  });
}

function _aiLoadModelList(provider) {
  closeModelDd();
  if (_aiModelCache[provider]) {
    _aiSetModelButtons(_aiModelCache[provider].length > 0);
    return;
  }
  _aiSetModelButtons(false);
  fetch(_apiBase() + '/api/ai-settings/models?provider=' + encodeURIComponent(provider))
    .then(function(r) { return r.json(); })
    .then(function(data) {
      if (!data.ok || !data.models) return;
      _aiModelCache[provider] = data.models;
      if (document.getElementById('aiProviderSelect').value === provider) {
        _aiSetModelButtons(data.models.length > 0);
      }
    })
    .catch(function() {});
}

function toggleModelDd(inputId, ev) {
  if (ev) ev.stopPropagation();
  var dd = document.getElementById('aiModelDd');
  if (!dd) return;
  if (_modelDdTarget === inputId && dd.style.display === 'block') { closeModelDd(); return; }
  var provider = document.getElementById('aiProviderSelect').value;
  var models = _aiModelCache[provider] || [];
  if (!models.length) { closeModelDd(); return; }
  _modelDdTarget = inputId;
  var input = document.getElementById(inputId);
  var current = input.value.trim();
  var html = '';
  if (models.length > 20) {
    html += '<input type="text" class="model-dd-filter" oninput="filterModelDd(this)" onclick="event.stopPropagation()">';
  }
  if (inputId === 'aiChatModelInput') {
    html += '<div class="model-dd-item' + (current === '' ? ' active' : '') + '" data-model="" tabindex="0" role="button">&mdash;</div>';
  }
  html += models.map(function(m) {
    var esc = m.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');
    return '<div class="model-dd-item' + (m === current ? ' active' : '') + '" data-model="' + esc + '" tabindex="0" role="button">' + esc + '</div>';
  }).join('');
  dd.innerHTML = html;
  var r = input.getBoundingClientRect();
  dd.style.display = 'block';
  dd.style.left = r.left + 'px';
  dd.style.width = r.width + 'px';
  var ddHeight = Math.min(260, dd.scrollHeight);
  var top = r.bottom + 4;
  if (top + ddHeight > window.innerHeight - 8) top = Math.max(8, r.top - ddHeight - 4);
  dd.style.top = top + 'px';
  var filter = dd.querySelector('.model-dd-filter');
  if (filter) filter.focus();
  var active = dd.querySelector('.model-dd-item.active');
  if (active) active.scrollIntoView({ block: 'center' });
}

function filterModelDd(filterInput) {
  var q = filterInput.value.trim().toLowerCase();
  document.querySelectorAll('#aiModelDd .model-dd-item').forEach(function(item) {
    item.style.display = !q || item.dataset.model.toLowerCase().indexOf(q) !== -1 ? '' : 'none';
  });
}

function closeModelDd() {
  var dd = document.getElementById('aiModelDd');
  if (dd) dd.style.display = 'none';
  _modelDdTarget = null;
}

document.addEventListener('click', function(e) {
  var dd = document.getElementById('aiModelDd');
  if (!dd || dd.style.display !== 'block') return;
  var item = e.target.closest('.model-dd-item');
  if (item && dd.contains(item)) {
    var input = document.getElementById(_modelDdTarget);
    if (input) input.value = item.dataset.model;
    closeModelDd();
    return;
  }
  if (!dd.contains(e.target)) closeModelDd();
});

window.addEventListener('scroll', function(e) {
  var dd = document.getElementById('aiModelDd');
  if (!dd || dd.style.display !== 'block') return;
  if (e.target === dd) return;
  closeModelDd();
}, true);

function aiSettingsSave(cb) {
  var p = document.getElementById('aiProviderSelect').value;
  var payload = {
    ai_provider: p,
    chat_model: document.getElementById('aiChatModelInput').value
  };
  if (p !== 'none') {
    payload[p + '_model'] = document.getElementById('aiModelInput').value;
    if (p === 'ollama') payload.ollama_host = document.getElementById('aiHostInput').value;
    if (p === 'openai_compatible') payload.openai_compatible_base_url = document.getElementById('aiBaseUrlInput').value;
    var key = document.getElementById('aiApiKeyInput').value.trim();
    if (key) payload[p + '_api_key'] = key;
  }
  _aiStatus('…');
  _aiBusy(true);
  fetch(_apiBase() + '/api/ai-settings', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
    body: JSON.stringify(payload)
  })
    .then(function(r) { return r.json(); })
    .then(function(data) {
      if (!data.ok) { _aiStatus(T.ai_save_failed, 'error'); _aiBusy(false); return; }
      if (payload[p + '_api_key']) delete _aiModelCache[p];
      document.getElementById('aiApiKeyInput').value = '';
      _aiStatus(T.ai_saved, 'ok');
      if (typeof cb === 'function') { cb(); return; }
      location.reload();
    })
    .catch(function() { _aiStatus(T.ai_save_failed, 'error'); _aiBusy(false); });
}

function aiSettingsTest() {
  aiSettingsSave(function() {
    _aiStatus(T.ai_testing);
    fetch(_apiBase() + '/api/ai-settings/test', {
      method: 'POST',
      headers: { 'X-Requested-With': 'XMLHttpRequest' }
    })
      .then(function(r) { return r.json(); })
      .then(function(data) {
        _aiStatus(data.ok ? T.ai_test_ok : T.ai_test_failed + ': ' + (data.error || ''),
                  data.ok ? 'ok' : 'error');
        _aiBusy(false);
      })
      .catch(function() { _aiStatus(T.ai_test_failed, 'error'); _aiBusy(false); });
  });
}

function _aiBackfillStatus(key, kind, done, total, detail) {
  var el = document.getElementById('aiBackfillStatus');
  el.textContent = T[key].replace('{done}', done).replace('{total}', total) + (detail ? ': ' + detail : '');
  el.className = 'ai-status' + (kind ? ' ' + kind : '');
}

function aiBackfillLoad() {
  var btn = document.getElementById('aiBackfillBtn');
  if (!btn) return;
  fetch(_apiBase() + '/api/enrich-wine/pending')
    .then(function(r) { return r.json(); })
    .then(function(data) {
      var total = data.ids.length;
      btn.disabled = !total;
      _aiBackfillStatus(total ? 'ai_backfill_pending' : 'ai_backfill_none', total ? '' : 'ok', 0, total);
    });
}

function aiBackfillStart() {
  fetch(_apiBase() + '/api/enrich-wine/pending')
    .then(function(r) { return r.json(); })
    .then(function(data) {
      var total = data.ids.length;
      if (!total) { _aiBackfillStatus('ai_backfill_none', 'ok'); return; }
      appConfirm(T.ai_backfill_confirm.replace('{total}', total), { okLabel: T.btn_ai_backfill, primary: true }).then(function(ok) {
        if (ok) _aiBackfillNext(data.ids, 0, 0);
      });
    });
}

function _aiBackfillNext(ids, index, filled) {
  var btn = document.getElementById('aiBackfillBtn');
  if (index === ids.length) {
    btn.disabled = filled === ids.length;
    _aiBackfillStatus('ai_backfill_done', 'ok', filled, ids.length);
    return;
  }
  btn.disabled = true;
  _aiBackfillStatus('ai_backfill_progress', '', index, ids.length);
  fetch(_apiBase() + '/api/enrich-wine/' + ids[index], {
    method: 'POST',
    headers: { 'X-Requested-With': 'XMLHttpRequest' }
  })
    .then(function(r) { return r.json(); })
    .then(function(data) {
      if (!data.ok) throw new Error(data.message || data.error);
      var w = data.wine;
      if (typeof window._onWineSaved === 'function') window._onWineSaved(data);
      _aiBackfillNext(ids, index + 1, filled + (w.maturity_data || w.taste_profile || w.food_pairings ? 1 : 0));
    })
    .catch(function(err) {
      btn.disabled = false;
      _aiBackfillStatus('ai_backfill_failed', 'error', index, ids.length, err.message);
    });
}

// ── Data: Export ──────────────────────────────────────────────────────────────

function exportBackup() {
  var btn = document.getElementById('exportBackupBtn');
  if (btn) btn.disabled = true;
  fetch(_apiBase() + '/export')
    .then(function(r) {
      if (!r.ok) throw new Error('export failed');
      var dispo = r.headers.get('Content-Disposition') || '';
      var match = dispo.match(/filename="?([^";]+)"?/);
      var name = match ? match[1] : 'wine-tracker-export.zip';
      return r.blob().then(function(blob) { return { blob: blob, name: name }; });
    })
    .then(function(res) {
      var embedded = document.body.classList.contains('embedded');
      if (embedded && navigator.canShare) {
        var file = new File([res.blob], res.name, { type: 'application/zip' });
        if (navigator.canShare({ files: [file] })) {
          return navigator.share({ files: [file] }).catch(function() {});
        }
      }
      var url = URL.createObjectURL(res.blob);
      var a = document.createElement('a');
      a.href = url;
      a.download = res.name;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(function() { URL.revokeObjectURL(url); }, 10000);
    })
    .catch(function() { window.location.href = _apiBase() + '/export'; })
    .finally(function() { if (btn) btn.disabled = false; });
}

// ── Data: Import ──────────────────────────────────────────────────────────────
// Remember the token returned by /import/preview so confirmImport() can commit.
var _importToken = null;

function _ingressPrefix() {
  // Best-effort: reuse any ingress path already baked into links on the page.
  var anchor = document.querySelector('a[href*="/export"]');
  if (anchor) return anchor.getAttribute('href').replace(/\/export$/, '');
  return '';
}

function _showImportError(msg) {
  var el = document.getElementById('importError');
  if (!el) { appToast(msg, 'error'); return; }
  el.textContent = msg;
  el.style.display = 'block';
}

function _clearImportError() {
  var el = document.getElementById('importError');
  if (el) { el.textContent = ''; el.style.display = 'none'; }
}

function handleImportFile(input) {
  var file = input && input.files && input.files[0];
  if (!file) return;

  var fd = new FormData();
  fd.append('file', file);

  // Close settings, prepare preview modal.
  if (typeof closeModal === 'function') closeModal('settingsModal');
  _clearImportError();
  openModal('importPreviewModal');

  fetch(_ingressPrefix() + '/import/preview', {
      method: 'POST',
      body: fd,
      headers: { 'X-Requested-With': 'XMLHttpRequest' },
    })
    .then(function(r) { return r.json().then(function(j) { return { ok: r.ok, body: j }; }); })
    .then(function(res) {
      if (!res.ok || !res.body.ok) {
        _showImportError(res.body.error || T.import_error_title);
        return;
      }
      _importToken = res.body.token;
      _renderImportPreview(res.body);
    })
    .catch(function(err) {
      _showImportError(String(err));
    })
    .finally(function() { input.value = ''; });
}

function _renderImportPreview(data) {
  var c = data.counts || {};
  document.getElementById('importCountNew').textContent = c.new || 0;
  document.getElementById('importCountDup').textContent = c.duplicates || 0;
  document.getElementById('importCountTotal').textContent = c.total || 0;
  document.getElementById('importNewCountInline').textContent = c.new || 0;
  document.getElementById('importDupCountInline').textContent = c.duplicates || 0;

  var newList = document.getElementById('importNewList');
  newList.innerHTML = '';
  (data.new || []).forEach(function(item) {
    var li = document.createElement('li');
    li.textContent = item.label;
    newList.appendChild(li);
  });

  var dupList = document.getElementById('importDupList');
  dupList.innerHTML = '';
  (data.duplicates || []).forEach(function(item) {
    var li = document.createElement('li');
    li.textContent = item.label;
    dupList.appendChild(li);
  });

  // If no duplicates, hide strategy block (nothing to choose).
  var hasDups = (c.duplicates || 0) > 0;
  var block = document.getElementById('importStrategyBlock');
  if (block) block.style.display = hasDups ? '' : 'none';
}

function confirmImport() {
  if (!_importToken) {
    _showImportError(T.import_err_not_prepared);
    return;
  }
  var strategyEl = document.querySelector('input[name="importStrategy"]:checked');
  var strategy = strategyEl ? strategyEl.value : 'skip';

  var btn = document.getElementById('importConfirmBtn');
  if (btn) { btn.disabled = true; btn.textContent = '…'; }
  _clearImportError();

  fetch(_ingressPrefix() + '/import/commit', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Requested-With': 'XMLHttpRequest',
    },
    body: JSON.stringify({ token: _importToken, strategy: strategy }),
  })
    .then(function(r) { return r.json().then(function(j) { return { ok: r.ok, body: j }; }); })
    .then(function(res) {
      if (!res.ok || !res.body.ok) {
        _showImportError(res.body.error || T.import_error_title);
        return;
      }
      // Success - reload so the new wines appear.
      closeModal('importPreviewModal');
      location.reload();
    })
    .catch(function(err) { _showImportError(String(err)); })
    .finally(function() {
      if (btn) { btn.disabled = false; btn.textContent = btn.getAttribute('data-label') || 'Import'; }
    });
}

var PREF_KEYS = ['wine-theme', 'wine-theme-name', 'wineViewMode', 'wineTableSortCol',
                 'wineTableSortAsc', 'wine-show-empty', 'wine-advanced-filter-default',
                 'chatEditWines', 'chatRecording'];
var _prefSyncTimer = null;

function _collectPrefs() {
  var prefs = {};
  PREF_KEYS.forEach(function(k) {
    var v = localStorage.getItem(k);
    if (v !== null) prefs[k] = v;
  });
  return prefs;
}

function _schedulePrefSync() {
  clearTimeout(_prefSyncTimer);
  _prefSyncTimer = setTimeout(function() {
    fetch((window.INGRESS !== undefined ? window.INGRESS : _ingressPrefix()) + '/api/prefs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
      body: JSON.stringify(_collectPrefs()),
      keepalive: true
    }).catch(function() {});
  }, 400);
}

(function() {
  var origSetItem = localStorage.setItem.bind(localStorage);
  localStorage.setItem = function(k, v) {
    origSetItem(k, v);
    if (PREF_KEYS.indexOf(k) !== -1) _schedulePrefSync();
  };
  var origRemoveItem = localStorage.removeItem.bind(localStorage);
  localStorage.removeItem = function(k) {
    origRemoveItem(k);
    if (PREF_KEYS.indexOf(k) !== -1) _schedulePrefSync();
  };
  if (window._serverPrefsEmpty === true && Object.keys(_collectPrefs()).length) {
    document.addEventListener('DOMContentLoaded', _schedulePrefSync);
  }
})();

// Apply theme name on load (mode is handled by inline script + OS listener)
(function() {
  var name = localStorage.getItem('wine-theme-name') || 'noir';
  applyThemeName(name);
})();

// ── Shared toast (pages without their own qtyUndoToast host) ─────────────────
var _appToastTimer = null;
function appToast(message, kind) {
  var el = document.getElementById('appToast');
  if (kind === 'error' && typeof showErrorToast === 'function' && document.getElementById('qtyUndoToast')) {
    if (el) el.style.display = 'none';
    showErrorToast(message);
    return;
  }
  if (!el) {
    el = document.createElement('div');
    el.id = 'appToast';
    el.className = 'app-toast';
    el.style.display = 'none';
    el.innerHTML = '<span></span>';
    document.body.appendChild(el);
  }
  el.querySelector('span').textContent = message;
  el.classList.toggle('error', kind === 'error');
  el.style.display = 'flex';
  el.style.opacity = '1';
  clearTimeout(_appToastTimer);
  _appToastTimer = setTimeout(function() {
    el.style.opacity = '0';
    setTimeout(function() { el.style.display = 'none'; }, 400);
  }, kind === 'error' ? 4000 : 2500);
}

// ── Shared confirm dialog (replaces native confirm, blocked in HA ingress) ───
var _appConfirmResolve = null;
function _ensureAppConfirm() {
  var el = document.getElementById('appConfirmDialog');
  if (el) return el;
  el = document.createElement('div');
  el.className = 'modal-overlay app-confirm-overlay';
  el.id = 'appConfirmDialog';
  el.innerHTML = '<div class="modal" style="max-width:360px">' +
    '<div class="app-confirm-body" id="appConfirmMsg"></div>' +
    '<div class="delete-confirm-actions">' +
    '<button type="button" class="btn-cancel" id="appConfirmCancel"></button>' +
    '<button type="button" class="btn-delete" id="appConfirmOk"></button>' +
    '</div></div>';
  document.body.appendChild(el);
  el.addEventListener('click', function(e) { if (e.target === el) _appConfirmClose(false); });
  el.querySelector('#appConfirmCancel').addEventListener('click', function() { _appConfirmClose(false); });
  el.querySelector('#appConfirmOk').addEventListener('click', function() { _appConfirmClose(true); });
  return el;
}
function _appConfirmClose(result) {
  var el = document.getElementById('appConfirmDialog');
  if (el) el.classList.remove('open');
  var resolve = _appConfirmResolve;
  _appConfirmResolve = null;
  if (_appConfirmReturnFocus && _appConfirmReturnFocus.focus) {
    try { _appConfirmReturnFocus.focus(); } catch (e) {}
  }
  _appConfirmReturnFocus = null;
  if (resolve) resolve(result);
}
var _appConfirmReturnFocus = null;
function appConfirm(message, opts) {
  opts = opts || {};
  var el = _ensureAppConfirm();
  var tr = window.T || {};
  if (_appConfirmResolve) _appConfirmClose(false);
  _appConfirmReturnFocus = document.activeElement;
  el.querySelector('#appConfirmMsg').textContent = message;
  el.querySelector('#appConfirmCancel').textContent = opts.cancelLabel || tr.btn_cancel || 'Cancel';
  var ok = el.querySelector('#appConfirmOk');
  ok.textContent = opts.okLabel || 'OK';
  ok.className = opts.primary ? 'btn-submit' : 'btn-delete';
  return new Promise(function(resolve) {
    _appConfirmResolve = resolve;
    el.classList.add('open');
    setTimeout(function() { try { ok.focus(); } catch (e) {} }, 50);
  });
}

// ── Shared close behavior: one layer per ESC, overlay click closes itself ────
function closeTopLayer() {
  var nav = document.getElementById('navMenu');
  if (nav && nav.classList.contains('open')) { nav.classList.remove('open'); return true; }
  var themeDd = document.querySelector('.theme-dropdown.open');
  if (themeDd) { themeDd.classList.remove('open'); return true; }
  var modelDd = document.getElementById('aiModelDd');
  if (modelDd && modelDd.style.display === 'block') { closeModelDd(); return true; }
  var filterDd = document.getElementById('filterDropdown');
  if (filterDd && filterDd.classList.contains('open')) { filterDd.classList.remove('open'); return true; }
  var qtyPop = document.getElementById('qtyPopover');
  if (qtyPop && qtyPop.style.display === 'flex') {
    if (typeof closeQtyPopover === 'function') closeQtyPopover(); else qtyPop.style.display = 'none';
    return true;
  }
  var reloadPop = document.getElementById('reloadPopover');
  if (reloadPop && reloadPop.style.display !== 'none') {
    if (typeof closeReloadPopover === 'function') closeReloadPopover();
    return true;
  }
  var lb = document.getElementById('lightbox');
  if (lb && lb.classList.contains('open')) {
    if (typeof closeLightbox === 'function') closeLightbox(); else lb.classList.remove('open');
    return true;
  }
  var confirmDlg = document.getElementById('appConfirmDialog');
  if (confirmDlg && confirmDlg.classList.contains('open')) { _appConfirmClose(false); return true; }
  var nameDlg = document.getElementById('advFilterNameDialog');
  if (nameDlg && nameDlg.classList.contains('open')) {
    if (window.AdvancedFilter && AdvancedFilter.closeNameDialog) AdvancedFilter.closeNameDialog();
    else nameDlg.classList.remove('open');
    return true;
  }
  var overlays = document.querySelectorAll('.modal-overlay.open');
  for (var i = overlays.length - 1; i >= 0; i--) {
    var el = overlays[i];
    if (el.id === 'advFilterNameDialog' || el.id === 'appConfirmDialog') continue;
    if (el.id === 'wineModal' && typeof tryCloseWineModal === 'function') tryCloseWineModal();
    else if (el.id === 'advancedFilterModal' && window.AdvancedFilter) AdvancedFilter.closeModal();
    else el.classList.remove('open');
    return true;
  }
  return false;
}
document.addEventListener('keydown', function(e) {
  if (e.key !== 'Escape') return;
  if (closeTopLayer()) e.preventDefault();
});
document.addEventListener('click', function(e) {
  var el = e.target;
  if (!el.classList || !el.classList.contains('modal-overlay') || !el.classList.contains('open')) return;
  if (el.id === 'wineModal' || el.id === 'advFilterNameDialog' || el.id === 'appConfirmDialog') return;
  if (el.id === 'advancedFilterModal' && window.AdvancedFilter) { AdvancedFilter.closeModal(); return; }
  el.classList.remove('open');
});

// Keyboard activation for non-native click targets (tabindex="0" + onclick)
document.addEventListener('keydown', function(e) {
  if (e.key !== 'Enter' && e.key !== ' ') return;
  var el = e.target;
  if (!el || !el.getAttribute || el.getAttribute('tabindex') !== '0') return;
  if (!el.hasAttribute('onclick') && el.getAttribute('role') !== 'button') return;
  if (el.matches('button, a, input, select, textarea, label')) return;
  e.preventDefault();
  el.click();
});

// OS theme change listener
window.matchMedia('(prefers-color-scheme: light)').addEventListener('change', function() {
  if ((localStorage.getItem('wine-theme') || 'system') === 'system') applyTheme('system');
});

// Initialize UI controls when DOM is ready
document.addEventListener('DOMContentLoaded', function() {
  updateThemeSegmented();
  updateThemeDropdown();
  initSettingsTabs();
  if (document.getElementById('aiProviderSelect')) aiSettingsLoad();
  ['aiModelInput', 'aiChatModelInput'].forEach(function(id) {
    var input = document.getElementById(id);
    if (input) input.addEventListener('click', function(e) {
      if (input.readOnly) toggleModelDd(id, e);
    });
  });
});
