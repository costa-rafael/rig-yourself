# Windows: instala (ou remove com -Uninstall) a recolha diária no Agendador de Tarefas.
# Corre todos os dias às 09:00 (e, se o PC estiver desligado a essa hora, assim que ligar).
# Uso: powershell -ExecutionPolicy Bypass -File .\install_daily.ps1
#      powershell -ExecutionPolicy Bypass -File .\install_daily.ps1 -Uninstall
#      $env:PCB_HOUR = "20"; ... .\install_daily.ps1   (outra hora)
param([switch]$Uninstall)
$ErrorActionPreference = "Stop"

$root = $PSScriptRoot
$taskName = "Rig Yourself - recolha diaria"
$hour = if ($env:PCB_HOUR) { [int]$env:PCB_HOUR } else { 9 }

if ($Uninstall) {
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Output "Removido."
    exit 0
}

$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    throw "Ainda não existe o .venv. Corre primeiro o run.ps1."
}
$log = Join-Path $root "data\collector.log"
New-Item -ItemType Directory -Force -Path (Join-Path $root "data") | Out-Null

# cmd /c faz o redirecionamento do log; PYTHONUTF8 evita erros de codificação no ficheiro.
$cmd = 'set PYTHONUTF8=1&& "{0}" -m pcbuilder.collector >> "{1}" 2>&1' -f $py, $log
$action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$cmd`"" -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -Daily -At ([datetime]::Today.AddHours($hour))
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings `
    -Description "Recolhe precos de Rig Yourself todos os dias." -Force | Out-Null

Write-Output "Instalado: recolha diaria as ${hour}:00. Log em $log"
Write-Output "Testar ja: Start-ScheduledTask -TaskName '$taskName'"
