# Mozilla PDF.js official viewer

Version: 6.4.299 (official distribution, no custom reader code).
Source: https://github.com/mozilla/pdf.js/releases/tag/v6.4.299
Archive: https://github.com/mozilla/pdf.js/releases/download/v6.4.299/pdfjs-6.4.299-dist.zip
Archive SHA256: f2245eb7ef3f674c872fe568a177bfec15874f5c034613e55d8e307f93ebd86d
License: Apache-2.0; LICENSE and upstream resource notices retained.

Vendored distribution is served locally. The workbench fetches a permitted local
API PDF as a browser Blob and opens the official `web/viewer.html?file=blob:...`.
DOCX preview is a server-produced PDF; no document is sent to a third-party site.
Vendor code is outside the maintained-source 200-line restriction.
Browser verification is pending the independent acceptance stage.
