# 04 软件交付

把前三阶段的数据与模型做成一个可以在 Windows 上安装、双击即用的桌面程序。

## 交付物

| 交付物 | 位置 | 说明 |
| --- | --- | --- |
| 可执行程序 | `代码\dist\学习预警助手\学习预警助手.exe` | PyInstaller `--onedir` 产物，**不是单文件**，需连同 `_internal` 目录一起分发 |
| 安装程序 | `安装程序\学习预警助手_安装程序_1.0.0.exe` | Inno Setup 生成的带向导安装包，52.65 MB |
| 应用源码 | `代码\main.py`、`代码\app\` | tkinter 界面、模型服务、数据导入、Canvas 图表 |
| 部署模型 | `代码\models\deploy_model.joblib` | 由 `03-建模实验\models` 复制，14.74 MB |
| 样例数据 | `代码\样例数据\样例_学员学习记录.csv` | 60 条，覆盖五个概率区间，安装后位于 `安装目录\样例数据\` |
| 界面截图 | `截图\` | 应用四个页签与安装向导全过程 |

## 代码结构

```
代码/
├── main.py                  入口；--selftest 触发打包自检
├── app/
│   ├── ui.py                主窗口：数据导入 / 预测与结果 / 可视化 / 模型与说明
│   ├── model_service.py     模型加载、概率预测、风险分级、干预建议
│   ├── io_tools.py          CSV、粘贴文本、手动录入三种输入的解析与校验
│   ├── charts.py            tkinter Canvas 绘制的柱状图、直方图、折线图
│   ├── selfcheck.py         打包后自检，结果写入 selftest.log
│   └── paths.py             源码运行与 exe 运行的资源路径定位
├── models/                  部署模型与元数据
├── 样例数据/                 内置样例 CSV
├── assets/icon.ico          应用与安装包图标
├── requirements.txt         运行时依赖
└── build/
    ├── build_exe.ps1        PyInstaller 打包脚本
    ├── build_installer.ps1  Inno Setup 编译脚本
    ├── installer.iss        安装脚本（可选安装位置 + 可选桌面快捷方式）
    └── ChineseSimplified.isl 由官方 Default.isl 生成的中文语言文件
```

## 为什么推理端不用 pandas / matplotlib

安装程序必须小于 100 MB，体积几乎全由第三方库决定。pandas 及其依赖 pytz、python-dateutil、tzdata 解包后约 60—80 MB，matplotlib 约 30 MB；两者在应用里只分别承担“读 CSV”和“画图”，用标准库 `csv` 与 tkinter `Canvas` 十几行即可替代，因此：

- 训练端（`03-建模实验`）照常使用 pandas、matplotlib，报告图表由它们生成；
- 推理端把列名换成列序号，`ColumnTransformer` 按位置取列，预测只吃 numpy 数组，因此应用运行环境只需要 numpy + scipy + scikit-learn + joblib。

实测两者预测完全一致：封存测试集上部署模型与训练模型的最大概率偏差为 `0.0`（见 `03-建模实验\outputs\metrics.json` 的 `deploy_parity`）。

## 打包环境

| 项目 | 版本 |
| --- | --- |
| 操作系统 | Windows 10 / 11 x64 |
| Python | 3.12.10 |
| numpy / scipy / scikit-learn / joblib | 1.26.4 / 1.11.4 / 1.4.0 / 1.4.2 |
| PyInstaller | 6.11.1 |
| Inno Setup | 6.5.4（`ISCC.exe` 默认路径 `C:\Program Files (x86)\Inno Setup 6`） |

准备环境：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r 代码\requirements.txt pyinstaller==6.11.1
```

> scipy 必须用 1.11.4。scipy 1.17 与 PyInstaller 6.11.1 的 hook 不匹配，打包后启动会报
> `ModuleNotFoundError: No module named 'scipy._cyutility'`。

## 第一步：源码直接运行

```powershell
cd 代码
..\..\..\.venv\Scripts\python.exe main.py
```

窗口出现、右上角显示“模型：随机森林 300 棵 · 阈值 0.41”即为正常。

## 第二步：打包为可执行程序（非单文件）

一条命令：

```powershell
cd 代码
powershell -ExecutionPolicy Bypass -File build\build_exe.ps1 -Python "C:\path\to\python.exe"
```

脚本内部执行的就是下面这条 PyInstaller 命令（参数含义见注释）：

