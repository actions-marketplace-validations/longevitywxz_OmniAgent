# Excel and Word Office.js add-ins

Release ZIPs already contain `dist`. From the extracted directory run `node serve.mjs --cert YOUR_CERT.pem --key YOUR_KEY.pem`, then sideload `dist/manifest-excel.xml` or `dist/manifest-word.xml`. Catalog manifest version 1.0.0.0 is the Office validator minimum; the product is OmniAgent 0.11.0.

`node build.mjs` builds `dist` plus separate Excel/Word XML manifests. Serve dist on **HTTPS localhost:9443** using a certificate you choose, then sideload the matching manifest via Office's add-in upload/developer workflow. No certificate, Office setting or registry change is made by this repository. For nonlocal deployment, change all manifest URLs to your approved HTTPS host before validation.

Capture a source selection and report selection, confirm mappings, and verify. Excel uses displayed cell text; Word accepts a selected structured CSV/TSV or Markdown table. It does not verify general prose or formula calculations. Only an explicit **Add review comments** click writes local document comments. Capture and verify again if the document changes. No automatic correction or network upload is performed. Excel comments require ExcelApi 1.10; Word comments require a host exposing Range.insertComment. The task pane can preview its offline CSV check in a browser, but preview does not prove Office-host compatibility.
