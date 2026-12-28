This is the repository for the yougo.biz website.

## YouGo Hub and deployment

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

`redeploy.bat` requires PowerShell 7 (`pwsh`) and the AWS CLI. It prepares the
Hub, syncs the website to the existing S3 bucket,
uploads the Hub with revalidation headers, and invalidates CloudFront.
The website sync uses `--delete` for the
other site files. The CloudFront cache policy must honor origin revalidation
headers (minimum TTL zero) for Hub updates. Deployment requires configured AWS
credentials and changes the live site.
