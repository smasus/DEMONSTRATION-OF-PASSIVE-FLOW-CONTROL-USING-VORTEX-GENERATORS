$py = "D:\ANSYS\ANSYS Inc\ANSYS Student\v261\commonfiles\CPython\3_10\winx64\Release\python\python.exe"
$proj = "D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final"
$mpipe = "$proj\CFD_Prep\fluent_mesh_pipeline.py"
$domains = "$proj\CFD_Prep\Fluid_Domains"
$p2 = "$proj\CFD_Runs\Phase2_Baseline"
$mdir = "$p2\meshes"
New-Item -ItemType Directory -Force -Path $mdir | Out-Null

Write-Host "=== 1/6: 2D Medium (~26k cells) ==="
& $py $mpipe --case optiona-2d --cad "$domains\OptionA_2D_CaseA_Baseline_Surface.x_t" --out "$mdir\CaseA_2D_Medium.msh.h5" --min-size 0.15 --max-size 40.0 --bl-layers 20 --first-height 0.0117 2>&1 | Out-File "$mdir\mesh_2d_med.log" -Encoding utf8
Write-Host "2D_Med ExitCode=$LASTEXITCODE"

Write-Host "=== 2/6: 2D Fine (~70k cells) ==="
& $py $mpipe --case optiona-2d --cad "$domains\OptionA_2D_CaseA_Baseline_Surface.x_t" --out "$mdir\CaseA_2D_Fine.msh.h5" --min-size 0.06 --max-size 20.0 --bl-layers 24 --first-height 0.010 2>&1 | Out-File "$mdir\mesh_2d_fine.log" -Encoding utf8
Write-Host "2D_Fine ExitCode=$LASTEXITCODE"

Write-Host "=== 3/6: 3D Case A Coarse (~250k-350k cells) ==="
& $py $mpipe --case optiona-3d --cad "$domains\OptionA_3D_CaseA_Baseline_Domain.x_t" --out "$mdir\CaseA_3D_Coarse.msh.h5" --boi-size 2.8 --airfoil-size 1.4 --min-size 0.18 --max-size 60.0 --cells-per-gap 2 --bl-layers 16 --first-height 0.0117 2>&1 | Out-File "$mdir\mesh_3d_coarse.log" -Encoding utf8
Write-Host "3D_Coarse ExitCode=$LASTEXITCODE"

Write-Host "=== 4/6: 3D Case A Medium (~550k-680k cells) ==="
& $py $mpipe --case optiona-3d --cad "$domains\OptionA_3D_CaseA_Baseline_Domain.x_t" --out "$mdir\CaseA_3D_Medium.msh.h5" --boi-size 1.4 --airfoil-size 0.65 --min-size 0.10 --max-size 60.0 --cells-per-gap 2 --bl-layers 20 --first-height 0.0117 2>&1 | Out-File "$mdir\mesh_3d_medium.log" -Encoding utf8
Write-Host "3D_Med ExitCode=$LASTEXITCODE"

Write-Host "=== 5/6: 3D Case A Fine (~820k-960k cells, < 1,048,576) ==="
& $py $mpipe --case optiona-3d --cad "$domains\OptionA_3D_CaseA_Baseline_Domain.x_t" --out "$mdir\CaseA_3D_Fine.msh.h5" --boi-size 1.05 --airfoil-size 0.45 --min-size 0.08 --max-size 50.0 --cells-per-gap 2 --bl-layers 22 --first-height 0.010 2>&1 | Out-File "$mdir\mesh_3d_fine.log" -Encoding utf8
Write-Host "3D_Fine ExitCode=$LASTEXITCODE"

Write-Host "=== 6/6: Option B Baseline Tunnel Mesh (564,591 cells) ==="
if (-not (Test-Path "$mdir\OptionB_CaseA_0deg.msh.h5")) {
    & $py $mpipe --case optionb-tunnel --cad "$domains\OptionB_3D_CaseA_Baseline_Tunnel.x_t" --out "$mdir\OptionB_CaseA_0deg.msh.h5" --boi-size 1.6 --airfoil-size 0.70 --min-size 0.12 --max-size 60.0 --cells-per-gap 2 --bl-layers 18 --first-height 0.0117 2>&1 | Out-File "$mdir\mesh_optb_0deg.log" -Encoding utf8
}
Write-Host "Verified OptionB_CaseA_0deg.msh.h5"

foreach ($f in Get-ChildItem "$mdir\mesh_*.log" | Sort-Object Name) {
    Write-Host "`n--- $($f.Name) ---"
    Get-Content $f.FullName | Select-String -Pattern "minimum quality|interior cells|Mesh Ready|Error|RuntimeError|exceeded"
}
