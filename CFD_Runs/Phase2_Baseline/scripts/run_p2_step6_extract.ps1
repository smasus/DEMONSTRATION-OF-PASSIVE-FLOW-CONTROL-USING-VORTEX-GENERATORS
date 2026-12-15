$py = "D:\ANSYS\ANSYS Inc\ANSYS Student\v261\commonfiles\CPython\3_10\winx64\Release\python\python.exe"
$proj = "D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final"
$ext = "$proj\CFD_Prep\extract_bl_and_taps.py"
$anl = "$proj\Experiment_Prep\analyze_cfd_and_tunnel.py"
$p2 = "$proj\CFD_Runs\Phase2_Baseline"
$post = "$p2\postproc"
New-Item -ItemType Directory -Force -Path $post | Out-Null

$cases = @(
    @{name="3D_Fine_kw_U25_A0";       cas="$p2\results_3d_polar\optiona_kw-sst-gpu_U25_A0.cas.h5";             cp="$p2\results_3d_polar\optiona_kw-sst-gpu_U25_A0_cp.xy"; u=25; dim=3},
    @{name="3D_Fine_kw_U25_A12";      cas="$p2\results_3d_polar\optiona_kw-sst-gpu_U25_A12.cas.h5";            cp="$p2\results_3d_polar\optiona_kw-sst-gpu_U25_A12_cp.xy"; u=25; dim=3},
    @{name="3D_Fine_kw_U25_A14";      cas="$p2\results_3d_gci\optiona_kw-sst-gpu_U25_A14_Fine.cas.h5";         cp="$p2\results_3d_gci\optiona_kw-sst-gpu_U25_A14_Fine_cp.xy"; u=25; dim=3},
    @{name="3D_Med_Trans_U25_A12";    cas="$p2\results_3d_polar\optiona_transition-sst-t4_U25_A12_MedTrans.cas.h5"; cp="$p2\results_3d_polar\optiona_transition-sst-t4_U25_A12_MedTrans_cp.xy"; u=25; dim=3}
)

foreach ($c in $cases) {
    Write-Host "=== Extracting $($c.name) ==="
    & $py -u $ext --case $c.cas --uinf $c.u --dim $c.dim --xspan 0.006 --cp-xy $c.cp --out "$post\bl_taps_$($c.name).json"
    Write-Host "  Exit=$LASTEXITCODE"
}

Write-Host "`n=== Full Phase 2 Summary ==="
& $py "$p2\scripts\summarize_phase2.py" | Tee-Object -FilePath "$post\phase2_summary_table.txt"

Write-Host "`n=== analyze_cfd_and_tunnel batch audit ==="
foreach ($sub in @("results_2d","results_3d_gci","results_3d_polar","results_optb")) {
    & $py $anl --cfd-dir "$p2\$sub"
}
