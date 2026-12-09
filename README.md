# PhotoDrop for iPhone

Pick photos and videos on your iPhone and send them to your PC over your home WiFi.

**What's here**
- `PhotoDrop/` – the app's code (Swift / SwiftUI)
- `PROTOCOL.md` – exactly how the iPhone talks to the PC app
- `windows/` – the Windows PC app (PhotoDropReceiver.exe); setup steps in `windows/README.md`
- `test_receiver.py` – a tiny stand-in PC receiver for testing
- `project.yml` and `.github/workflows/build-ipa.yml` – build helpers (explained below)

**What the app does (v1)**
- Finds your PC automatically on the WiFi (Bonjour), or you type its IP address.
- Lets you pick any number of photos/videos with the normal iPhone picker. No access to your whole library is asked for.
- Sends originals (HEIC, full quality) by default; flip the switch to send JPEG instead.
- Shows progress, and says which files failed.

> **Not tested on a real iPhone yet.** It was written without a Mac, so the first build may show a small error or two. Paste them back here and they get fixed.

---

## Installing it on your iPhone

Apple doesn't let you install an app from a file the way Android does. There are two free routes. Both use your normal Apple ID, and **a free Apple ID's app stops opening after 7 days**: you just reinstall it (takes a minute). A paid Apple Developer account ($99/year) makes it last a year.

First, on the iPhone: **Settings → Privacy & Security → Developer Mode → On** (it restarts). You only do this once.

### Route A – you have a Mac (simplest)
1. Install **Xcode** from the Mac App Store (free, large download).
2. Open Terminal and run `brew install xcodegen` (if you don't have Homebrew, get it from brew.sh first).
3. In Terminal, go to this folder and run `xcodegen generate`. A file `PhotoDrop.xcodeproj` appears; double-click it.
4. In Xcode: click **PhotoDrop** at the top of the left sidebar → **Signing & Capabilities** → tick *Automatically manage signing* → **Team**: *Add an Account…* and sign in with your Apple ID. Change *Bundle Identifier* to something unique, e.g. `com.allen.photodrop`.
5. Plug in your iPhone with a cable, pick it in the device menu at the top, press ▶ (Run).
6. First time only, on the iPhone: **Settings → General → VPN & Device Management** → tap your Apple ID → **Trust**.

### Route B – Windows only (no Mac): GitHub build + AltStore
GitHub's free Mac machines build the app. **AltStore** then installs it, and AltServer on your PC renews it every 7 days over WiFi, so you don't have to.

**1. Get the app file (`PhotoDrop.ipa`)**
1. Make a free GitHub account and create a new **private** repository. Upload everything in this folder, including the hidden `.github` folder.
2. In the repository, open **Actions → Build unsigned IPA → Run workflow**. After about 5 minutes, download **PhotoDrop-ipa** from the finished run and unzip it to get `PhotoDrop.ipa`.

**2. Put AltStore on the iPhone (one time)**
1. On Windows, install **iTunes and iCloud from Apple's website** (apple.com), *not* the Microsoft Store versions. AltServer needs these.
2. Download **AltServer for Windows** from altstore.io, install it and run it. A diamond icon appears in the system tray near the clock (it may be under the ^ arrow).
3. Plug in the iPhone with a cable and tap **Trust** on the phone. Open iTunes, click the phone icon and tick **"Sync with this iPhone over Wi-Fi"**, then click Apply. This lets renewals happen without the cable.
4. Click the AltServer tray icon → **Install AltStore** → pick your iPhone. Sign in with your Apple ID.
5. On the iPhone: **Settings → General → VPN & Device Management** → tap your Apple ID → **Trust**.

**3. Install PhotoDrop**
1. Get `PhotoDrop.ipa` onto the iPhone. The easiest way is to save it to iCloud Drive from the PC (or email it to yourself), then save it to **Files** on the phone.
2. Open **AltStore** on the iPhone → **My Apps** → **+** (top left) → choose `PhotoDrop.ipa`.

**Staying installed:** apps from a free Apple ID expire after 7 days. Keep AltServer running on the PC (set it to start with Windows) and keep the phone on the same WiFi. AltStore then refreshes the apps in the background. You can also open AltStore and tap **Refresh All**. A free Apple ID allows 3 sideloaded apps at once, and AltStore itself counts as one.

**If AltStore install fails**, the AltStore troubleshooting guide at faq.altstore.io covers the common errors. Most of them come from using the Microsoft Store version of iTunes/iCloud.

---

## Using it
1. Start **PhotoDropReceiver.exe** on the PC (see `windows/README.md`).
2. iPhone and PC must be on the same WiFi. The first time, the iPhone asks to **allow local network access**: say **Allow** (if you missed it: Settings → PhotoDrop → Local Network).
3. Tap your PC in the list. It should say "Connected to …".
4. Tap **Choose photos and send**, pick, tap **Add**.

**PC not showing?** Windows Firewall often blocks it. When Windows asks, allow it on *Private networks*, and make sure your home WiFi is set to *Private* in Windows. Or type the PC's IP address in the app (on Windows: open Command Prompt, type `ipconfig`, use the *IPv4 Address*).

**HEIC files won't open on Windows?** Install the free *HEIF Image Extensions* from the Microsoft Store, or turn off "Send originals" in the app.
