# PhotoDrop Receiver for Windows

The PC half of PhotoDrop. It sits in a small window and saves whatever the iPhone sends.

## Get it
1. On GitHub, open this repository → **Releases** (right side) → **Windows receiver** → download **PhotoDropReceiver.exe**.
2. Put it somewhere handy, e.g. your Desktop or `Documents`. There's nothing to install.

## First run
1. Double-click **PhotoDropReceiver.exe**.
2. **"Windows protected your PC"** (blue box)? That's because the app isn't from a big company. Click **More info → Run anyway**. Only the first time.
3. **Windows Firewall** pops up: tick **Private networks**, then **Allow access**. This is what lets the iPhone reach the PC.
4. Make sure your home WiFi is set to **Private** in Windows: **Settings → Network & internet → Wi-Fi** (or Ethernet) → click your network → **Network profile type: Private**.

The window says *Ready to receive* and shows the PC's name and IP address.

## Send photos
On the iPhone, open PhotoDrop, tap your PC's name, pick photos and send. Each file shows up in the window's list as it arrives.

If the PC isn't listed on the iPhone, type the IP address shown in the window (port 8765).

## Where photos go
**Pictures\PhotoDrop** (that's `C:\Users\<you>\Pictures\PhotoDrop`). Click **Open folder** to see them, or **Change folder…** to pick another one. It remembers your choice.
Files are never overwritten: a second `IMG_0412.HEIC` is saved as `IMG_0412 (1).HEIC`.

## Handy
- **Start with Windows**: tick it in the window and the receiver opens (minimised) every time you log in.
- Close the window to stop receiving.
- HEIC photos won't open? Install the free **HEIF Image Extensions** from the Microsoft Store, or turn off "Send originals" in the iPhone app.

## If the firewall question never appeared, or you clicked Cancel
Start menu → type **Allow an app through Windows Firewall** → **Change settings** → find **PhotoDropReceiver** and tick **Private** → OK.
Not in the list? Click **Allow another app… → Browse…**, pick PhotoDropReceiver.exe, **Add**, then tick **Private**.

## For the curious
`photodrop_receiver.py` is the whole app (Python). GitHub Actions (`.github/workflows/build-windows.yml`) turns it into the .exe and checks it answers the way the iPhone expects (see `PROTOCOL.md`).
