$py = "D:\ANSYS\ANSYS Inc\ANSYS Student\v261\commonfiles\CPython\3_10\winx64\Release\python\python.exe"
$proj = "D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final"
$ext = "$proj\CFD_Prep\extract_bl_and_taps.py"
$p2b = "$proj\CFD_Runs\Phase2_Baseline\results_optb"
$p4 = "$proj\CFD_Runs\Phase4_WindTunnel"
$pol = "$p4\results_polar"
$uns = "$p4\results_urans"
$post = "$p4\postproc"
New-Item -ItemType Directory -Force -Path $post | Out-Null

$jobs = @(
    @{ tag="OptB_U25_A0";           cas="$p2b\optionb_kw-sst-gpu_U25_A0.cas.h5";                                csv="$p2b\optionb_kw-sst-gpu_U25_A0_span_channels.csv";                       cp="$p2b\optionb_kw-sst-gpu_U25_A0_cp.xy";                       pitch=0  },
    @{ tag="OptB_U25_A12";          cas="$pol\optionb_kw-sst-gpu_U25_A12.cas.h5";                               csv="$pol\optionb_kw-sst-gpu_U25_A12_span_channels.csv";                      cp="$pol\optionb_kw-sst-gpu_U25_A12_cp.xy";                      pitch=12 },
    @{ tag="OptB_U25_A14";          cas="$pol\optionb_kw-sst-gpu_U25_A14.cas.h5";                               csv="$pol\optionb_kw-sst-gpu_U25_A14_span_channels.csv";                      cp="$pol\optionb_kw-sst-gpu_U25_A14_cp.xy";                      pitch=14 },
    @{ tag="OptB_U25_A16";          cas="$pol\optionb_kw-sst-gpu_U25_A16.cas.h5";                               csv="$pol\optionb_kw-sst-gpu_U25_A16_span_channels.csv";                      cp="$pol\optionb_kw-sst-gpu_U25_A16_cp.xy";                      pitch=16 },
    @{ tag="OptB_TransSST_U25_A12"; cas="$uns\optionb_transition-sst-t4_U25_A12_OptBTrans.cas.h5";             csv="$uns\optionb_transition-sst-t4_U25_A12_OptBTrans_span_channels.csv";     cp="$uns\optionb_transition-sst-t4_U25_A12_OptBTrans_cp.xy";     pitch=12 },
    @{ tag="OptB_TransSST_U25_A14"; cas="$uns\optionb_transition-sst-t4_U25_A14_OptBTrans.cas.h5";             csv="$uns\optionb_transition-sst-t4_U25_A14_OptBTrans_span_channels.csv";     cp="$uns\optionb_transition-sst-t4_U25_A14_OptBTrans_cp.xy";     pitch=14 },
    @{ tag="OptB_URANS_U25_A16";    cas="$uns\optionb_kw-sst-gpu_urans_U25_A16.cas.h5";                        csv="$uns\optionb_kw-sst-gpu_urans_U25_A16_span_channels.csv";                cp="$uns\optionb_kw-sst-gpu_urans_U25_A16_cp.xy";                pitch=16 }
)

foreach ($j in $jobs) {
    $outJ = "$post\bl_taps_$($j.tag).json"
    if (Test-Path $outJ) {
        Write-Host "=== [SKIP] $($j.tag) already extracted ==="
        continue
    }
    if (-not (Test-Path $j.cas)) {
        Write-Host "=== [MISS] $($j.cas) not found ==="
        continue
    }
    Write-Host "=== Extracting $($j.tag) (pitch=$($j.pitch) deg, xspans=0.000,0.050,0.095) ==="
    $csvArg = @()
    if (Test-Path $j.csv) { $csvArg = @("--span-csv", $j.csv) }
    & $py -u $ext --case $j.cas --uinf 25 --dim 3 --xspans "0.000,0.050,0.095" --stations "0.15,0.20,0.30,0.50,0.80" --cad-pitch $j.pitch --cp-xy $j.cp @csvArg --out $outJ
    Write-Host "  Exit=$LASTEXITCODE"
}
