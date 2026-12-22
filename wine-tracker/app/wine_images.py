"""
Photos of a wine.

`wines.images` holds a JSON list of {"file", "kind"} objects in the order the
photos were added; the one picked as cover by the user carries "cover": true.
`wines.image` always holds the file name of the cover, so everything that shows
a single photo can keep reading it. Wines saved before `images` existed have
only `image`, which counts as one generic photo.
"""
import json

MAX_IMAGES = 8
ALLOWED_EXT = {"jpg", "jpeg", "png", "webp", "gif"}
COVER_PRECEDENCE = ("bottle", "front", "back", "generic")


def safe_upload_ref(name):
    """Validate a client-supplied upload filename reference.

    Returns the name if it is a bare filename with an allowed extension
    (same rules as uploaded_file), otherwise None. Prevents path traversal
    via form fields like ai_image that later end up in os.remove().
    """
    if not isinstance(name, str) or not name or "/" in name or "\\" in name:
        return None
    parts = name.rsplit(".", 1)
    if len(parts) != 2 or parts[1].lower() not in ALLOWED_EXT:
        return None
    return name


def clean_images(entries):
    """Reduce untrusted data to valid, distinct photos with one cover at most."""
    images, seen, has_cover = [], set(), False
    for entry in entries if isinstance(entries, list) else []:
        file = safe_upload_ref(entry.get("file")) if isinstance(entry, dict) else None
        if not file or file in seen:
            continue
        seen.add(file)
        kind = entry.get("kind")
        image = {"file": file, "kind": kind if kind in COVER_PRECEDENCE else "generic"}
        if entry.get("cover") is True and not has_cover:
            image["cover"] = has_cover = True
        images.append(image)
    return images


def load_images(wine):
    """Photos of a wine row or dict, in the order they were added."""
    try:
        images = clean_images(json.loads(wine["images"] or "[]"))
    except (ValueError, TypeError):
        images = []
    if wine["image"] not in [i["file"] for i in images]:
        # Written by an app version that only knows `image`: it replaced or
        # deleted the former cover and left the other photos alone.
        cover = cover_image(images)
        images = [i for i in images if i is not cover]
        if wine["image"]:
            images.append({"file": wine["image"], "kind": "generic"})
    return images


def cover_image(images):
    """The photo picked by the user, else the first one of the best kind."""
    if not images:
        return None
    return min(images, key=lambda i: (not i.get("cover"), COVER_PRECEDENCE.index(i["kind"])))


def label_file(images):
    """File of the photo the AI can read best: a front label, else the cover."""
    fronts = [i for i in images if i["kind"] == "front"]
    best = fronts[0] if fronts else cover_image(images)
    return best and best["file"]


def limit_images(images):
    """The first MAX_IMAGES photos, always including the cover."""
    cover = cover_image(images)
    others = [i for i in images if i is not cover][:MAX_IMAGES - 1]
    return [i for i in images if i is cover or i in others]


def image_columns(images):
    """Values of the two `wines` columns that store these photos."""
    cover = cover_image(images)
    return {
        "image": cover and cover["file"],
        "images": json.dumps(images) if images else None,
    }
