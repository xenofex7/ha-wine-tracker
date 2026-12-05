"""
Tests for Flask routes - CRUD operations on wines.
All requests use AJAX headers to get JSON responses.
"""
import io
import json
import os
import re
import sys

from datetime import datetime, timedelta
from unittest.mock import patch

import pytest

APP_DIR = os.path.join(os.path.dirname(__file__), "..", "app")
sys.path.insert(0, APP_DIR)

AJAX = {"X-Requested-With": "XMLHttpRequest"}


# ── GET / (index) ─────────────────────────────────────────────────────────────

class TestIndex:
    def test_index_loads(self, client):
        resp = client.get("/")
        assert resp.status_code == 200

    def test_index_contains_wine_tracker(self, client):
        resp = client.get("/")
        assert b"Wine Tracker" in resp.data or b"wine" in resp.data.lower()

    def test_search_filter(self, client, sample_wine):
        resp = client.get("/?q=Château")
        assert resp.status_code == 200
        assert b"teau Test" in resp.data

    def test_search_no_results(self, client, sample_wine):
        resp = client.get("/?q=NonexistentWine12345")
        assert resp.status_code == 200

    def test_edit_param_loads(self, client, sample_wine):
        """Index with ?edit=ID should load successfully (JS opens modal client-side)."""
        wine_id = sample_wine["wine"]["id"]
        resp = client.get(f"/?edit={wine_id}")
        assert resp.status_code == 200
        # The wine card should be present for JS to find
        assert str(wine_id).encode() in resp.data

    def test_view_modal_opens_in_place(self, client, sample_wine):
        """View modal JS (openViewModal) should be present on index page."""
        resp = client.get("/")
        assert b'openViewModal' in resp.data

    def test_advanced_filter_modal_rendered(self, client, sample_wine):
        """Advanced filter modal markup and its JS bundle should be on the page."""
        resp = client.get("/")
        assert b'id="advancedFilterModal"' in resp.data
        assert b'filter-advanced.js' in resp.data
        # Popover entry point is present so users can reach the modal
        assert b'openAdvancedFilter' in resp.data
        # Settings toggle for the "advanced-as-default" preference
        assert b'advancedFilterDefaultToggle' in resp.data

    def test_filter_preset_name_dialog_rendered(self, client, sample_wine):
        """Inline name-prompt dialog must be present.

        Regression test: window.prompt() is silently blocked in the HA Ingress
        iframe on iOS Safari, so the Save / Save-as-new flow needs an in-page
        dialog instead. Without this markup, tapping "Save preset" on mobile
        does nothing.
        """
        resp = client.get("/")
        assert b'id="advFilterNameDialog"' in resp.data
        assert b'id="advFilterNameInput"' in resp.data
        # The JS-exposed handlers wired to the dialog's buttons:
        assert b'AdvancedFilter.closeNameDialog' in resp.data
        assert b'AdvancedFilter.confirmNameDialog' in resp.data

    def test_type_filter(self, client, sample_wine):
        resp = client.get("/?type=Rotwein")
        assert resp.status_code == 200

    def test_drink_window_filter_labels_rendered(self, client, sample_wine):
        """Drink-window filter radios must render their translated labels.

        Regression test for a bug where {{ t.filter_all }}, {{ t.filter_dw_in }}
        and {{ t.filter_dw_last }} had lost their `t.` prefix, causing the
        labels to render as empty strings and leaving only the counts visible
        in the filter dropdown.
        """
        resp = client.get("/")
        html = resp.data.decode()
        # Default language is German; the three labels:
        assert "Im Trinkfenster" in html
        assert "Letztes Jahr" in html
        # And the one that was always correct (sanity check):
        assert "Ausserhalb" in html
        # The buggy raw Jinja variable names must NOT leak into the output:
        assert "{{ filter_all }}" not in html
        assert "{{ filter_dw_in }}" not in html
        assert "{{ filter_dw_last }}" not in html

    def test_about_section_with_version(self, client):
        """Settings modal should contain About section with app version."""
        import app as wine_app
        resp = client.get("/")
        html = resp.data.decode()
        assert f"v{wine_app.APP_VERSION}" in html
        assert "settings_about" in html or "Über" in html

    def test_view_modal_present(self, client):
        """Index page should contain the viewModal overlay."""
        resp = client.get("/")
        assert b'id="viewModal"' in resp.data

    def test_card_body_calls_view(self, client, sample_wine):
        """Card body onclick should call viewFromCard."""
        resp = client.get("/")
        assert b'viewFromCard(this)' in resp.data

    def test_pencil_still_calls_edit(self, client, sample_wine):
        """Pencil button should still call editFromCard."""
        resp = client.get("/")
        assert b'editFromCard(this)' in resp.data

    def test_hide_empty_bottles(self, client):
        """show_empty=0 should hide wines with quantity=0."""
        # Add a wine with quantity 0
        client.post("/add", data={"name": "Empty Wine", "quantity": "0"}, headers=AJAX)
        client.post("/add", data={"name": "Full Wine", "quantity": "5"}, headers=AJAX)
        resp = client.get("/?show_empty=0")
        assert b"Full Wine" in resp.data
        assert b"Empty Wine" not in resp.data

    def test_view_toggle_buttons_present(self, client):
        """Settings modal should contain view mode radio buttons for all 4 view modes."""
        resp = client.get("/")
        html = resp.data.decode()
        assert 'view-mode-radios' in html
        assert 'value="cards"' in html
        assert 'value="list"' in html
        assert 'value="grid"' in html
        assert 'value="table"' in html
        assert 'lucide-layout-grid' in html
        assert 'lucide-list' in html
        assert 'lucide-grid-3x3' in html
        assert 'lucide-table' in html

    def test_view_mode_js_functions_present(self, client):
        """Index page should contain JS functions for view mode switching."""
        resp = client.get("/")
        html = resp.data.decode()
        assert 'setViewMode' in html
        assert 'renderTableView' in html
        assert 'wineViewMode' in html

    def test_wine_grid_has_view_class(self, client):
        """Wine grid container should have view-cards class and id."""
        resp = client.get("/")
        html = resp.data.decode()
        assert 'id="wineGrid"' in html
        assert 'view-cards' in html


# ── POST /add ─────────────────────────────────────────────────────────────────

class TestAddWine:
    def test_add_wine_ajax(self, client):
        resp = client.post(
            "/add",
            data={"name": "Testvin", "year": "2021", "type": "Weisswein", "quantity": "2"},
            headers=AJAX,
        )
        data = json.loads(resp.data)
        assert data["ok"] is True
        assert data["wine"]["name"] == "Testvin"
        assert data["wine"]["year"] == 2021
        assert data["wine"]["type"] == "Weisswein"
        assert data["wine"]["quantity"] == 2

    def test_add_wine_redirect(self, client):
        """Non-AJAX add should redirect."""
        resp = client.post(
            "/add",
            data={"name": "Redirect Wine", "quantity": "1"},
        )
        assert resp.status_code == 302

    def test_add_wine_minimal(self, client):
        """Only name is required."""
        resp = client.post("/add", data={"name": "Minimal"}, headers=AJAX)
        data = json.loads(resp.data)
        assert data["ok"] is True
        assert data["wine"]["name"] == "Minimal"
        assert data["wine"]["quantity"] == 1  # default

    def test_add_wine_with_price(self, client):
        resp = client.post(
            "/add",
            data={"name": "Priced Wine", "price": "49.50"},
            headers=AJAX,
        )
        data = json.loads(resp.data)
        assert data["wine"]["price"] == 49.50

    def test_add_wine_with_bottle_format(self, client):
        resp = client.post(
            "/add",
            data={"name": "Magnum", "bottle_format": "1.5", "quantity": "1"},
            headers=AJAX,
        )
        data = json.loads(resp.data)
        assert data["wine"]["bottle_format"] == 1.5

    def test_add_wine_default_bottle_format(self, client):
        resp = client.post(
            "/add",
            data={"name": "Standard Bottle"},
            headers=AJAX,
        )
        data = json.loads(resp.data)
        assert data["wine"]["bottle_format"] == 0.75

    def test_add_wine_with_vivino_id(self, client):
        resp = client.post(
            "/add",
            data={"name": "Vivino Wine", "vivino_id": "12345"},
            headers=AJAX,
        )
        data = json.loads(resp.data)
        assert data["wine"]["vivino_id"] == 12345

    def test_add_wine_updates_stats(self, client):
        resp = client.post(
            "/add",
            data={"name": "Stats Wine", "quantity": "5"},
            headers=AJAX,
        )
        data = json.loads(resp.data)
        assert data["stats"]["total"] == 5

    def test_add_wine_with_image(self, client, upload_dir):
        """Upload a fake image file."""
        fake_image = (io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100), "label.png")
        resp = client.post(
            "/add",
            data={"name": "Photo Wine", "image": fake_image},
            headers=AJAX,
            content_type="multipart/form-data",
        )
        data = json.loads(resp.data)
        assert data["ok"] is True
        assert data["wine"]["image"] is not None
        assert data["wine"]["image"].endswith(".png")
        # File should exist on disk
        assert os.path.isfile(os.path.join(upload_dir, data["wine"]["image"]))

    def test_add_wine_ai_image_adopted(self, client, upload_dir):
        """A bare ai_image filename already in the upload dir is adopted."""
        fname = "aabbccdd.jpg"
        with open(os.path.join(upload_dir, fname), "wb") as f:
            f.write(b"fake")
        resp = client.post(
            "/add", data={"name": "AI Wine", "ai_image": fname}, headers=AJAX
        )
        data = json.loads(resp.data)
        assert data["wine"]["image"] == fname

    def test_add_wine_ai_image_path_traversal_rejected(self, client):
        """ai_image with path components must not be adopted (would later
        end up in os.remove when the image is replaced or deleted)."""
        import app as wine_app
        outside = os.path.join(wine_app.DATA_DIR, "evil.jpg")
        with open(outside, "wb") as f:
            f.write(b"fake")
        resp = client.post(
            "/add", data={"name": "Evil Wine", "ai_image": "../evil.jpg"}, headers=AJAX
        )
        data = json.loads(resp.data)
        assert data["wine"]["image"] is None
        assert os.path.isfile(outside)


# ── POST /edit/<id> ───────────────────────────────────────────────────────────

