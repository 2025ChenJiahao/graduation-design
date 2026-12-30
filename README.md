# 脉图 ArteryLab

冠状动脉 CTA 研究与复核工作站。本仓库包括 React 医生工作站、管理后台、FastAPI 后端、DICOM/NIfTI 影像处理、YOLO 研究实验、微信小程序和 Blender 三维教学模型。

**版本** V0.3 本地工程验证版，仅供科研教学。斑块检测尚无真实标注独立测试，不能用于临床诊断。公开 ImageCAS 开发样本参与过参数调整。合成训练只验证流程可运行。

[V0.3 验收记录](release/V0.3.md) · [设计拆解与规格](docs/design-v0.3.md) · [离线改版对照](release/V0.3-compare.html) · [实机录屏](release/v0.3-exhibit/exhibit.webm) · [医生工作站截图](release/v0.3-screenshots/doctor.png) · [管理后台截图](release/v0.3-screenshots/admin.png) · [YOLO 实验说明](research/README.md) · [论文阶段稿](paper/main.pdf) · [演示脚本](paper/答辩演示.md)

![医生工作站](release/v0.3-screenshots/doctor.png)

## 获取和体验

本机已有完整 V0.3 工作目录时直接执行下方快速启动。双击 [V0.3-compare.html](release/V0.3-compare.html) 可离线查看 14 组前后截图、四种屏幕宽度与教学及病例模型操作录像。保持 release 下各子目录相对位置不变。

以下命令获取 **V0.3** 发布快照。原有 version_1.0 分支及标签保留不变，可继续复现旧版。

    git clone --branch v0.3 https://github.com/2025ChenJiahao/graduation-design.git
    cd graduation-design

要获取 main 最新版，可省略 --branch v0.3；要复现旧版，可指定 --branch version_1.0。

## Windows 快速启动

安装 Python 3.12、Node.js 22.12 或 24、npm，以及支持 WebGL 2 的 Edge 或 Chrome。在项目根目录双击 start.cmd。脚本会按需创建 Python 环境、安装依赖、构建前端并启动工作站。

浏览器打开 http://127.0.0.1:8765，点「医生演示」或「管理员演示」。手动登录也可使用下列本地演示账号。

| 角色 | 账号 | 密码 |
|---|---|---|
| 医生 | doctor | ArteryDemo1! |
| 管理员 | admin | ArteryAdmin1! |

Ctrl+C 可停止本机服务。演示密码是公开的，仅适合本机演示。服务只监听 127.0.0.1。

## 前端、后端分别启动

在项目根目录打开两个 PowerShell 窗口。终端 A 创建环境并运行 FastAPI。

    py -3.12 -m venv .venv
    .venv/Scripts/python.exe -m pip install -r requirements.txt
    .venv/Scripts/python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8765

终端 B 安装 Web 依赖并启动前端开发服务器。

    npm.cmd --prefix web ci
    npm.cmd --prefix web run dev -- --host 127.0.0.1

访问 http://127.0.0.1:5173。Vite 将 /api 请求代理到 127.0.0.1:8765。API 文档为 http://127.0.0.1:8765/api/docs。

构建后由 FastAPI 提供前端页面的步骤如下。

    npm.cmd --prefix web run build

保留运行中的后端，再访问 http://127.0.0.1:8765。

macOS/Linux 使用 python3.12 -m venv .venv、.venv/bin/python -m pip install -r requirements.txt 和 .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765。Web 依赖和开发服务器可分别用 npm --prefix web ci、npm --prefix web run dev -- --host 127.0.0.1。运行需要 Python 3.12、Node.js 22.12+ 或 24、npm 和支持 WebGL 2 的浏览器。

## 演示路线

1. 首页向下滚动或点「近看冠脉」。用「医生演示」进入工作总览，打开合成 CTA 病例，点示例标记跳至第 81 层。
2. 查看轴位切片、分割叠加、带标记切片刻度和三维预览。点击「窄窗」再调节 WW / WL，点「默认」恢复。这里只对已裁剪到 −200 至 700 的 8 位 PNG 近似调窗，不能恢复原始 HU。
3. 在三维视图显示中心线，再打开冠脉拉直视图。
4. 保存复核报告，查看报告历史，使用浏览器打印为 PDF。
5. 在病例档案检索、分析任务按状态过滤、报告中心查找病例。进入解剖图谱，滚动或点 01–03 切换观察点。点「自由拆解」或「交互查看」，勾选显隐，点名称聚焦，按方向键旋转。切层模型可调整 1–9 层。
6. 退出并登录管理员演示，查看真实系统统计、账户权限、任务监控、模型设置和审计日志。

