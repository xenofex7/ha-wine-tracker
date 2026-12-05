var _chatSessionId = null;
var _chatSending = false;
var _chatHistory = [];
var _chatUnrecorded = [];
var CHAT_UNRECORDED_KEY = 'chatUnrecorded';
var CHAT_UNRECORDED_THUMB_WIDTH = 240;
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

function saveUnrecordedChat() {
  sessionStorage.setItem(CHAT_UNRECORDED_KEY, JSON.stringify(_chatUnrecorded));
}

function forgetUnrecordedChat() {
  _chatUnrecorded = [];
  sessionStorage.removeItem(CHAT_UNRECORDED_KEY);
}

function unrecordedThumbnail(img) {
  if (!img.naturalWidth) return null;
  var scale = Math.min(1, CHAT_UNRECORDED_THUMB_WIDTH / img.naturalWidth);
  var canvas = document.createElement('canvas');
  canvas.width = Math.round(img.naturalWidth * scale);
  canvas.height = Math.round(img.naturalHeight * scale);
  canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height);
  return canvas.toDataURL('image/jpeg', 0.8);
}

function rememberUnrecordedExchange(text, thumbnail, data) {
  var question = {role: 'user', content: text};
  if (thumbnail) question.image_data = thumbnail;
  var reply = {role: 'assistant', content: data.response};
  if (data.wine_proposal) reply.wine_action = {state: 'pending', proposal: data.wine_proposal};
  if (data.wine_proposal_error) reply.wine_action = {state: 'failed'};
  _chatUnrecorded.push(question, reply);
  saveUnrecordedChat();
  return reply;
}

function restoreUnrecordedChat() {
  _chatUnrecorded = JSON.parse(sessionStorage.getItem(CHAT_UNRECORDED_KEY) || '[]');
  renderChatMessages(_chatUnrecorded, true);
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
  _chatHistory = [];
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
      forgetUnrecordedChat();
      clearChatMessages();
      renderChatMessages(data.messages || [], false);
      onChatSessionChanged();
    });
}

function renderChatMessages(messages, unrecorded) {
  messages.forEach(function(msg) {
    _chatHistory.push({role: msg.role, content: msg.content});
    var imageSrc = msg.image_data || (msg.image_path ? INGRESS + '/uploads/' + encodeURI(msg.image_path) : null);
    if (imageSrc && msg.role === 'user') {
      appendChatMessage(msg.role, '<img class="chat-msg-thumb" src="' + imageSrc + '" alt="">\n' + escapeHtml(msg.content), true);
    } else if (msg.content) {
      appendChatMessage(msg.role, msg.content);
    }
    if (msg.wine_action) appendStoredChatWineAction(msg, unrecorded);
  });
}

function startNewChatSession() {
  _chatSessionId = null;
  forgetUnrecordedChat();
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

var CHAT_PROPOSAL_ICONS = {add: 'lucide-plus', edit: 'lucide-pencil', delete: 'lucide-trash-2'};

function appendChatCard(html) {
  var bubble = appendChatMessage('assistant', '');
  bubble.innerHTML = html;
  scrollChatBottom();
  return bubble;
}

function chatWineLabel(w) {
  return escapeHtml(w.name + (w.year ? ' ' + w.year : ''));
}

function chatWineActionHtml(w) {
  if (w.action === 'deleted') {
    return '<div class="chat-wine-deleted"><i class="lucide lucide-trash-2"></i> '
      + chatWineLabel(w) + ' ' + escapeHtml(T.chat_wine_deleted) + '</div>';
  }
  return '<div class="chat-wine-added"><i class="lucide lucide-circle-check"></i> '
    + '<a href="wine:' + w.id + '">' + chatWineLabel(w) + '</a> '
    + escapeHtml(w.action === 'edited' ? T.chat_wine_edited : T.chat_wine_added) + '</div>';
}

function chatProposalFailedHtml() {
  return '<div class="chat-wine-failed"><i class="lucide lucide-triangle-alert"></i> '
    + escapeHtml(T.chat_proposal_failed) + '</div>';
}

function chatProposalDismissedHtml() {
  return '<div class="chat-wine-dismissed">' + escapeHtml(T.chat_proposal_dismissed) + '</div>';
}

function appendStoredChatWineAction(msg, unrecorded) {
  var stored = msg.wine_action;
  if (stored.state === 'pending') appendChatWineProposal(stored.proposal, msg.id, unrecorded ? msg : null);
  else if (stored.state === 'done') appendChatCard(chatWineActionHtml(stored.result));
  else if (stored.state === 'dismissed') appendChatCard(chatProposalDismissedHtml());
  else appendChatCard(chatProposalFailedHtml());
}

function postChatWineAction(payload) {
  return fetch(INGRESS + '/api/chat/action', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(payload)
  }).then(function(r) { return r.json(); });
}