class TestEditWine:
    def test_edit_wine(self, client, sample_wine):
        wine_id = sample_wine["wine"]["id"]
        resp = client.post(
            f"/edit/{wine_id}",
            data={
                "name": "Château Edited",
                "year": "2021",
                "type": "Weisswein",
                "quantity": "10",
                "rating": "5",
                "region": "Loire, FR",
                "notes": "Updated",
                "grape": "Chardonnay",
                "bottle_format": "1.5",
            },
            headers=AJAX,
        )
        data = json.loads(resp.data)
        assert data["ok"] is True
        assert data["wine"]["name"] == "Château Edited"
        assert data["wine"]["year"] == 2021
        assert data["wine"]["type"] == "Weisswein"
        assert data["wine"]["quantity"] == 10
        assert data["wine"]["rating"] == 5
        assert data["wine"]["grape"] == "Chardonnay"
        assert data["wine"]["bottle_format"] == 1.5

    def test_edit_ai_image_path_traversal_rejected(self, client, sample_wine):
        """ai_image with path components must not be adopted on edit."""
        import app as wine_app
        wine_id = sample_wine["wine"]["id"]
        outside = os.path.join(wine_app.DATA_DIR, "evil.jpg")
        with open(outside, "wb") as f:
            f.write(b"fake")
        resp = client.post(
            f"/edit/{wine_id}",
            data={"name": "Still Safe", "quantity": "3", "ai_image": "../evil.jpg"},
            headers=AJAX,
        )
        data = json.loads(resp.data)
        assert data["wine"]["image"] is None
        assert os.path.isfile(outside)

    def test_edit_nonexistent_wine(self, client):
        resp = client.post(
            "/edit/99999",
            data={"name": "Ghost"},
            headers=AJAX,
        )
        # Should redirect (wine not found)
        assert resp.status_code == 302

    def test_edit_preserves_enrichment_on_minimal_form(self, client, sample_wine):
        """Minimal FormData (as sent by the quantity +/- buttons) must not wipe
        maturity_data, taste_profile or food_pairings."""
        wine_id = sample_wine["wine"]["id"]
        # First, seed enrichment via a full form submission (edit modal style)
        client.post(
            f"/edit/{wine_id}",
            data={
                "name": "Château Test",
                "year": "2020",
                "type": "Rotwein",
                "region": "Bordeaux",
                "quantity": "3",
                "rating": "4",
                "notes": "",
                "grape": "Merlot",
                "bottle_format": "0.75",
                "maturity_data": '{"youth":[2020,2022],"maturity":[2022,2025],"peak":[2025,2028],"decline":[2028,2032]}',
                "taste_profile": '{"body":4,"tannin":3,"acidity":3,"sweetness":1}',
                "food_pairings": '["Steak","Cheese"]',
            },
            headers=AJAX,
        )
        # Sanity check
        row = client.get(f"/api/wine/{wine_id}").get_json()
        assert row["wine"]["maturity_data"]["peak"] == [2025, 2028]
        assert row["wine"]["taste_profile"]["body"] == 4
        assert row["wine"]["food_pairings"] == ["Steak", "Cheese"]

        # Now simulate a quantity +1 click - minimal FormData without the
        # enrichment fields (as built by changeQty in index.html).
        resp = client.post(
            f"/edit/{wine_id}",
            data={
                "name": "Château Test",
                "year": "2020",
                "type": "Rotwein",
                "region": "Bordeaux",
                "quantity": "4",
                "rating": "4",
                "notes": "",
                "grape": "Merlot",
                "bottle_format": "0.75",
            },
            headers=AJAX,
        )
        assert resp.status_code == 200
        row = client.get(f"/api/wine/{wine_id}").get_json()
        w = row["wine"]
        # Quantity was updated
        assert w["quantity"] == 4
        # Enrichment MUST still be there
        assert w["maturity_data"]["peak"] == [2025, 2028]
        assert w["taste_profile"]["body"] == 4
        assert w["food_pairings"] == ["Steak", "Cheese"]

    def test_edit_explicit_empty_clears_enrichment(self, client, sample_wine):
        """When the edit modal explicitly submits empty enrichment hidden
        inputs, the values should be cleared (explicit intent)."""
        wine_id = sample_wine["wine"]["id"]
        # Seed enrichment
        client.post(
            f"/edit/{wine_id}",
            data={
                "name": "Château Test",
                "type": "Rotwein",
                "quantity": "3",
                "maturity_data": '{"youth":[2020,2022],"maturity":[2022,2025],"peak":[2025,2028],"decline":[2028,2032]}',
                "taste_profile": '{"body":4,"tannin":3,"acidity":3,"sweetness":1}',
                "food_pairings": '["Steak"]',
            },
            headers=AJAX,
        )
        # Now submit with explicit empty strings (edit modal default)
        client.post(
            f"/edit/{wine_id}",
            data={
                "name": "Château Test",
                "type": "Rotwein",
                "quantity": "3",
                "maturity_data": "",
                "taste_profile": "",
                "food_pairings": "",
            },
            headers=AJAX,
        )
        row = client.get(f"/api/wine/{wine_id}").get_json()
        assert row["wine"]["maturity_data"] is None
        assert row["wine"]["taste_profile"] is None
        assert row["wine"]["food_pairings"] is None

    def test_edit_updates_stats(self, client, sample_wine):
        wine_id = sample_wine["wine"]["id"]
        resp = client.post(
            f"/edit/{wine_id}",
            data={"name": "Stats Edit", "quantity": "20"},
            headers=AJAX,
        )
        data = json.loads(resp.data)
        assert data["stats"]["total"] == 20

    def test_edit_delete_image(self, client, upload_dir):
        """Editing with delete_image=1 should remove the image."""
        # First add wine with image
        fake_image = (io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100), "label.png")
        resp = client.post(
            "/add",
            data={"name": "Delete Image Wine", "image": fake_image},
            headers=AJAX,
            content_type="multipart/form-data",
        )
        wine = json.loads(resp.data)["wine"]
        assert wine["image"] is not None
        img_path = os.path.join(upload_dir, wine["image"])
        assert os.path.isfile(img_path)

        # Now edit with delete_image
        resp = client.post(
            f"/edit/{wine['id']}",
            data={"name": "Delete Image Wine", "delete_image": "1"},
            headers=AJAX,
        )
        data = json.loads(resp.data)
        assert data["wine"]["image"] is None
        assert not os.path.isfile(img_path)


# ── POST /duplicate/<id> ─────────────────────────────────────────────────────

class TestDuplicateWine:
    def test_duplicate_wine(self, client, sample_wine):
        wine_id = sample_wine["wine"]["id"]
        resp = client.post(
            f"/duplicate/{wine_id}",
            data={"new_year": "2021", "quantity": "6"},
            headers=AJAX,
        )
        data = json.loads(resp.data)
        assert data["ok"] is True
        new_wine = data["wine"]
        assert new_wine["name"] == "Château Test"
        assert new_wine["year"] == 2021  # changed
        assert new_wine["quantity"] == 6  # changed
        assert new_wine["region"] == "Bordeaux, FR"  # copied
        assert new_wine["grape"] == "Merlot"  # copied
        assert new_wine["id"] != wine_id  # new ID

    def test_duplicate_nonexistent_wine(self, client):
        resp = client.post("/duplicate/99999", data={}, headers=AJAX)
        assert resp.status_code == 302

    def test_duplicate_preserves_bottle_format(self, client):
        """Duplicated wine should keep the bottle format."""
        # Add magnum
        resp = client.post(
            "/add",
            data={"name": "Magnum", "bottle_format": "1.5", "quantity": "1"},
            headers=AJAX,
        )
        wine_id = json.loads(resp.data)["wine"]["id"]

        # Duplicate
        resp = client.post(f"/duplicate/{wine_id}", data={}, headers=AJAX)
        data = json.loads(resp.data)
        assert data["wine"]["bottle_format"] == 1.5


# ── POST /delete/<id> ────────────────────────────────────────────────────────

class TestDeleteWine:
    def test_delete_wine(self, client, sample_wine):
        wine_id = sample_wine["wine"]["id"]
        resp = client.post(f"/delete/{wine_id}", headers=AJAX)
        data = json.loads(resp.data)
        assert data["ok"] is True
        assert data["deleted"] == wine_id
        assert data["stats"]["total"] == 0

    def test_delete_nonexistent_wine(self, client):
        resp = client.post("/delete/99999", headers=AJAX)
        data = json.loads(resp.data)
        assert data["ok"] is True  # Still returns ok (idempotent)

    def test_delete_keeps_image_for_undo(self, client, upload_dir):
        """Deleting a wine keeps its image so the deletion can be undone;
        orphaned files are reclaimed by cleanup_orphan_uploads() on start."""
        fake_image = (io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100), "label.png")
        resp = client.post(
            "/add",
            data={"name": "Delete Me", "image": fake_image},
            headers=AJAX,
            content_type="multipart/form-data",
        )
        wine = json.loads(resp.data)["wine"]
        img_path = os.path.join(upload_dir, wine["image"])
        assert os.path.isfile(img_path)

        client.post(f"/delete/{wine['id']}", headers=AJAX)
        assert os.path.isfile(img_path)


# ── GET /stats ────────────────────────────────────────────────────────────────

def _stat_card(html, title):
    return html.split(title, 1)[1].split('class="stat-card', 1)[0]


