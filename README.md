<p align="center">
  <img src="web/public/brand/arterylab-mark.svg" width="72" alt="脉图标志">
</p>
<h1 align="center">脉图 · ArteryLab</h1>
<p align="center">冠状动脉 CTA 影像研究与复核工作站</p>
<p align="center">
  <a href="#快速启动">本机体验</a> ·
  <a href="deploy/DEPLOY.md">云端部署</a> ·
  <a href="docs/miniprogram-deploy.md">微信小程序</a> ·
  <a href="research/README.md">YOLO 实验</a> ·
  <a href="release/V0.4.md">版本记录</a>
</p>

> **V0.4 · 科研教学工程版**：Web 医生工作站、管理后台、微信移动复核端、CTA 影像基础管线、三维教学图谱及病例网格重建。尚未完成真实标注斑块的独立评价；不能作为临床诊断、治疗决策或已获审批的医疗产品。

![入口与动态心脏展示](release/v0.4-screenshots/web-login.png)

## 产品能力

| Web 医生工作站 | Web 管理后台 | 微信小程序 |
|---|---|---|
| 工作总览、影像阅片 | 运行概览与模型配置 | 医生登录、离线教学 |
| 病例档案、影像导入 | 用户及角色权限 | 病例列表、任务状态 |
| 分析任务、标记复核 | 任务监控与操作审计 | 切片、复核报告、重建预览 |
| 报告中心、解剖图谱 | 系统统计 | 小脉研究助手 |

医生端面向完整影像操作；小程序定位于移动复核、轻量查询和教学，而非在手机端执行大体积 CTA 重建。服务端校验用户及病例权限。项目使用统一图标、明亮的影像工作台、独立色彩层级、动态教学场景及处理过程动画。小脉提供领域知识和操作说明，支持配置外部模型接口；其回答不替代专业复核。

![合成 CTA 示例的影像阅片工作台](release/v0.4-screenshots/web-reader.png)

| 交互式解剖图谱 | 病例三维重建 |
|---|---|
| ![教学心脏](release/v0.4-screenshots/atlas.png) | ![合成病例网格](release/v0.4-screenshots/web-case-render.png) |
| 管理后台 | 小程序重建预览（本地模拟演示） |
| ![运行与模型管理](release/v0.4-screenshots/web-admin-models.png) | ![移动端](release/v0.4-screenshots/mini.png) |

所有上图均来自本地工程演示，使用合成病例；移动端示意不是公开上线证明。

## 影像与实验管线

```mermaid
flowchart LR
  A["授权脱敏 CTA<br/>DICOM / NIfTI"] --> B["体数据读取<br/>空间坐标与强度"]
  B --> C["基础候选分割<br/>中心线与切片"]
  C --> D["候选标记及 CPR"]
  C --> E["病例网格转换<br/>GLB + PNG"]
  F["可信 YOLO 权重<br/>后续独立标注训练"] -.-> D
  D --> G["医生复核与报告"]
  E --> G
  G --> H["Web / 微信移动复核"]
```

- 单张普通二维图片不能准确复原特定患者的三维解剖。病例三维模型必须来自该病例体数据处理产生的网格；教学图谱则独立存在。
- 未配置可信斑块权重时仅展示基础候选与未评估状态，不把启发式密度判断当作训练模型诊断。
- ImageCAS 首个开发样本参与过调参，记录 Dice 0.43265；不是独立测试成绩，也没有三类斑块框标签。合成训练只用于验证流程，不行使医学评价。
- 真实研究需要授权、脱敏、患者级数据拆分、人工复核标签、独立测试，以及论文指标的可重复实验。详见 [CTA 基线](docs/cta-baseline.md)、[实验文档](research/README.md) 和 [产品边界](docs/product-scope.md)。

## 快速启动

要求：Python 3.12、Node.js 22.12+（或 24）、npm、支持 WebGL 2 的浏览器。Blender 仅在重新制作教学场景或转换病例网格时需要，已导出的教学资产可直接查看。

```powershell
git clone https://github.com/2025ChenJiahao/graduation-design.git
cd graduation-design
.\start.cmd
```

