$ErrorActionPreference = "Stop"
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot "web"))
$types = @{ ".html" = "text/html; charset=utf-8"; ".js" = "text/javascript; charset=utf-8"; ".json" = "application/json"; ".png" = "image/png"; ".jpg" = "image/jpeg" }
$listener = New-Object Net.HttpListener
$listener.Prefixes.Add("http://localhost:8124/")
$listener.Start()
Write-Host "http://localhost:8124/ (close this window to stop)"
Start-Process "http://localhost:8124/"
while ($listener.IsListening) {
  $c = $listener.GetContext()
  try {
    $rel = [Uri]::UnescapeDataString($c.Request.Url.AbsolutePath).TrimStart("/")
    if ($rel -eq "") { $rel = "index.html" }
    $path = [IO.Path]::GetFullPath((Join-Path $root $rel))
    if ($path.StartsWith($root + [IO.Path]::DirectorySeparatorChar) -and (Test-Path -LiteralPath $path -PathType Leaf)) {
      $type = $types[[IO.Path]::GetExtension($path).ToLower()]
      if ($type) { $c.Response.ContentType = $type }
      $bytes = [IO.File]::ReadAllBytes($path)
      $c.Response.ContentLength64 = $bytes.Length
      $c.Response.OutputStream.Write($bytes, 0, $bytes.Length)
    } else { $c.Response.StatusCode = 404 }
    $c.Response.Close()
  } catch { }
}
