/**
 * photo-crop.js - Crops a full-bottle photo to a fixed bottle-shaped frame.
 *
 * The photo is moved (drag, arrow keys) and zoomed (pinch, wheel, slider)
 * behind a centered frame; the part inside it replaces the photo.
 *
 * Expects wine-modal.js: activeWinePhoto(), replacePhoto()
 */

/* global activeWinePhoto, closeModal, openModal, photoUrl, replacePhoto */

var CROP_RATIO = 1 / 3;        // width / height of the frame
var CROP_MAX_ZOOM = 5;
var CROP_MAX_HEIGHT = 1800;    // same limit as MAX_IMAGE_PX on the server
var CROP_FRAME_MARGIN = 16;

var photoCrop = null;          // { photo, frameW, frameH, minScale, scale, x, y }
var cropPointers = {};

function isBottleShaped(img) {
  return img.naturalWidth / img.naturalHeight <= CROP_RATIO * 1.2;
}

function openPhotoCrop() {
  var photo = activeWinePhoto();
  var img = document.getElementById('cropImg');
  photoCrop = null;
  cropPointers = {};
  img.onload = function() {
    var stage = document.getElementById('cropStage');
    var frame = document.getElementById('cropFrame');
    var frameH = stage.clientHeight - 2 * CROP_FRAME_MARGIN;
    var frameW = frameH * CROP_RATIO;
    var minScale = Math.max(frameW / img.naturalWidth, frameH / img.naturalHeight);
    frame.style.width = frameW + 'px';
    frame.style.height = frameH + 'px';
    photoCrop = {
      photo: photo, frameW: frameW, frameH: frameH, minScale: minScale, scale: minScale,
      x: (frameW - img.naturalWidth * minScale) / 2,
      y: (frameH - img.naturalHeight * minScale) / 2
    };
    updatePhotoCrop();
  };
  img.src = photoUrl(photo.file);
  openModal('photoCropModal');
}

function updatePhotoCrop() {
  var c = photoCrop;
  var img = document.getElementById('cropImg');
  var stage = document.getElementById('cropStage');
  var w = img.naturalWidth * c.scale;
  var h = img.naturalHeight * c.scale;
  // The photo always covers the frame
  c.x = Math.min(0, Math.max(c.frameW - w, c.x));
  c.y = Math.min(0, Math.max(c.frameH - h, c.y));
  img.style.width = w + 'px';
  img.style.height = h + 'px';
  img.style.left = (stage.clientWidth - c.frameW) / 2 + c.x + 'px';
  img.style.top = (stage.clientHeight - c.frameH) / 2 + c.y + 'px';
  document.getElementById('cropZoom').value = c.scale / c.minScale;
}

function movePhotoCrop(dx, dy) {
  photoCrop.x += dx;
  photoCrop.y += dy;
  updatePhotoCrop();
}

// Zooms around the center of the frame
function zoomPhotoCrop(zoom) {
  var c = photoCrop;
  if (!c) return;
  var scale = c.minScale * Math.min(CROP_MAX_ZOOM, Math.max(1, zoom));
  var factor = scale / c.scale;
  c.x = c.frameW / 2 - (c.frameW / 2 - c.x) * factor;
  c.y = c.frameH / 2 - (c.frameH / 2 - c.y) * factor;
  c.scale = scale;
  updatePhotoCrop();
}

function applyPhotoCrop() {
  var c = photoCrop;
  if (!c) return;
  var height = Math.min(CROP_MAX_HEIGHT, Math.round(c.frameH / c.scale));
  var canvas = document.createElement('canvas');
  canvas.height = height;
  canvas.width = Math.round(height * CROP_RATIO);
  canvas.getContext('2d').drawImage(
    document.getElementById('cropImg'),
    -c.x / c.scale, -c.y / c.scale, c.frameW / c.scale, c.frameH / c.scale,
    0, 0, canvas.width, canvas.height
  );
  closeModal('photoCropModal');
  replacePhoto(c.photo, canvas, 'bottle');
}

(function() {
  var stage = document.getElementById('cropStage');

  function pointerDistance() {
    var p = Object.values(cropPointers);
    return Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y);
  }

  stage.addEventListener('pointerdown', function(e) {
    stage.setPointerCapture(e.pointerId);
    cropPointers[e.pointerId] = { x: e.clientX, y: e.clientY };
  });
  stage.addEventListener('pointermove', function(e) {
    var last = cropPointers[e.pointerId];
    if (!last || !photoCrop) return;
    var fingers = Object.keys(cropPointers).length;
    var before = fingers === 2 ? pointerDistance() : 0;
    cropPointers[e.pointerId] = { x: e.clientX, y: e.clientY };
    if (before) zoomPhotoCrop(photoCrop.scale / photoCrop.minScale * pointerDistance() / before);
    movePhotoCrop((e.clientX - last.x) / fingers, (e.clientY - last.y) / fingers);
  });
  ['pointerup', 'pointercancel'].forEach(function(type) {
    stage.addEventListener(type, function(e) { delete cropPointers[e.pointerId]; });
  });
  stage.addEventListener('wheel', function(e) {
    if (!photoCrop) return;
    e.preventDefault();
    zoomPhotoCrop(photoCrop.scale / photoCrop.minScale * Math.exp(-e.deltaY / 500));
  }, { passive: false });
  stage.addEventListener('keydown', function(e) {
    var step = { ArrowLeft: [-10, 0], ArrowRight: [10, 0], ArrowUp: [0, -10], ArrowDown: [0, 10] }[e.key];
    if (!step || !photoCrop) return;
    e.preventDefault();
    movePhotoCrop(step[0], step[1]);
  });
})();
