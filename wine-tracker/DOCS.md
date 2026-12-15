# Home Assistant App: Wine Tracker

<p align="center">
  <img src="https://raw.githubusercontent.com/xenofex7/ha-wine-tracker/main/logo.png" alt="Wine Tracker logo" width="128">
</p>

![version][version-badge]

Wine Tracker manages your wine cellar from label photo to tasting note,
directly in your Home Assistant sidebar. Snap a photo and let AI fill in the
details, search Vivino for ratings and prices, and ask the AI sommelier to add,
edit or delete wines straight from the chat.

## Screenshots

<p align="center">
  <img src="https://raw.githubusercontent.com/xenofex7/ha-wine-tracker/main/assets/261018_main_screen.png" alt="Cellar overview" width="800">
</p>
<p align="center">
  <img src="https://raw.githubusercontent.com/xenofex7/ha-wine-tracker/main/assets/261018_statistics_screen.png" alt="Statistics with globe and charts" width="800">
</p>
<p align="center">
  <img src="https://raw.githubusercontent.com/xenofex7/ha-wine-tracker/main/assets/261018_add_wine_screen.png" alt="Add a wine via AI, Vivino or manually" width="800">
  <img src="https://raw.githubusercontent.com/xenofex7/ha-wine-tracker/main/assets/261018_wine_edit_screen.png" alt="Edit wine details" width="800">
</p>

## Features