```powershell
python -m PyInstaller --noconfirm --clean --windowed --name "学习预警助手" `
    --icon "assets\icon.ico" `
    --add-data "models;models" --add-data "样例数据;样例数据" --add-data "assets;assets" `
    --hidden-import sklearn --hidden-import sklearn.ensemble --hidden-import sklearn.pipeline `
    --hidden-import sklearn.compose --hidden-import sklearn.preprocessing --hidden-import sklearn.tree `
    --exclude-module matplotlib --exclude-module pandas --exclude-module PyQt5 `
    --exclude-module PySide6 --exclude-module IPython --exclude-module notebook --exclude-module pytest `
    main.py
```

- `--windowed`：GUI 程序不弹黑色控制台；
- 未使用 `--onefile`：单文件模式每次启动都要把上百兆解压到临时目录，启动慢且易被杀毒软件误判，题目也明确要求非单文件；
- `--add-data`：把模型、样例、图标按相对路径放进 `_internal`，运行时由 `paths.resource()` 定位；
- `--hidden-import sklearn*`：模型是 joblib 反序列化出来的，sklearn 的导入发生在反序列化这一刻，PyInstaller 静态扫描看不到，漏写就会出现“能打开界面但报 `No module named 'sklearn'`”；
- `--exclude-module`：排除应用根本用不到的重型库，直接决定安装包能否压进 100 MB。

产物：`dist\学习预警助手\学习预警助手.exe`，整目录约 195 MB（未压缩）。

验证是否真的能跑（不依赖源码环境）：

```powershell
.\dist\学习预警助手\学习预警助手.exe --selftest
Get-Content .\dist\学习预警助手\selftest.log
```

正常输出：

```
模型加载：成功
阈值：0.41｜特征：8 个
样例数据：60 条
推理：60 条完成，平均概率 0.5024，预警 24 条
退出码：0
```

## 第三步：封装安装程序

安装 Inno Setup 6（https://jrsoftware.org/isdl.php ），确认 `C:\Program Files (x86)\Inno Setup 6\ISCC.exe` 存在，然后：

```powershell
cd 代码
powershell -ExecutionPolicy Bypass -File build\build_installer.ps1
```

等价于：

```powershell
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" build\installer.iss
```

`build\installer.iss` 的关键设置：

| 设置 | 作用 |
| --- | --- |
| `DefaultDirName={autopf}\学习预警助手` 配合 `DisableDirPage=no` | 向导第一步就是目录页，用户可改安装位置 |
| `[Tasks] desktopicon` + `Flags: checkedonce` | 附加任务页提供“创建桌面快捷方式”复选框，默认勾选、可取消 |
| `PrivilegesRequired=lowest` | 按当前用户安装到 `%LocalAppData%\Programs`，全程不弹 UAC |
| `Compression=lzma2/max` + `SolidCompression=yes` | 195 MB 目录压到 52.65 MB |
| `[Languages] MessagesFile: "ChineseSimplified.isl"` | 简体中文向导；官方安装包不带中文，该文件由 `Default.isl` 改写而来 |
| `[Files] ..\样例数据\*.csv -> {app}\样例数据` | 样例随安装包一起装好，用户手册里可直接指明位置 |

产物：`安装程序\学习预警助手_安装程序_1.0.0.exe`，**52.65 MB**（要求 < 100 MB）。

## 安装后验证

在向导中走完“选择安装位置 → 附加任务 → 准备安装 → 安装”，完成后检查：

- 安装目录：`%LocalAppData%\Programs\学习预警助手`，含 `学习预警助手.exe`、`_internal\`、`样例数据\`、`unins000.exe`；
- 开始菜单：`学习预警助手` 程序组；
- 桌面：`学习预警助手` 快捷方式（未取消勾选时）；
- 双击启动，右上角模型徽标显示版本与阈值，即安装成功。

## 常见问题

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| 启动弹窗 `No module named 'sklearn'` | 漏了 `--hidden-import sklearn*` | 按上面的命令重新打包 |
| 启动报 `scipy._cyutility` 缺失或 scipy “seems to be broken” | scipy 1.17 与本机 PyInstaller hook 不兼容 | `pip install scipy==1.11.4` 后重新打包 |
| 安装包超过 100 MB | 混入了 pandas / matplotlib | 检查 `--exclude-module` 是否生效，`_internal` 下不应出现 pandas、matplotlib 目录 |
| 界面中文变成方块 | 目标机缺少微软雅黑 | Windows 10 及以上自带，一般不会出现；可在 `ui.py` 顶部把 `FONT` 改为 `SimHei` |

## 卸载

控制面板“应用和功能”中找到“学习预警助手”卸载，或直接运行安装目录下 `unins000.exe`。卸载会删除程序目录与样例数据，不残留注册表项。