$ErrorActionPreference = 'Stop'
$secret = Read-Host 'New Groq API key' -AsSecureString
try {
    $env:GROQ_API_KEY = [System.Net.NetworkCredential]::new('', $secret).Password
    if (!$env:GROQ_API_KEY.StartsWith('gsk_')) { throw 'Expected a Groq API key.' }
    docker compose up -d --build --no-deps --force-recreate backend
    if ($LASTEXITCODE) { throw 'Backend startup failed.' }
} finally {
    Remove-Item Env:GROQ_API_KEY -ErrorAction SilentlyContinue
    $secret.Dispose()
}
