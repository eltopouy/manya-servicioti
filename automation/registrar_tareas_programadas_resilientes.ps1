# -*- coding: utf-8 -*-
<#
.SYNOPSIS
Registrador de Tarea Programada Diaria Resiliente para Manya ServicioTI (v11.0).
Configura una unica actualizacion diaria a las 07:35 hs UY sin fallos de codificacion
por el caracter 'e' con tilde en el perfil de usuario y evitando colisiones con la
ventana matutina de Blogger Noticias (05:25-07:27) y EV Uruguay (08:00).

.DESCRIPTION
1. Elimina tareas heredadas frecuentes si existen:
   - Manya_Guardian_Autocorreccion (antes cada 60 min)
   - Manya_Madrugada_0005_Hoy_Juega (antes 00:05 hs UY)
2. Registra una unica tarea diaria en el Programador de Tareas de Windows con
   -StartWhenAvailable y -WakeToRun:
   - Manya_Vigilante_Partidos_Y_Prensa (Diario 07:35 hs UY):
     Ejecuta manya_partidos_daemon.py --once -> sync_manya_hub.py (mode=full)
     con limpieza automatica de locks huerfanos, hash semantico anti-spam,
     publicacion segura en Blogger (fuera de ScheduleSafety 05:25-07:15) y
     sincronizacion conflict-free hacia GitHub Pages.
#>

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

Write-Host "=== REGISTRANDO TAREA PROGRAMADA DIARIA RESILIENTE DE MANYA SERVICIOTI v11.0 ===" -ForegroundColor Yellow

$pythonCmd = (Get-Command python.exe -ErrorAction SilentlyContinue).Source
if (-not $pythonCmd) {
    $pythonCmd = "$env:LOCALAPPDATA\Programs\Python\Python314\python.exe"
}

$repoDir = "$env:USERPROFILE\.gemini\antigravity\scratch\manya_servicioti"
$automationDir = "$repoDir\automation"

$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -WakeToRun `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 20) `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 5) `
    -MultipleInstances IgnoreNew

$principal = New-ScheduledTaskPrincipal `
    -UserId "$env:USERDOMAIN\$env:USERNAME" `
    -LogonType Interactive `
    -RunLevel Limited

# Eliminar tareas heredadas para garantizar 1 sola actualizacion diaria
foreach ($legacyTask in @("Manya_Guardian_Autocorreccion", "Manya_Madrugada_0005_Hoy_Juega")) {
    if (Get-ScheduledTask -TaskName $legacyTask -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $legacyTask -Confirm:$false
        Write-Host "[REMOVED] Eliminada tarea heredada: $legacyTask" -ForegroundColor DarkYellow
    }
}

# Unica tarea activa: Manya_Vigilante_Partidos_Y_Prensa (Diario 07:35 hs UY)
$action1 = New-ScheduledTaskAction -Execute $pythonCmd -Argument "`"$automationDir\manya_partidos_daemon.py`" --once" -WorkingDirectory $repoDir
$trigger1 = New-ScheduledTaskTrigger -Daily -At "07:35:00"
Register-ScheduledTask -TaskName "Manya_Vigilante_Partidos_Y_Prensa" -Action $action1 -Trigger $trigger1 -Settings $settings -Principal $principal -Force | Out-Null
Write-Host "[OK] Registrada: Manya_Vigilante_Partidos_Y_Prensa (Diario 07:35 hs UY, StartWhenAvailable, WakeToRun)" -ForegroundColor Green

Write-Host "=== CONFIGURACION DIARIA v11.0 APLICADA (1 VEZ/DIA A LAS 07:35 HS UY) ===" -ForegroundColor Yellow
