# 学习预警助手 —— 打包为 Windows 可执行程序（目录形式，禁止单文件）
#
# 用法（在 04-软件交付/代码 目录下执行）：
#   powershell -ExecutionPolicy Bypass -File build\build_exe.ps1
#   powershell -ExecutionPolicy Bypass -File build\build_exe.ps1 -Python "C:\path\to\python.exe"
#
# 产物：dist\学习预警助手\学习预警助手.exe

param(
    [string]$Python = "python",
    [switch]$SkipClean
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "[1/5] 检查解释器与依赖" -ForegroundColor Cyan
& $Python -c "import numpy, scipy, sklearn, joblib, PyInstaller; print('numpy', numpy.__version__, '| scipy', scipy.__version__, '| sklearn', sklearn.__version__, '| PyInstaller', PyInstaller.__version__)"
if ($LASTEXITCODE -ne 0) { throw "依赖不完整，请先执行 pip install -r requirements.txt pyinstaller" }
& $Python -c "import scipy; assert scipy.__version__ == '1.11.4', '请使用 scipy 1.11.4，新版本与 PyInstaller 6.11 的 hook 不兼容'"

Write-Host "[2/5] 校验模型与素材" -ForegroundColor Cyan
foreach ($f in @("models\deploy_model.joblib", "models\model_meta.json",
                 "样例数据\样例_学员学习记录.csv", "assets\icon.ico")) {
    if (-not (Test-Path $f)) { throw "缺少文件：$f（模型应从 03-建模实验\models 复制过来）" }
}
Write-Host ("    deploy_model.joblib {0:N1} MB" -f ((Get-Item "models\deploy_model.joblib").Length / 1MB))

Write-Host "[3/5] PyInstaller 打包（--onedir，非单文件）" -ForegroundColor Cyan
$pyiArgs = @(
    "-m", "PyInstaller",
    "--noconfirm",
    "--windowed",                       # 不弹控制台窗口
    "--name", "学习预警助手",
    "--icon", "assets\icon.ico",
    "--add-data", "models;models",
    "--add-data", "样例数据;样例数据",
    "--add-data", "assets;assets",
    # sklearn 由 joblib 反序列化时动态导入，静态分析看不到，必须显式声明
    "--hidden-import", "sklearn",
    "--hidden-import", "sklearn.ensemble",
    "--hidden-import", "sklearn.pipeline",
    "--hidden-import", "sklearn.compose",
    "--hidden-import", "sklearn.preprocessing",
    "--hidden-import", "sklearn.tree",
    # 应用不复用训练端的 pandas 与 matplotlib，排除以压缩体积
    "--exclude-module", "matplotlib",
    "--exclude-module", "pandas",
    "--exclude-module", "PyQt5",
    "--exclude-module", "PySide6",
    "--exclude-module", "IPython",
    "--exclude-module", "notebook",
    "--exclude-module", "pytest",
    "--exclude-module", "tkinter.test",
    "main.py"
)
if (-not $SkipClean) { $pyiArgs += "--clean" }
& $Python @pyiArgs
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 打包失败" }

Write-Host "[4/5] 启动自检（脱离源码环境验证模型与推理）" -ForegroundColor Cyan
$exe = "dist\学习预警助手\学习预警助手.exe"
if (-not (Test-Path $exe)) { throw "未找到 $exe" }
$log = "dist\学习预警助手\selftest.log"
if (Test-Path $log) { Remove-Item $log -Force }
$p = Start-Process -FilePath (Resolve-Path $exe) -ArgumentList "--selftest" -PassThru -Wait
Get-Content $log -ErrorAction SilentlyContinue | ForEach-Object { "    $_" }
if ($p.ExitCode -ne 0) { throw "自检失败，退出码 $($p.ExitCode)，详见 $log" }

Write-Host "[5/5] 结果" -ForegroundColor Cyan
$size = (Get-ChildItem "dist\学习预警助手" -Recurse -File | Measure-Object -Property Length -Sum).Sum / 1MB
Write-Host ("    {0} 已生成，整目录 {1:N1} MB" -f $exe, $size) -ForegroundColor Green
Write-Host "    下一步执行 build\build_installer.ps1 生成安装程序" -ForegroundColor Yellow