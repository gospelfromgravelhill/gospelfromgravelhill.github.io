<#
.SYNOPSIS
    Makes small cover images (page 1) for the tract, article and book PDFs, so
    pages show their cover straight away instead of waiting for archive.org.

.DESCRIPTION
    The Gospel from Gravel Hill - built and maintained by From Gravel Hill Enterprises
    https://fromgravelhill.ca/

    For every post that shows a PDF with {% include pdf.html file="..." %}, and
    every book with a book_pdf: line in its front matter, this
    script downloads page 1 from the Internet Archive item, shrinks it to a
    300-pixel-wide JPG (about 15-30 KB) and saves it in assets/covers/, using the
    same folder and name as the PDF:

        tracts/Tract-Zoo-Baby.pdf  ->  assets/covers/tracts/Tract-Zoo-Baby.jpg

    The site uses these automatically (see _includes/pdf.html). Covers that
    already exist are skipped, so run it again whenever you add new tracts.

    Page 1 comes from the page images archive.org makes for each PDF. If a PDF has
    none yet (the articles at the moment), it is listed as "no page images" and
    skipped; the site then shows only the "Open the PDF" button for it.

.EXAMPLE
    From the root of the gospelfromgravelhill.github.io folder:
        powershell -ExecutionPolicy Bypass -File .\tools\make-covers.ps1

.EXAMPLE
    Re-make every cover (for example after replacing a tract PDF):
        powershell -ExecutionPolicy Bypass -File .\tools\make-covers.ps1 -Force

.EXAMPLE
    Re-make only some covers (any part of the PDF name, * allowed):
        powershell -ExecutionPolicy Bypass -File .\tools\make-covers.ps1 -Force -Only Heart-Checkup,More-than-a-Game

.NOTES
    Folded cards: if page 1 shows both sides of a folded card, add one line to
    the tract's front matter and re-make its cover with -Force -Only:
        cover_crop: right-half    (front cover is the right half of page 1)
        cover_crop: left-half     (front cover is the left half of page 1)
