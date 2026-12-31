# ArteryLab 单机长期部署（Linux，科研教学）

本目录提供部署方案，不是已购买或已上线的服务器。生产用途仍仅限科研与教学，不是经验证的临床诊断系统。未经授权的真实患者资料不要上传或复制到服务器、GitHub 或第三方问答接口。业务数据只能在本人拥有并授权的服务器中保存，真实数据部署还需完成隐私、伦理、脱敏、访问控制、服务器所在地法规及合规审核。

## 结构与默认权限

- Web 和 API 同域：`https://你的域名/` 与 `https://你的域名/api`。小程序的真实 HTTPS API 地址填写后者，微信公众平台配置同一个合法 request 域名；真机预览/发布仍需自己的官方 AppID 和所需域名资质。不能用本机 127.0.0.1 作为真机长期服务。
- 一个 Docker 应用容器，单 Uvicorn worker、单任务处理线程。同一运行卷有进程独占锁，阻止第二个实例在相同数据卷启动。任务队列是进程内队列；重启后未完成任务会标记中断并可重试，而非宣称自动断点恢复。不要使用多 worker 或多副本扩容。
- SQLite 默认内嵌数据库与私有原始影像、生成结果和报告都保存在命名卷 `arterylab_runtime`；数据库没有网络端口。模型从只读 `deploy/weights` 加载；只有服务器管理者可放入可信本地三类权重，且须管理员在工作站中选择模型。默认不加载任何权重。
- Caddy 为唯一公布端口的容器（80/TCP、443/TCP 和可选 HTTP/3 443/UDP），对应用提供自动 TLS，HTTP 重定向到 HTTPS，应用端口 8765 不映射到主机；只信任固定内部代理 IPv4 的转发头（默认 172.29.83.2），不信任其他来源。若默认 Docker 子网冲突，应同时修改 .env 中 ARTERYLAB_APP_SUBNET 与 ARTERYLAB_PROXY_IPV4 并保持代理 IP 属于该子网。Web 首页及教学资产可公开访问；病例、文件、报告、建模、问答等业务接口必须登录，并按账号所有权隔离。为每个参与者建立独立账号；不要共用医生/管理员账号。
- 生产首次启动必须显式配置两个独立强密码与不同账号。公开本机演示密码或使用它们的历史迁移库将被拒绝，绝不自动重置账号。默认不生成演示病例；医生经认证可手动创建明确标注的合成演示（无患者信息）。用户名、密码与域名在服务器本地 `deploy/.env` 保存，不进入镜像或仓库；Docker 主机与管理员可读取运行配置，因此仅让受信管理员访问主机/Docker socket。不要公网开放 Docker daemon。
- 默认不启用外部自定义问答服务，内置指南独立运行，不要求 Ollama。只有服务器管理者明确将 `ARTERYLAB_ENABLE_CUSTOM_PROVIDER=1` 并重建应用后才启用自定义 HTTPS 问答路径，仍需用户逐次明确同意并避免输入身份信息；服务器不会自动附加病例资料。内置敏感词过滤不是脱敏保障。生产不使用本机模型接口。
- 生产不暴露 API Swagger/OpenAPI；登录限制每来源 IP 五分钟20次、所有来源五分钟120次（进程内，重启清空），限制上传为1 GiB、1024层、DICOM每层16 MiB，生产同一时间只接收一个影像上传。建议另配防火墙/WAF、防攻击及磁盘告警；这些只是基础保护，不等同医疗级安全或高可用架构。
- 镜像以允许列表构建，不包含 Git 历史、`data/`、`.runtime/`、`weights/`、学校论文资料或私有 .env。不要把患者资料放在 `web/public`（这里为公开教学资产）。部署前仍应检查将发布的仓库及静态资源确实无敏感信息。

## 服务器要求与运行
推荐 x86-64 Linux VPS（Debian/Ubuntu），Docker Engine + Docker Compose v2，独立域名的 A/AAAA 记录指向服务器。先向服务商核实内存、磁盘容量、带宽、域名/地区要求。基础单实例实验建议至少4核8GB内存、80GB持久 SSD（非硬性最小规格，取决于影像大小/用户数量）；若 CPU 模型或建模渲染，则建议更多内存与 CPU，实际耗时需压测。允许 SSH 和 HTTPS/HTTP，SSH 限制管理员来源、密钥登录。不能仅靠此文档保证服务全年可用。

把已审查的代码库复制到服务器（不要复制电脑上的 .runtime、病人文件、旧数据库或临时权重）。在项目根目录，使用实际由自己控制并已配置 DNS 的域名，不要照用示例：

```sh
python3 deploy/prepare-env.py 附有合法DNS记录的域名
chmod 600 deploy/.env
mkdir -p deploy/weights
# 编译、启动（首次需访问 npm、PyPI、Docker Hub、Debian 软件源）
docker compose --env-file deploy/.env -f deploy/compose.yaml config --quiet
docker compose --env-file deploy/.env -f deploy/compose.yaml up -d --build
docker compose --env-file deploy/.env -f deploy/compose.yaml ps
docker compose --env-file deploy/.env -f deploy/compose.yaml logs --tail=80 app proxy
```

生成脚本仅首次创建 .env 和随机密码，不会覆盖已存在环境文件；如有既有部署请保护该文件。仅在自己服务器本地读取管理员与医生的初始化账号和密码（不要发到聊天或仓库）。修改 .env 中的初始化密码不等于重置数据库账号；如需正式账号密码恢复，要另行实现有审计的安全运维流程。默认生产须新数据卷。

检查域名、TLS 和 API 冒烟（将示例域名替换为真实域名）：

