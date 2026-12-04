var _chatSessionId = null;
var _chatSending = false;
var _chatImageFile = null;
var _sommelierWines = [];
var CHAT_SUGGESTIONS = ['chat_suggest_dinner', 'chat_suggest_drink_soon', 'chat_suggest_gaps'];

function renderMarkdown(text) {
  if (typeof marked !== 'undefined' && typeof DOMPurify !== 'undefined') {
    marked.setOptions({breaks: true, gfm: true});
    return DOMPurify.sanitize(marked.parse(text), {
      ALLOWED_URI_REGEXP: /^(?:(?:https?|mailto|wine):|[^a-z]|[a-z+.\-]+(?:[^a-z+.\-:]|$))/i
    });
  }
  return text.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/\n/g,'<br>');
}

function _isChatRecordingEnabled() {
  return localStorage.getItem('chatRecording') !== '0';
}

function scrollChatBottom() {
  var el = document.getElementById('chatMessages');
  el.scrollTop = el.scrollHeight;
}

function appendChatMessage(role, text, isHtml) {
  var container = document.getElementById('chatMessages');
  var welcome = container.querySelector('.chat-welcome');
  if (welcome) welcome.remove();

  var div = document.createElement('div');
  div.className = 'chat-msg chat-msg-' + role;

  var bubble = document.createElement('div');
  bubble.className = 'chat-bubble';
  if (role === 'assistant') {
    bubble.innerHTML = renderMarkdown(text);
  } else if (isHtml) {
    bubble.innerHTML = text;
  } else {
    bubble.textContent = text;
  }

  div.appendChild(bubble);
  container.appendChild(div);
  scrollChatBottom();
  return bubble;
}

function appendChatLoading() {
  var container = document.getElementById('chatMessages');
  var div = document.createElement('div');
  div.className = 'chat-msg chat-msg-assistant';
  div.id = 'chatLoading';

  var bubble = document.createElement('div');
  bubble.className = 'chat-bubble chat-bubble-loading';
  bubble.innerHTML = '<span class="chat-dots"><span>.</span><span>.</span><span>.</span></span>';

  div.appendChild(bubble);
  container.appendChild(div);
  scrollChatBottom();
}

function removeChatLoading() {
  var el = document.getElementById('chatLoading');
  if (el) el.remove();
}

function clearChatMessages() {
  var container = document.getElementById('chatMessages');
  var html = '<div class="chat-welcome">'
    + '<img class="sommelier-welcome-logo" src="' + INGRESS + '/static/logo.png" alt="">'
    + '<p>' + escapeHtml(T.chat_welcome) + '</p>'
    + '<div class="sommelier-suggestions">';
  CHAT_SUGGESTIONS.forEach(function(key) {
    html += '<button type="button" class="sommelier-suggestion">' + escapeHtml(T[key]) + '</button>';
  });
  container.innerHTML = html + '</div></div>';
}

function autosizeChatInput() {
  var el = document.getElementById('chatInput');
  el.style.height = 'auto';
  el.style.height = el.scrollHeight + 'px';
  el.style.overflowY = el.scrollHeight > el.clientHeight ? 'auto' : 'hidden';
}

function toggleChatSidebar() {
  document.querySelector('.sommelier').classList.toggle('sidebar-open');
}

function closeChatSidebar() {
  document.querySelector('.sommelier').classList.remove('sidebar-open');
}

function onChatSessionChanged() {
  loadChatSessionList();
  closeChatSidebar();
}

function switchSommelierPane(name) {
  document.querySelectorAll('.sommelier-tabs .settings-tab').forEach(function(tab) {
    var active = tab.dataset.pane === name;
    tab.classList.toggle('active', active);
    tab.setAttribute('aria-selected', active);
  });
  document.querySelectorAll('.sommelier-pane').forEach(function(pane) {
    pane.hidden = pane.dataset.pane !== name;
  });
}

function wineTypeDotClass(type) {
  return 'type-dot-' + (type || 'anderes').toLowerCase().replace(/é/g, 'e').replace(/ö/g, 'oe');
}