#>
[CmdletBinding()]
param(
    [string]$Item = 'gospel-from-gravel-hill-library',
    [int]$Width = 300,
    [ValidateRange(40, 100)][int]$Quality = 80,
    [switch]$Force,
    [string[]]$Only
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'   # makes Invoke-WebRequest much faster in Windows PowerShell

Add-Type -AssemblyName System.Drawing
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

$repo = Split-Path -Parent $PSScriptRoot
$postsDir = Join-Path $repo '_posts'
$coversDir = Join-Path $repo 'assets\covers'

if (-not (Test-Path -LiteralPath $postsDir)) {
    throw "Can't find the _posts folder. Put this script in the repo's tools folder and run it from there."
}

# 1. Find every PDF shown with the pdf.html include or named by book_pdf: (and any cover_crop setting)
$pattern = '(?m)\{%-?\s*include\s+pdf\.html\s+file="([^"]+\.pdf)"|^book_pdf:\s*"?([^"\r\n]+\.pdf)"?\s*$'
$crops = @{}
$pdfs = Get-ChildItem -LiteralPath $postsDir -Recurse -File -Filter '*.md' |
    ForEach-Object {
        $text = Get-Content -LiteralPath $_.FullName -Raw -Encoding UTF8
        $crop = $null
        $cm = [regex]::Match($text, '(?m)^cover_crop:\s*(left-half|right-half)\s*$')
        if ($cm.Success) { $crop = $cm.Groups[1].Value }
        foreach ($m in [regex]::Matches($text, $pattern)) {
            $found = $m.Groups[1].Value
            if (-not $found) { $found = $m.Groups[2].Value.Trim() }
            if ($crop) { $crops[$found] = $crop }
            $found
        }
    } |
    Sort-Object -Unique

if ($Only) {
    # "-Only a,b" arrives as one piece of text when run with -File, so split it here
    $Only = @($Only | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
    $pdfs = @($pdfs | Where-Object {
        $name = $_
        @($Only | Where-Object { $name -like ('*' + $_.Trim('*') + '*') }).Count -gt 0
    })
}

Write-Host ("Found {0} PDFs in the posts." -f @($pdfs).Count)

# JPEG encoder at the chosen quality
$jpegCodec = [Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object { $_.MimeType -eq 'image/jpeg' }
$encoderParams = New-Object Drawing.Imaging.EncoderParameters 1
$encoderParams.Param[0] = New-Object Drawing.Imaging.EncoderParameter ([Drawing.Imaging.Encoder]::Quality, [long]$Quality)

$made = 0; $skipped = 0; $noImages = 0; $failed = 0
$tmp = Join-Path ([IO.Path]::GetTempPath()) ('fgh-cover-' + [guid]::NewGuid().ToString('N') + '.jpg')

foreach ($pdf in $pdfs) {
    $parts = $pdf -split '/'
    $base = [IO.Path]::GetFileNameWithoutExtension($parts[-1])
    $dirParts = @()
    if ($parts.Count -gt 1) { $dirParts = $parts[0..($parts.Count - 2)] }

    $outDir = $coversDir
    foreach ($d in $dirParts) { $outDir = Join-Path $outDir $d }
    $outFile = Join-Path $outDir ($base + '.jpg')

    if ((Test-Path -LiteralPath $outFile) -and -not $Force) { $skipped++; continue }

    # https://archive.org/download/<item>/<dir>/<base>_jp2.zip/<base>_jp2%2F<base>_0000.jp2&ext=jpg
    $enc = [Uri]::EscapeDataString($base)
    $dirUrl = ($dirParts | ForEach-Object { [Uri]::EscapeDataString($_) }) -join '/'
    if ($dirUrl) { $dirUrl += '/' }
    $url = "https://archive.org/download/$Item/$dirUrl${enc}_jp2.zip/${enc}_jp2%2F${enc}_0000.jp2&ext=jpg"

    Write-Host -NoNewline ("{0} ... " -f $pdf)

    # Download (archive.org makes the image on request, so allow time and retry)
    $ok = $false; $missing = $false
    for ($try = 1; $try -le 3 -and -not $ok -and -not $missing; $try++) {
        try {
            Invoke-WebRequest -Uri $url -OutFile $tmp -UseBasicParsing -TimeoutSec 120
            $ok = $true
        } catch {
            $status = $null
            if ($_.Exception.Response) { $status = [int]$_.Exception.Response.StatusCode }
            if ($status -eq 404 -or $status -eq 403) { $missing = $true }
            elseif ($try -lt 3) { Start-Sleep -Seconds (5 * $try) }
        }
    }

    if ($missing) { Write-Host 'no page images on archive.org yet, skipped' -ForegroundColor Yellow; $noImages++; continue }
    if (-not $ok) { Write-Host 'download failed, try again later' -ForegroundColor Red; $failed++; continue }

    # Shrink to $Width pixels wide and save as JPG
    $img = $null; $bmp = $null; $g = $null
    try {
        $img = [Drawing.Image]::FromFile($tmp)

        # Part of page 1 to use (all of it, or one half for folded cards)
        $srcX = 0; $srcW = $img.Width
        switch ($crops[$pdf]) {
            'right-half' { $srcX = [int][Math]::Floor($img.Width / 2); $srcW = $img.Width - $srcX }
            'left-half'  { $srcW = [int][Math]::Floor($img.Width / 2) }
        }

        $w = [Math]::Min($Width, $srcW)
        $h = [int][Math]::Round($img.Height * $w / $srcW)

        $bmp = New-Object Drawing.Bitmap $w, $h
        $g = [Drawing.Graphics]::FromImage($bmp)
        $g.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
        $g.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::HighQuality
        $g.PixelOffsetMode = [Drawing.Drawing2D.PixelOffsetMode]::HighQuality
        $dest = New-Object Drawing.Rectangle 0, 0, $w, $h
        $g.DrawImage($img, $dest, $srcX, 0, $srcW, $img.Height, [Drawing.GraphicsUnit]::Pixel)

        if (-not (Test-Path -LiteralPath $outDir)) { New-Item -ItemType Directory -Path $outDir -Force | Out-Null }
        $bmp.Save($outFile, $jpegCodec, $encoderParams)

        $kb = [Math]::Round((Get-Item -LiteralPath $outFile).Length / 1KB)
        $note = ''
        if ($crops[$pdf]) { $note = ', ' + $crops[$pdf] }
        Write-Host ("made ({0} KB{1})" -f $kb, $note) -ForegroundColor Green
        $made++
    } catch {
        Write-Host ("could not read the image: {0}" -f $_.Exception.Message) -ForegroundColor Red
        $failed++
    } finally {
        if ($g) { $g.Dispose() }
        if ($bmp) { $bmp.Dispose() }
        if ($img) { $img.Dispose() }
        if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Force }
    }
}

Write-Host ''
Write-Host ("Done. Made {0}, already there {1}, no page images {2}, failed {3}." -f $made, $skipped, $noImages, $failed)
Write-Host 'Covers are in assets\covers\. Commit them with the rest of your changes.'
