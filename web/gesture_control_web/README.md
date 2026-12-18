# Gesture App — Final Competition Web Demo

A colorful, camera-controlled interaction demo built with HTML, CSS, JavaScript and MediaPipe Hand Landmarker. No Python server or VS Code is needed **after deployment**.

## Features

- **Pointer mode:** move your index finger to position the glowing virtual pointer; pinch thumb + index finger to click in-app controls and target cards.
- **Final gesture lab:** raise index + middle (other fingers folded) and move vertically to scroll the sample list. Point both index fingers and spread/bring them together to zoom the sample text. Thumb + middle pinch/release triggers the right-click action on a target card; thumb + ring triggers its double-click action. These actions are in-page simulations, not native OS gestures.
- **Drawing mode:** pinch and MOVE to draw a continuous stroke immediately (no long-hold delay). Release to finish. Supports colors, brush size, undo, clear and PNG export.
- **Presentation mode:** pinch the next/previous arrow buttons or swipe left/right to change built-in slides.
- **Open palm:** hold approximately one second to pause/resume camera gesture control.
- On-device hand landmark tracking, overlaid webcam skeleton, stabilization and pinch hysteresis, camera Start/Stop, visible status and action log.
- Full mouse/touch fallback for testing the UI with no webcam.

## Fastest way to share with judges — HTTPS URL

1. Go to **https://app.netlify.com/drop** (Netlify Drop), sign in if required.
2. Unzip the delivery archive and drag the **`gesture_control_web` folder** into Netlify Drop.
3. Open the generated HTTPS website. Click **Start camera** and **Allow**.
4. Bookmark the URL or use Chrome/Edge's *Create shortcut* / *Install as app* option if it is available.

**Alternative GitHub Pages:** Create a repository, upload the files **from inside** `gesture_control_web` to its root, open repository **Settings → Pages**, select **Deploy from a branch** and choose `main / (root)`. Wait for the URL to be published, then open it.

## Running locally once (optional)

Run this in the folder with `index.html`:

```bash
python -m http.server 8000
```

Open **http://localhost:8000**. You can do this from Command Prompt or PowerShell, without opening VS Code. You do **not** need this step after hosting.

## Competition demo sequence (2 minutes)

1. Open website and click **Start camera**. Face the webcam with good lighting and one visible hand.
2. Move the index finger over an **Explore** / **Launch** / **Connect** card, then briefly pinch to click (watch the counter increase).
3. Select **Air drawing**. Pinch and move to draw a shape, choose another color, then click **Save PNG**.
4. Select **Presentation**, pinch **Next**, or swipe sideways.
5. Hold an open palm for one second to pause; release your hand and hold an open palm again to resume.

## Important limitations

- The web version intentionally controls **only its own webpage**, not the native Windows mouse, desktop, volume, other tabs or PowerPoint. Browser security prevents such access. Use the parent desktop project or build GestureApp.exe for real desktop actions.
- Webcam use requires a secure context (HTTPS or localhost) and user permission. A normal `http://192.168.*.*` page is not sufficient.
- The first camera start **needs an internet connection** to download the MediaPipe WASM runtime and hand landmark model. Once hosted, your laptop does not need VS Code or a Python runtime.
- Network policies, privacy extensions or school firewalls may block CDN or model downloads. Test on the actual competition laptop/network before presenting.
- To keep the in-app pointer smooth, keep one hand visible and avoid very low lighting.

## Troubleshooting

- **No webcam:** close other webcam apps; check camera access in the browser and Windows Settings → Privacy & security → Camera.
- **No model loading:** check internet access to `cdn.jsdelivr.net` and `storage.googleapis.com`.
- **Cursor reversed:** this app intentionally mirrors the webcam, so your hand moves in the expected direction.
- **Accidental clicks:** increase Cursor smoothing and ensure thumb/index are separated between clicks.
- **Drawing does nothing:** select Air drawing, move your pointer over the central canvas, then pinch and move.

## Development tests

With Node.js installed, run:

```bash
node --test gesture-core.test.mjs
```

Source entry point: `index.html`. `app.js` contains UI and camera behavior. `gesture-core.mjs` contains testable gesture detection math. `styles.css` provides the layout. No bundler is required.
