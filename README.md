This is the repository for the yougo.biz website.

## Printed device case

`3d files/ParametericCase.scad` generates the device case. Its lid hinge axis
is at the lid rim so the rim seats on the base's alignment shoulder when pinned.
The latch uses the same seating datum to align its 1.2 mm hook with a matching
45-degree catch and 0.25 mm clearance.
The `closed` and `open` previews use that shared axis. Reprint both the base
and lid for the updated catch and hinge, and regenerate any saved 3MF/STL
exports; existing exports are not updated automatically. The case is 6 mm deeper,
with the added space ahead of the front row for lid clearance. Reprint the base,
lid, and logo inlay for the revised depth. Device pocket dimensions are unchanged.
The lid uses 3.5 mm nominal headroom; accounting for the alignment-lip overlap,
the total internal height is 47.7 mm.
The lid artwork is rotated 180 degrees; regenerate both lid and inlay exports.

## YouGo Hub and deployment

### Screenshot artwork

Refresh screenshot-derived images before building and deploying the Hub:

- Regenerate every firmware view with
  `..\YouGoFirmware\tools\lvgl-screen-capture\capture-all.ps1`. The complete
  native-resolution PNG/PPM set is in that repository's
  `build\lvgl-screen-capture\captures`.
- Copy the active/waiting PNGs into the Hub's `assets\firmware`, then use its
  opt-in `test\artwork_capture_test.dart` to export the current welcome artwork
  and connected tracker (see the Hub README for the command).
- Convert `..\YouGoHub\build\artwork\welcome-artwork.png` to the website's
  920 x 713 lossless `html\assets\welcome-artwork.webp`. The tablet crop from
  that same capture is `html\assets\hub-tablet.webp` at 570 x 323.
- Refresh the saved scene textures and render
  [Waddle Waddle - Blue Player View](scenes/waddle-waddle-preview/README.md).
  Preserve version 1's references; the website uses
  `html\assets\waddle-waddle-scene-v2.webp`, generated at 1920 x 1080 from the
  3840 x 2160 `ReferenceImages\waddle-waddle-scene-v2.png`.

Firmware screen textures are actual firmware/LVGL output; Hub artwork is
captured from actual widgets with simulated player data. Neither is a live
hardware connection. Keep image dimensions in the HTML consistent with the
generated assets.

The install landing page is `https://yougo.biz/app`. YouGo Hub is a Flutter
web app, served at `/hubapp/index.html`; browsers offer installation rather
than a separate app-store download. Web Bluetooth requires HTTPS, a compatible
browser and Bluetooth hardware; iOS browsers do not support it.

Build the Hub from the parallel `..\YouGoHub` repository:

```powershell
cd ..\YouGoHub
flutter build web --release --web-content-hash --no-web-resources-cdn --base-href /hubapp/
cd ..\YouGoBiz
.\prepare-hub.ps1
```

The preparation script validates the offline release and copies it into
`html\hubapp`, which is generated and not committed. It overlays files without
deleting older build artifacts. Rebuild and prepare again after Hub changes.
For local testing, serve `html` over HTTP and open `/app/`. The site's
CloudFront clean-URL rule also maps `/app` to `app/index.html`.

To deploy only the Hub without deleting or changing other site files, run
`.\deploy-hub.bat` after building the release. It prepares the Hub, uploads its
files with revalidation headers and the correct WebAssembly content type, and
requests a CloudFront invalidation for `/hubapp/*`. It requires PowerShell 7
(`pwsh`), the AWS CLI, and configured deployment credentials. The script uses
the `yougo-publisher` AWS profile unless `AWS_PROFILE` is already set.

`redeploy.bat` requires PowerShell 7 (`pwsh`) and the AWS CLI. It prepares the
Hub, syncs the website to the existing S3 bucket,
uploads the Hub with revalidation headers, and invalidates CloudFront.
The website sync uses `--delete` for the
other site files. The CloudFront cache policy must honor origin revalidation
headers (minimum TTL zero) for Hub updates. Deployment requires configured AWS
credentials and changes the live site.

## Firmware releases

Each platform has an independent schema-2 manifest at
`https://yougo.biz/firmware/platforms/<product>/latest.json` and immutable
images at `/firmware/releases/<product>/<version>/firmware.bin`. Products are
`waveshare-c6-amoled-216` (platform ID 1, ESP32-C6) and
`waveshare-s3-amoled-216` (platform ID 2, ESP32-S3). Publishing one does not
change the other. The legacy `firmware/latest.json` is no longer generated;
remove that object on the next website deployment. Never replace a release.

Build and sign the touchscreen application in your ESP-IDF environment, keeping
the RSA-3072 signing key outside all repositories. Keep using the same key for
every release; the OTA bootstrap trusts it. Then verify and prepare the release:

```powershell
.\prepare-firmware.ps1 -Platform c6-216 -ImageFile ..\YouGoFirmware\apps\waveshare\build\c6-216\yougo_ws_c6_216.bin `
    -VerificationKey C:\path\outside-repositories\yougo-signing-public.pem
```

Use an environment containing the ESP-IDF `espsecure` command, supply its
path with `-EspSecureCommand`, or use `-PythonCommand python` to invoke
`python -m espsecure` in your ESP-IDF environment. The publisher checks chip,
project identity, signature and the shared firmware version before staging.
Use `-Platform s3-216` for the S3 image. Add `-Publish` to upload the verified image,
publish the manifest last, and invalidate the manifest's CloudFront cache.
This does not build, sign, flash, or deploy the Hub. If the Hub and website
origins differ (for example, local development), configure CORS for the
firmware paths. The hosted Hub on yougo.biz uses same-origin requests.

For the one-command workflow, use `upload_gui_firmware.bat` in the parallel
YouGoFirmware repository. Its default verifies and uploads the already-signed
GUI build. To sign an unsigned image before uploading, pass the private key,
the image path and `/sign`:

```bat
upload_gui_firmware.bat c6-216 "C:\YouGoKeys\yougo-signing-private.pem" "C:\Releases\yougo-0.2.6-unsigned.bin" /sign
```

Keep keys outside all repositories, and keep using the bootstrap's signing key.
Increase `version.txt` before each new firmware release; local and remote
version collisions are rejected. Identical already-published images can be
verified and their manifest republished without overwriting the immutable binary.
The publisher uploads only firmware paths, never signing keys or unrelated site
files. AWS credentials need permission to inspect/create release objects, write
the manifest, and invalidate CloudFront. Publishing does not update devices:
the Hub still asks users to approve the download and group update separately.
S3 has a separate build profile and board adapter. Validate the user-built
image on real S3 hardware before publishing; publishing support alone does not
certify hardware operation.
