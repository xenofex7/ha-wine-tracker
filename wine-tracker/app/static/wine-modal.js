/**
 * wine-modal.js - Shared functions for the wine add/edit modal.
 *
 * Expects global variables (defined inline before this script loads):
 *   T       - translation object
 *   INGRESS - HA ingress base path (string)
 *   PHOTO_COVER_PRECEDENCE, MAX_PHOTOS - photo rules shared with the server
 *
 * Provides:
 *   openWinePhotos(), addWinePhotos(), addStoredPhoto(), setAiPhoto(),
 *   activeWinePhoto(), rotateWinePhoto(), deleteWinePhoto(),
 *   getWineFormState(), isWineFormDirty(), tryCloseWineModal(),
 *   toggleVivinoIdPopover(), closeVivinoIdPopover(),
 *   updateVivinoIdFromPopover(), updateVivinoIdTestLink()
 */

/* global T, INGRESS, PHOTO_COVER_PRECEDENCE, MAX_PHOTOS */
/* global appConfirm, appToast, closeModal, photoStripHtml, photoUrl */
/* global isBottleShaped, openPhotoCrop */

// ── Dirty-tracking ────────────────────────────────────────────────────────────
var wineFormSnapshot = '';

function getWineFormState() {
  var fields = ['wine_name','wine_producer','wine_year','wine_qty','wine_type','wine_region',
                'wine_notes','wine_purchased_at','wine_price','wine_drink_from',
                'wine_drink_until','wine_location','wine_grape','wine_bottle_format',
                'wine_alcohol_pct'];
  var parts = fields.map(function(id) { return document.getElementById(id).value; });
  for (var i = 1; i <= 5; i++) {
    var el = document.getElementById('wine_star' + i);
    if (el && el.checked) { parts.push('star' + i); break; }
  }
  parts.push(document.getElementById('winePhotosField').value);
  return parts.join('|');
}

function isWineFormDirty() {
  return getWineFormState() !== wineFormSnapshot;
}

function tryCloseWineModal() {
  if (isWineFormDirty()) {
    appConfirm(T.confirm_discard).then(function(ok) {
      if (ok) closeModal('wineModal');
    });
    return;
  }
  closeModal('wineModal');
}

// ── Photos ────────────────────────────────────────────────────────────────────
// The form edits a list of {file, kind, cover} objects. Every photo is uploaded
// as soon as it is picked; the wine only changes when the form is saved.

var winePhotos = [];
var activePhotoFile = null;
var photoSession = 0;      // ignores uploads that finish after the modal was reopened
var photoUploads = 0;
var aiPhotoFile = null;    // photo of the running AI analysis, replaced on retry

function openWinePhotos(images, activeFile) {
  photoSession++;
  photoUploads = 0;
  aiPhotoFile = null;
  winePhotos = images.map(function(p) { return Object.assign({}, p); });
  activePhotoFile = activeFile || null;
  renderWinePhotos();
}

function activeWinePhoto() {
  return winePhotos.find(function(p) { return p.file === activePhotoFile; }) || winePhotos[0] || null;
}

function coverWinePhoto() {
  function rank(p) { return p.cover ? -1 : PHOTO_COVER_PRECEDENCE.indexOf(p.kind); }
  return winePhotos.reduce(function(best, p) {
    return best && rank(best) <= rank(p) ? best : p;
  }, null);
}

function renderWinePhotos() {
  var photo = activeWinePhoto();
  var cover = coverWinePhoto();
  var preview = document.getElementById('winePreview');
  var img = document.getElementById('winePreviewImg');

  document.getElementById('winePhotosField').value = JSON.stringify(winePhotos);
  preview.classList.toggle('has-photo', !!photo);
  preview.classList.toggle('is-bottle', !!photo && photo.kind === 'bottle');
  img.style.display = photo ? '' : 'none';
  if (photo) img.src = photoUrl(photo.file); else img.removeAttribute('src');

  document.getElementById('photoOptions').style.display = photo ? '' : 'none';
  if (photo) {
    document.getElementById('photoKind').value = photo.kind;
    document.getElementById('photoCropBtn').style.display = photo.kind === 'bottle' ? '' : 'none';
    var coverBtn = document.getElementById('photoCoverBtn');
    coverBtn.setAttribute('aria-pressed', photo.cover ? 'true' : 'false');
    coverBtn.querySelector('.lucide').className = 'lucide ' + (photo.cover ? 'lucide-star-filled' : 'lucide-star');
  }

  var strip = document.getElementById('photoStrip');
  strip.innerHTML = photoStripHtml(winePhotos, photo && photo.file, cover && cover.file, 'selectWinePhoto');
  if (photoUploads) {
    strip.insertAdjacentHTML('beforeend',
      '<span class="photo-thumb photo-add"><i class="lucide lucide-loader-circle lucide-spin"></i></span>');
  } else if (photo && winePhotos.length < MAX_PHOTOS) {
    strip.insertAdjacentHTML('beforeend',
      '<label class="photo-thumb photo-add" title="' + escapeHtml(T.photo_add) + '"><i class="lucide lucide-plus"></i>'
        + '<input type="file" accept="image/*" multiple aria-label="' + escapeHtml(T.photo_add) + '" onchange="addWinePhotos(this)"></label>');
  }
  document.getElementById('wineSubmitBtn').disabled = photoUploads > 0;
}

function selectWinePhoto(index) {
  activePhotoFile = winePhotos[index].file;
  renderWinePhotos();
}