function appendChatWineProposal(p, messageId, unrecordedReply) {
  var html = '<div class="chat-wine-proposal">'
    + '<div class="chat-wine-proposal-title"><i class="lucide ' + CHAT_PROPOSAL_ICONS[p.action] + '"></i> '
    + escapeHtml(T['chat_propose_' + p.action]) + ' <strong>' + chatWineLabel(p) + '</strong></div>'
    + '<dl class="chat-wine-proposal-details">';
  p.details.forEach(function(d) {
    html += '<dt>' + escapeHtml(d.label) + '</dt><dd>' + escapeHtml(d.value) + '</dd>';
  });
  html += '</dl><div class="ai-actions">'
    + '<button type="button" class="' + (p.action === 'delete' ? 'btn-delete' : 'btn-submit') + ' ai-action-btn" data-proposal="confirm">'
    + escapeHtml(T.chat_proposal_confirm) + '</button>'
    + '<button type="button" class="btn-cancel ai-action-btn" data-proposal="dismiss">'
    + escapeHtml(T.chat_proposal_dismiss) + '</button>'
    + '</div></div>';
  var card = appendChatCard(html).firstChild;
  card.proposal = p;
  card.messageId = messageId;
  card.unrecordedReply = unrecordedReply;
}

function keepUnrecordedOutcome(card, wineAction) {
  if (!card.unrecordedReply) return;
  card.unrecordedReply.wine_action = wineAction;
  saveUnrecordedChat();
}

function resolveChatWineProposal(button) {
  var card = button.closest('.chat-wine-proposal');
  if (button.dataset.proposal === 'dismiss') {
    if (card.messageId) postChatWineAction({action: 'dismiss', message_id: card.messageId});
    keepUnrecordedOutcome(card, {state: 'dismissed'});
    card.outerHTML = chatProposalDismissedHtml();
    return;
  }
  var buttons = card.querySelectorAll('button');
  buttons.forEach(function(b) { b.disabled = true; });
  postChatWineAction({
    action: card.proposal.action, data: card.proposal.data,
    session_id: _chatSessionId, message_id: card.messageId
  })
    .then(function(data) {
      keepUnrecordedOutcome(card, data.ok ? {state: 'done', result: data.wine_action} : {state: 'failed'});
      card.outerHTML = data.ok ? chatWineActionHtml(data.wine_action) : chatProposalFailedHtml();
      if (data.ok) loadSommelierWines();
    })
    .catch(function() {
      buttons.forEach(function(b) { b.disabled = false; });
      appToast(T.chat_error, 'error');
    });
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
  var unrecordedThumb = thumbSrc && !chatRecOn ? unrecordedThumbnail(document.getElementById('chatImageThumb')) : null;
  var editWines = localStorage.getItem('chatEditWines') === '1';
  var fetchOpts = {method: 'POST'};
  if (_chatImageFile) {
    var fd = new FormData();
    fd.append('message', text);
    fd.append('image', _chatImageFile);
    if (chatRecOn && _chatSessionId) fd.append('session_id', _chatSessionId);
    if (!chatRecOn) {
      fd.append('save', 'false');
      fd.append('history', JSON.stringify(_chatHistory.slice(-20)));
    }
    if (editWines) fd.append('edit_wines', 'true');
    fetchOpts.body = fd;
    removeChatImage();
  } else {
    var payload = {message: text};
    if (chatRecOn && _chatSessionId) payload.session_id = _chatSessionId;
    if (!chatRecOn) {
      payload.save = false;
      payload.history = _chatHistory.slice(-20);
    }
    if (editWines) payload.edit_wines = true;
    fetchOpts.headers = {'Content-Type': 'application/json'};
    fetchOpts.body = JSON.stringify(payload);
  }

  fetch(INGRESS + '/api/chat', fetchOpts)
  .then(function(r) { return r.json(); })
  .then(function(data) {
    removeChatLoading();
    if (data.ok) {
      if (data.response) appendChatMessage('assistant', data.response);
      _chatHistory.push({role: 'user', content: text}, {role: 'assistant', content: data.response});
      if (data.session_id && chatRecOn) {
        _chatSessionId = data.session_id;
      }
      var unrecordedReply = chatRecOn ? null : rememberUnrecordedExchange(text, unrecordedThumb, data);
      if (data.wine_proposal) appendChatWineProposal(data.wine_proposal, data.message_id, unrecordedReply);
      if (data.wine_proposal_error) appendChatCard(chatProposalFailedHtml());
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
  var proposalButton = e.target.closest('[data-proposal]');
  if (proposalButton) {
    resolveChatWineProposal(proposalButton);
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
    forgetUnrecordedChat();
    loadMostRecentSession();
  } else {
    restoreUnrecordedChat();
  }
  document.getElementById('chatInput').focus();
})();
