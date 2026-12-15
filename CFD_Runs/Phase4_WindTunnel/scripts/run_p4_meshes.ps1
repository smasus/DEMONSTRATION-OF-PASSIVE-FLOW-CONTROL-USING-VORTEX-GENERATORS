$py = "D:\ANSYS\ANSYS Inc\ANSYS Student\v261\commonfiles\CPython\3_10\winx64\Release\python\python.exe"
$proj = "D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final"
$mpipe = "$proj\CFD_Prep\fluent_mesh_pipeline.py"
$cadDir = "$proj\CFD_Prep\Fluid_Domains\OptionB_Pitched"
$p4 = "$proj\CFD_Runs\Phase4_WindTunnel"
$mdir = "$p4\meshes"
$logs = "$p4\logs"
New-Item -ItemType Directory -Force -Path $mdir, $logs | Out-Null

$jobs = @(
    @{ tag="OptionB_CaseA_A4";         cad="$cadDir\OptionB_3D_CaseA_Tunnel_A4.x_t";  boi=3.2; af=1.5; ep=3.2 },
    @{ tag="OptionB_CaseA_A8";         cad="$cadDir\OptionB_3D_CaseA_Tunnel_A8.x_t";  boi=3.2; af=1.5; ep=3.2 },
    @{ tag="OptionB_CaseA_A12";        cad="$cadDir\OptionB_3D_CaseA_Tunnel_A12.x_t"; boi=3.2; af=1.5; ep=3.2 },
    @{ tag="OptionB_CaseA_A14";        cad="$cadDir\OptionB_3D_CaseA_Tunnel_A14.x_t"; boi=3.2; af=1.5; ep=3.2 },
    @{ tag="OptionB_CaseA_A16";        cad="$cadDir\OptionB_3D_CaseA_Tunnel_A16.x_t"; boi=3.2; af=1.5; ep=3.2 },
    @{ tag="OptionB_CaseA_A18";        cad="$cadDir\OptionB_3D_CaseA_Tunnel_A18.x_t"; boi=3.2; af=1.5; ep=3.2 },
    @{ tag="OptionB_CaseA_A14_Coarse"; cad="$cadDir\OptionB_3D_CaseA_Tunnel_A14.x_t"; boi=4.6; af=2.2; ep=4.5 },
    @{ tag="OptionB_CaseA_A14_Fine";   cad="$cadDir\OptionB_3D_CaseA_Tunnel_A14.x_t"; boi=2.5; af=1.1; ep=2.5 }
)

$total = $jobs.Count
for ($i = 0; $i -lt $total; $i++) {
    $j = $jobs[$i]
    $outMsh = "$mdir\$($j.tag).msh.h5"
    $log = "$logs\mesh_$($j.tag).log"
    if (Test-Path $outMsh) {
        Write-Host "=== [$($i+1)/$total] SKIP existing $($j.tag) ==="
        continue
    }
    Write-Host "=== [$($i+1)/$total] Meshing $($j.tag) (boi=$($j.boi), af=$($j.af), ep=$($j.ep)) ==="
    & $py -u $mpipe --case optionb-3d --cad $j.cad --out $outMsh --boi-size $j.boi --airfoil-size $j.af --endplate-size $j.ep --cells-per-gap 1 2>&1 | Out-File $log -Encoding utf8
    $ec = $LASTEXITCODE
    $stats = Get-Content $log | Select-String -Pattern "minimum quality|interior cells|Mesh Ready|Error|RuntimeError|exceeded" | ForEach-Object { $_.Line.Trim() }
    Write-Host "  Exit=$ec | $($stats -join ' || ')"
    if ($ec -ne 0) {
        Write-Host "  [WARN] Mesh $($j.tag) failed with exit=$ec"
    }
}
