$ErrorActionPreference = "Continue"
$py = "D:\ANSYS\ANSYS Inc\ANSYS Student\v261\commonfiles\CPython\3_10\winx64\Release\python\python.exe"
$proj = "D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final"
$env:TEMP = "$proj\_tmp"
$env:TMP  = "$proj\_tmp"

$ext  = "$proj\CFD_Prep\extract_bl_and_taps.py"
$p3a  = "$proj\CFD_Prep\phase3_analysis.py"
$p2   = "$proj\CFD_Runs\Phase2_Baseline"
$p3   = "$proj\CFD_Runs\Phase3_PassiveControl"
$post = "$p3\postproc"
New-Item -ItemType Directory -Force -Path $post | Out-Null

# 1. Analytical Span-Avg, CFU (|X|<=1mm), CFD (|X|>=4.2mm), LSB & % Separation Reduction across all cases
& $py -u $p3a --root $proj
$rcA = $LASTEXITCODE
Write-Host "=== phase3_analysis ExitCode=$rcA ==="

# 2. Extract BL delta_99, theta, shape factor H, wake fullness (x/c = 0.15, 0.20, 0.30, 0.50, 0.80) at CFU & CFD + 14-tap Cp
$jobs = @(
    @{ Name="CaseA_kw_A12"; Cas="$p2\results_3d_polar\optiona_kw-sst-gpu_U25_A12.cas.h5"; SpanCsv=""; CpXy="$p2\results_3d_polar\optiona_kw-sst-gpu_U25_A12_cp.xy" },
    @{ Name="CaseA_kw_A14"; Cas="$p2\results_3d_gci\optiona_kw-sst-gpu_U25_A14_Fine.cas.h5"; SpanCsv=""; CpXy="$p2\results_3d_gci\optiona_kw-sst-gpu_U25_A14_Fine_cp.xy" },
    @{ Name="CaseB_kw_A12"; Cas="$p3\results_caseb\optiona_kw-sst-gpu_U25_A12_CaseB_Med.cas.h5"; SpanCsv="$p3\results_caseb\optiona_kw-sst-gpu_U25_A12_CaseB_Med_span_channels.csv"; CpXy="" },
    @{ Name="CaseB_kw_A14"; Cas="$p3\results_caseb\optiona_kw-sst-gpu_U25_A14_CaseB_Med.cas.h5"; SpanCsv="$p3\results_caseb\optiona_kw-sst-gpu_U25_A14_CaseB_Med_span_channels.csv"; CpXy="" },
    @{ Name="CaseC_kw_A12"; Cas="$p3\results_casec\optiona_kw-sst-gpu_U25_A12_CaseC_Med.cas.h5"; SpanCsv="$p3\results_casec\optiona_kw-sst-gpu_U25_A12_CaseC_Med_span_channels.csv"; CpXy="" },
    @{ Name="CaseC_kw_A14"; Cas="$p3\results_casec\optiona_kw-sst-gpu_U25_A14_CaseC_Med.cas.h5"; SpanCsv="$p3\results_casec\optiona_kw-sst-gpu_U25_A14_CaseC_Med_span_channels.csv"; CpXy="" },
    @{ Name="CaseD_kw_A12"; Cas="$p3\results_cased\optiona_kw-sst-gpu_U25_A12_CaseD_Med.cas.h5"; SpanCsv="$p3\results_cased\optiona_kw-sst-gpu_U25_A12_CaseD_Med_span_channels.csv"; CpXy="" },
    @{ Name="CaseD_kw_A14"; Cas="$p3\results_cased\optiona_kw-sst-gpu_U25_A14_CaseD_Med.cas.h5"; SpanCsv="$p3\results_cased\optiona_kw-sst-gpu_U25_A14_CaseD_Med_span_channels.csv"; CpXy="" },
    @{ Name="CaseA_Trans_A14"; Cas="$p2\results_3d_polar\optiona_transition-sst-t4_U25_A14_MedTrans.cas.h5"; SpanCsv=""; CpXy="$p2\results_3d_polar\optiona_transition-sst-t4_U25_A14_MedTrans_cp.xy" },
    @{ Name="CaseB_Trans_A14"; Cas="$p3\results_caseb\optiona_transition-sst-t4_U25_A14_CaseB_MedTrans.cas.h5"; SpanCsv="$p3\results_caseb\optiona_transition-sst-t4_U25_A14_CaseB_MedTrans_span_channels.csv"; CpXy="" },
    @{ Name="CaseC_Trans_A14"; Cas="$p3\results_casec\optiona_transition-sst-t4_U25_A14_CaseC_MedTrans.cas.h5"; SpanCsv="$p3\results_casec\optiona_transition-sst-t4_U25_A14_CaseC_MedTrans_span_channels.csv"; CpXy="" },
    @{ Name="CaseD_Trans_A14"; Cas="$p3\results_cased\optiona_transition-sst-t4_U25_A14_CaseD_MedTrans.cas.h5"; SpanCsv="$p3\results_cased\optiona_transition-sst-t4_U25_A14_CaseD_MedTrans_span_channels.csv"; CpXy="" }
)

$codes = @($rcA)
foreach ($j in $jobs) {
    if (-not (Test-Path $j.Cas)) {
        Write-Host "[SKIP missing] $($j.Cas)"
        continue
    }
    $args = @("--case", $j.Cas, "--uinf", "25", "--dim", "3", "--xspans", "0.000,0.0055", "--stations", "0.15,0.20,0.30,0.50,0.80", "--out", "$post\bl_taps_$($j.Name).json")
    if ($j.SpanCsv -and (Test-Path $j.SpanCsv)) { $args += @("--span-csv", $j.SpanCsv) }
    elseif ($j.CpXy -and (Test-Path $j.CpXy))   { $args += @("--cp-xy", $j.CpXy) }
    Write-Host "=== Extracting BL & Taps: $($j.Name) ==="
    & $py -u $ext @args
    $codes += $LASTEXITCODE
}

if (($codes | Where-Object { $_ -ne 0 }).Count -gt 0) { exit 1 }
exit 0
