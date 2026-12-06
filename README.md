<p align="center">
  <img src="src/assets/logo.png" width="96" height="96" alt="Cache Shredder logo">
</p>

<h1 align="center">Cache Shredder</h1>

<p align="center">
  A one-click Chrome extension that deletes the browser cache after every page load.<br>
  No settings, no network requests of its own, no changes to the requests you send.
</p>

<p align="center">
  <img alt="Manifest V3" src="https://img.shields.io/badge/manifest-v3-4285F4?logo=googlechrome&logoColor=white">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-green">
  <img alt="No dependencies" src="https://img.shields.io/badge/dependencies-0-brightgreen">
</p>

<p align="center">
  <b>English</b> · <a href="README.ru.md">Русский</a>
</p>

---

## Features

- **On right after installation.** One click on the toolbar icon turns it off and on again.
  The icon is green when on and grey when off.
- **Cleans up after every load.** About a second after a page finishes loading, the whole HTTP cache and the V8 code cache are deleted.
- **Invisible to websites.** Requests are not modified, so it adds nothing to your browser fingerprint.
- **Off means off.** When disabled, the extension does not listen to requests at all and the browser caches as usual.
- **Remembers its state** across browser restarts and Manifest V3 service-worker restarts.
- **Tiny:** one ~100-line service worker, no options page, no dependencies, no analytics.

## Installation

### From a release

1. Download `cache-shredder-x.y.z.zip` from the [latest release](https://github.com/TheRes1stance/cache-shredder/releases/latest) and unzip it.
2. Open `chrome://extensions` and turn on **Developer mode**.
3. Click **Load unpacked** and select the unzipped folder.

### From source

```sh
git clone https://github.com/TheRes1stance/cache-shredder.git
```

Then load the `src/extension/` folder via **Load unpacked** as described above.

Works in Chrome and other Chromium-based browsers (Edge, Brave, Opera, Vivaldi).

## How it works

```mermaid
sequenceDiagram
    participant P as Page
    participant C as Chrome HTTP cache (disk)
    participant E as Cache Shredder
    P->>C: requests are served and written to the cache as usual
    C-->>E: webRequest.onCompleted / onErrorOccurred
    Note over E: wait 1 s after the last request<br>(at most 5 s during continuous traffic)
    E->>C: browsingData.removeCache({ since: 0 })
```

The cache is also cleared right after installation and whenever you turn the extension **on**
(to remove what was there), when you turn it **off** (to remove the last page), and on browser
startup while it is on.

## Permissions

| Permission | Why it is needed |
|---|---|
| `browsingData` | to delete the cache |
| `webRequest` + access to all sites | to know when a page load has finished. Requests are only observed, never modified or blocked |
| `storage` | to remember whether the extension is on |

## Limitations

- **Cached data does reach the disk** and lives there for about a second before it is deleted.
  Deleted files may be recoverable with forensic tools until they are overwritten.
  If you need the cache to never touch the disk, see the next section.
- The **whole** browser cache is cleared, for every site, not only the current tab.
- Pages load slower and use more traffic, because nothing is reused from the disk cache.
- Other site storage (cookies, localStorage, IndexedDB, Service Worker Cache Storage) is not touched.
- In Incognito, Chrome already keeps the cache in memory only.

## Why not block caching entirely?

Chrome gives extensions no API to disable the disk cache. We tested the alternatives:

| Approach | Result |
|---|---|
| Set `Cache-Control: no-store` on responses (declarativeNetRequest) | ❌ Does not work: Chrome writes the response to the cache before extensions modify its headers |
| Add a conditional header to requests (e.g. `If-Unmodified-Since`) | ✅ Disables the cache, but ❌ every request carries an unusual header that servers can use to fingerprint you |
| DevTools "Disable cache" via `chrome.debugger` | ⚠️ Adds `Cache-Control: no-cache` to requests and shows a permanent "debugging this browser" banner |
| **Delete the cache right after loading** (this extension) | ✅ Requests stay untouched; ⚠️ data is on disk for about a second |

If you need the cache to **never** be written to disk, don't use an extension.
Point the cache to a RAM disk instead. Requests are not affected:

```sh
# Linux: /dev/shm is already in memory
google-chrome --disk-cache-dir=/dev/shm/chrome-cache
```

On Windows and macOS, create a RAM disk and pass its path in the same flag,
or set the `DiskCacheDir` policy. Both the HTTP cache and the code cache move there.

## Development

```
src/
  extension/            the extension itself (load this folder unpacked)
  tests/                end-to-end tests: real Chromium + local web server
  scripts/build.py      packs extension/ into dist/cache-shredder-<version>.zip
  scripts/make_icons.py regenerates icons from code (needs rsvg-convert)
  assets/               logo and SVG sources of the icons
.github/workflows/      runs the tests on every push, publishes releases for v* tags
```

All commands below are run from the `src/` folder.

### Running the tests

The tests start Chromium with the extension, load pages from a local server and inspect the
cache folders of the browser profile on disk.

```sh
pip install -r requirements-dev.txt
python -m playwright install chromium
python -m pytest -v tests            # Linux without a display: xvfb-run -a python -m pytest -v tests
```

To use another browser, set `CHROME_PATH` (Chromium or Chrome for Testing; branded Google Chrome
137+ ignores `--load-extension`).

The tests cover:

- the extension is on by default, and installing it clears the existing cache;
- with the extension off, the browser caches normally;
- clicking the icon toggles the state and updates the icon title;
- turning it on clears the existing cache;
- the cache is deleted shortly after a page load (HTTP cache and code cache);
- turning it off restores normal caching;
- it keeps working after Chrome stops its service worker;
- both states (on and off) survive a browser restart;
- request headers are identical with the extension on and off.

### Releasing

1. Bump `version` in `src/extension/manifest.json` and commit.
2. Push a tag with the same version:
   ```sh
   git tag v1.0.1
   git push origin v1.0.1
   ```
3. GitHub Actions runs the tests, builds `cache-shredder-1.0.1.zip` and publishes it
   on the [Releases](https://github.com/TheRes1stance/cache-shredder/releases) page. The release fails if the tag does not match the manifest version.

To build the zip locally (for example, for the Chrome Web Store):

```sh
python scripts/build.py     # -> dist/cache-shredder-<version>.zip
```

## License

[MIT](LICENSE)