function loadSommelierWines() {
  fetch(INGRESS + '/api/chat/wines')
    .then(function(r) { return r.json(); })
    .then(function(data) {
      if (!data.ok) return;
      _sommelierWines = data.wines;
      document.getElementById('sommelierWineCount').textContent = data.wines.length;
      renderSommelierWines();
      renderSommelierContext();
    });
}

function renderSommelierWines() {
  var query = document.getElementById('sommelierWineSearch').value.trim().toLowerCase();
  var wines = _sommelierWines.filter(function(w) {
    return [w.name, w.year, w.region].join(' ').toLowerCase().indexOf(query) !== -1;
  });
  var list = document.getElementById('sommelierWineList');
  if (!wines.length) {
    list.innerHTML = '<div class="sommelier-empty">'
      + escapeHtml(_sommelierWines.length ? T.empty_no_results : T.empty_no_wines) + '</div>';
    return;
  }
  var html = '';
  wines.forEach(function(w) {
    var detail = [w.year, w.region].filter(Boolean).join(' · ');
    var thumb = w.image
      ? '<img class="sommelier-wine-thumb" loading="lazy" alt="" src="' + INGRESS + '/uploads/' + encodeURI(w.image) + '">'
      : '<span class="sommelier-wine-thumb"><i class="lucide lucide-bottle-wine"></i></span>';
    html += '<div class="sommelier-wine">'
      + '<button type="button" class="sommelier-wine-main" data-ask-wine="' + w.id + '" title="' + escapeHtml(T.chat_wine_ask) + '">'
      + thumb
      + '<span class="sommelier-wine-info">'
      + '<span class="sommelier-wine-name">' + escapeHtml(w.name) + '</span>'
      + '<span class="sommelier-wine-detail"><span class="type-dot ' + wineTypeDotClass(w.type) + '"></span><span>' + escapeHtml(detail) + '</span></span>'
      + '</span>'
      + '<span class="sommelier-wine-qty">' + w.quantity + '×</span>'
      + '</button>'
      + '<button type="button" class="icon-btn" data-open-wine="' + w.id + '" title="' + escapeHtml(T.chat_wine_details) + '" aria-label="' + escapeHtml(T.chat_wine_details) + '"><i class="lucide lucide-eye"></i></button>'
      + '</div>';
  });
  list.innerHTML = html;
}

function clearSommelierWineSearch() {
  var input = document.getElementById('sommelierWineSearch');
  input.value = '';
  renderSommelierWines();
  input.focus();
}

function askAboutWine(wineId) {
  var wine = _sommelierWines.filter(function(w) { return w.id === wineId; })[0];
  var input = document.getElementById('chatInput');
  var label = wine.name + (wine.year ? ' ' + wine.year : '');
  input.value = input.value.trim() ? input.value.replace(/\s*$/, ' ') + label + ' ' : label + ' ';
  autosizeChatInput();
  closeChatSidebar();
  input.focus();
}

function renderSommelierContext() {
  var html = escapeHtml(T.chat_context_hint.replace('{count}', _sommelierWines.length));
  if (!AUTH_READONLY) {
    html += ' <button type="button" class="sommelier-context-link" onclick="openSommelierSettings()">'
      + escapeHtml(T.chat_context_link) + '</button>';
  }
  document.getElementById('sommelierContext').innerHTML = html;
}

function openSommelierSettings() {
  openModal('settingsModal');
  switchSettingsTab('sommelier');
}

function loadMostRecentSession() {
  return fetch(INGRESS + '/api/chat/sessions')
    .then(function(r) { return r.json(); })
    .then(function(data) {
      if (data.ok && data.sessions.length > 0) {
        var s = data.sessions[0];
        var age = Date.now() - new Date(s.updated).getTime();
        if (age < 3600000) {
          loadChatSession(s.id);
        }
      }
    });
}