打开 [http://127.0.0.1:8765](http://127.0.0.1:8765)，使用「医生演示」或「管理员演示」。本机配置仅用于回环演示，**不要将演示账户、数据库或默认密码用于互联网**。Ctrl+C 结束服务。

分别开发前后端（Windows）：

```powershell
py -3.12 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
# 另一个终端
npm.cmd --prefix web ci
npm.cmd --prefix web run dev -- --host 127.0.0.1
```

开发页面为 http://127.0.0.1:5173；Vite 代理 /api 到后端。生产前端运行 `npm --prefix web run build` 后由 FastAPI 提供。Linux/macOS 本地环境使用 `python3.12 -m venv .venv` 与 `.venv/bin/python`。

### 推荐演示路线

1. 登录页观看动态心脏，医生演示进入合成 CTA。
2. 切换轴位切片、标记、窗口、分割叠加、CPR；窗口仅对已裁剪 8 位 PNG 近似调整，不恢复原始 HU。
3. 经授权的脱敏完整体数据可导入、运行分析、生成三维 GLB 与渲染图；无网格时不会用教学模型冒充病例。
4. 保存复核报告，查看病例、任务、报告历史及解剖图谱。
5. 试用小脉研究助手；切换管理员体验账户、模型与审计。
6. 小程序查看病例、进展、切片、报告和已生成模型预览，或使用不联网的离线教学。

## 云端部署与数据持久化

推荐 Linux x86_64 云服务器，Docker Compose 单实例 FastAPI + Caddy 自动 HTTPS，持久化数据库、影像和产物。Web 与小程序使用同一 HTTPS 服务和 API。基础镜像不安装大型推理或渲染组件；需要病例 GLB/PNG 时按部署手册启用 Blender，真实 YOLO 推理则待可信权重就绪后启用并验证。部署细节及恢复命令见 [Docker 部署指南](deploy/DEPLOY.md)，购买/备案/容量规划见 [服务器选择](docs/server-selection.md)。

- 小规模工程演示：2 核 4 GB 起，完整流程建议 4 核 8 GB / 120 GB SSD 起；实际影像规模与并发须压测，模型训练 GPU 单独按需租用。
- 公网部署不使用本机 .runtime 数据；首次创建全新私有数据库和强随机凭据，持久卷随容器重启保留。外部助手默认不转发研究内容。
- 网站允许访问不代表所有人拥有病例/管理员权限。仅开放合成匿名教学示例；不接受真实患者数据公开上传。生产发布需核实网站、微信小程序备案及业务资质。
- 自托管模板不是已上线服务，仍需真实域名、云主机、证书、备份与端到端测试。

## 微信小程序

微信开发者工具导入 `miniprogram/`；游客配置和本机 API 用于开发测试。真机回环地址指向手机自身，不会连接电脑。纯离线教学无需后端。在发布真实小程序前，请使用官方 AppID 与合法 HTTPS API 域名，按 [构建与上线指南](docs/miniprogram-deploy.md) 设置、编译和预览。请勿提交 AppSecret、真实 AppID 私有配置、登录令牌或临时预览二维码。真机预览与正式上线不同。

## 仓库结构

| 路径 | 职责 |
|---|---|
| `backend/` | FastAPI、认证、角色权限、病例、任务、报告与审计 |
| `imaging/` | DICOM/NIfTI、坐标、候选分割、中心线与网格 |
| `research/` | 患者级拆分、YOLO 基线/P2、训练及评价 |
| `web/` | React / TypeScript / Vite 医生与管理工作站 |
| `miniprogram/` | 微信原生页面、离线教学和移动复核 |
| `art/` | 可编辑教学场景、三维建模与渲染脚本 |
| `deploy/` | Linux 容器部署、安全默认配置与持久化 |
| `docs/` | 设计、产品、助手、研究及部署说明 |
| `release/` | 版本记录与合成数据演示截图 |

## 数据和可重复验证

本机 SQLite 和影像默认位于 `.runtime/`；可配置 `ARTERYLAB_RUNTIME`、`ARTERYLAB_WEIGHTS`、`ARTERYLAB_BLENDER`。数据库及原始影像、权重、私有环境文件、学校材料初稿和整段演示录像不进入新版本公开提交。生产首次初始化账户需强随机凭据；环境变量不重置已有账户密码。

```powershell
.\verify.cmd
```

测试包括 Python 后端和影像研究、前端构建、浏览器交互和响应式布局、真实工具生成合成病例模型、图谱动效、助手、微信编译及模拟接口联调。详见 [V0.4 验证记录](release/V0.4.md)。自动化不等于真实病例评价，也不等于微信真机发布验收。

研究工具入口：
```powershell
.venv/Scripts/python.exe -m research.dataset --help
.venv/Scripts/python.exe -m research.experiment --help
```

## 版本历史

- [V0.4 · 双端设计、影像流程及云部署准备](release/V0.4.md)
- [V0.3 · 交互图谱与本地工程版](release/V0.3.md)
- [V0.2](release/V0.2.md) · [V0.1](release/V0.1.md)

设计细节：[设计精度](docs/design-precision.md) · [小脉助手](docs/companion.md) · [V0.3 设计记录](docs/design-v0.3.md)。

---

科研教学项目 · 真实临床应用和医学性能尚未验证。