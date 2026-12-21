# 学习预警助手 —— 生成安装程序（Inno Setup 6）
#
# 前置：已执行 build\build_exe.ps1，dist\学习预警助手\ 存在
# 用法（在 04-软件交付/代码 目录下执行）：
#   powershell -ExecutionPolicy Bypass -File build\build_installer.ps1
#
# 产物：..\安装程序\学习预警助手_安装程序_1.0.0.exe

param(
    [string]$Iscc = "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Test-Path "dist\学习预警助手\学习预警助手.exe")) {
    throw "请先执行 build\build_exe.ps1 生成 dist\学习预警助手\"
}
if (-not (Test-Path $Iscc)) {
    throw "未找到 ISCC.exe，请先安装 Inno Setup 6：https://jrsoftware.org/isdl.php"
}

Write-Host "[1/2] 编译安装脚本 installer.iss" -ForegroundColor Cyan
& $Iscc "build\installer.iss"
if ($LASTEXITCODE -ne 0) { throw "Inno Setup 编译失败" }

Write-Host "[2/2] 结果" -ForegroundColor Cyan
$setup = Get-ChildItem "..\安装程序\*.exe" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
$mb = $setup.Length / 1MB
Write-Host ("    {0}  {1:N2} MB" -f $setup.Name, $mb) -ForegroundColor Green
if ($mb -ge 100) { Write-Host "    警告：安装程序超过 100 MB，需要进一步精简依赖" -ForegroundColor Red }
else { Write-Host "    体积满足小于 100 MB 的要求" -ForegroundColor Green }