function loadChatSession(sessionId) {
  fetch(INGRESS + '/api/chat/sessions/' + sessionId)
    .then(function(r) { return r.json(); })
    .then(function(data) {
      if (!data.ok) return;
      _chatSessionId = sessionId;
      clearChatMessages();
      if (data.messages && data.messages.length > 0) {
        data.messages.forEach(function(msg) {
          if (msg.image_path && msg.role === 'user') {
            appendChatMessage(msg.role, '<img class="chat-msg-thumb" src="' + INGRESS + '/uploads/' + encodeURI(msg.image_path) + '" alt="">\n' + escapeHtml(msg.content), true);
          } else {
            appendChatMessage(msg.role, msg.content);
          }
        });
      }
      onChatSessionChanged();
    });
}

function startNewChatSession() {
  _chatSessionId = null;
  clearChatMessages();
  document.getElementById('chatInput').focus();
  onChatSessionChanged();
}

function loadChatSessionList() {
  var body = document.getElementById('chatSessionListBody');
  fetch(INGRESS + '/api/chat/sessions')
    .then(function(r) { return r.json(); })
    .then(function(data) {
      if (!data.ok) return;
      if (data.sessions.length === 0) {
        body.innerHTML = '<div class="sommelier-empty">' + escapeHtml(T.chat_no_sessions) + '</div>';
        return;
      }
      var html = '';
      data.sessions.forEach(function(s) {
        var isActive = s.id === _chatSessionId;
        var title = s.title || (T.chat_new || 'New chat');
        var dateStr = '';
        if (s.updated) {
          var d = new Date(s.updated);
          dateStr = d.toLocaleDateString(document.documentElement.lang, {day: '2-digit', month: '2-digit', year: 'numeric'});
        }
        html += '<div class="chat-session-item' + (isActive ? ' active' : '') + '" tabindex="0" role="button" onclick="loadChatSession(' + s.id + ')">';
        html += '<div class="chat-session-item-info">';
        html += '<div class="chat-session-item-title">' + escapeHtml(title) + '</div>';
        var msgLabel = s.message_count === 1 ? (T.chat_message || 'message') : (T.chat_messages || 'messages');
        html += '<div class="chat-session-item-date">' + escapeHtml(dateStr) + ' · ' + s.message_count + ' ' + msgLabel + '</div>';
        html += '</div>';
        if (!AUTH_READONLY) {
          html += '<button class="chat-session-delete" onclick="event.stopPropagation();deleteChatSession(' + s.id + ')" title="' + (T.chat_delete || 'Delete chat') + '"><i class="lucide lucide-trash-2"></i></button>';
        }
        html += '</div>';
      });
      body.innerHTML = html;
    });
}

function deleteChatSession(sessionId) {
  appConfirm(T.chat_delete_confirm || 'Really delete this chat?').then(function(ok) {
    if (ok) doDeleteChatSession(sessionId);
  });
}

function doDeleteChatSession(sessionId) {
  fetch(INGRESS + '/api/chat/sessions/' + sessionId, {method: 'DELETE'})
    .then(function(r) { return r.json(); })
    .then(function(data) {
      if (data.ok) {
        if (_chatSessionId === sessionId) {
          _chatSessionId = null;
          clearChatMessages();
        }
        loadChatSessionList();
      }
    });
}

function previewChatImage(input) {
  var file = input.files && input.files[0];
  if (!file) return;
  _chatImageFile = file;
  var reader = new FileReader();
  reader.onload = function(e) {
    document.getElementById('chatImageThumb').src = e.target.result;
    document.getElementById('chatImagePreview').style.display = '';
  };
  reader.readAsDataURL(file);
}

function removeChatImage() {
  _chatImageFile = null;
  document.getElementById('chatImageInput').value = '';
  document.getElementById('chatImagePreview').style.display = 'none';
  document.getElementById('chatImageThumb').src = '';
}