class TestStatsPage:
    def test_stats_loads_empty(self, client):
        resp = client.get("/stats")
        assert resp.status_code == 200

    def test_stats_with_data(self, client, sample_wine):
        resp = client.get("/stats")
        assert resp.status_code == 200
        # Should contain stat labels
        assert b"Rotwein" in resp.data or b"Red" in resp.data

    def _tiles(self, client):
        html = client.get("/stats").data.decode()
        tiles = html.split('class="highlights"', 1)[1].split('class="stat-grid"', 1)[0]
        return re.findall(r'big-number">([^<]+)</div>\s*<div class="label">([^<]+)<', tiles)

    def test_stats_tiles_show_bottles_wines_ready_and_value(self, client):
        self._add_drink_window_wines(client)
        client.post("/add", data={"name": "Priced", "quantity": "1", "price": "40"}, headers=AJAX)
        assert self._tiles(client) == [
            ("16", "Flaschen gesamt"),
            ("6", "Verschiedene Weine"),
            ("4", "Flaschen trinkreif"),
            ("40", "CHF Gesamtwert"),
        ]

    def test_stats_tiles_skip_ready_and_value_without_data(self, client):
        client.post("/add", data={"name": "Bare", "quantity": "2"}, headers=AJAX)
        assert self._tiles(client) == [("2", "Flaschen gesamt"), ("1", "Wein")]

    def test_stats_sections_follow_the_reading_order(self, client, sample_wine):
        client.post("/add", data={"name": "Bare", "quantity": "2"}, headers=AJAX)
        html = client.get("/stats").data.decode()
        markers = ['class="highlights"', 'id="globeCanvas"', 'class="status-bar"', 'class="dw-chart"',
                   'class="stock-chart-svg"', 'class="stat-card donut-card"', 'class="bar-list"',
                   'class="missing-item"']
        positions = [html.index(marker) for marker in markers]
        assert positions == sorted(positions)

    def test_stats_tooltip_data_contains_wine_id(self, client, sample_wine):
        """WINE_DATA in stats page should include wine IDs for clickable tooltips."""
        wine_id = sample_wine["wine"]["id"]
        resp = client.get("/stats")
        html = resp.data.decode()

        # wines_by_type should contain the wine ID
        assert f'"id": {wine_id}' in html or f'"id":{wine_id}' in html

    def test_stats_tooltip_links_to_edit(self, client, sample_wine):
        """Tooltip items should open the shared view modal inline."""
        resp = client.get("/stats")
        html = resp.data.decode()
        # The JS template builds <a href="#" onclick="openWineById(ID); return false;" class="chart-tooltip-item">
        assert "openWineById(" in html
        assert "chart-tooltip-item" in html

    def test_stats_editwine_opens_view_modal(self, client, sample_wine):
        """Stats wine links should open the view modal in-place (markup present)."""
        resp = client.get("/stats")
        html = resp.data.decode()
        assert "openWineById(" in html
        assert 'id="viewModal"' in html

    def test_stats_has_lightbox(self, client, sample_wine):
        """Stats page should contain the lightbox overlay for wine image viewing."""
        resp = client.get("/stats")
        html = resp.data.decode()
        assert 'id="lightbox"' in html
        assert "closeLightbox()" in html

    def test_stats_no_from_stats_links(self, client, sample_wine):
        """Stats page should not contain from=stats links (edit is inline now)."""
        resp = client.get("/stats")
        html = resp.data.decode()
        assert "from=stats" not in html

    def test_stats_has_edit_modal(self, client, sample_wine):
        """Stats page should contain the inline wine edit modal."""
        resp = client.get("/stats")
        html = resp.data.decode()
        assert 'id="wineModal"' in html
        assert 'id="wineForm"' in html

    def test_stats_stock_chart_with_timeline(self, client, sample_wine, db):
        """Stats page should include stock chart data when timeline entries exist."""
        resp = client.get("/stats")
        html = resp.data.decode()
        # sample_wine creates a timeline entry via /add, so the chart should render
        assert "stock-chart-svg" in html
        assert "Bestandsverlauf" in html  # translated title (de)

    def test_stats_stock_chart_shows_correct_stock(self, client, db):
        """Stock chart final value should match current total bottles."""
        client.post("/add", data={"name": "Wine A", "quantity": "5"}, headers=AJAX)
        client.post("/add", data={"name": "Wine B", "quantity": "3"}, headers=AJAX)
        resp = client.get("/stats")
        html = resp.data.decode()
        # Current stock is 8, chart should contain data-stock="8"
        assert 'data-stock="8"' in html

    def test_stats_stock_chart_empty_db(self, client):
        """Stats page with no wines should not render stock chart."""
        resp = client.get("/stats")
        html = resp.data.decode()
        assert "stock-chart-svg" not in html

    def test_stats_stock_chart_tracks_consumption(self, client, db):
        """Stock chart should reflect consumption changes."""
        # Add wine with qty=10
        resp = client.post("/add", data={"name": "Consumed Wine", "quantity": "10"}, headers=AJAX)
        import json
        wine_id = json.loads(resp.data)["wine"]["id"]
        # Consume 4 bottles via edit
        client.post(f"/edit/{wine_id}", data={
            "name": "Consumed Wine", "quantity": "6",
        }, headers=AJAX)
        resp = client.get("/stats")
        html = resp.data.decode()
        # Final stock should be 6
        assert 'data-stock="6"' in html

    def test_stats_counts_only_wines_in_stock(self, client):
        client.post("/add", data={
            "name": "Leere Flasche", "quantity": "0", "type": "Weisswein", "region": "Wallis, CH",
            "price": "5", "rating": "5",
        }, headers=AJAX)
        client.post("/add", data={
            "name": "Voller Keller", "quantity": "2", "type": "Rotwein", "region": "Bordeaux, FR",
            "price": "20", "rating": "3",
        }, headers=AJAX)
        html = client.get("/stats").data.decode()

        assert re.search(r'big-number">1</div>\s*<div class="label">Wein</div>', html)
        assert 'data-key="Rotwein"' in html
        assert 'data-key="Weisswein"' not in html
        assert 'data-key="Bordeaux, FR"' in html
        assert 'data-key="Wallis, CH"' not in html
        assert "Leere Flasche" not in _stat_card(html, "Beste Bewertungen")
        prices = _stat_card(html, "Preisübersicht")
        assert "Leere Flasche" not in prices
        assert "CHF 5.00" not in prices

    def test_stats_keeps_the_page_when_every_wine_is_out_of_stock(self, client):
        client.post("/add", data={"name": "Leere Flasche", "quantity": "0"}, headers=AJAX)
        html = client.get("/stats").data.decode()
        assert "empty-state" not in html
        assert 'class="highlights"' in html

    def test_stats_region_share_is_measured_against_all_bottles(self, client):
        client.post("/add", data={"name": "Big", "quantity": "2", "region": "Region 0"}, headers=AJAX)
        for i in range(1, 9):
            client.post("/add", data={"name": f"Small {i}", "quantity": "1", "region": f"Region {i}"}, headers=AJAX)
        regions = _stat_card(client.get("/stats").data.decode(), "Top Regionen")
        assert '<div class="bar-value">20%</div>' in regions
        assert "25%" not in regions

    def test_stats_total_value_groups_thousands(self, client):
        client.post("/add", data={"name": "Pricey", "quantity": "100", "price": "125"}, headers=AJAX)
        html = client.get("/stats").data.decode()
        assert "12&#39;500" in html

    def test_stats_stock_chart_separates_removed_from_consumed(self, client):
        client.post("/add", data={"name": "Kept", "quantity": "5"}, headers=AJAX)
        resp = client.post("/add", data={"name": "Deleted", "quantity": "3"}, headers=AJAX)
        client.post(f"/delete/{json.loads(resp.data)['wine']['id']}", headers=AJAX)
        html = client.get("/stats").data.decode()
        assert 'data-consumed="0" data-removed="3"' in html
        assert "T_REMOVED" in html

    def test_stats_stock_chart_covers_six_months_with_aligned_labels(self, client, sample_wine):
        html = client.get("/stats").data.decode()
        assert html.count('class="stock-hover-target"') == 6
        labels = html.split('class="stock-chart-labels"', 1)[1].split("</div>", 1)[0]
        assert re.findall(r'left: ([\d.]+)%', labels) == ["10.0", "27.5", "45.0", "62.5", "80.0", "97.5"]

    def test_stats_value_names_how_many_bottles_have_a_price(self, client):
        client.post("/add", data={"name": "Everyday", "quantity": "3", "price": "10"}, headers=AJAX)
        client.post("/add", data={"name": "Treasure", "quantity": "1", "price": "50"}, headers=AJAX)
        client.post("/add", data={"name": "Gift", "quantity": "2"}, headers=AJAX)
        html = client.get("/stats").data.decode()

        tiles = html.split('class="highlights"', 1)[1].split('class="stat-card', 1)[0]
        assert '<div class="note">4 von 6 Flaschen mit Preis</div>' in tiles
        prices = _stat_card(html, "Preisübersicht")
        assert "4 von 6 Flaschen mit Preis" in prices
        assert "CHF 20.00" in prices
        assert "CHF 30.00" not in prices

    def test_stats_value_has_no_coverage_note_when_every_bottle_has_a_price(self, client):
        client.post("/add", data={"name": "Everyday", "quantity": "3", "price": "10"}, headers=AJAX)
        html = client.get("/stats").data.decode()
        assert 'class="note"' not in html
        assert "Günstigster Wein" not in _stat_card(html, "Preisübersicht")

    def _add_drink_window_wines(self, client):
        year = datetime.now().year
        wines = [
            ("Future", 4, year + 2, year + 8),
            ("Ready", 3, year - 3, year + 5),
            ("Last chance", 1, year - 5, year),
            ("Overdue", 2, year - 9, year - 1),
            ("Unknown", 5, "", ""),
        ]
        for name, quantity, drink_from, drink_until in wines:
            client.post("/add", data={
                "name": name, "quantity": str(quantity),
                "drink_from": str(drink_from), "drink_until": str(drink_until),
            }, headers=AJAX)
        return year

    def test_stats_drinking_status_counts_bottles(self, client):
        self._add_drink_window_wines(client)
        card = _stat_card(client.get("/stats").data.decode(), "Flaschen nach Trinkreife")
        counts = dict(re.findall(
            r'donut-legend-label">([^<]+)</span>\s*<span class="donut-legend-value">(\d+)<', card))
        assert counts == {
            "Vorbei": "2", "Letzte Chance": "1", "Im Fenster": "3", "Noch nicht": "4",
            "Ohne Trinkfenster": "5",
        }
        assert re.findall(r'status-seg status-(\w+)', card) == ["past", "last", "in", "future"]

    def test_stats_drinking_status_hidden_without_drink_windows(self, client):
        client.post("/add", data={"name": "Unknown", "quantity": "5"}, headers=AJAX)
        html = client.get("/stats").data.decode()
        assert 'class="status-bar"' not in html
        assert 'class="wine-meta"' not in html

    def test_stats_open_first_lists_the_earliest_window_ends(self, client):
        year = self._add_drink_window_wines(client)
        card = _stat_card(client.get("/stats").data.decode(), "Zuerst öffnen")
        assert re.findall(r'wine-name">([^<]+)<', card) == ["Overdue", "Last chance", "Ready"]
        assert f"bis {year - 1}" in card
        assert "Future" not in card

    def test_stats_list_markers_explain_themselves_on_hover(self, client):
        client.post("/add", data={
            "name": "Marked", "quantity": "1", "type": "Rotwein", "rating": "4",
            "drink_until": str(datetime.now().year),
        }, headers=AJAX)
        html = client.get("/stats").data.decode()
        open_first = _stat_card(html, "Zuerst öffnen")
        assert '<span class="type-corner type-rotwein" title="Rotwein"></span>' in open_first
        assert '<span class="donut-dot status-last" title="Letzte Chance"></span>' in open_first
        assert 'class="type-corner type-rotwein" title="Rotwein"' in _stat_card(html, "Beste Bewertungen")

    def test_stats_drinking_status_tooltip_lists_the_wines(self, client):
        self._add_drink_window_wines(client)
        html = client.get("/stats").data.decode()
        by_status = json.loads(re.search(r"byStatus: (\{.*\})", html).group(1))
        assert [w["n"] for w in by_status["past"]] == ["Overdue"]
        assert [w["n"] for w in by_status["future"]] == ["Future"]

    def _drink_window_columns(self, client):
        html = client.get("/stats").data.decode()
        chart = html.split('class="dw-chart"', 1)[1].split('class="dw-legend"', 1)[0]
        columns = []
        for column in chart.split('class="dw-bar-col')[1:]:
            label = re.search(r'dw-bar-label">\s*(?:<span[^>]*>[^<]*</span>\s*<span[^>]*>)?([^<\s]+)', column).group(1)
            total = re.search(r'dw-bar-total">(\d+)<', column)
            columns.append((label, int(total.group(1)) if total else 0))
        return columns

    def test_stats_drink_window_chart_starts_in_the_current_year(self, client):
        year = datetime.now().year
        client.post("/add", data={
            "name": "Open window", "quantity": "2",
            "drink_from": str(year - 5), "drink_until": str(year + 2),
        }, headers=AJAX)
        client.post("/add", data={
            "name": "No start", "quantity": "1", "drink_until": str(year + 1),
        }, headers=AJAX)
        client.post("/add", data={
            "name": "Overdue", "quantity": "4",
            "drink_from": str(year - 9), "drink_until": str(year - 1),
        }, headers=AJAX)
        assert self._drink_window_columns(client) == [
            (str(year), 3), (str(year + 1), 3), (str(year + 2), 2),
        ]

    def test_stats_drink_window_chart_collects_late_years_in_one_column(self, client):
        year = datetime.now().year
        client.post("/add", data={
            "name": "Long keeper", "quantity": "2",
            "drink_from": str(year), "drink_until": str(year + 20),
        }, headers=AJAX)
        client.post("/add", data={
            "name": "Late starter", "quantity": "3",
            "drink_from": str(year + 15), "drink_until": str(year + 18),
        }, headers=AJAX)
        columns = self._drink_window_columns(client)
        assert len(columns) == 11
        assert columns[0] == (str(year), 2)
        assert columns[9] == (str(year + 9), 2)
        assert columns[10] == (f"{year + 10}+", 5)

    def test_stats_drink_window_chart_hidden_when_every_window_is_over(self, client):
        year = datetime.now().year
        client.post("/add", data={
            "name": "Overdue", "quantity": "4", "drink_until": str(year - 1),
        }, headers=AJAX)
        assert 'class="dw-chart"' not in client.get("/stats").data.decode()

    def test_stats_flow_bars_show_monthly_ins_and_outs(self, client):
        client.post("/add", data={"name": "Kept", "quantity": "8"}, headers=AJAX)
        resp = client.post("/add", data={"name": "Deleted", "quantity": "3"}, headers=AJAX)
        client.post(f"/delete/{json.loads(resp.data)['wine']['id']}", headers=AJAX)
        resp = client.post("/add", data={"name": "Drunk", "quantity": "4"}, headers=AJAX)
        client.post(f"/edit/{json.loads(resp.data)['wine']['id']}", data={"name": "Drunk", "quantity": "2"}, headers=AJAX)
        html = client.get("/stats").data.decode()
        flow = html.split('class="flow-chart"', 1)[1].split('class="stock-chart-labels"', 1)[0]

        assert re.findall(r'flow-value">([^<]+)<', flow) == ["+15", "-5"]
        assert re.findall(r'flow-bar flow-(\w+)" style="height: (\d+)', flow) == [
            ("added", "70"), ("consumed", "9"), ("removed", "14"),
        ]

    def _age_history(self, db, days):
        moment = (datetime.now() - timedelta(days=days)).isoformat()
        db.execute("UPDATE timeline SET timestamp = ? WHERE action = 'added'", (moment,))
        db.commit()

    def test_stats_forecast_shows_consumption_and_reach(self, client, db):
        resp = client.post("/add", data={"name": "Cellar", "quantity": "15"}, headers=AJAX)
        client.post(f"/edit/{json.loads(resp.data)['wine']['id']}", data={"name": "Cellar", "quantity": "10"}, headers=AJAX)
        self._age_history(db, 100)
        html = client.get("/stats").data.decode()
        kpis = html.split('class="stat-kpis"', 1)[1].split('class="stat-subtitle"', 1)[0]

        assert re.findall(r'stat-kpi-value">([^<]+)<', kpis) == ["1.5", "~7"]
        assert "Reichweite in Monaten" in kpis

    def test_stats_forecast_switches_to_years_for_a_long_reach(self, client, db):
        resp = client.post("/add", data={"name": "Cellar", "quantity": "125"}, headers=AJAX)
        client.post(f"/edit/{json.loads(resp.data)['wine']['id']}", data={"name": "Cellar", "quantity": "120"}, headers=AJAX)
        self._age_history(db, 100)
        html = client.get("/stats").data.decode()
        kpis = html.split('class="stat-kpis"', 1)[1].split('class="stat-subtitle"', 1)[0]

        assert re.findall(r'stat-kpi-value">([^<]+)<', kpis) == ["1.5", "~7"]
        assert "Reichweite in Jahren" in kpis

    def test_stats_forecast_hidden_with_a_short_history(self, client):
        resp = client.post("/add", data={"name": "Cellar", "quantity": "15"}, headers=AJAX)
        client.post(f"/edit/{json.loads(resp.data)['wine']['id']}", data={"name": "Cellar", "quantity": "10"}, headers=AJAX)
        assert 'class="stat-kpis"' not in client.get("/stats").data.decode()

    def test_stats_missing_details_lists_wines_in_stock(self, client, sample_wine):
        year = datetime.now().year
        client.post("/add", data={
            "name": "No price", "quantity": "1", "rating": "4", "drink_until": str(year + 3),
        }, headers=AJAX)
        client.post("/add", data={"name": "Bare", "quantity": "2", "price": "12"}, headers=AJAX)
        client.post("/add", data={"name": "Empty", "quantity": "0"}, headers=AJAX)
        html = client.get("/stats").data.decode()

        groups = {}
        for group in re.findall(r'<details class="missing-item">(.*?)</details>', html, re.S):
            label, count = re.search(
                r'missing-label">([^<]+)</span>\s*<span class="missing-count">(\d+)<', group).groups()
            groups[label] = (int(count), re.findall(r'wine-name">([^<]+)<', group))
        assert groups == {
            "Ohne Preis": (1, ["No price"]),
            "Ohne Trinkfenster": (1, ["Bare"]),
            "Ohne Bewertung": (1, ["Bare"]),
        }

    def test_stats_missing_details_hidden_when_everything_is_filled_in(self, client, sample_wine):
        assert 'class="missing-item"' not in client.get("/stats").data.decode()

    def test_stats_stock_chart_axis_has_evenly_spaced_whole_numbers(self, client):
        resp = client.post("/add", data={"name": "Cellar", "quantity": "5"}, headers=AJAX)
        client.post(f"/edit/{json.loads(resp.data)['wine']['id']}", data={"name": "Cellar", "quantity": "3"}, headers=AJAX)
        html = client.get("/stats").data.decode()
        chart = html.split('class="stock-chart-svg"', 1)[1].split("</svg>", 1)[0]
        labels = [int(value) for value in re.findall(r"<text[^>]*>(\d+)</text>", chart)]

        assert labels == [4, 3, 2, 1, 0]
        assert 'data-stock="3"' in chart

    @pytest.mark.parametrize("lang", ["de", "en", "fr", "it", "es", "pt", "nl"])
    def test_stats_renders_every_section_in_every_language(self, client, db, monkeypatch, lang):
        import app as wine_app
        from translations import TRANSLATIONS
        monkeypatch.setattr(wine_app, "LANG", lang)
        monkeypatch.setattr(wine_app, "T", TRANSLATIONS[lang])
        self._add_drink_window_wines(client)
        resp = client.post("/add", data={"name": "Priced", "quantity": "9", "price": "1500"}, headers=AJAX)
        client.post(f"/edit/{json.loads(resp.data)['wine']['id']}", data={
            "name": "Priced", "quantity": "4", "price": "1500",
        }, headers=AJAX)
        self._age_history(db, 100)

        resp = client.get("/stats")
        html = resp.data.decode()
        assert resp.status_code == 200
        for marker in ('class="status-bar"', 'class="wine-meta"', 'class="dw-chart"', 'class="stat-kpis"',
                       'class="flow-chart"', 'class="note"', 'class="missing-item"'):
            assert marker in html
        assert "{" not in html.split('class="highlights"', 1)[1].split('id="chartTooltip"', 1)[0]

    def test_stats_chart_taps_do_not_block_scrolling(self, client, sample_wine):
        html = client.get("/stats").data.decode()
        assert "passive: false" not in html
        assert "isTap(e)" in html


