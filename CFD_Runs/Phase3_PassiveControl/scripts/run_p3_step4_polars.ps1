$ErrorActionPreference = "Continue"
$py = "D:\ANSYS\ANSYS Inc\ANSYS Student\v261\commonfiles\CPython\3_10\winx64\Release\python\python.exe"
$proj = "D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final"
$env:TEMP = "$proj\_tmp"
$env:TMP  = "$proj\_tmp"

$drv = "$proj\CFD_Prep\fluent_3d_driver.py"
$p3  = "$proj\CFD_Runs\Phase3_PassiveControl"
$mdir = "$p3\meshes"
$ldir = "$p3\logs"
New-Item -ItemType Directory -Force -Path "$p3\results_gci","$p3\results_caseb","$p3\results_casec","$p3\results_cased",$ldir | Out-Null

function Run-Driver {
    param([string]$Label, [string[]]$ArgsList, [string]$LogName)
    Write-Host "=== [$Label] Starting $(Get-Date -Format 'HH:mm:ss') ==="
    & $py -u $drv @ArgsList 2>&1 | Out-File "$ldir\$LogName" -Encoding utf8
    $rc = $LASTEXITCODE
    Write-Host "=== [$Label] ExitCode=$rc ($(Get-Date -Format 'HH:mm:ss')) ==="
    Get-Content "$ldir\$LogName" | Select-String -Pattern "\[3D Done\]|Error|Exception|RuntimeError" | ForEach-Object { Write-Host "  $_" }
    return $rc
}

# 1. Case D Hybrid VG+Slot GCI Coarse & Fine at 14 deg, 25 m/s (Medium runs in Case D polar below)
$rcG1 = Run-Driver -Label "CaseD_GCI_Coarse_14deg" -LogName "solve_cased_gci_coarse.log" -ArgsList @(
    "--mesh", "$mdir\CaseD_3D_Coarse.msh.h5", "--config", "option-a", "--uinf", "25", "--alpha", "14",
    "--mode", "kw-sst-gpu", "--iters", "900", "--tag", "CaseD_GCI_Coarse", "--out-dir", "$p3\results_gci"
)
$rcG2 = Run-Driver -Label "CaseD_GCI_Fine_14deg" -LogName "solve_cased_gci_fine.log" -ArgsList @(
    "--mesh", "$mdir\CaseD_3D_Fine.msh.h5", "--config", "option-a", "--uinf", "25", "--alpha", "14",
    "--mode", "kw-sst-gpu", "--iters", "900", "--tag", "CaseD_GCI_Fine", "--out-dir", "$p3\results_gci"
)

# 2. Case B (Delta VG) Persistent Warm-Start Polar (0..18 deg at 25 m/s) + Re Sweep (15, 20 m/s at 14 deg)
$rcB1 = Run-Driver -Label "CaseB_Polar_U25" -LogName "solve_caseb_polar_u25.log" -ArgsList @(
    "--mesh", "$mdir\CaseB_3D_Medium.msh.h5", "--config", "option-a", "--uinf", "25",
    "--alphas", "0,4,8,12,14,16,18", "--mode", "kw-sst-gpu", "--iters", "900", "--warm-iters", "700",
    "--tag", "CaseB_Med", "--out-dir", "$p3\results_caseb"
)
$rcB2 = Run-Driver -Label "CaseB_Re15_14deg" -LogName "solve_caseb_u15_a14.log" -ArgsList @(
    "--mesh", "$mdir\CaseB_3D_Medium.msh.h5", "--config", "option-a", "--uinf", "15", "--alpha", "14",
    "--mode", "kw-sst-gpu", "--iters", "700", "--init-dat", "$p3\results_caseb\optiona_kw-sst-gpu_U25_A14_CaseB_Med.dat.h5",
    "--tag", "CaseB_Med", "--out-dir", "$p3\results_caseb"
)
$rcB3 = Run-Driver -Label "CaseB_Re20_14deg" -LogName "solve_caseb_u20_a14.log" -ArgsList @(
    "--mesh", "$mdir\CaseB_3D_Medium.msh.h5", "--config", "option-a", "--uinf", "20", "--alpha", "14",
    "--mode", "kw-sst-gpu", "--iters", "700", "--init-dat", "$p3\results_caseb\optiona_kw-sst-gpu_U25_A14_CaseB_Med.dat.h5",
    "--tag", "CaseB_Med", "--out-dir", "$p3\results_caseb"
)