function appendChatWineAction(w) {
  var label = w.name + (w.year ? ' ' + w.year : '');
  var icon = 'lucide-circle-check';
  var msg = T.chat_wine_added || 'added to cellar';
  var cssClass = 'chat-wine-added';
  if (w.action === 'edited') {
    msg = T.chat_wine_edited || 'updated';
  } else if (w.action === 'deleted') {
    icon = 'lucide-trash-2';
    msg = T.chat_wine_deleted || 'removed from cellar';
    cssClass = 'chat-wine-deleted';
  }
  var linkHtml = w.action === 'deleted'
    ? escapeHtml(label)
    : '<a href="wine:' + w.id + '">' + escapeHtml(label) + '</a>';
  appendChatMessage('assistant',
    '<div class="' + cssClass + '">'
    + '<i class="lucide ' + icon + '"></i> '
    + linkHtml + ' ' + msg
    + '</div>', true);
}

function sendChatMessage() {
  if (_chatSending) return;
  var input = document.getElementById('chatInput');
  var text = input.value.trim();
  if (!text) return;

  input.value = '';
  autosizeChatInput();
  _chatSending = true;
  document.getElementById('chatSendBtn').disabled = true;

  var thumbSrc = _chatImageFile ? document.getElementById('chatImageThumb').src : null;
  if (thumbSrc) {
    appendChatMessage('user', '<img class="chat-msg-thumb" src="' + thumbSrc + '" alt="">\n' + escapeHtml(text), true);
  } else {
    appendChatMessage('user', text);
  }
  appendChatLoading();

  var chatRecOn = _isChatRecordingEnabled();
  var editWines = localStorage.getItem('chatEditWines') === '1';
  var fetchOpts = {method: 'POST'};
  if (_chatImageFile) {
    var fd = new FormData();
    fd.append('message', text);
    fd.append('image', _chatImageFile);
    if (chatRecOn && _chatSessionId) fd.append('session_id', _chatSessionId);
    if (!chatRecOn) fd.append('save', 'false');
    if (editWines) fd.append('edit_wines', 'true');
    fetchOpts.body = fd;
    removeChatImage();
  } else {
    var payload = {message: text};
    if (chatRecOn && _chatSessionId) payload.session_id = _chatSessionId;
    if (!chatRecOn) payload.save = false;
    if (editWines) payload.edit_wines = true;
    fetchOpts.headers = {'Content-Type': 'application/json'};
    fetchOpts.body = JSON.stringify(payload);
  }

  fetch(INGRESS + '/api/chat', fetchOpts)
  .then(function(r) { return r.json(); })
  .then(function(data) {
    removeChatLoading();
    if (data.ok) {
      appendChatMessage('assistant', data.response);
      if (data.session_id && chatRecOn) {
        _chatSessionId = data.session_id;
      }
      if (data.wine_action) {
        appendChatWineAction(data.wine_action);
        loadSommelierWines();
      }
      loadChatSessionList();
    } else {
      appendChatMessage('assistant', T.chat_error || 'Error getting response. Please try again.');
    }
  })
  .catch(function() {
    removeChatLoading();
    appendChatMessage('assistant', T.chat_error || 'Error getting response. Please try again.');
  })
  .finally(function() {
    _chatSending = false;
    document.getElementById('chatSendBtn').disabled = false;
    document.getElementById('chatInput').focus();
  });
}

document.getElementById('chatMessages').addEventListener('click', function(e) {
  var suggestion = e.target.closest('.sommelier-suggestion');
  if (suggestion) {
    document.getElementById('chatInput').value = suggestion.textContent;
    sendChatMessage();
    return;
  }
  var link = e.target.closest('a[href^="wine:"]');
  if (!link) return;
  e.preventDefault();
  openWineById(link.getAttribute('href').replace('wine:', ''));
});

document.getElementById('sommelierWineList').addEventListener('click', function(e) {
  var open = e.target.closest('[data-open-wine]');
  if (open) { openWineById(open.dataset.openWine); return; }
  var ask = e.target.closest('[data-ask-wine]');
  if (ask) askAboutWine(parseInt(ask.dataset.askWine, 10));
});

(function() {
  clearChatMessages();
  loadChatSessionList();
  loadSommelierWines();
  var requestedSession = new URLSearchParams(window.location.search).get('session');
  if (requestedSession) {
    loadChatSession(parseInt(requestedSession, 10));
  } else if (_isChatRecordingEnabled()) {
    loadMostRecentSession();
  }
  document.getElementById('chatInput').focus();
})();