# ── GET /api/wine/<id> ────────────────────────────────────────────────────────

class TestApiGetWine:
    def test_get_existing_wine(self, client, sample_wine):
        wine_id = sample_wine["wine"]["id"]
        resp = client.get(f"/api/wine/{wine_id}")
        data = json.loads(resp.data)
        assert data["ok"] is True
        assert data["wine"]["id"] == wine_id
        assert data["wine"]["name"] == "Château Test"

    def test_get_nonexistent_wine(self, client):
        resp = client.get("/api/wine/99999")
        assert resp.status_code == 404
        data = json.loads(resp.data)
        assert data["ok"] is False

    def test_get_wine_includes_all_fields(self, client):
        """API response should include all wine fields."""
        resp = client.post(
            "/add",
            data={
                "name": "Full Wine",
                "year": "2020",
                "type": "Rotwein",
                "quantity": "5",
                "region": "Toscana, IT",
                "grape": "Sangiovese",
                "price": "25.00",
                "bottle_format": "0.75",
            },
            headers=AJAX,
        )
        wine_id = json.loads(resp.data)["wine"]["id"]

        resp = client.get(f"/api/wine/{wine_id}")
        data = json.loads(resp.data)
        wine = data["wine"]
        assert wine["name"] == "Full Wine"
        assert wine["year"] == 2020
        assert wine["type"] == "Rotwein"
        assert wine["quantity"] == 5
        assert wine["region"] == "Toscana, IT"
        assert wine["grape"] == "Sangiovese"
        assert wine["price"] == 25.00
        assert wine["bottle_format"] == 0.75


# ── GET /api/summary ──────────────────────────────────────────────────────────

class TestApiSummary:
    def test_empty_cellar(self, client):
        resp = client.get("/api/summary")
        data = json.loads(resp.data)
        assert data["total_bottles"] == 0
        assert data["by_type"] == []

    def test_with_wines(self, client, sample_wine):
        resp = client.get("/api/summary")
        data = json.loads(resp.data)
        assert data["total_bottles"] == 3
        assert len(data["by_type"]) == 1
        assert data["by_type"][0]["type"] == "Rotwein"

    def test_multiple_types(self, client):
        client.post("/add", data={"name": "Red", "type": "Rotwein", "quantity": "2"}, headers=AJAX)
        client.post("/add", data={"name": "White", "type": "Weisswein", "quantity": "3"}, headers=AJAX)
        resp = client.get("/api/summary")
        data = json.loads(resp.data)
        assert data["total_bottles"] == 5
        assert len(data["by_type"]) == 2


# ── GET /timeline ─────────────────────────────────────────────────────────────

class TestTimelinePage:
    def test_timeline_loads(self, client):
        resp = client.get("/timeline")
        assert resp.status_code == 200
        assert b"timeline" in resp.data.lower() or b"Zeitverlauf" in resp.data

    def test_timeline_type_ribbon_names_the_wine_type_on_hover(self, client):
        html = client.get("/timeline").data.decode()
        assert """title="' + escapeHtml(T['wine_type_' + e.wine_type] || e.wine_type)""" in html


# ── Wine log integration ─────────────────────────────────────────────────────

class TestWineLog:
    def test_add_creates_log_entry(self, client, db):
        """Adding a wine should create an 'added' log entry."""
        resp = client.post(
            "/add",
            data={"name": "Log Wine", "quantity": "3"},
            headers=AJAX,
        )
        data = json.loads(resp.data)
        wine_id = data["wine"]["id"]
        log = db.execute(
            "SELECT * FROM timeline WHERE wine_id=? AND action='added'", (wine_id,)
        ).fetchone()
        assert log is not None
        assert log["quantity"] == 3

    def test_edit_quantity_down_creates_consumed_log(self, client, sample_wine, db):
        """Reducing quantity via edit should log 'consumed'."""
        wine_id = sample_wine["wine"]["id"]
        client.post(
            f"/edit/{wine_id}",
            data={"name": "Château Test", "quantity": "1"},
            headers=AJAX,
        )
        log = db.execute(
            "SELECT * FROM timeline WHERE wine_id=? AND action='consumed'", (wine_id,)
        ).fetchone()
        assert log is not None
        assert log["quantity"] == 2  # 3 - 1 = 2

    def test_edit_quantity_up_creates_restocked_log(self, client, sample_wine, db):
        """Increasing quantity via edit should log 'restocked'."""
        wine_id = sample_wine["wine"]["id"]
        client.post(
            f"/edit/{wine_id}",
            data={"name": "Château Test", "quantity": "7"},
            headers=AJAX,
        )
        log = db.execute(
            "SELECT * FROM timeline WHERE wine_id=? AND action='restocked'", (wine_id,)
        ).fetchone()
        assert log is not None
        assert log["quantity"] == 4  # 7 - 3 = 4

    def test_edit_same_quantity_no_log(self, client, sample_wine, db):
        """No log entry when quantity stays the same."""
        wine_id = sample_wine["wine"]["id"]
        client.post(
            f"/edit/{wine_id}",
            data={"name": "Château Test", "quantity": "3"},
            headers=AJAX,
        )
        consumed = db.execute(
            "SELECT * FROM timeline WHERE wine_id=? AND action='consumed'", (wine_id,)
        ).fetchone()
        restocked = db.execute(
            "SELECT * FROM timeline WHERE wine_id=? AND action='restocked'", (wine_id,)
        ).fetchone()
        assert consumed is None
        assert restocked is None

    def test_delete_creates_removed_log(self, client, sample_wine, db):
        """Deleting a wine should create a 'removed' log entry."""
        wine_id = sample_wine["wine"]["id"]
        client.post(f"/delete/{wine_id}", headers=AJAX)
        log = db.execute(
            "SELECT * FROM timeline WHERE wine_id=? AND action='removed'", (wine_id,)
        ).fetchone()
        assert log is not None
        assert log["quantity"] == 3

    def test_timeline_keeps_name_of_deleted_wine(self, client, sample_wine):
        """History entries of a deleted wine keep its name and are flagged."""
        wine_id = sample_wine["wine"]["id"]
        client.post(f"/delete/{wine_id}", headers=AJAX)
        entries = [
            e for e in client.get("/api/timeline").get_json()["entries"]
            if e["wine_id"] == wine_id
        ]
        assert {e["action"] for e in entries} == {"added", "removed"}
        assert all(e["wine_name"] == "Château Test" for e in entries)
        assert all(e["wine_deleted"] for e in entries)

    def test_timeline_uses_final_name_for_deleted_wine(self, client, sample_wine):
        """A rename before deletion shows up on every entry of that wine."""
        wine_id = sample_wine["wine"]["id"]
        client.post(
            f"/edit/{wine_id}",
            data={"name": "Renamed Wine", "quantity": "3"},
            headers=AJAX,
        )
        client.post(f"/delete/{wine_id}", headers=AJAX)
        entries = [
            e for e in client.get("/api/timeline").get_json()["entries"]
            if e["wine_id"] == wine_id
        ]
        assert entries and all(e["wine_name"] == "Renamed Wine" for e in entries)

    def test_timeline_existing_wine_not_flagged_deleted(self, client, sample_wine):
        entry = client.get("/api/timeline").get_json()["entries"][0]
        assert entry["wine_name"] == "Château Test"
        assert entry["wine_deleted"] is False

    def test_api_timeline_returns_data(self, client, sample_wine):
        """GET /api/timeline should return log entries."""
        resp = client.get("/api/timeline")
        data = json.loads(resp.data)
        assert data["ok"] is True
        assert isinstance(data["entries"], list)
        assert len(data["entries"]) >= 1
        entry = data["entries"][0]
        assert "wine_name" in entry
        assert "action" in entry
        assert "timestamp" in entry

    def test_api_timeline_with_months_filter(self, client, sample_wine):
        """GET /api/timeline?months=1 should work without error."""
        resp = client.get("/api/timeline?months=1")
        data = json.loads(resp.data)
        assert data["ok"] is True
        assert isinstance(data["entries"], list)


# ── GET /chat ────────────────────────────────────────────────────────────────

