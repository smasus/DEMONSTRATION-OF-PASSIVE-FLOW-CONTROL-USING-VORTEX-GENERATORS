$ErrorActionPreference = "Continue"
$py = "D:\ANSYS\ANSYS Inc\ANSYS Student\v261\commonfiles\CPython\3_10\winx64\Release\python\python.exe"
$proj = "D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final"
$env:TEMP = "$proj\_tmp"
$env:TMP  = "$proj\_tmp"

$drv  = "$proj\CFD_Prep\fluent_3d_driver.py"
$p3   = "$proj\CFD_Runs\Phase3_PassiveControl"
$mdir = "$p3\meshes"
$ldir = "$p3\logs"
New-Item -ItemType Directory -Force -Path $ldir | Out-Null

function Run-Driver {
    param([string]$Label, [string[]]$ArgsList, [string]$LogName)
    Write-Host "=== [$Label] Starting $(Get-Date -Format 'HH:mm:ss') ==="
    & $py -u $drv @ArgsList 2>&1 | Out-File "$ldir\$LogName" -Encoding utf8
    $rc = $LASTEXITCODE
    Write-Host "=== [$Label] ExitCode=$rc ($(Get-Date -Format 'HH:mm:ss')) ==="
    Get-Content "$ldir\$LogName" | Select-String -Pattern "\[3D Done\]|Error|Exception|RuntimeError" | ForEach-Object { Write-Host "  $_" }
    return $rc
}

# 1. Fast RTX 4050 GPU Unsteady URANS Post-Stall Runs (warm-started from steady Step 4 .dat.h5, w/ shedding frame capture)
$codes = @()
foreach ($spec in @(
    @{ Case="CaseD"; Msh="CaseD_3D_Medium.msh.h5"; Res="results_cased"; Tag="CaseD_Med"; Alpha="16"; InitTag="CaseD_Med" },
    @{ Case="CaseD"; Msh="CaseD_3D_Medium.msh.h5"; Res="results_cased"; Tag="CaseD_Med"; Alpha="18"; InitTag="CaseD_Med" },
    @{ Case="CaseC"; Msh="CaseC_3D_Medium.msh.h5"; Res="results_casec"; Tag="CaseC_Med"; Alpha="16"; InitTag="CaseC_Med" },
    @{ Case="CaseB"; Msh="CaseB_3D_Medium.msh.h5"; Res="results_caseb"; Tag="CaseB_Med"; Alpha="16"; InitTag="CaseB_Med" }
)) {
    $fdir = "$p3\$($spec.Res)\urans_frames_A$($spec.Alpha)"
    New-Item -ItemType Directory -Force -Path $fdir | Out-Null
    $idat = "$p3\$($spec.Res)\optiona_kw-sst-gpu_U25_A$($spec.Alpha)_$($spec.InitTag).dat.h5"
    $rc = Run-Driver -Label "$($spec.Case)_URANS_A$($spec.Alpha)" -LogName "solve_$($spec.Case.ToLower())_urans_a$($spec.Alpha).log" -ArgsList @(
        "--mesh", "$mdir\$($spec.Msh)", "--config", "option-a", "--uinf", "25", "--alpha", $spec.Alpha,
        "--mode", "kw-sst-gpu", "--unsteady", "--dt", "1e-4", "--tsteps", "200", "--subiters", "10",
        "--init-dat", $idat, "--frame-dir", $fdir, "--frame-every", "6",
        "--tag", $spec.Tag, "--out-dir", "$p3\$($spec.Res)"
    )
    $codes += $rc
}

# 2. 4-CPU Transition-SST Warm-Started Stall/LSB Confirmation (12 & 14 deg, 25 m/s) across Cases D, C, B
foreach ($spec in @(
    @{ Case="CaseD"; Msh="CaseD_3D_Medium.msh.h5"; Res="results_cased"; Tag="CaseD_MedTrans"; InitTag="CaseD_Med"; Alpha="12" },
    @{ Case="CaseD"; Msh="CaseD_3D_Medium.msh.h5"; Res="results_cased"; Tag="CaseD_MedTrans"; InitTag="CaseD_Med"; Alpha="14" },
    @{ Case="CaseC"; Msh="CaseC_3D_Medium.msh.h5"; Res="results_casec"; Tag="CaseC_MedTrans"; InitTag="CaseC_Med"; Alpha="12" },
    @{ Case="CaseC"; Msh="CaseC_3D_Medium.msh.h5"; Res="results_casec"; Tag="CaseC_MedTrans"; InitTag="CaseC_Med"; Alpha="14" },
    @{ Case="CaseB"; Msh="CaseB_3D_Medium.msh.h5"; Res="results_caseb"; Tag="CaseB_MedTrans"; InitTag="CaseB_Med"; Alpha="12" },
    @{ Case="CaseB"; Msh="CaseB_3D_Medium.msh.h5"; Res="results_caseb"; Tag="CaseB_MedTrans"; InitTag="CaseB_Med"; Alpha="14" }
)) {
    $idat = "$p3\$($spec.Res)\optiona_kw-sst-gpu_U25_A$($spec.Alpha)_$($spec.InitTag).dat.h5"
    $rc = Run-Driver -Label "$($spec.Case)_TransSST_A$($spec.Alpha)" -LogName "solve_$($spec.Case.ToLower())_trans_a$($spec.Alpha).log" -ArgsList @(
        "--mesh", "$mdir\$($spec.Msh)", "--config", "option-a", "--uinf", "25", "--alpha", $spec.Alpha,
        "--mode", "transition-sst-t4", "--iters", "160",
        "--init-dat", $idat,
        "--tag", $spec.Tag, "--out-dir", "$p3\$($spec.Res)"
    )
    $codes += $rc
}

Write-Host "=== Step 5 Summary ExitCodes: $($codes -join ',') ==="
if (($codes | Where-Object { $_ -ne 0 }).Count -gt 0) { exit 1 }
exit 0