# 3. Case C (Serrated VG) Persistent Warm-Start Polar (0..18 deg at 25 m/s) + Re Sweep
$rcC1 = Run-Driver -Label "CaseC_Polar_U25" -LogName "solve_casec_polar_u25.log" -ArgsList @(
    "--mesh", "$mdir\CaseC_3D_Medium.msh.h5", "--config", "option-a", "--uinf", "25",
    "--alphas", "0,4,8,12,14,16,18", "--mode", "kw-sst-gpu", "--iters", "900", "--warm-iters", "700",
    "--tag", "CaseC_Med", "--out-dir", "$p3\results_casec"
)
$rcC2 = Run-Driver -Label "CaseC_Re15_14deg" -LogName "solve_casec_u15_a14.log" -ArgsList @(
    "--mesh", "$mdir\CaseC_3D_Medium.msh.h5", "--config", "option-a", "--uinf", "15", "--alpha", "14",
    "--mode", "kw-sst-gpu", "--iters", "700", "--init-dat", "$p3\results_casec\optiona_kw-sst-gpu_U25_A14_CaseC_Med.dat.h5",
    "--tag", "CaseC_Med", "--out-dir", "$p3\results_casec"
)
$rcC3 = Run-Driver -Label "CaseC_Re20_14deg" -LogName "solve_casec_u20_a14.log" -ArgsList @(
    "--mesh", "$mdir\CaseC_3D_Medium.msh.h5", "--config", "option-a", "--uinf", "20", "--alpha", "14",
    "--mode", "kw-sst-gpu", "--iters", "700", "--init-dat", "$p3\results_casec\optiona_kw-sst-gpu_U25_A14_CaseC_Med.dat.h5",
    "--tag", "CaseC_Med", "--out-dir", "$p3\results_casec"
)

# 4. Case D (Hybrid Serrated + Slotted VG) Persistent Warm-Start Polar (0..18 deg at 25 m/s) + Re Sweep
$rcD1 = Run-Driver -Label "CaseD_Polar_U25" -LogName "solve_cased_polar_u25.log" -ArgsList @(
    "--mesh", "$mdir\CaseD_3D_Medium.msh.h5", "--config", "option-a", "--uinf", "25",
    "--alphas", "0,4,8,12,14,16,18", "--mode", "kw-sst-gpu", "--iters", "900", "--warm-iters", "700",
    "--tag", "CaseD_Med", "--out-dir", "$p3\results_cased"
)
$rcD2 = Run-Driver -Label "CaseD_Re15_14deg" -LogName "solve_cased_u15_a14.log" -ArgsList @(
    "--mesh", "$mdir\CaseD_3D_Medium.msh.h5", "--config", "option-a", "--uinf", "15", "--alpha", "14",
    "--mode", "kw-sst-gpu", "--iters", "700", "--init-dat", "$p3\results_cased\optiona_kw-sst-gpu_U25_A14_CaseD_Med.dat.h5",
    "--tag", "CaseD_Med", "--out-dir", "$p3\results_cased"
)
$rcD3 = Run-Driver -Label "CaseD_Re20_14deg" -LogName "solve_cased_u20_a14.log" -ArgsList @(
    "--mesh", "$mdir\CaseD_3D_Medium.msh.h5", "--config", "option-a", "--uinf", "20", "--alpha", "14",
    "--mode", "kw-sst-gpu", "--iters", "700", "--init-dat", "$p3\results_cased\optiona_kw-sst-gpu_U25_A14_CaseD_Med.dat.h5",
    "--tag", "CaseD_Med", "--out-dir", "$p3\results_cased"
)

# Clean redundant multi-file flush stubs from warm-start switches (*_forces_<digits>.out)
Get-ChildItem "$p3\results_*" -Recurse -File | Where-Object { $_.Name -match "_forces_\d+\.out$" } | Remove-Item -Force -ErrorAction SilentlyContinue

$codes = @($rcG1, $rcG2, $rcB1, $rcB2, $rcB3, $rcC1, $rcC2, $rcC3, $rcD1, $rcD2, $rcD3)
Write-Host "=== Step 4 Summary ExitCodes: $($codes -join ',') ==="
if ($codes -contains 1 -or ($codes | Where-Object { $_ -ne 0 }).Count -gt 0) { exit 1 }
exit 0