class TestChatPage:
    """Tests for the /chat page route."""

    @patch("app.load_options")
    def test_chat_page_with_ai(self, mock_opts, client):
        mock_opts.return_value = {
            "currency": "CHF", "language": "en",
            "ai_provider": "anthropic", "anthropic_api_key": "sk-test",
            "anthropic_model": "claude-sonnet-4-20250514",
            "openai_api_key": "", "openrouter_api_key": "",
            "ollama_host": "", "ollama_model": "",
        }
        response = client.get("/chat")
        assert response.status_code == 200
        assert b"chatMessages" in response.data
        assert b"chatInput" in response.data

    @patch("app.load_options")
    def test_chat_page_without_ai_redirects(self, mock_opts, client):
        mock_opts.return_value = {
            "currency": "CHF", "language": "en",
            "ai_provider": "none", "anthropic_api_key": "",
            "openai_api_key": "", "openrouter_api_key": "",
            "ollama_host": "", "ollama_model": "",
        }
        response = client.get("/chat")
        assert response.status_code == 302

    @patch("app.load_options")
    def test_chat_wine_links_open_view_modal(self, mock_opts, client):
        """Chat page wine: link handler should open view modal in-place (not redirect)."""
        mock_opts.return_value = {
            "currency": "CHF", "language": "en",
            "ai_provider": "anthropic", "anthropic_api_key": "sk-test",
            "anthropic_model": "claude-sonnet-4-20250514",
            "openai_api_key": "", "openrouter_api_key": "",
            "ollama_host": "", "ollama_model": "",
        }
        response = client.get("/chat")
        html = response.data.decode()
        assert 'id="viewModal"' in html
        assert "openWineById(" in client.get("/static/chat.js").data.decode()

    @patch("app.load_options")
    def test_chat_page_sanitizes_markdown(self, mock_opts, client):
        """Chat markdown must be sanitized with DOMPurify (XSS via AI response),
        and stored messages must be escaped before innerHTML on session load."""
        mock_opts.return_value = {
            "currency": "CHF", "language": "en",
            "ai_provider": "anthropic", "anthropic_api_key": "sk-test",
            "anthropic_model": "claude-sonnet-4-20250514",
            "openai_api_key": "", "openrouter_api_key": "",
            "ollama_host": "", "ollama_model": "",
        }
        response = client.get("/chat")
        html = response.data.decode()
        assert "dompurify" in html.lower()
        assert "/static/chat.js" in html
        chat_js = client.get("/static/chat.js").data.decode()
        assert "DOMPurify.sanitize" in chat_js
        assert "escapeHtml(msg.content)" in chat_js

    AI_OPTS = {
        "currency": "CHF", "language": "en",
        "ai_provider": "anthropic", "anthropic_api_key": "sk-test",
        "anthropic_model": "claude-sonnet-4-20250514",
        "openai_api_key": "", "openrouter_api_key": "",
        "ollama_host": "", "ollama_model": "",
    }

    @pytest.mark.parametrize("path", ["/", "/stats", "/timeline", "/chat"])
    @patch("app.load_options")
    def test_sommelier_nav_entry_links_to_the_chat_page(self, mock_opts, client, path):
        mock_opts.return_value = self.AI_OPTS

        html = client.get(path).data.decode()

        assert re.search(r'<a class="nav-link[^"]*" href="/chat">', html)
        assert '<a href="/chat" class="nav-menu-item' in html

    @pytest.mark.parametrize("path", ["/", "/stats", "/timeline"])
    @patch("app.load_options")
    def test_other_pages_no_longer_embed_the_chat(self, mock_opts, client, path):
        mock_opts.return_value = self.AI_OPTS

        html = client.get(path).data.decode()

        assert "chatMessages" not in html
        assert "/static/chat.js" not in html
        assert "toggleChatPanel" not in html

    @patch("app.load_options")
    def test_chat_page_has_chat_and_wine_sidebar(self, mock_opts, client):
        mock_opts.return_value = self.AI_OPTS

        html = client.get("/chat").data.decode()

        assert 'id="chatSessionListBody"' in html
        assert 'id="sommelierWineList"' in html
        assert 'id="sommelierWineSearch"' in html

    @patch("app.load_options")
    def test_chat_new_button_closes_sidebar_drawer(self, mock_opts, client):
        """A new chat must close the mobile sidebar drawer, otherwise the
        empty chat stays hidden behind it."""
        mock_opts.return_value = self.AI_OPTS
        chat_js = client.get("/static/chat.js").data.decode()

        def function_body(name):
            start = chat_js.find(f"function {name}()")
            assert start != -1, f"{name} not found"
            return chat_js[start:chat_js.find("\n}", start)]

        assert "onChatSessionChanged()" in function_body("startNewChatSession")
        assert "closeChatSidebar()" in function_body("onChatSessionChanged")
        assert "classList.remove('sidebar-open')" in function_body("closeChatSidebar")

    def test_page_sends_the_thread_when_recording_is_off(self, client):
        """Without recording the server has no stored messages to load, so
        both request forms carry the conversation kept in the page."""
        chat_js = client.get("/static/chat.js").data.decode()
        send = chat_js[chat_js.find("function sendChatMessage()"):]
        send = send[:send.find("\n}")]

        assert "payload.history = _chatHistory.slice(-20);" in send
        assert "fd.append('history', JSON.stringify(_chatHistory.slice(-20)));" in send
        assert "_chatHistory.push({role: 'user', content: text}, {role: 'assistant', content: data.response});" in send
        clear = chat_js[chat_js.find("function clearChatMessages()"):]
        assert "_chatHistory = [];" in clear[:clear.find("\n}")]

    def test_reopened_chat_restores_its_change_cards(self, client):
        chat_js = client.get("/static/chat.js").data.decode()
        load = chat_js[chat_js.find("function loadChatSession("):]
        load = load[:load.find("\n}")]
        stored = chat_js[chat_js.find("function appendStoredChatWineAction("):]
        stored = stored[:stored.find("\n}")]

        render = chat_js[chat_js.find("function renderChatMessages("):]
        render = render[:render.find("\n}")]

        assert "renderChatMessages(data.messages || [], false);" in load
        assert "if (msg.wine_action) appendStoredChatWineAction(msg, unrecorded);" in render
        assert "appendChatWineProposal(stored.proposal, msg.id, unrecorded ? msg : null)" in stored
        assert "chatWineActionHtml(stored.result)" in stored
        assert "chatProposalDismissedHtml()" in stored
        assert "chatProposalFailedHtml()" in stored

    def test_unrecorded_chat_is_kept_for_the_tab_only(self, client):
        """Without recording the conversation lives in sessionStorage: it
        survives a reload or a page change, ends with the tab and never
        reaches the preferences synced to the server."""
        chat_js = client.get("/static/chat.js").data.decode()

        def function_body(name):
            start = chat_js.find(f"function {name}(")
            assert start != -1, f"{name} not found"
            return chat_js[start:chat_js.find("\n}", start)]

        assert "sessionStorage.setItem(CHAT_UNRECORDED_KEY, JSON.stringify(_chatUnrecorded));" in function_body("saveUnrecordedChat")
        assert "localStorage.setItem" not in chat_js
        assert "renderChatMessages(_chatUnrecorded, true);" in function_body("restoreUnrecordedChat")
        assert "sessionStorage.removeItem(CHAT_UNRECORDED_KEY);" in function_body("forgetUnrecordedChat")
        assert "forgetUnrecordedChat();" in function_body("startNewChatSession")
        assert "forgetUnrecordedChat();" in function_body("loadChatSession")
        assert "var unrecordedReply = chatRecOn ? null : rememberUnrecordedExchange(text, unrecordedThumb, data);" in function_body("sendChatMessage")
        boot = chat_js[chat_js.rfind("(function() {"):]
        assert boot.index("forgetUnrecordedChat();") < boot.index("loadMostRecentSession();") < boot.index("restoreUnrecordedChat();")

    def test_unrecorded_chat_keeps_a_small_copy_of_its_images(self, client):
        """The server stores no image without recording, so the tab keeps a
        downscaled copy and shows it again after a reload."""
        chat_js = client.get("/static/chat.js").data.decode()

        def function_body(name):
            start = chat_js.find(f"function {name}(")
            assert start != -1, f"{name} not found"
            return chat_js[start:chat_js.find("\n}", start)]

        send = function_body("sendChatMessage")
        thumb = "var unrecordedThumb = thumbSrc && !chatRecOn ? unrecordedThumbnail(document.getElementById('chatImageThumb')) : null;"
        assert thumb in send
        assert send.index(thumb) < send.index("removeChatImage();")
        assert "Math.min(1, CHAT_UNRECORDED_THUMB_WIDTH / img.naturalWidth)" in function_body("unrecordedThumbnail")
        assert "if (thumbnail) question.image_data = thumbnail;" in function_body("rememberUnrecordedExchange")
        render = function_body("renderChatMessages")
        assert "var imageSrc = msg.image_data || (msg.image_path ? INGRESS + '/uploads/' + encodeURI(msg.image_path) : null);" in render
        assert "_chatHistory.push({role: msg.role, content: msg.content});" in render

    def test_unrecorded_change_cards_keep_their_outcome(self, client):
        chat_js = client.get("/static/chat.js").data.decode()
        resolve = chat_js[chat_js.find("function resolveChatWineProposal("):]
        resolve = resolve[:resolve.find("\n}")]

        assert "keepUnrecordedOutcome(card, {state: 'dismissed'});" in resolve
        assert "keepUnrecordedOutcome(card, data.ok ? {state: 'done', result: data.wine_action} : {state: 'failed'});" in resolve

    def test_wine_changes_wait_for_the_confirm_button(self, client):
        """The chat only renders a proposal; the action endpoint is reached
        from the confirm button alone."""
        chat_js = client.get("/static/chat.js").data.decode()
        send = chat_js[chat_js.find("function sendChatMessage()"):]
        send = send[:send.find("\n}")]
        resolve = chat_js[chat_js.find("function resolveChatWineProposal("):]
        resolve = resolve[:resolve.find("\n}")]

        post = chat_js[chat_js.find("function postChatWineAction("):]
        post = post[:post.find("\n}")]

        assert "appendChatWineProposal(data.wine_proposal, data.message_id, unrecordedReply)" in send
        assert "data.wine_proposal_error" in send
        assert "postChatWineAction(" not in send
        assert chat_js.count("/api/chat/action") == 1
        assert "/api/chat/action" in post
        assert chat_js.count("postChatWineAction(") == 3
        assert resolve.count("postChatWineAction(") == 2
        assert 'data-proposal="confirm"' in chat_js
        assert "resolveChatWineProposal(proposalButton)" in chat_js

    @patch("app.load_options")
    def test_settings_show_instructions_and_context(self, mock_opts, client):
        mock_opts.return_value = self.AI_OPTS

        html = client.get("/chat").data.decode()

        assert 'id="chatInstructionsInput"' in html
        assert 'id="chatContextPreview"' in html

    @patch("app.load_options")
    def test_readonly_settings_hide_instructions_and_context(self, mock_opts, auth_client):
        mock_opts.return_value = self.AI_OPTS
        client = auth_client({"viewer": ("pass", "readonly")})
        client.post("/login", data={"username": "viewer", "password": "pass"})

        html = client.get("/chat").data.decode()

        assert 'id="chatRecordingToggle"' in html
        assert 'id="chatInstructionsInput"' not in html
        assert 'id="chatContextPreview"' not in html


# ── Authentication ────────────────────────────────────────────────────────────

