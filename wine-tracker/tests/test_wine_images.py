"""
Tests for multiple photos per wine: cover choice, limit, upload, storage,
migration, undo, orphan cleanup and backups.
"""
import io
import json
import os
import sqlite3
import time
import zipfile
from unittest.mock import patch

import pytest
from PIL import Image

import app as wine_app
import export_import
from wine_images import MAX_IMAGES, clean_images, cover_image, label_file, limit_images, load_images

AJAX = {"X-Requested-With": "XMLHttpRequest"}


def photo_bytes(size=(60, 40), fmt="JPEG"):
    buf = io.BytesIO()
    Image.new("RGB", size, "white").save(buf, format=fmt)
    return buf.getvalue()


def gallery(*specs):
    """("a.jpg", "front") or ("a.jpg", "front", True) tuples as image dicts."""
    return [{"file": s[0], "kind": s[1], **({"cover": True} if len(s) > 2 else {})} for s in specs]


def on_disk(name):
    return os.path.isfile(os.path.join(wine_app.UPLOAD_DIR, name))


@pytest.fixture
def store():
    """Write photo files straight into the upload folder."""
    def make(*names):
        for name in names:
            with open(os.path.join(wine_app.UPLOAD_DIR, name), "wb") as f:
                f.write(photo_bytes())
    return make


@pytest.fixture
def save(client, store):
    """Save a wine with a gallery through the form, creating missing files."""
    def submit(images, wine_id=None, **fields):
        store(*[i["file"] for i in images if not on_disk(i["file"])])
        return client.post(
            f"/edit/{wine_id}" if wine_id else "/add",
            data={"name": "Barolo", "quantity": "1", "images": json.dumps(images), **fields},
            headers=AJAX,
        )
    return submit


# ── Cover, label photo and validation ─────────────────────────────────────────

class TestCover:
    @pytest.mark.parametrize("images, expected", [
        ([], None),
        (gallery(("g", "generic")), "g"),
        (gallery(("g", "generic"), ("r", "back")), "r"),
        (gallery(("g", "generic"), ("r", "back"), ("f", "front")), "f"),
        (gallery(("g", "generic"), ("r", "back"), ("f", "front"), ("b", "bottle")), "b"),
        (gallery(("f1", "front"), ("f2", "front")), "f1"),
        (gallery(("b", "bottle"), ("g", "generic", True)), "g"),
    ])
    def test_picked_photo_wins_then_best_kind(self, images, expected):
        cover = cover_image(images)
        assert (cover and cover["file"]) == expected

    def test_ai_reads_the_front_label_before_the_cover(self):
        assert label_file(gallery(("b", "bottle"), ("f", "front"))) == "f"
        assert label_file(gallery(("g", "generic"), ("b", "bottle"))) == "b"
        assert label_file([]) is None


class TestCleanImages:
    def test_drops_invalid_and_repeated_entries(self):
        images = clean_images([
            {"file": "a.jpg", "kind": "front"},
            {"file": "a.jpg", "kind": "back"},
            {"file": "../../wine.db", "kind": "front"},
            {"file": "sub/b.jpg"}, {"file": "c\\d.jpg"}, {"file": "e.exe"},
            {"file": 5}, {"kind": "front"}, "f.jpg", None,
        ])
        assert images == gallery(("a.jpg", "front"))

    def test_unknown_kind_is_generic_and_only_one_cover_stays(self):
        images = clean_images([
            {"file": "a.jpg", "kind": "selfie", "cover": True, "extra": 1},
            {"file": "b.jpg", "kind": "back", "cover": True},
        ])
        assert images == gallery(("a.jpg", "generic", True), ("b.jpg", "back"))

    @pytest.mark.parametrize("data", [None, {}, "x", 3])
    def test_no_list_means_no_photos(self, data):
        assert clean_images(data) == []

    def test_limit_keeps_the_cover(self):
        images = gallery(*[(f"{n}.jpg", "generic") for n in range(MAX_IMAGES + 2)], ("b.jpg", "bottle"))
        kept = limit_images(images)
        assert len(kept) == MAX_IMAGES
        assert kept[-1]["file"] == "b.jpg"