```sh
curl -fsS https://你的域名/api/healthz
curl -sS -o /dev/null -w '%{http_code}\n' https://你的域名/api/cases
```

预期健康检查为 `{"status":"ok"}`，匿名病例请求为401。随后以初始化医生账号在浏览器登录并用**合成演示、脱敏测试体模**验证导入、分析、阅片、下载、复核和独立账号访问隔离；配置真机小程序前再验证域名合法配置和认证请求。不能用公开共享账号承载患者数据。

## 可选模型与三维导出渲染

- 默认 `ARTERYLAB_WITH_YOLO=0`，不会安装深度学习框架，也不会生成模型诊断结果；基础启发式密度信号、分割、网格和阅片可运行。Linux CPU 版开关 `ARTERYLAB_WITH_YOLO=1` 会从官方 CPU wheel 索引安装 SHA-256 固定的 torch 2.16.0+cpu / torchvision 0.29.1+cpu（lnx x86_64、cp312），并安装 Ultralytics 8.4.266；构建检查 `torch.version.cuda is None`。原 Windows 实验锁为 torchvision 0.29.2；截至本次核验官方 CPU 索引未提供其 Linux cp312 x86_64 wheel，因此单独使用官方 CPU 版0.29.1，其包元数据明确要求 torch>=2.14.0，Ultralytics 对 torchvision 要求>=0.9.0。此处只核验轮子存在、包元数据兼容，尚未在 Linux 运行验证。实际部署的推理结果需重新验证，不能等同论文实验版本。此版本没有训练好的医学权重。仅在获得可信三类别权重后将其放入服务器自己的 `deploy/weights/`（不要进 Git；确保容器 UID10001 能读取文件但没有写权限），管理员选择并验证真实推理。不要加载来历不明的 .pt，因为可能执行任意代码。按 CPU 限制内存和线程，目前只预设 x86-64 Linux wheel；若具体架构无相应版本或镜像源不可达，保持默认关闭，需另外配适配环境。
- 默认 `ARTERYLAB_WITH_BLENDER=0`（浏览病例时的交互网格重建、2D/CPR仍由基础流程提供）。设为1 后，构建安装 Debian trixie 仓库的 Blender 4.3 系列，用 CPU 运行现有重建脚本（不需要服务器GPU/显示器）；如服务器CPU耗时过长、工具不可用或渲染失败，接口明确失败，已有基础三维阅片不受影响。若导出GLB成功而PNG失败，交互模型仍可下载。正式部署需要对具体服务器真实压测并核验 GLB/PNG 两个文件。Windows本地曾使用 5.3 版本；Linux 4.3不是同一运行环境，不能假定全部兼容。
- 修改以上构建开关后运行 `docker compose --env-file deploy/.env -f deploy/compose.yaml up -d --build`。不要为获得效果图下载随机权重或伪造病例渲染。

## 持久存储、运维与备份

- `docker compose ... down`（不加 `-v`）保留命名卷。不要操作 `down -v`、`docker volume prune`、手工删除运行卷或在生产目录运行测试。应用、原始影像、数据库、报告都必须同步备份而非直接复制运行中的 SQLite 数据库。
- 维护窗口先停止应用，确认没有待处理任务。创建权限为0700的私有服务器备份目录，备份整个运行卷且加密保存，并验证恢复到独立隔离环境（不要覆盖现有实例）。示例命令如下，仅在确认有足够磁盘空间、已安排停机之后操作：

```sh
docker compose --env-file deploy/.env -f deploy/compose.yaml stop app
umask 077
mkdir -p "$HOME/arterylab-private-backups"
docker run --rm -v arterylab_runtime:/data:ro -v "$HOME/arterylab-private-backups:/backup" alpine:3.22 \
  tar -C /data -czf /backup/runtime-$(date +%F-%H%M%S).tar.gz .
docker compose --env-file deploy/.env -f deploy/compose.yaml start app
```

备份含身份相关研究资料，请按授权要求加密、限制访问、设置保留期和异地恢复。另保管域名、.env、可信模型权重及 TLS 卷备份。定期检查应用与 Caddy 健康、资源、日志、证书续期和数据卷大小；运行卷中旧版分析结果保留策略需经授权制定，不能随意删除报告依赖数据。代码升级前保存版本并备份，先在隔离测试环境验证，再部署。公网长期运行仍依赖主机/网络安全、域名有效期、服务器付费和用户实际维护。

## 已/待验证事项

- 在 Windows 项目上验证生产安全逻辑和现有基础合成影像链路，测试库与真实病例独立。
- Compose YAML 通过静态校验（config --quiet），本地 pip check 通过。通过官方 PyPI JSON 核验了全部基础锁版本及 Linux x86_64 cp312 或通用 wheel，包括 psycopg-binary；官方 PyTorch CPU 索引已核验上述可选轮子和哈希，未下载/实际安装它们。
- 本机 Docker Desktop Linux 引擎未运行时，Docker 构建、Linux wheel 下载、Linux Blender 4.3 导出/渲染、真实域名 TLS 与微信真机发布都**尚未验证**。请在取得服务器及合法域名后实际执行上面的命令，确认部署结果。不要把配置文件已生成等同服务已上线。

参考：官方 [Caddy 自动 HTTPS 指南](https://caddyserver.com/docs/quick-starts/https)、[Docker Python 镜像标签](https://hub.docker.com/_/python/tags)、[Debian trixie Blender 软件包](https://packages.debian.org/en/trixie/amd64/graphics/blender)。部署版本和包可用性最终以目标 Linux 主机实际构建为准。