class TestAuth:
    """Tests for the optional authentication system (standalone Docker)."""

    USERS = {"admin": ("secret", "admin"), "user1": ("pass123", "admin")}

    def test_no_auth_by_default(self, client):
        """With AUTH_ENABLED=false (default), all routes should be open."""
        resp = client.get("/")
        assert resp.status_code == 200

    def test_auth_redirects_to_login(self, auth_client):
        """With AUTH_ENABLED=true, unauthenticated requests redirect to /login."""
        client = auth_client(self.USERS)
        resp = client.get("/")
        assert resp.status_code == 302
        assert "/login" in resp.headers["Location"]

    def test_login_page_loads(self, auth_client):
        """The /login page should render successfully."""
        client = auth_client(self.USERS)
        resp = client.get("/login")
        assert resp.status_code == 200
        assert b"Wine Tracker" in resp.data
        assert b"username" in resp.data

    def test_login_page_uses_translations(self, auth_client):
        """Login labels and submit button come from translations.py."""
        import app as wine_app

        client = auth_client(self.USERS)
        html = client.get("/login").data.decode()
        assert wine_app.T["login_username"] in html
        assert wine_app.T["login_password"] in html
        assert wine_app.T["login_submit"] in html

    def test_login_success(self, auth_client):
        """Correct credentials should log the user in and redirect."""
        client = auth_client(self.USERS)
        resp = client.post(
            "/login",
            data={"username": "admin", "password": "secret"},
            follow_redirects=False,
        )
        assert resp.status_code == 302
        assert "/login" not in resp.headers.get("Location", "")

    def test_login_wrong_password(self, auth_client):
        """Wrong password should re-render login page with error."""
        client = auth_client(self.USERS)
        resp = client.post(
            "/login",
            data={"username": "admin", "password": "wrong"},
        )
        assert resp.status_code == 200
        assert b"Invalid" in resp.data or b"error" in resp.data.lower()

    def test_login_unknown_user(self, auth_client):
        """Unknown user should re-render login page."""
        client = auth_client(self.USERS)
        resp = client.post(
            "/login",
            data={"username": "nobody", "password": "test"},
        )
        assert resp.status_code == 200

    def test_logout(self, auth_client):
        """Logout should clear the session and redirect to login."""
        client = auth_client(self.USERS)
        # Login first
        client.post("/login", data={"username": "admin", "password": "secret"})
        # Then logout
        resp = client.get("/logout")
        assert resp.status_code == 302
        # Verify logged out - next request should redirect to login
        resp = client.get("/")
        assert resp.status_code == 302
        assert "/login" in resp.headers["Location"]

    def test_static_accessible_without_login(self, auth_client):
        """Static files (CSS, JS) should be accessible without authentication."""
        client = auth_client(self.USERS)
        resp = client.get("/static/style.css")
        assert resp.status_code == 200

    def test_api_requires_auth(self, auth_client):
        """API endpoints should return 401 when not authenticated."""
        client = auth_client(self.USERS)
        resp = client.get("/api/summary")
        assert resp.status_code == 401
        data = json.loads(resp.data)
        assert data["ok"] is False

    def test_authenticated_access(self, auth_client):
        """After login, all routes should be accessible."""
        client = auth_client(self.USERS)
        client.post("/login", data={"username": "admin", "password": "secret"})
        resp = client.get("/")
        assert resp.status_code == 200

    def test_login_disabled_redirects_to_index(self, client):
        """/login should redirect to / when auth is disabled."""
        resp = client.get("/login")
        assert resp.status_code == 302
        assert resp.headers["Location"].endswith("/")

    # ── Readonly role tests ──────────────────────────────────────────────────

    def test_readonly_cannot_add(self, auth_client):
        """Readonly users cannot add wines."""
        client = auth_client({**self.USERS, "viewer": ("pass", "readonly")})
        client.post("/login", data={"username": "viewer", "password": "pass"})
        resp = client.post("/add", data={"name": "Test Wine"})
        assert resp.status_code in (302, 403)

    def test_readonly_cannot_delete(self, auth_client):
        """Readonly users cannot delete wines."""
        client = auth_client({**self.USERS, "viewer": ("pass", "readonly")})
        client.post("/login", data={"username": "viewer", "password": "pass"})
        resp = client.post("/delete/1")
        assert resp.status_code in (302, 403)

    def test_readonly_cannot_edit(self, auth_client):
        """Readonly users cannot edit wines."""
        client = auth_client({**self.USERS, "viewer": ("pass", "readonly")})
        client.post("/login", data={"username": "viewer", "password": "pass"})
        resp = client.post("/edit/1", data={"name": "Hacked"}, headers=AJAX)
        assert resp.status_code == 403
        data = json.loads(resp.data)
        assert data["error"] == "readonly"

    def test_readonly_cannot_duplicate(self, auth_client):
        """Readonly users cannot duplicate wines."""
        client = auth_client({**self.USERS, "viewer": ("pass", "readonly")})
        client.post("/login", data={"username": "viewer", "password": "pass"})
        resp = client.post("/duplicate/1", data={}, headers=AJAX)
        assert resp.status_code == 403

    def test_readonly_can_view(self, auth_client):
        """Readonly users can view the wine list."""
        client = auth_client({**self.USERS, "viewer": ("pass", "readonly")})
        client.post("/login", data={"username": "viewer", "password": "pass"})
        resp = client.get("/")
        assert resp.status_code == 200

    def test_readonly_can_view_stats(self, auth_client):
        """Readonly users can view the stats page."""
        client = auth_client({**self.USERS, "viewer": ("pass", "readonly")})
        client.post("/login", data={"username": "viewer", "password": "pass"})
        resp = client.get("/stats")
        assert resp.status_code == 200

    def test_readonly_can_chat(self, auth_client):
        """Readonly users can use the chat API."""
        client = auth_client({**self.USERS, "viewer": ("pass", "readonly")})
        client.post("/login", data={"username": "viewer", "password": "pass"})
        with patch("app.load_options") as mock_opts, patch("app._call_chat") as mock_chat:
            mock_opts.return_value = {
                "currency": "CHF", "language": "en",
                "ai_provider": "anthropic", "anthropic_api_key": "sk-test",
                "anthropic_model": "claude-sonnet-4-20250514",
                "openai_api_key": "", "openrouter_api_key": "",
                "ollama_host": "", "ollama_model": "",
            }
            mock_chat.return_value = "Nice wine!"
            resp = client.post(
                "/api/chat",
                data=json.dumps({"message": "hi", "history": []}),
                content_type="application/json",
            )
            assert resp.status_code == 200

    def test_readonly_hides_fab(self, auth_client):
        """Readonly users should not see the FAB (add wine) button."""
        client = auth_client({**self.USERS, "viewer": ("pass", "readonly")})
        client.post("/login", data={"username": "viewer", "password": "pass"})
        resp = client.get("/")
        assert b'class="fab"' not in resp.data

    def test_readonly_hides_card_actions(self, auth_client):
        """Readonly users should not see card action buttons in server-rendered cards."""
        client = auth_client({**self.USERS, "viewer": ("pass", "readonly")})
        # Login as admin first to add a wine
        client.post("/login", data={"username": "admin", "password": "secret"})
        client.post("/add", data={"name": "Visible Wine", "quantity": "2"}, headers=AJAX)
        client.get("/logout")
        # Login as readonly
        client.post("/login", data={"username": "viewer", "password": "pass"})
        resp = client.get("/")
        html = resp.data.decode()
        # The server-rendered card divs should not have card-actions
        # (the JS renderCard function string still exists in source but is
        # guarded by AUTH_READONLY, so we check the actual HTML cards only)
        # Count card-actions outside of <script> tags
        import re
        # Remove all script blocks from HTML
        html_no_script = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL)
        assert 'class="card-actions"' not in html_no_script

    def test_admin_can_add(self, auth_client):
        """Admin users can add wines normally."""
        client = auth_client(self.USERS)
        client.post("/login", data={"username": "admin", "password": "secret"})
        resp = client.post("/add", data={"name": "Admin Wine"}, headers=AJAX)
        assert resp.status_code == 200
        data = json.loads(resp.data)
        assert data["ok"] is True

    def test_readonly_blocks_api_write(self, auth_client):
        """Readonly users cannot use write API endpoints."""
        client = auth_client({**self.USERS, "viewer": ("pass", "readonly")})
        client.post("/login", data={"username": "viewer", "password": "pass"})
        resp = client.post(
            "/api/vivino-image",
            data=json.dumps({"url": "https://example.com/img.jpg"}),
            content_type="application/json",
        )
        assert resp.status_code == 403

    def test_login_sets_role_in_session(self, auth_client):
        """Login should store the user role in the session."""
        client = auth_client({**self.USERS, "viewer": ("pass", "readonly")})
        client.post("/login", data={"username": "viewer", "password": "pass"})
        # Verify by checking auth_readonly in template context
        resp = client.get("/")
        assert resp.status_code == 200
        assert b"AUTH_READONLY = true" in resp.data


# ── DEV_AUTH ─────────────────────────────────────────────────────────────────