- **Wine cards** with photo, vintage, type, region, grape variety, rating and notes
- **Up to 8 photos per wine** - front label, back label, full bottle (with a bottle-shaped crop) or generic, with a cover of your choice
- **AI wine label recognition** fills in all fields, including maturity phases, taste profile and food pairings (Anthropic, OpenAI, OpenRouter, Ollama, MiniMax, Mistral)
- **AI sommelier on its own page with full cellar CRUD** - chats and the wines in stock in a sidebar; ask about your cellar, upload label photos, and add, edit or delete wines from the conversation, each change shown as a card you confirm before it is saved; sessions persist
- **Transparent AI context** - Settings > Sommelier shows the full text sent to the AI provider and lets you edit the instructions that shape the answers and choose which wine details are included
- **Vivino wine search** - search the full catalogue by name (same index as Vivino's own search bar), see ratings and region, and import directly; a digits-only query loads that exact wine by its Vivino ID
- **Vivino ID management** - view, edit and test Vivino wine links in the edit modal
- **Reload missing data** - re-analyze wines with incomplete fields via AI or Vivino; with a Vivino ID set, exactly that wine is loaded and the ID is never overwritten
- **Star rating** (1-5), quick `+`/`-` quantity buttons and wine duplication
- **Bottle format** from Piccolo (0.1875 l) to Nebuchadnezzar (15 l), auto-detected by AI
- **Cellar view modes** - Cards, List, Grid and a sortable Table view with responsive columns
- **Quick filter** by wine type, vintage year and grape variety
- **Advanced filter** - AND-combined conditions across every field, with text, number, choice and drink-window operators and autocomplete in the inputs
- **Filter presets** - save a filter set under a name, reuse it later, and make the advanced filter the default one
- **Activity timeline** - chronological log of wines added, consumed, restocked and removed
- **Maturity graph** - AI-generated bell curve from Youth to Maturity, Peak and Decline, with a "Today" marker
- **Taste profile and food pairings** - AI-generated body/tannin/acidity/sweetness bars and matching dishes in your language
- **Drink window** (from/until year) with AI estimation
- **Purchase price** with configurable currency
- **Autocomplete** for region, grape variety, purchase source and storage location
- **Interactive 3D globe** showing your wine regions
- **Statistics** for the bottles in stock - drinking status with an "open first" list, drink window chart, stock history with monthly ins and outs and a supply forecast, types and regions, value overview and wines with missing details
- **Backup and restore** - export the whole cellar as a ZIP (JSON + CSV + images) and import it back with a duplicate preview
- **7 themes** with dark and light mode
- **7 languages**: DE, EN, FR, IT, ES, PT, NL
- **REST API** at `/api/summary` for HA sensor integration
- **Fully responsive** - desktop, tablet and mobile

## Configuration

Currency and language are set on the Home Assistant add-on configuration page.

> **Recommended: configure AI inside the app.** **Settings -> AI provider**
> offers a provider picker, model lists loaded from the provider, masked key
> fields and a connection test. Values saved there are stored in the database
> and override both these add-on options and any environment variables. The AI
> options below remain available as an alternative; API keys are masked on the
> configuration page.

### General

| Option | Default | Description |
|--------|---------|-------------|
| `currency` | `CHF` | Currency shown with prices, e.g. `CHF`, `EUR`, `USD`. |
| `language` | `de` | UI language: `de`, `en`, `fr`, `it`, `es`, `pt`, `nl` |

### AI Provider (optional)

Pick one AI provider and configure its API key and model. The AI is used for
label recognition, maturity/taste/food enrichment and the sommelier chat.

| Option | Default | Description |
|--------|---------|-------------|
| `ai_provider` | `none` | `none`, `anthropic`, `openai`, `openrouter`, `ollama`, `minimax`, `mistral`, `openai_compatible` |
| `anthropic_api_key` | _(empty)_ | Claude API key from [console.anthropic.com](https://console.anthropic.com) |
| `anthropic_model` | `claude-opus-4-8` | Anthropic model identifier |
| `openai_api_key` | _(empty)_ | OpenAI API key from [platform.openai.com](https://platform.openai.com) |
| `openai_model` | `gpt-5.5` | OpenAI vision model |
| `openrouter_api_key` | _(empty)_ | OpenRouter API key from [openrouter.ai](https://openrouter.ai) |
| `openrouter_model` | `anthropic/claude-opus-4.8` | Any vision-capable OpenRouter model |
| `ollama_host` | `http://localhost:11434` | Local Ollama server URL |
| `ollama_model` | `llama3.2-vision` | Local Ollama vision model |
| `minimax_api_key` | _(empty)_ | MiniMax API key from [platform.minimaxi.com](https://platform.minimaxi.com) |
| `minimax_model` | `MiniMax-M3` | MiniMax model, vision-capable despite the name |
| `mistral_api_key` | _(empty)_ | Mistral API key from [console.mistral.ai](https://console.mistral.ai) |
| `mistral_model` | `mistral-medium-latest` | Mistral model, use a Pixtral model for label recognition |
| `openai_compatible_base_url` | _(empty)_ | Base URL of any OpenAI-compatible API, e.g. `http://localhost:11434/v1` (Ollama), LM Studio, vLLM |
| `openai_compatible_api_key` | _(empty)_ | Optional - many local servers need no key |
| `openai_compatible_model` | _(empty)_ | Model identifier as the server expects it |
| `chat_model` | _(empty)_ | Separate model for the sommelier chat only. Empty means the chat uses the provider model above. |

> **Tip:** Ollama runs fully local and requires no API key. Pull a vision model
> (`ollama pull llama3.2-vision`) and point `ollama_host` at your Ollama server.

### Sidebar visibility for non-admin users

Home Assistant only shows add-on ingress panels to users with admin rights.
This is enforced by Home Assistant itself and cannot be changed by the add-on.
If other household members should use Wine Tracker, run it in
[standalone Docker mode](https://github.com/xenofex7/ha-wine-tracker#docker-standalone)
with per-user logins, including view-only (readonly) accounts.

## Data Persistence

All data (SQLite database + photos) is stored under `/share/wine-tracker/` -
preserved across add-on updates, restarts and Home Assistant updates.

Back up before updating: **Settings -> Data -> Export backup** writes a ZIP
with the database, a CSV and all images, which **Settings -> Data -> Import**
reads back with a duplicate preview.

## Home Assistant Sensor (Optional)

```yaml
sensor:
  - platform: rest
    name: "Wine Stock"
    resource: "http://localhost:5050/api/summary"
    value_template: "{{ value_json.total_bottles }}"
    unit_of_measurement: "bottles"
    json_attributes:
      - by_type
    scan_interval: 3600
```

## Roadmap

Planned features are tracked in
[ROADMAP.md](https://github.com/xenofex7/ha-wine-tracker/blob/main/ROADMAP.md).

## Documentation

See the full documentation on
[GitHub](https://github.com/xenofex7/ha-wine-tracker).

[version-badge]: https://img.shields.io/badge/version-v1.11.0-blue.svg
