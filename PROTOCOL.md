# PhotoDrop protocol, version 1

How the iPhone app talks to the PC receiver. The PC app must do exactly this.

## Discovery (Bonjour / mDNS)
- The PC advertises service type `_photodrop._tcp` on the local network.
- Service name: the PC's friendly name (shown in the iPhone list), e.g. "Allen's PC".
- Port: any; default **8765**. TXT record optional: `ver=1`.
- The PC should listen on IPv4 (`0.0.0.0`). The iPhone resolves to an IPv4 address.
- If Bonjour can't work, the user can type the PC's IP and port in the app.

## HTTP endpoints (plain HTTP, no TLS, LAN only)

### GET /ping
Reply `200` with JSON: `{"name": "Allen's PC", "ver": 1}`

### POST /upload
- Body: the raw bytes of one file (not multipart).
- `X-Filename`: original file name, percent-encoded UTF-8 (e.g. `IMG_0412.HEIC`). Decode it.
- `Content-Type`: the file's MIME type, e.g. `image/heic`, `image/jpeg`, `video/quicktime`.
- `Content-Length`: set by the iPhone.
- The PC saves the file into its chosen folder. It must:
  - strip any path parts from the name (keep only the base name) to stay inside the folder,
  - not overwrite an existing file: add ` (1)`, ` (2)`... before the extension.
- Reply `200` with JSON `{"saved": "<final file name>"}`. Any other status counts as failed.

Files are sent one at a time, in the order picked. Videos can be several GB, so stream the body to disk rather than holding it in memory.