function addStoredPhoto(file) {
  if (winePhotos.length >= MAX_PHOTOS) return;
  winePhotos.push({ file: file, kind: 'generic' });
  activePhotoFile = file;
  renderWinePhotos();
}

function setAiPhoto(file) {
  winePhotos = winePhotos.filter(function(p) { return p.file !== aiPhotoFile; });
  aiPhotoFile = file;
  addStoredPhoto(file);
}

function uploadPhoto(blob, name) {
  var fd = new FormData();
  fd.append('image', blob, name);
  return fetch(INGRESS + '/api/wine-image', {
    method: 'POST', body: fd,
    headers: { 'X-Requested-With': 'XMLHttpRequest' }
  })
  .then(function(r) { return r.json(); })
  .then(function(data) {
    if (!data.ok) throw new Error(data.error);
    return data.filename;
  });
}

// Runs an upload for the open form: saving waits for it, errors show a toast,
// and the result is dropped if the modal was reopened in the meantime.
function withPhotoUpload(upload, apply) {
  var session = photoSession;
  photoUploads++;
  renderWinePhotos();
  return upload()
    .then(function(file) { if (session === photoSession) apply(file); })
    .catch(function() { if (session === photoSession) appToast(T.photo_error, 'error'); })
    .then(function() {
      if (session !== photoSession) return;
      photoUploads--;
      renderWinePhotos();
    });
}

function addWinePhotos(input) {
  var session = photoSession;
  var free = MAX_PHOTOS - winePhotos.length;
  var files = Array.from(input.files);
  input.value = '';
  if (files.length > free) appToast(T.photo_limit.replace('{n}', MAX_PHOTOS), 'error');
  files.slice(0, free).reduce(function(previous, file) {
    return previous.then(function() {
      if (session !== photoSession) return;
      return withPhotoUpload(function() { return uploadPhoto(file, file.name); }, addStoredPhoto);
    });
  }, Promise.resolve());
}

// A photo becomes a full bottle by cropping it; until then it keeps its kind.
function setPhotoKind(kind) {
  if (kind === 'bottle' && !isBottleShaped(document.getElementById('winePreviewImg'))) {
    openPhotoCrop();
  } else {
    activeWinePhoto().kind = kind;
  }
  renderWinePhotos();
}

function togglePhotoCover() {
  var photo = activeWinePhoto();
  var pick = !photo.cover;
  winePhotos.forEach(function(p) { delete p.cover; });
  if (pick) photo.cover = true;
  renderWinePhotos();
}

// Uploads a canvas as the new file of a photo; PNGs stay PNG (transparency).
function replacePhoto(photo, canvas, kind) {
  withPhotoUpload(function() {
    return new Promise(function(resolve) {
      canvas.toBlob(resolve, /\.png$/i.test(photo.file) ? 'image/png' : 'image/jpeg', 0.9);
    }).then(function(blob) {
      return uploadPhoto(blob, blob.type === 'image/png' ? 'photo.png' : 'photo.jpg');
    });
  }, function(file) {
    if (activePhotoFile === photo.file) activePhotoFile = file;
    photo.file = file;
    photo.kind = kind;
  });
}

function rotateWinePhoto() {
  var photo = activeWinePhoto();
  var img = document.getElementById('winePreviewImg');
  if (photoUploads || !img.naturalWidth) return;
  var canvas = document.createElement('canvas');
  var ctx = canvas.getContext('2d');
  canvas.width = img.naturalHeight;
  canvas.height = img.naturalWidth;
  ctx.translate(canvas.width, 0);
  ctx.rotate(Math.PI / 2);
  ctx.drawImage(img, 0, 0);
  activePhotoFile = photo.file;
  replacePhoto(photo, canvas, photo.kind);
}

function deleteWinePhoto() {
  var photo = activeWinePhoto();
  appConfirm(T.confirm_delete_photo || 'Delete photo?').then(function(ok) {
    if (!ok) return;
    winePhotos = winePhotos.filter(function(p) { return p !== photo; });
    activePhotoFile = null;
    renderWinePhotos();
  });
}

// ── Vivino ID popover ─────────────────────────────────────────────────────────

function toggleVivinoIdPopover() {
  var pop = document.getElementById('vivinoIdPopover');
  if (!pop) return;
  var isOpen = pop.style.display === 'none' || !pop.style.display;
  pop.style.display = isOpen ? '' : 'none';
  if (isOpen) {
    var val = document.getElementById('wine_vivino_id').value || '';
    document.getElementById('vivinoIdInput').value = val;
    updateVivinoIdTestLink(val);
    document.getElementById('vivinoIdInput').focus();
  }
}

function closeVivinoIdPopover() {
  var pop = document.getElementById('vivinoIdPopover');
  if (pop) pop.style.display = 'none';
}

function updateVivinoIdFromPopover() {
  var val = document.getElementById('vivinoIdInput').value.trim();
  document.getElementById('wine_vivino_id').value = val;
  updateVivinoIdTestLink(val);
}

function updateVivinoIdTestLink(val) {
  var link = document.getElementById('vivinoIdTestLink');
  if (!link) return;
  if (val) {
    link.href = 'https://www.vivino.com/w/' + val;
    link.style.display = '';
  } else {
    link.style.display = 'none';
  }
}

// Close Vivino-ID popover on outside click
document.addEventListener('click', function(e) {
  var vwrap = document.getElementById('vivinoIdWrap');
  if (vwrap && !vwrap.contains(e.target)) closeVivinoIdPopover();
});