顶栏「心脏示意」为独立的 Blender 教学模型。病例重建来源于当前病例的影像处理网格。

### 独立验证病例三维重建

用医生账号点「导入影像」，选择获授权且已脱敏的完整 NIfTI 或同一序列的多张 DICOM，填写研究编号并确认导入。点击「开始分析」，完成后进入「三维重建」→「Blender 重建模型」。首次由本机 Blender 转换该次分析生成的 mesh.json，之后可旋转、缩放或下载 GLB。没有可用网格时检查影像与处理结果，不会显示教学模型。单张普通图片不能精确复原个体解剖。

### 编辑教学模型

四个独立场景见 [art](art/)，文件名以 exhibit- 开头。网页直接读取 [已导出的模型和预览](web/public/exhibit/)，无需预装 Blender 就能操作图谱。若需重新生成，用本机 Blender 5.3 在根目录执行以下命令。重新生成将改写对应的新版场景和导出资产，请先另存手工修改。

    & 'E:\Program Files\Blender Foundation\Blender 5.3\blender.exe' --background --factory-startup --python-exit-code 1 --python art/exhibit.py
    Copy-Item web/public/exhibit/heart.webp miniprogram/src/assets/specimen.webp
    npm.cmd --prefix web run build

路径按实际安装位置替换。仅重建一项可在 Blender 命令最后加 `-- plaque` 等参数。脚本继承 art/heart-editorial.blend，V0.2 原始资产仍保留。

## 项目目录

| 路径 | 功能 |
|---|---|
| backend | FastAPI、认证、角色权限、病例、分析队列、复核报告和操作审计 |
| imaging | DICOM/NIfTI、LPS 坐标、分割候选、中心线、网格和 CPR |
| research | 患者级拆分、YOLO 基线/P2 实验、评价、绘图和推理 |
| web | React、TypeScript、Tailwind、Cornerstone、vtk.js、Three.js |
| miniprogram | 微信医生端登录、病例、状态、切片和报告查阅 |
| art | Blender 教学场景和患者网格转换脚本 |
| paper | 学校格式材料、LaTeX 阶段稿和答辩演示 |
| release | 版本记录和测试截图 |
| start.cmd | Windows 启动前后端 |
| verify.cmd | Windows 运行完整复验 |

医生只访问本人病例。管理员管理用户、权重配置和系统审计。权限由后端校验。

## 数据、账户和模型

SQLite 默认数据库在 .runtime/arterylab.db，影像和分析结果在 .runtime/images/。程序首次启动创建演示账户和合成病例。数据库、原始影像、权重、密钥和本机 .env 文件均不应提交到仓库。

初次初始化可用的配置项：

- ARTERYLAB_RUNTIME 指定数据库及影像目录。
- ARTERYLAB_WEIGHTS 指定可信本地权重目录，默认 weights/。
- ARTERYLAB_DOCTOR_USERNAME、ARTERYLAB_DOCTOR_PASSWORD 设置首次创建的医生账户。
- ARTERYLAB_ADMIN_USERNAME、ARTERYLAB_ADMIN_PASSWORD 设置首次创建的管理员账户。
- ARTERYLAB_SEED_DEMO=0 关闭首次启动的合成病例。
- DATABASE_URL 可连接 PostgreSQL，例如 postgresql+psycopg://user:password@localhost:5432/arterylab。
- ARTERYLAB_BLENDER 指定本机 Blender 可执行文件的绝对路径。

账户只在空数据库初始化时创建，改动环境变量不会重设已有密码。

教学场景 art/heart.blend、art/heart-editorial.blend 和 art/atlas.py 不包含患者数据。患者三维网格取自已分析病例，Blender 转换产物写入该病例的私有结果目录。未配置 Blender 时 vtk.js 三维查看仍可用。

## ImageCAS 开发样本

确认遵循数据集使用条件后，从 ImageCAS 下载首例：

    .venv/Scripts/python.exe -m research.imagecas_sample

