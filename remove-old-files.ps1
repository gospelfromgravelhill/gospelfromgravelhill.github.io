# Removes the files these fixes no longer use.
# Run from the root of your gospelfromgravelhill.github.io folder (on the dev branch):
#   powershell -ExecutionPolicy Bypass -File .\remove-old-files.ps1
$files = @(
  "assets/css/ie.scss",
  "assets/js/dropcap.min.js",
  "assets/js/jquery-1.11.2.min.js",
  "assets/js/modernizr.custom.15390.js",
  "assets/js/responsive-nav.min.js",
  "assets/lightbox/css/lightbox.css",
  "assets/lightbox/css/lightbox.min.css",
  "assets/lightbox/images/close.png",
  "assets/lightbox/images/loading.gif",
  "assets/lightbox/images/next.png",
  "assets/lightbox/images/prev.png",
  "assets/lightbox/js/lightbox-plus-jquery.js",
  "assets/lightbox/js/lightbox-plus-jquery.min.js",
  "assets/lightbox/js/lightbox-plus-jquery.min.map",
  "assets/lightbox/js/lightbox.js",
  "assets/lightbox/js/lightbox.min.js",
  "assets/lightbox/js/lightbox.min.map",
  "thank-you.md"
)
foreach ($f in $files) {
  if (Test-Path $f) { git rm -q -- $f; Write-Host "Removed $f" } else { Write-Host "Already gone: $f" }
}
if (Test-Path "assets/lightbox") { Remove-Item -Recurse -Force "assets/lightbox"; Write-Host "Removed empty assets/lightbox folder" }