class TestDevAuth:
    """Tests for the DEV_AUTH environment variable shortcut."""

    def test_dev_auth_single_user_login(self, auth_client):
        """DEV_AUTH with single user should allow login."""
        client = auth_client("dev:devpass")
        resp = client.get("/")
        assert resp.status_code == 302
        assert "/login" in resp.headers["Location"]
        resp = client.post("/login", data={"username": "dev", "password": "devpass"})
        assert resp.status_code == 302
        resp = client.get("/")
        assert resp.status_code == 200

    def test_dev_auth_with_role(self, auth_client):
        """DEV_AUTH user with readonly role should be restricted."""
        client = auth_client("viewer:pass:readonly")
        client.post("/login", data={"username": "viewer", "password": "pass"})
        resp = client.post(
            "/add",
            data={"name": "Test"},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        assert resp.status_code == 403

    def test_dev_auth_multiple_users(self, auth_client):
        """DEV_AUTH with multiple users should allow each to login."""
        client = auth_client("admin:pass1:admin,viewer:pass2:readonly")
        # Admin can login
        client.post("/login", data={"username": "admin", "password": "pass1"})
        resp = client.get("/")
        assert resp.status_code == 200
        client.get("/logout")
        # Viewer can login
        client.post("/login", data={"username": "viewer", "password": "pass2"})
        resp = client.get("/")
        assert resp.status_code == 200

    def test_dev_auth_wrong_password_rejected(self, auth_client):
        """DEV_AUTH should reject wrong passwords."""
        client = auth_client("admin:secret")
        resp = client.post("/login", data={"username": "admin", "password": "wrong"})
        assert resp.status_code == 200  # Re-renders login page
        resp = client.get("/")
        assert resp.status_code == 302  # Still redirects to login

    def test_dev_auth_logout(self, auth_client):
        """Logout should work with DEV_AUTH users."""
        client = auth_client("admin:pass")
        client.post("/login", data={"username": "admin", "password": "pass"})
        resp = client.get("/")
        assert resp.status_code == 200
        client.get("/logout")
        resp = client.get("/", follow_redirects=False)
        assert resp.status_code == 302
        assert "/login" in resp.headers["Location"]


# ── Themes ────────────────────────────────────────────────────────────────────

class TestThemes:
    """The theme list in theme.js, the picker, the labels and the CSS stay in sync."""

    THEME_FALLBACK = "localStorage.getItem('wine-theme-name')||'noir'"

    def _theme_keys(self, client):
        js = client.get("/static/theme.js").data.decode()
        return re.findall(r"\{ key: '(\w+)',", js)

    def test_every_theme_is_selectable_labelled_and_styled(self, client):
        keys = self._theme_keys(client)
        page = client.get("/").data.decode()
        css = client.get("/static/style.css").data.decode()
        labels = json.loads(re.search(r"data-theme-labels='([^']+)'", page).group(1))
        assert len(keys) == 7
        for key in keys:
            assert f"setThemeName('{key}')" in page
            assert labels[key].strip()
            if key != "classic":
                assert f'html[data-theme="{key}"] {{' in css
                assert f'html[data-theme="{key}"].light {{' in css

    def test_noir_is_the_default_theme(self, client):
        assert self._theme_keys(client)[0] == "noir"
        js = client.get("/static/theme.js").data.decode()
        assert "|| 'homeassistant'" not in js
        for path in ("/", "/stats", "/timeline"):
            assert self.THEME_FALLBACK in client.get(path).data.decode()

    @patch("app.load_options")
    def test_noir_is_the_default_theme_on_chat_page(self, mock_opts, client):
        mock_opts.return_value = {
            "currency": "CHF", "language": "en",
            "ai_provider": "anthropic", "anthropic_api_key": "sk-test",
            "anthropic_model": "claude-sonnet-4-20250514",
        }
        assert self.THEME_FALLBACK in client.get("/chat").data.decode()

    def test_noir_is_the_default_theme_on_login_page(self, auth_client):
        client = auth_client({"admin": ("secret", "admin")})
        assert self.THEME_FALLBACK in client.get("/login").data.decode()


# ── Icons ─────────────────────────────────────────────────────────────────────

class TestIcons:
    """Every icon the UI references ships in the local Lucide stylesheet."""

    def _source_files(self):
        for folder, extension in (("templates", ".html"), ("static", ".js")):
            directory = os.path.join(APP_DIR, folder)
            for name in sorted(os.listdir(directory)):
                if name.endswith(extension):
                    yield os.path.join(directory, name)

    def test_every_used_icon_is_defined_in_the_stylesheet(self, client):
        css = client.get("/static/lucide.css").data.decode()
        defined = set(re.findall(r"^\.lucide-([a-z0-9-]+) \{", css, re.M))
        used = set()
        for path in self._source_files():
            with open(path, encoding="utf-8") as f:
                used |= set(re.findall(r"lucide-([a-z0-9-]+)", f.read()))
        assert len(used) > 50
        assert used - defined == set()

    def test_pages_load_icons_locally(self, client):
        for path in ("/", "/stats", "/timeline"):
            page = client.get(path).data.decode()
            assert "/static/lucide.css" in page
            assert "materialdesignicons" not in page
            assert 'class="mdi' not in page

    def test_photo_placeholder_matches_the_wine_type(self, client):
        for name, wine_type in (("Cuvee Test", "Schaumwein"), ("Rouge Test", "Rotwein")):
            client.post("/add", data={"name": name, "type": wine_type, "quantity": "1"}, headers=AJAX)
        page = client.get("/").data.decode()
        placeholders = re.findall(r'<div class="card-img"[^>]*>\s*<i class="lucide (lucide-[a-z-]+)">', page)
        assert sorted(placeholders) == ["lucide-champagne", "lucide-wine"]

    def test_login_page_loads_icons_locally(self, auth_client):
        client = auth_client({"admin": ("secret", "admin")})
        page = client.get("/login").data.decode()
        assert "/static/lucide.css" in page
        assert "materialdesignicons" not in page


# ── Frontend libraries ────────────────────────────────────────────────────────

class TestSettingsInfoTips:
    HINT_KEYS = [
        "settings_chat_instructions_hint", "settings_chat_wine_fields_hint", "settings_chat_context_hint",
        "settings_ai_chat_model_hint", "ai_backfill_hint", "data_export_hint", "data_import_hint",
    ]

    @patch("app.load_options")
    def test_hints_sit_in_an_info_tip_behind_the_label(self, mock_opts, client):
        import app as wine_app
        mock_opts.return_value = TestChatPage.AI_OPTS

        html = client.get("/").data.decode()

        assert html.count('class="info-tip"') == len(self.HINT_KEYS)
        for key in self.HINT_KEYS:
            hint = str(wine_app.T[key])
            assert f'aria-label="{hint}"' in html
            assert f'<span class="info-tip-text" aria-hidden="true">{hint}</span>' in html
        assert "data-row-hint" not in html
        assert "data-row-hint" not in client.get("/static/style.css").data.decode()

    def test_tooltip_escapes_the_scrolling_modal_body(self, client):
        """The settings modal body scrolls and would clip an absolutely
        positioned tooltip, so it is fixed and placed by script."""
        css = client.get("/static/style.css").data.decode()
        js = client.get("/static/theme.js").data.decode()

        assert re.search(r"^\.info-tip-text \{[^}]*position: fixed", css, re.M)
        assert "positionInfoTip(tip)" in js
        assert "['mouseover', 'focusin']" in js


class TestSearchField:
    def test_clear_button_stays_hidden_despite_icon_button_class(self, client):
        """The clear button also carries .icon-btn, whose display rule must not
        override the hidden state of an empty search field."""
        css = client.get("/static/style.css").data.decode()
        hide = re.search(r"^([^{}\n]*\.search-clear) \{[^}]*display: none", css, re.M)
        icon_btn = re.search(r"^\.icon-btn \{[^}]*display: inline-flex", css, re.M)

        assert hide and icon_btn
        assert hide.group(1).count(".") > 1 or hide.start() > icon_btn.start()
        assert 'class="search-clear icon-btn"' in client.get("/").data.decode()

    def test_icon_is_inset_by_a_margin(self, client):
        """Icons are a masked 1em box, so padding would shrink the mask area
        to nothing and leave the glyph glued to the field's edge."""
        css = client.get("/static/style.css").data.decode()
        icon = re.search(r"^\.search-icon \{([^}]*)\}", css, re.M).group(1)

        assert "margin-left: .75rem" in icon
        assert "padding" not in icon

    def test_focus_ring_follows_the_rounded_field(self, client):
        """The borderless inner input must not draw its own square ring over
        the icon; the ring belongs to the rounded wrapper."""
        css = client.get("/static/style.css").data.decode()

        assert re.search(r"^\.search-wrap:has\(input:focus-visible\) \{ box-shadow: 0 0 0 2px [^}]*var\(--accent\)", css, re.M)
        assert re.search(r"^\.search-wrap input:focus-visible \{ box-shadow: none; \}", css, re.M)


class TestClippedText:
    @patch("app.load_options")
    def test_every_page_gets_hover_titles_for_cut_off_text(self, mock_opts, client):
        """One listener in the shared script names any ellipsis-clipped text on
        hover, so no template has to carry a title for it."""
        mock_opts.return_value = {
            "currency": "CHF", "language": "en",
            "ai_provider": "anthropic", "anthropic_api_key": "sk-test",
        }
        js = client.get("/static/theme.js").data.decode()
        listener = js[js.find("function titleClippedText("):js.find("// ── Settings modal tabs")]

        assert "var clipped = el.scrollWidth > el.clientWidth;" in listener
        assert "document.addEventListener('mouseover'" in listener
        assert "if (getComputedStyle(el).textOverflow === 'ellipsis') return titleClippedText(el);" in listener
        for page in ("/", "/chat", "/timeline", "/stats"):
            assert "/static/theme.js" in client.get(page).data.decode()

    def test_only_its_own_titles_are_replaced_or_removed(self, client):
        js = client.get("/static/theme.js").data.decode()
        body = js[js.find("function titleClippedText("):]
        body = body[:body.find("\n}")]

        assert "if (clipped && (ownTitle || !el.title))" in body
        assert "else if (!clipped && ownTitle)" in body
        assert "el.removeAttribute('title');" in body


class TestVendoredLibraries:
    """The UI works without internet access: no script or style comes from a CDN."""

    EXTERNAL_ASSET = re.compile(r"""(?:<script[^>]+src|<link[^>]+href|\bimport[^;'"]*)\s*=?\s*['"]https?://""")

    @patch("app.load_options")
    def test_pages_load_no_external_assets(self, mock_opts, client):
        mock_opts.return_value = {
            "currency": "CHF", "language": "en",
            "ai_provider": "anthropic", "anthropic_api_key": "sk-test",
            "anthropic_model": "claude-sonnet-4-20250514",
        }
        for path in ("/", "/stats", "/timeline", "/chat"):
            page = client.get(path).data.decode()
            assert self.EXTERNAL_ASSET.search(page) is None, path

    def test_vendored_libraries_are_served(self, client):
        for name in ("marked", "dompurify", "cobe", "phenomenon"):
            resp = client.get(f"/static/vendor/{name}.js")
            assert resp.status_code == 200
            assert resp.mimetype in ("text/javascript", "application/javascript")

    def test_globe_library_imports_its_dependency_locally(self, client):
        cobe = client.get("/static/vendor/cobe.js").data.decode()
        assert 'from"./phenomenon.js"' in cobe


# ── User preferences ──────────────────────────────────────────────────────────

class TestUserPrefs:
    """Tests for server-side persistence of UI preferences (/api/prefs)."""

    def test_save_and_seed_prefs(self, client, db):
        """POST /api/prefs stores whitelisted keys and seeds them into pages."""
        resp = client.post("/api/prefs", json={"wine-theme": "dark", "wineViewMode": "table"})
        assert resp.status_code == 200
        assert resp.get_json()["ok"] is True
        rows = {
            r["key"]: r["value"]
            for r in db.execute("SELECT key, value FROM user_prefs WHERE user='default'")
        }
        assert rows == {"wine-theme": "dark", "wineViewMode": "table"}
        page = client.get("/")
        assert b'"wine-theme": "dark"' in page.data

    def test_unknown_keys_ignored(self, client, db):
        """Keys outside the whitelist are not stored."""
        client.post("/api/prefs", json={"evil-key": "x", "wine-theme": "light"})
        rows = db.execute("SELECT key FROM user_prefs").fetchall()
        assert [r["key"] for r in rows] == ["wine-theme"]

    def test_post_replaces_previous_prefs(self, client, db):
        """A POST replaces the full pref snapshot, removing absent keys."""
        client.post("/api/prefs", json={"wine-theme": "dark", "wine-show-empty": "1"})
        client.post("/api/prefs", json={"wine-theme": "light"})
        rows = {
            r["key"]: r["value"] for r in db.execute("SELECT key, value FROM user_prefs")
        }
        assert rows == {"wine-theme": "light"}

    def test_non_string_values_ignored(self, client, db):
        """Only string values are accepted."""
        client.post("/api/prefs", json={"wine-theme": {"nested": True}, "wineViewMode": "cards"})
        rows = {r["key"]: r["value"] for r in db.execute("SELECT key, value FROM user_prefs")}
        assert rows == {"wineViewMode": "cards"}


class TestUserPrefsAuth:
    """Per-user separation and readonly access for /api/prefs."""

    USERS = {"admin": ("secret", "admin"), "viewer": ("pass", "readonly")}

    def test_prefs_are_per_user(self, db, auth_client):
        """Each authenticated user gets an own pref set."""
        client = auth_client(self.USERS)
        client.post("/login", data={"username": "admin", "password": "secret"})
        client.post("/api/prefs", json={"wine-theme": "dark"})
        client.get("/logout")
        client.post("/login", data={"username": "viewer", "password": "pass"})
        client.post("/api/prefs", json={"wine-theme": "light"},
                    headers={"X-Requested-With": "XMLHttpRequest"})
        rows = {
            r["user"]: r["value"]
            for r in db.execute("SELECT user, value FROM user_prefs WHERE key='wine-theme'")
        }
        assert rows == {"admin": "dark", "viewer": "light"}

    def test_readonly_can_save_prefs(self, db, auth_client):
        """Readonly users may store their own UI preferences."""
        client = auth_client(self.USERS)
        client.post("/login", data={"username": "viewer", "password": "pass"})
        resp = client.post("/api/prefs", json={"wineViewMode": "list"},
                           headers={"X-Requested-With": "XMLHttpRequest"})
        assert resp.status_code == 200
        assert resp.get_json()["ok"] is True

    def test_prefs_require_login(self, auth_client):
        """Unauthenticated POSTs are rejected."""
        client = auth_client(self.USERS)
        resp = client.post("/api/prefs", json={"wine-theme": "dark"})
        assert resp.status_code == 401


# ── Producer & alcohol fields ─────────────────────────────────────────────────

class TestProducerAlcoholFields:
    """Tests for the producer and alcohol_pct wine fields (issue #25)."""

    def test_add_with_producer_and_alcohol(self, client, db):
        """Adding a wine stores producer and alcohol_pct."""
        resp = client.post(
            "/add",
            data={"name": "Barolo", "quantity": "2", "producer": "Marchesi di Barolo",
                  "alcohol_pct": "14.5"},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        assert resp.status_code == 200
        wine = resp.get_json()["wine"]
        assert wine["producer"] == "Marchesi di Barolo"
        assert wine["alcohol_pct"] == 14.5

    def test_add_without_producer_and_alcohol(self, client):
        """Both fields are optional and default to null."""
        resp = client.post(
            "/add", data={"name": "Simple", "quantity": "1"},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        wine = resp.get_json()["wine"]
        assert wine["producer"] is None
        assert wine["alcohol_pct"] is None

    def test_edit_updates_producer_and_alcohol(self, client, sample_wine):
        """Editing a wine updates both fields."""
        wine_id = sample_wine["wine"]["id"]
        resp = client.post(
            f"/edit/{wine_id}",
            data={"name": sample_wine["wine"]["name"], "quantity": "1",
                  "producer": "Neue Kellerei", "alcohol_pct": "12.0"},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        wine = resp.get_json()["wine"]
        assert wine["producer"] == "Neue Kellerei"
        assert wine["alcohol_pct"] == 12.0

    def test_minimal_edit_keeps_producer_and_alcohol(self, client, sample_wine):
        """A FormData without the keys (qty popover) must not wipe the fields."""
        wine_id = sample_wine["wine"]["id"]
        client.post(
            f"/edit/{wine_id}",
            data={"name": sample_wine["wine"]["name"], "quantity": "1",
                  "producer": "Kellerei X", "alcohol_pct": "13.5"},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        resp = client.post(
            f"/edit/{wine_id}",
            data={"name": sample_wine["wine"]["name"], "quantity": "3"},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        wine = resp.get_json()["wine"]
        assert wine["producer"] == "Kellerei X"
        assert wine["alcohol_pct"] == 13.5

    def test_duplicate_copies_producer_and_alcohol(self, client, db):
        """Duplicating a wine carries both fields over."""
        resp = client.post(
            "/add",
            data={"name": "Orig", "quantity": "1", "producer": "Weingut Y",
                  "alcohol_pct": "13.0"},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        wine_id = resp.get_json()["wine"]["id"]
        resp = client.post(
            f"/duplicate/{wine_id}", data={"quantity": "1"},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        dup = resp.get_json()["wine"]
        assert dup["producer"] == "Weingut Y"
        assert dup["alcohol_pct"] == 13.0

    def test_prefs_without_json_body_rejected(self, client, db):
        """A POST without JSON body must return 400 and keep existing prefs."""
        client.post("/api/prefs", json={"wine-theme": "dark"})
        resp = client.post("/api/prefs", data="not json",
                           content_type="text/plain")
        assert resp.status_code == 400
        rows = {r["key"]: r["value"] for r in db.execute("SELECT key, value FROM user_prefs")}
        assert rows == {"wine-theme": "dark"}


# ── Quantity undo ─────────────────────────────────────────────────────────────

class TestQtyUndo:
    """Undo of a quantity change removes the reverted timeline entry."""

    XHR = {"X-Requested-With": "XMLHttpRequest"}

    def _timeline_actions(self, db, wine_id):
        rows = db.execute(
            "SELECT action, quantity FROM timeline WHERE wine_id=? ORDER BY id",
            (wine_id,),
        ).fetchall()
        return [(r["action"], r["quantity"]) for r in rows]

    def test_undo_consumed_removes_timeline_entry(self, client, db, sample_wine):
        """Undoing a minus click deletes the consumed entry instead of logging restocked."""
        wine_id = sample_wine["wine"]["id"]
        name = sample_wine["wine"]["name"]
        client.post(f"/edit/{wine_id}", data={"name": name, "quantity": "2"}, headers=self.XHR)
        assert ("consumed", 1) in self._timeline_actions(db, wine_id)
        resp = client.post(
            f"/edit/{wine_id}",
            data={"name": name, "quantity": "3", "qty_undo": "1"},
            headers=self.XHR,
        )
        assert resp.get_json()["wine"]["quantity"] == 3
        actions = self._timeline_actions(db, wine_id)
        assert ("consumed", 1) not in actions
        assert ("restocked", 1) not in actions

    def test_undo_restocked_removes_timeline_entry(self, client, db, sample_wine):
        """Undoing a plus click deletes the restocked entry instead of logging consumed."""
        wine_id = sample_wine["wine"]["id"]
        name = sample_wine["wine"]["name"]
        client.post(f"/edit/{wine_id}", data={"name": name, "quantity": "4"}, headers=self.XHR)
        assert ("restocked", 1) in self._timeline_actions(db, wine_id)
        client.post(
            f"/edit/{wine_id}",
            data={"name": name, "quantity": "3", "qty_undo": "1"},
            headers=self.XHR,
        )
        actions = self._timeline_actions(db, wine_id)
        assert ("restocked", 1) not in actions
        assert ("consumed", 1) not in actions

    def test_undo_without_matching_entry_logs_normally(self, client, db, sample_wine):
        """qty_undo without a matching entry falls back to normal logging."""
        wine_id = sample_wine["wine"]["id"]
        name = sample_wine["wine"]["name"]
        client.post(
            f"/edit/{wine_id}",
            data={"name": name, "quantity": "5", "qty_undo": "1"},
            headers=self.XHR,
        )
        assert ("restocked", 2) in self._timeline_actions(db, wine_id)


# ── AI settings ───────────────────────────────────────────────────────────────

class TestAiSettings:
    """Tests for in-app AI settings (/api/ai-settings)."""

    XHR = {"X-Requested-With": "XMLHttpRequest"}

    def test_save_and_overlay(self, client):
        """Saved settings override HA options via load_options()."""
        resp = client.post("/api/ai-settings", json={
            "ai_provider": "anthropic", "anthropic_api_key": "sk-test-123",
            "anthropic_model": "claude-x", "chat_model": "claude-chat",
        })
        assert resp.get_json()["ok"] is True
        import app as wine_app
        opts = wine_app.load_options()
        assert opts["ai_provider"] == "anthropic"
        assert opts["anthropic_api_key"] == "sk-test-123"
        assert opts["anthropic_model"] == "claude-x"
        assert opts["chat_model"] == "claude-chat"

    def test_get_masks_key_values(self, client):
        """GET reports stored keys as booleans and never returns key material."""
        client.post("/api/ai-settings", json={"anthropic_api_key": "sk-secret-456"})
        data = client.get("/api/ai-settings").get_json()
        assert data["ok"] is True
        assert data["keys"]["anthropic_api_key"] is True
        assert "sk-secret-456" not in json.dumps(data)

    def test_empty_key_keeps_stored_value(self, client):
        """An empty api_key field leaves the stored key untouched."""
        client.post("/api/ai-settings", json={"anthropic_api_key": "sk-keep"})
        client.post("/api/ai-settings", json={"anthropic_api_key": "", "anthropic_model": "m2"})
        import app as wine_app
        opts = wine_app.load_options()
        assert opts["anthropic_api_key"] == "sk-keep"
        assert opts["anthropic_model"] == "m2"

    def test_null_deletes_override(self, client):
        """null removes the stored override."""
        client.post("/api/ai-settings", json={"anthropic_api_key": "sk-x"})
        client.post("/api/ai-settings", json={"anthropic_api_key": None})
        import app as wine_app
        assert wine_app.load_options()["anthropic_api_key"] == ""

    def test_unknown_keys_ignored(self, client, db):
        """Only AI setting keys are stored."""
        client.post("/api/ai-settings", json={"currency": "EUR", "evil": "x"})
        assert db.execute("SELECT COUNT(*) AS c FROM app_settings").fetchone()["c"] == 0

    def test_test_endpoint_uses_chat_call(self, client):
        """The test endpoint dispatches to the configured chat provider."""
        client.post("/api/ai-settings", json={
            "ai_provider": "anthropic", "anthropic_api_key": "sk-t", "chat_model": "chat-m",
        })
        with patch("app._call_chat", return_value="OK") as mock_call:
            resp = client.post("/api/ai-settings/test", headers=self.XHR)
        assert resp.get_json()["ok"] is True
        assert resp.get_json()["reply"] == "OK"
        assert mock_call.call_args[0][0] == "anthropic"
        opts_used = mock_call.call_args[0][3]
        assert opts_used["anthropic_model"] == "chat-m"

    def test_test_endpoint_reports_error(self, client):
        """Provider errors surface as 502 with a message."""
        client.post("/api/ai-settings", json={
            "ai_provider": "anthropic", "anthropic_api_key": "sk-t",
        })
        with patch("app._call_chat", side_effect=RuntimeError("bad key")):
            resp = client.post("/api/ai-settings/test", headers=self.XHR)
        assert resp.status_code == 502
        assert "bad key" in resp.get_json()["error"]

    def test_test_endpoint_unconfigured(self, client):
        """Without a configured provider the test endpoint returns 400."""
        resp = client.post("/api/ai-settings/test", headers=self.XHR)
        assert resp.status_code == 400

    def test_openai_compatible_save_and_get(self, client):
        """Base URL, key and model round-trip; GET exposes the base URL."""
        client.post("/api/ai-settings", json={
            "ai_provider": "openai_compatible",
            "openai_compatible_base_url": "http://localhost:11434/v1",
            "openai_compatible_api_key": "sk-local",
            "openai_compatible_model": "llama3.2",
        })
        import app as wine_app
        opts = wine_app.load_options()
        assert opts["ai_provider"] == "openai_compatible"
        assert opts["openai_compatible_base_url"] == "http://localhost:11434/v1"
        assert opts["openai_compatible_model"] == "llama3.2"
        assert wine_app._is_ai_configured(opts) is True
        data = client.get("/api/ai-settings").get_json()
        assert data["settings"]["openai_compatible_base_url"] == "http://localhost:11434/v1"
        assert data["settings"]["openai_compatible_model"] == "llama3.2"
        assert data["keys"]["openai_compatible_api_key"] is True
        assert "sk-local" not in json.dumps(data)

    def test_test_endpoint_openai_compatible(self, client):
        """The test endpoint dispatches to the OpenAI-compatible chat call."""
        client.post("/api/ai-settings", json={
            "ai_provider": "openai_compatible",
            "openai_compatible_base_url": "http://localhost:11434/v1",
            "openai_compatible_model": "llama3.2",
        })
        with patch("app._call_chat", return_value="OK") as mock_call:
            resp = client.post("/api/ai-settings/test", headers=self.XHR)
        assert resp.get_json()["ok"] is True
        assert mock_call.call_args[0][0] == "openai_compatible"
        opts_used = mock_call.call_args[0][3]
        assert opts_used["openai_compatible_base_url"] == "http://localhost:11434/v1"

    def test_saved_none_disables_ai_despite_stored_key(self, client):
        """Choosing "Deaktiviert" in the UI must stick even when a key exists."""
        client.post("/api/ai-settings", json={"anthropic_api_key": "sk-test"})
        client.post("/api/ai-settings", json={"ai_provider": "none"})
        import app as wine_app
        opts = wine_app.load_options()
        assert opts["ai_provider"] == "none"
        assert wine_app._is_ai_configured(opts) is False


class TestAiSettingsAuth:
    """Readonly users must not read or change AI settings."""

    USERS = {"admin": ("secret", "admin"), "viewer": ("pass", "readonly")}

    def test_readonly_cannot_read_or_write(self, auth_client):
        client = auth_client(self.USERS)
        client.post("/login", data={"username": "viewer", "password": "pass"})
        assert client.get("/api/ai-settings").status_code == 403
        resp = client.post("/api/ai-settings", json={"ai_provider": "openai"},
                           headers={"X-Requested-With": "XMLHttpRequest"})
        assert resp.status_code == 403

    def test_admin_can_save(self, auth_client):
        client = auth_client(self.USERS)
        client.post("/login", data={"username": "admin", "password": "secret"})
        resp = client.post("/api/ai-settings", json={"ai_provider": "openai"},
                           headers={"X-Requested-With": "XMLHttpRequest"})
        assert resp.get_json()["ok"] is True


# ── Delete undo ───────────────────────────────────────────────────────────────

class TestDeleteUndo:
    """Deleting a wine can be undone via /api/wine/<id>/restore."""

    XHR = {"X-Requested-With": "XMLHttpRequest"}

    def test_delete_is_restorable(self, client, db, sample_wine):
        """Delete keeps the data restorable and restore brings the wine back."""
        wine_id = sample_wine["wine"]["id"]
        resp = client.post(f"/delete/{wine_id}", headers=self.XHR)
        assert resp.get_json()["restorable"] is True
        assert db.execute("SELECT 1 FROM wines WHERE id=?", (wine_id,)).fetchone() is None

        resp = client.post(f"/api/wine/{wine_id}/restore", headers=self.XHR)
        data = resp.get_json()
        assert data["ok"] is True
        assert data["wine"]["id"] == wine_id
        assert data["wine"]["name"] == sample_wine["wine"]["name"]
        assert data["wine"]["producer"] == sample_wine["wine"]["producer"]

    def test_restore_removes_removed_timeline_entry(self, client, db, sample_wine):
        """Undoing a delete also removes the logged 'removed' entry."""
        wine_id = sample_wine["wine"]["id"]
        client.post(f"/delete/{wine_id}", headers=self.XHR)
        client.post(f"/api/wine/{wine_id}/restore", headers=self.XHR)
        rows = db.execute(
            "SELECT action FROM timeline WHERE wine_id=?", (wine_id,)
        ).fetchall()
        assert "removed" not in [r["action"] for r in rows]

    def test_restore_unknown_wine_404(self, client):
        resp = client.post("/api/wine/99999/restore", headers=self.XHR)
        assert resp.status_code == 404

    def test_restore_twice_404(self, client, sample_wine):
        """A second restore of the same wine is rejected."""
        wine_id = sample_wine["wine"]["id"]
        client.post(f"/delete/{wine_id}", headers=self.XHR)
        client.post(f"/api/wine/{wine_id}/restore", headers=self.XHR)
        resp = client.post(f"/api/wine/{wine_id}/restore", headers=self.XHR)
        assert resp.status_code == 404
