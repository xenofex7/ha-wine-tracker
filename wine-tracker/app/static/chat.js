var _chatSessionId = null;
var _chatSending = false;
var _chatImageFile = null;
var _chatListOpen = false;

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
  container.innerHTML = '<div class="chat-welcome">'
    + '<img src="' + INGRESS + '/static/logo.png" alt="Wine Tracker" style="width: 48px; height: 48px; opacity: .7;">'
    + '<p>' + (T.chat_welcome || '') + '</p></div>';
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
  body.innerHTML = '<div style="padding:16px;text-align:center;color:var(--muted);"><i class="lucide lucide-loader-circle lucide-spin"></i></div>';
  fetch(INGRESS + '/api/chat/sessions')
    .then(function(r) { return r.json(); })
    .then(function(data) {
      if (!data.ok) return;
      if (data.sessions.length === 0) {
        body.innerHTML = '<div style="padding:24px;text-align:center;color:var(--muted);font-size:.9rem;line-height:1.5;">' + (T.chat_no_sessions || 'No conversations yet') + '</div>';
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
        html += '<div class="chat-session-item-icon"><i class="lucide lucide-message-circle"></i></div>';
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
      if (data.wine_action) appendChatWineAction(data.wine_action);
      if (_chatListOpen) loadChatSessionList();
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
  var link = e.target.closest('a[href^="wine:"]');
  if (!link) return;
  e.preventDefault();
  openWineById(link.getAttribute('href').replace('wine:', ''));
});
