# Browser extension (MV3)

Run `node build.mjs`, then load `dist` with Chrome/Edge's **Load unpacked** developer action. The packaged ZIP can be extracted to the same directory; no store account or user settings are modified by the build.

Select a structured CSV/TSV or single Markdown report table on a normal web page, click the extension, then capture the selection. Open a local source CSV/TSV, confirm key/value/unit/ref mappings, and verify. Only selected structured fields are checked; prose remains unverified. The extension has only activeTab/scripting permissions, no background reader, no storage, no host_permissions and no network requests. It does not rewrite the page or automatically apply suggestions.
