# Servidores de las pruebas de caja negra: API + worker (puerto 8020) y web de producción (3020),
# contra la base aislada `dataflow_calidad`, con IA determinista y correo a un buzón en disco.
#   . .\pruebas-de-calidad\comun\servidores.ps1
#   Iniciar-Servidores      # compila la web si hace falta, arranca y espera a que respondan
#   Detener-Servidores
. "$PSScriptRoot\entorno.ps1"

$Global:ApiUrl = "http://127.0.0.1:8020"
$Global:WebUrl = "http://127.0.0.1:3020"
$Global:Registros = Join-Path $Raiz ".data\calidad-servidores"
$PidsArchivo = Join-Path $Registros "pids.json"

function Esperar-Url([string]$Url, [int]$Segundos = 180) {
    $limite = (Get-Date).AddSeconds($Segundos)
    while ((Get-Date) -lt $limite) {
        try { Invoke-WebRequest $Url -UseBasicParsing -TimeoutSec 5 | Out-Null; return $true } catch { Start-Sleep -Seconds 2 }
    }
    throw "No respondió a tiempo: $Url"
}

function Iniciar-Servidores([switch]$SinCompilar) {
    New-Item -ItemType Directory -Force $Registros, $Outbox | Out-Null
    foreach ($k in $EnvServidor.Keys) { Set-Item "Env:\$k" $EnvServidor[$k] }
    $env:DATAFLOW_ALLOWED_ORIGINS = '["http://127.0.0.1:3020","http://localhost:3020"]'
    $env:API_INTERNAL_URL = $ApiUrl
    if (-not $SinCompilar) {
        Push-Location $Raiz
        npm run build --workspace @dataflow/web *> (Join-Path $Registros "web-build.txt")
        Pop-Location
    }
    $api = Start-Process -FilePath $Py -ArgumentList "-m", "dataflow.bootstrap.run", "--port", "8020", "--with-worker" `
        -WorkingDirectory $Api -PassThru -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $Registros "api.log") -RedirectStandardError (Join-Path $Registros "api.err.log")
    $web = Start-Process -FilePath "npm.cmd" -ArgumentList "run", "start", "--workspace", "@dataflow/web", "--", "--port", "3020", "--hostname", "127.0.0.1" `
        -WorkingDirectory $Raiz -PassThru -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $Registros "web.log") -RedirectStandardError (Join-Path $Registros "web.err.log")
    @{ api = $api.Id; web = $web.Id } | ConvertTo-Json | Set-Content $PidsArchivo
    Esperar-Url "$ApiUrl/health/ready" | Out-Null
    Esperar-Url "$WebUrl/" | Out-Null
    foreach ($k in $EnvServidor.Keys) { Remove-Item "Env:\$k" -ErrorAction SilentlyContinue }
    "Servidores listos: API $ApiUrl (pid $($api.Id)), web $WebUrl (pid $($web.Id))"
}

function Detener-Servidores {
    if (Test-Path $PidsArchivo) {
        $pids = Get-Content $PidsArchivo | ConvertFrom-Json
        foreach ($id in @($pids.api, $pids.web)) {
            # Detiene el proceso y sus hijos (worker, subprocesos, next start).
            taskkill /PID $id /T /F *> $null
        }
        Remove-Item $PidsArchivo
    }
    "Servidores detenidos"
}
