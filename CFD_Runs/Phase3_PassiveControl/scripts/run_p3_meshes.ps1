$ErrorActionPreference = "Continue"
$py = "D:\ANSYS\ANSYS Inc\ANSYS Student\v261\commonfiles\CPython\3_10\winx64\Release\python\python.exe"
$proj = "D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final"
$env:TEMP = "$proj\_tmp"
$env:TMP  = "$proj\_tmp"
New-Item -ItemType Directory -Force -Path $env:TEMP | Out-Null

$mpipe = "$proj\CFD_Prep\fluent_mesh_pipeline.py"
$domains = "$proj\CFD_Prep\Fluid_Domains"
$p3 = "$proj\CFD_Runs\Phase3_PassiveControl"
$mdir = "$p3\meshes"
$ldir = "$p3\logs"
New-Item -ItemType Directory -Force -Path $mdir,$ldir | Out-Null

function Build-Mesh {
    param(
        [string]$Label,
        [string]$CadFile,
        [string]$OutMsh,
        [string]$LogFile,
        [double]$BoiSize,
        [double]$AirfoilSize,
        [double]$VgSize,
        [double]$MinSize,
        [double]$MaxSize,
        [int]$Cpg,
        [int]$BlLayers,
        [double]$FirstHeight
    )
    Write-Host "=== Building $Label -> $(Split-Path $OutMsh -Leaf) (boi=$BoiSize af=$AirfoilSize vg=$VgSize min=$MinSize cpg=$Cpg bl=$BlLayers) ==="
    & $py -u $mpipe --case optiona-3d --cad "$domains\$CadFile" --out "$OutMsh" `
        --procs 4 --boi-size $BoiSize --airfoil-size $AirfoilSize --vg-size $VgSize `
        --min-size $MinSize --max-size $MaxSize --cells-per-gap $Cpg `
        --bl-layers $BlLayers --first-height $FirstHeight 2>&1 | Out-File "$ldir\$LogFile" -Encoding utf8
    $rc = $LASTEXITCODE
    Write-Host "[$Label] ExitCode=$rc"
    Get-Content "$ldir\$LogFile" | Select-String -Pattern "Minimum Orthogonal|number of interior cells|Mesh Ready|RuntimeError|exceeded|FAILED" | Select-Object -Last 6 | ForEach-Object { Write-Host "  $_" }
    return $rc
}

# 1: Heaviest geometry bellwether first (Case D Hybrid VG+Slot Medium) -> target ~500k-620k cells for clean GCI & GPU speed
$boiM = 1.45; $afM = 0.65; $vgM = 0.17; $minM = 0.080
$rcDm = Build-Mesh -Label "CaseD_Medium" -CadFile "OptionA_3D_CaseD_HybridVG_Domain.x_t" -OutMsh "$mdir\CaseD_3D_Medium.msh.h5" -LogFile "mesh_cased_med.log" `
    -BoiSize $boiM -AirfoilSize $afM -VgSize $vgM -MinSize $minM -MaxSize 58.0 -Cpg 3 -BlLayers 20 -FirstHeight 0.010

if ($rcDm -ne 0) {
    Write-Host "[CaseD_Medium] Exceeded cap or failed; relaxing matched baseline slightly..."
    $boiM = 1.55; $afM = 0.70; $vgM = 0.20; $minM = 0.085
    $rcDm = Build-Mesh -Label "CaseD_Medium_Retry" -CadFile "OptionA_3D_CaseD_HybridVG_Domain.x_t" -OutMsh "$mdir\CaseD_3D_Medium.msh.h5" -LogFile "mesh_cased_med_retry.log" `
        -BoiSize $boiM -AirfoilSize $afM -VgSize $vgM -MinSize $minM -MaxSize 58.0 -Cpg 3 -BlLayers 20 -FirstHeight 0.010
}

# 2-3: Matched Comparative Production Meshes for Cases B & C
$rcB = Build-Mesh -Label "CaseB_Medium" -CadFile "OptionA_3D_CaseB_DeltaVG_Domain.x_t" -OutMsh "$mdir\CaseB_3D_Medium.msh.h5" -LogFile "mesh_caseb_med.log" `
    -BoiSize $boiM -AirfoilSize $afM -VgSize $vgM -MinSize $minM -MaxSize 58.0 -Cpg 3 -BlLayers 20 -FirstHeight 0.010

$rcC = Build-Mesh -Label "CaseC_Medium" -CadFile "OptionA_3D_CaseC_SerratedVG_Domain.x_t" -OutMsh "$mdir\CaseC_3D_Medium.msh.h5" -LogFile "mesh_casec_med.log" `
    -BoiSize $boiM -AirfoilSize $afM -VgSize $vgM -MinSize $minM -MaxSize 58.0 -Cpg 3 -BlLayers 20 -FirstHeight 0.010

# 4: Case D GCI Coarse (~250k-350k cells)
$rcDc = Build-Mesh -Label "CaseD_Coarse" -CadFile "OptionA_3D_CaseD_HybridVG_Domain.x_t" -OutMsh "$mdir\CaseD_3D_Coarse.msh.h5" -LogFile "mesh_cased_coarse.log" `
    -BoiSize 2.50 -AirfoilSize 1.15 -VgSize 0.24 -MinSize 0.10 -MaxSize 60.0 -Cpg 3 -BlLayers 16 -FirstHeight 0.0117

# 5: Case D GCI Fine (target ~840k-990k cells, strictly < 1,048,576; auto-relax if Student cap exceeded)
$rcDf = Build-Mesh -Label "CaseD_Fine" -CadFile "OptionA_3D_CaseD_HybridVG_Domain.x_t" -OutMsh "$mdir\CaseD_3D_Fine.msh.h5" -LogFile "mesh_cased_fine.log" `
    -BoiSize 1.12 -AirfoilSize 0.48 -VgSize 0.12 -MinSize 0.065 -MaxSize 50.0 -Cpg 3 -BlLayers 20 -FirstHeight 0.010

if ($rcDf -ne 0) {
    Write-Host "[CaseD_Fine] Retrying with relaxed BOI/VG size to stay strictly < 1,048,576 cells..."
    $rcDf = Build-Mesh -Label "CaseD_Fine_Retry" -CadFile "OptionA_3D_CaseD_HybridVG_Domain.x_t" -OutMsh "$mdir\CaseD_3D_Fine.msh.h5" -LogFile "mesh_cased_fine_retry.log" `
        -BoiSize 1.22 -AirfoilSize 0.52 -VgSize 0.14 -MinSize 0.070 -MaxSize 52.0 -Cpg 3 -BlLayers 20 -FirstHeight 0.010
}

Write-Host "=== Summary ExitCodes: CaseDm=$rcDm CaseB=$rcB CaseC=$rcC CaseDc=$rcDc CaseDf=$rcDf ==="
if (($rcB -ne 0) -or ($rcC -ne 0) -or ($rcDm -ne 0) -or ($rcDc -ne 0) -or ($rcDf -ne 0)) {
    exit 1
}
exit 0