文件下载至被忽略的 data/imagecas/，包含 1.img.nii.gz 和 1.label.nii.gz。将影像通过 Web 医生工作站导入。完成分析后，用结果目录和同一病例标注计算掩膜指标：

    .venv/Scripts/python.exe -m research.validate_case .runtime/images/病例ID/结果ID data/imagecas/1.label.nii.gz

首例参与过调参，项目记录 Dice 0.43265，不是独立测试成绩。该数据没有三类斑块框标签，不能据此得出斑块检测结果。数据集入口为 https://www.kaggle.com/datasets/xiaoweixumedicalai/imagecas 。

## 训练和评价

数据清单、患者划分、合成样例、训练和真实标注实验步骤见 research/README.md。帮助命令：

    .venv/Scripts/python.exe -m research.dataset --help
    .venv/Scripts/python.exe -m research.experiment --help

正式实验需要获得授权、完成脱敏、核对三类定义并人工复核的冠脉 CTA 标注。没有可信的本地权重时，病例保持「未评估」。已完成的合成试跑没有命中验证样本目标。

## 微信小程序

微信开发者工具导入 miniprogram/。当前 AppID 是 touristappid，配置供开发演示。开发者工具本机 API 地址是 http://127.0.0.1:8765/api。真机中的 127.0.0.1 是手机自身。

本机真实 AppID 的独立预览副本已编译，并曾成功生成微信官方临时真机预览二维码。公开仓库保留游客配置，不提交真实 AppID、AppSecret、登录状态或预览二维码。使用有相应开发权限的账号登录开发者工具，在 PowerShell 中执行：

    $env:WECHAT_APP_ID = 'wx替换为自己的AppID'
    node miniprogram/prepare-preview.cjs

将 `.runtime/wechat-v03` 导入微信开发者工具。登录页的「离线教学」可在没有 HTTPS 服务及合法域名时浏览 13 张合成切片、预设标记及两版教学报告，无需登录且不发出网络请求。若要在真机使用医生登录和实际病例，仍需已授权的 HTTPS 测试 API 和 request 合法域名；将 miniprogram/src/config.js 中 baseUrl 改为该服务地址（保留 /api），再构建预览副本。真机不使用电脑回环地址。小程序面向医生，管理员请使用 Web 后台。

确认编译成功后，点击微信开发者工具右上角「预览」，让具备相应权限的微信用户扫描工具实时生成的二维码，按工具显示的有效期扫码，先体验离线教学切片和报告；连接获授权的 HTTPS 服务后再测试医生登录及真实接口。不要将临床数据、访问令牌或数据库放入预览包。当前没有开放公网访问。

## 自动复验

Windows 可双击 verify.cmd。也可在根目录按顺序执行：

    .venv/Scripts/python.exe -m pytest backend imaging research -q
    .venv/Scripts/python.exe -m pip check
    npm.cmd --prefix web run build
    node web/tests/smoke.mjs
    npm.cmd --prefix miniprogram ci
    node miniprogram/tests/compile.js
    .venv/Scripts/python.exe miniprogram/tests/integration.py

浏览器和接口测试使用隔离的合成演示数据。小程序自动化模拟微信请求后连接本机 FastAPI，不会修改默认病例数据库。自动测试不能替代独立真实病例评价或真机验收。

XeLaTeX 编译论文阶段稿：

    cd paper
    xelatex -halt-on-error -interaction=nonstopmode main.tex
    xelatex -halt-on-error -interaction=nonstopmode main.tex
    cd ..

### V0.3 额外复验

以下命令在项目根目录执行。先运行 verify.cmd 保证构建完成。两个脚本自动启动隔离库和 Edge，结果保存到终端打印的 .runtime 子目录。录屏测试需要 Blender 和 Playwright 的 FFmpeg。

    node web/tests/layout.mjs
    $env:PLAYWRIGHT_SKIP_BROWSER_GC='1'
    node web/node_modules/playwright/cli.js install ffmpeg
    node web/tests/exhibit.mjs

## 发布记录

- [V0.3 发布和复验结果](release/V0.3.md)

- [V0.2 发布和复验结果](release/V0.2.md)
- [V0.1 初版验收](release/V0.1.md)
- [医生工作站](release/v0.3-screenshots/doctor.png)
- [管理员概览](release/v0.3-screenshots/admin.png)
- [五分钟答辩演示](paper/答辩演示.md)