class TestLoadImages:
    def test_wine_from_before_the_gallery_has_one_generic_photo(self):
        assert load_images({"image": "old.jpg", "images": None}) == gallery(("old.jpg", "generic"))
        assert load_images({"image": None, "images": None}) == []

    def test_broken_json_falls_back_to_the_cover(self):
        for broken in ("{not json", '"text"', "[1, 2]"):
            assert load_images({"image": "a.jpg", "images": broken}) == gallery(("a.jpg", "generic"))

    def test_cover_replaced_or_deleted_by_an_older_app_version(self):
        stored = json.dumps(gallery(("gone.jpg", "bottle"), ("back.jpg", "back")))
        assert load_images({"image": "new.jpg", "images": stored}) == gallery(
            ("back.jpg", "back"), ("new.jpg", "generic"))
        assert load_images({"image": None, "images": stored}) == gallery(("back.jpg", "back"))


# ── POST /api/wine-image ──────────────────────────────────────────────────────

class TestUpload:
    def _upload(self, client, data, name="photo.jpg"):
        return client.post("/api/wine-image", data={"image": (io.BytesIO(data), name)}, headers=AJAX,
                           content_type="multipart/form-data")

    def test_photo_is_stored_and_downscaled(self, client):
        resp = self._upload(client, photo_bytes((3000, 1000)))
        name = resp.get_json()["filename"]
        with Image.open(os.path.join(wine_app.UPLOAD_DIR, name)) as img:
            assert img.size == (wine_app.MAX_IMAGE_PX, wine_app.MAX_IMAGE_PX // 3)

    @pytest.mark.parametrize("data, name, error", [
        (b"not a photo", "photo.jpg", "invalid_image"),
        (photo_bytes(), "photo.txt", "no_image"),
        (photo_bytes(), "photo", "no_image"),
    ])
    def test_other_files_are_rejected_and_not_stored(self, client, data, name, error):
        resp = self._upload(client, data, name)
        assert resp.status_code == 400
        assert resp.get_json()["error"] == error
        assert os.listdir(wine_app.UPLOAD_DIR) == []

    def test_missing_file(self, client):
        assert client.post("/api/wine-image", headers=AJAX).status_code == 400

    def test_readonly_user_cannot_upload(self, auth_client):
        viewer = auth_client({"viewer": ("pw", "readonly")})
        viewer.post("/login", data={"username": "viewer", "password": "pw"})
        assert self._upload(viewer, photo_bytes()).status_code == 403
        assert os.listdir(wine_app.UPLOAD_DIR) == []


# ── /add and /edit ────────────────────────────────────────────────────────────

class TestSaveGallery:
    def test_gallery_is_stored_with_its_automatic_cover(self, client, save):
        images = gallery(("g.jpg", "generic"), ("f.jpg", "front"), ("b.jpg", "bottle"))
        wine = save(images).get_json()["wine"]
        assert wine["images"] == images
        assert wine["image"] == "b.jpg"
        assert wine["cover_kind"] == "bottle"
        assert client.get(f"/api/wine/{wine['id']}").get_json()["wine"]["images"] == images

    def test_picked_cover_survives_and_can_be_given_back(self, save):
        wine = save(gallery(("g.jpg", "generic", True), ("b.jpg", "bottle"))).get_json()["wine"]
        assert wine["image"] == "g.jpg"
        wine = save(gallery(("g.jpg", "generic"), ("b.jpg", "bottle")), wine["id"]).get_json()["wine"]
        assert wine["image"] == "b.jpg"

    def test_removing_the_picked_cover_returns_to_the_automatic_one(self, save):
        wine = save(gallery(("g.jpg", "generic", True), ("f.jpg", "front"))).get_json()["wine"]
        wine = save(gallery(("f.jpg", "front")), wine["id"]).get_json()["wine"]
        assert wine["image"] == "f.jpg"
        assert not on_disk("g.jpg")
        assert on_disk("f.jpg")

    def test_limit(self, db, save):
        full = gallery(*[(f"{n}.jpg", "generic") for n in range(MAX_IMAGES)])
        wine = save(full).get_json()["wine"]
        assert len(wine["images"]) == MAX_IMAGES == 8

        resp = save(full + gallery(("one-more.jpg", "front")), wine["id"], name="Changed")
        assert resp.status_code == 400
        assert str(MAX_IMAGES) in resp.get_json()["error"]
        row = db.execute("SELECT * FROM wines").fetchone()
        assert row["name"] == "Barolo"
        assert load_images(row) == full

        assert save(full + gallery(("one-more.jpg", "front"))).status_code == 400
        assert db.execute("SELECT COUNT(*) FROM wines").fetchone()[0] == 1

    @pytest.mark.parametrize("raw", ["", "{oops", "{}", "null"])
    def test_unreadable_gallery_changes_nothing(self, client, db, save, raw):
        wine = save(gallery(("a.jpg", "front"))).get_json()["wine"]
        resp = client.post(f"/edit/{wine['id']}", data={"name": "Changed", "images": raw}, headers=AJAX)
        assert resp.status_code == 400
        assert db.execute("SELECT name, image FROM wines").fetchone()[:] == ("Barolo", "a.jpg")

    def test_empty_gallery_removes_all_photos(self, db, save):
        wine = save(gallery(("a.jpg", "front"), ("b.jpg", "back"))).get_json()["wine"]
        wine = save([], wine["id"]).get_json()["wine"]
        assert (wine["image"], wine["images"], wine["cover_kind"]) == (None, [], None)
        assert not on_disk("a.jpg") and not on_disk("b.jpg")

    def test_missing_files_and_photos_of_other_wines_are_ignored(self, client, save):
        save(gallery(("theirs.jpg", "front")))
        resp = client.post("/add", headers=AJAX, data={
            "name": "Thief", "images": json.dumps(gallery(("theirs.jpg", "front"), ("missing.jpg", "back")))})
        assert resp.get_json()["wine"]["images"] == []
        assert on_disk("theirs.jpg")

    def test_photo_shared_by_two_wines_is_kept_for_the_other_one(self, db, save, store):
        store("shared.jpg")
        db.execute("INSERT INTO wines (name, image) VALUES ('Copy', 'shared.jpg'), ('Barolo', 'shared.jpg')")
        db.commit()
        wine = save(gallery(("shared.jpg", "front")), 2).get_json()["wine"]
        assert wine["image"] == "shared.jpg"
        save([], 2)
        assert on_disk("shared.jpg")

    def test_form_without_gallery_keeps_the_photos(self, client, save):
        images = gallery(("g.jpg", "generic", True), ("b.jpg", "bottle"))
        wine = save(images).get_json()["wine"]
        resp = client.post(f"/edit/{wine['id']}", data={"name": "Barolo", "quantity": "2"}, headers=AJAX)
        assert resp.get_json()["wine"]["images"] == images
        assert on_disk("g.jpg") and on_disk("b.jpg")

    def test_single_photo_fields_act_on_the_cover(self, client, save, store):
        wine = save(gallery(("f.jpg", "front"), ("r.jpg", "back"))).get_json()["wine"]
        url = f"/edit/{wine['id']}"

        store("new.jpg")
        resp = client.post(url, data={"name": "Barolo", "ai_image": "new.jpg"}, headers=AJAX)
        assert resp.get_json()["wine"]["images"] == gallery(("new.jpg", "front"), ("r.jpg", "back"))
        assert not on_disk("f.jpg")

        resp = client.post(url, data={"name": "Barolo", "ai_image": "r.jpg"}, headers=AJAX)
        assert resp.get_json()["wine"]["images"] == gallery(("new.jpg", "front"), ("r.jpg", "back"))

        resp = client.post(url, data={"name": "Barolo", "delete_image": "1"}, headers=AJAX)
        assert resp.get_json()["wine"]["images"] == gallery(("r.jpg", "back"))
        assert resp.get_json()["wine"]["image"] == "r.jpg"


# ── Migration of existing databases ───────────────────────────────────────────

class TestMigration:
    def test_photos_of_an_existing_database_are_kept(self, store):
        wine_app.init_db()
        with sqlite3.connect(wine_app.DB_PATH) as conn:
            conn.execute("ALTER TABLE wines DROP COLUMN images")
            conn.execute("INSERT INTO wines (name, image) VALUES ('With', 'old.jpg'), ('Without', NULL)")
        store("old.jpg")

        wine_app.init_db()
        wine_app.init_db()

        client = wine_app.app.test_client()
        wine = client.get("/api/wine/1").get_json()["wine"]
        assert wine["image"] == "old.jpg"
        assert wine["images"] == gallery(("old.jpg", "generic"))
        assert client.get("/api/wine/2").get_json()["wine"]["images"] == []
        assert "/uploads/old.jpg" in client.get("/").data.decode()

        images = wine["images"] + gallery(("f.jpg", "front"))
        store("f.jpg")
        resp = client.post("/edit/1", data={"name": "With", "images": json.dumps(images)}, headers=AJAX)
        assert resp.get_json()["wine"]["images"] == images
        assert resp.get_json()["wine"]["image"] == "f.jpg"


# ── Duplicate, delete, undo, cleanup ──────────────────────────────────────────

class TestWineLifecycle:
    IMAGES = gallery(("f.jpg", "front"), ("g.jpg", "generic", True), ("b.jpg", "bottle"))

    def test_duplicate_copies_every_photo(self, client, save):
        wine = save(self.IMAGES).get_json()["wine"]
        copy = client.post(f"/duplicate/{wine['id']}", data={"quantity": "1"}, headers=AJAX).get_json()["wine"]
        assert [i["kind"] for i in copy["images"]] == ["front", "generic", "bottle"]
        assert copy["image"] == copy["images"][1]["file"]
        files = {i["file"] for i in copy["images"]}
        assert len(files) == 3 and not files & {i["file"] for i in self.IMAGES}

        save([], copy["id"])
        assert all(on_disk(i["file"]) for i in self.IMAGES)

    def test_duplicate_skips_photos_missing_on_disk(self, client, save):
        wine = save(self.IMAGES).get_json()["wine"]
        os.remove(os.path.join(wine_app.UPLOAD_DIR, "g.jpg"))
        copy = client.post(f"/duplicate/{wine['id']}", data={"quantity": "1"}, headers=AJAX).get_json()["wine"]
        assert [i["kind"] for i in copy["images"]] == ["front", "bottle"]
        assert copy["cover_kind"] == "bottle"

    def test_undo_restores_the_whole_gallery(self, client, save):
        wine = save(self.IMAGES).get_json()["wine"]
        client.post(f"/delete/{wine['id']}", headers=AJAX)
        assert all(on_disk(i["file"]) for i in self.IMAGES)
        restored = client.post(f"/api/wine/{wine['id']}/restore", headers=AJAX).get_json()["wine"]
        assert restored["images"] == self.IMAGES
        assert restored["image"] == "g.jpg"

    def test_cleanup_on_start_keeps_every_photo_of_a_wine(self, client, save, store):
        save(self.IMAGES)
        store("orphan.jpg")
        old = time.time() - 48 * 3600
        for name in os.listdir(wine_app.UPLOAD_DIR):
            os.utime(os.path.join(wine_app.UPLOAD_DIR, name), (old, old))
        wine_app.cleanup_orphan_uploads()
        assert sorted(os.listdir(wine_app.UPLOAD_DIR)) == ["b.jpg", "f.jpg", "g.jpg"]


class TestAiPhoto:
    @patch("app.load_options", return_value={"ai_provider": "openai", "openai_api_key": "k"})
    def test_enrichment_reads_the_front_label(self, _opts, client, save):
        wine = save(gallery(("b.jpg", "bottle"), ("f.jpg", "front"))).get_json()["wine"]
        with patch("app._load_image_b64", return_value=("x", "image/jpeg")) as load, \
                patch("app._analyze_wine_from_context", return_value={}):
            client.post(f"/api/enrich-wine/{wine['id']}", headers=AJAX)
        load.assert_called_once_with("f.jpg")


# ── Backups ───────────────────────────────────────────────────────────────────

class TestBackup:
    IMAGES = gallery(("f.jpg", "front"), ("g.jpg", "generic", True), ("r.jpg", "back"))

    def _import(self, client, data, strategy="overwrite", name="b.zip"):
        preview = client.post("/import/preview", data={"file": (io.BytesIO(data), name)},
                              content_type="multipart/form-data").get_json()
        assert preview["ok"], preview
        result = client.post("/import/commit", json={"token": preview["token"], "strategy": strategy})
        return result.get_json()

    def _zip(self, wine, *files):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("manifest.json", json.dumps({"schema_version": 1}))
            zf.writestr("wines.json", json.dumps([{"id": 1, "name": "Barolo", "quantity": 1, **wine}]))
            for name in files:
                zf.writestr(f"images/{name}", photo_bytes())
        return buf.getvalue()

    def _wine(self, client, wine_id=1):
        return client.get(f"/api/wine/{wine_id}").get_json()["wine"]

    def test_roundtrip_restores_every_photo(self, client, db, save):
        save(self.IMAGES)
        data = client.get("/export").data
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            photos = sorted(n for n in zf.namelist() if n.startswith("images/"))
            assert photos == ["images/f.jpg", "images/g.jpg", "images/r.jpg"]
            assert json.loads(zf.read("manifest.json"))["schema_version"] == 1
            assert "g.jpg" in zf.read("wines.csv").decode()

        db.execute("DELETE FROM wines")
        db.commit()
        for image in self.IMAGES:
            os.remove(os.path.join(wine_app.UPLOAD_DIR, image["file"]))

        self._import(client, data, "skip")
        wine = self._wine(client, db.execute("SELECT id FROM wines").fetchone()[0])
        assert wine["images"] == self.IMAGES
        assert wine["image"] == "g.jpg"
        assert all(on_disk(i["file"]) for i in self.IMAGES)

    def test_overwrite_takes_the_gallery_of_the_backup(self, client, save):
        wine = save(self.IMAGES).get_json()["wine"]
        data = client.get("/export").data
        save(gallery(("later.jpg", "bottle")), wine["id"])
        self._import(client, data)
        assert self._wine(client)["images"] == self.IMAGES

    def test_backup_from_before_the_gallery(self, client):
        self._import(client, self._zip({"image": "old.jpg"}, "old.jpg"))
        wine = self._wine(client)
        assert wine["images"] == gallery(("old.jpg", "generic"))
        assert wine["image"] == "old.jpg"

    def test_overwrite_with_an_older_backup_keeps_the_existing_photos(self, client, save):
        save(gallery(("g.jpg", "generic"), ("r.jpg", "back")))
        self._import(client, self._zip({"image": "old.jpg", "notes": "From backup"}, "old.jpg"))
        wine = self._wine(client)
        assert wine["notes"] == "From backup"
        assert wine["images"] == gallery(("old.jpg", "generic"), ("g.jpg", "generic"), ("r.jpg", "back"))

    def test_older_backup_does_not_reset_the_kind_of_a_known_photo(self, client, save):
        save(self.IMAGES)
        self._import(client, self._zip({"image": "f.jpg"}, "f.jpg"))
        assert self._wine(client)["images"] == self.IMAGES

    def test_older_backup_does_not_exceed_the_limit(self, client, save):
        full = gallery(*[(f"{n}.jpg", "generic") for n in range(MAX_IMAGES)])
        save(full)
        self._import(client, self._zip({"image": "old.jpg"}, "old.jpg"))
        assert self._wine(client)["images"] == full

    def test_csv_overwrite_keeps_the_photos(self, client, save):
        save(self.IMAGES)
        self._import(client, b"name,notes\nBarolo,From CSV\n", name="w.csv")
        wine = self._wine(client)
        assert wine["notes"] == "From CSV"
        assert wine["images"] == self.IMAGES

    def test_damaged_gallery_is_reduced_to_valid_photos(self, client):
        entries = [{"file": "../../wine.db", "kind": "front"}, {"file": "ok.jpg", "kind": "nonsense"}]
        entries += [{"file": f"{n}.jpg", "kind": "back"} for n in range(12)]
        data = self._zip({"image": "0.jpg", "images": json.dumps(entries)}, "ok.jpg")
        wine = export_import.parse_import_file(data)["wines"][0]
        images = json.loads(wine["images"])
        assert len(images) == MAX_IMAGES
        assert images[0] == {"file": "ok.jpg", "kind": "generic"}
        assert wine["image"] == "0.jpg"

    @pytest.mark.parametrize("value", ["{broken", [], {}, ["x"], 7])
    def test_unreadable_gallery_still_imports_the_wine(self, client, value):
        self._import(client, self._zip({"image": "a.jpg", "images": value}, "a.jpg"))
        assert self._wine(client)["images"] == gallery(("a.jpg", "generic"))


# ── Pages ─────────────────────────────────────────────────────────────────────

class TestPages:
    def test_only_full_bottle_covers_are_shown_uncropped(self, client, save):
        save(gallery(("f.jpg", "front"), ("b.jpg", "bottle")), name="Bottle")
        save(gallery(("f2.jpg", "front", True), ("b2.jpg", "bottle")), name="Label")
        cards = client.get("/").data.decode().split('data-name="')[1:]
        uncropped = {card.split('"')[0]: "is-bottle" in card.split("card-body")[0] for card in cards}
        assert uncropped == {"Bottle": True, "Label": False}

    def test_edit_modal_offers_every_kind_and_the_limit(self, client):
        page = client.get("/").data.decode()
        for kind in ("bottle", "front", "back", "generic"):
            assert f'<option value="{kind}">{wine_app.T["photo_kind_" + kind]}</option>' in page
        assert f"var MAX_PHOTOS = {MAX_IMAGES};" in page
