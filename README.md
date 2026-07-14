# Inventory Manager

A Windows desktop inventory management app for hotel/motel supplies. Built with
**PySide6**. The **Google Sheet is the single source of truth** — every read and
write hits it directly via an OAuth (user-login) connection. Low-stock levels
trigger **Gmail email alerts** over SMTP.

## Features

- **Masterlist** — searchable, filterable table of all stock. Filter by
  category and sub-category, or show only low-stock items. Add / edit / delete.
- **Multi-category tagging** — an item can belong to several categories, each
  with an optional sub-category (e.g. King Sheets → `room › bedding` and
  `housekeeping › bedding`).
- **Check In / Out** — record stock movements; check-out is blocked below zero.
- **Low-stock alerts** — when a movement drops an item **below its minimum**, an
  email is sent to the configured recipients.
- **Activity log** — recent check in/out transactions, stored in the sheet.
- **Categories editor** — manage the category → sub-category taxonomy in-app.

## Data model (Google Sheet layout)

Two worksheets are created automatically if missing:

**Inventory**

| Item | Supplier | SupplierCode | Quantity | Unit | Minimum | Categories | Notes | LastUpdated |
|------|----------|--------------|----------|------|---------|------------|-------|-------------|

`Categories` is a single cell holding all tags, e.g. `room>bedding | housekeeping>bedding`.

**Transactions**

| Timestamp | Item | Action | Change | NewQuantity | User | Note |
|-----------|------|--------|--------|-------------|------|------|

## Setup

### 1. Install dependencies

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Create a Google OAuth client (one-time)

1. Go to the [Google Cloud Console](https://console.cloud.google.com/) → create/select a project.
2. Enable the **Google Sheets API** and **Google Drive API**.
3. **APIs & Services → Credentials → Create Credentials → OAuth client ID**.
4. Application type: **Desktop app**. Download the JSON (`client_secret_….json`).
5. Make sure your Google account has **edit access** to the target spreadsheet.

### 3. Configure the app

Run it, open the **Settings** tab, and set:
- **Spreadsheet ID** (pre-filled with the project sheet).
- **OAuth client secret** → browse to the downloaded `client_secret….json`.
- **Gmail alerts**: sender Gmail, a 16-char [App Password](https://myaccount.google.com/apppasswords)
  (requires 2-Step Verification), and recipient(s).

Click **Save & Connect to sheet**. A browser opens once for Google login; the
token is cached in `~/.inventory_manager/`.

### 4. (Optional) Load the starter data

The original sheet CSV was parsed into **126 tagged starter items**
(`inventory/seed_data.json`). To populate the sheet:

- In the app: **Sheet menu → Import starter data…**, or
- From the CLI: `python seed_sheet.py`

> ⚠️ Importing **overwrites** the entire Inventory worksheet.

## Run

```bash
python main.py
```

## Build a Windows .exe

> A Windows executable must be built **on Windows** — PyInstaller does not
> cross-compile. Copy this project folder to a Windows machine with **Python
> 3.10+** installed, then build with the bundled spec.

**Easiest — one click:** double-click **`build_windows.bat`** (or run it from a
Command Prompt in the project folder). It creates a virtual environment,
installs dependencies + PyInstaller, and builds the app. When it finishes:

```
dist\InventoryManager\InventoryManager.exe
```

Distribute (zip) the **entire `dist\InventoryManager` folder** — the `.exe`
needs the files beside it.

**Manual equivalent:**

```bat
py -3 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm InventoryManager.spec
```

The spec (`InventoryManager.spec`) bundles `inventory/seed_data.json` and the
Orbitron/Inter fonts, and builds a windowed (no console) app. To add an icon,
drop `inventory/assets/icon.ico` in place and set `icon='inventory/assets/icon.ico'`
in the spec.

Notes:
- The app writes its config, offline data, and Google token under
  `%USERPROFILE%\.inventory_manager\` on the end user's machine.
- First launch shows the 126 starter items offline; connect a Google Sheet
  (Settings → Save & Connect) to go live.

## Config & secrets

App config (including the Gmail app password) lives in
`~/.inventory_manager/config.json` (chmod 600). It is **not** committed. The
OAuth `client_secret*.json` and cached token are also git-ignored.
