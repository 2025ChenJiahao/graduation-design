# 公网长期开通：服务器与域名选型

本项目以中国大陆用户和微信小程序为目标。开发阶段先使用合成影像；真实患者数据必须取得授权、脱敏、限权、完成必要合规评估，不应公开上传。此页提供采购和部署规划，没有代购或开通账号。

## 选型与费用

腾讯云轻量应用服务器中国大陆官方刊例（2026-12-31 查询，实际结算、库存、地域和续费规则以购买页面为准）：

| 使用目标 | CPU / 内存 / SSD / 带宽 | 月刊例 | 12个月参考（85折） |
|---|---|---:|---:|
| 轻量合成演示 | 2核 / 4GB / 60GB / 5Mbps | ¥65 | ¥663 |
| 预算平衡 | 2核 / 8GB / 80GB / 7Mbps | ¥95 | ¥969 |
| 推荐完整双端演示 | 4核 / 8GB / 120GB / 10Mbps | ¥210 | ¥2142 |

**推荐第三档**，Ubuntu 24.04 LTS x86_64，按年购；预算紧则第二档，任务串行并压测。带宽为上限，较大 CTA 上传可能耗时较长。真实大体积影像与并发建模可能需要 16GB 或更多内存、更多 CPU 与存储。YOLO 训练使用独立按需 GPU 实例，别为教学站点常驻 GPU。镜像和快照可能另计。

域名参考：.cn 新注册约 ¥33–39、续费约 ¥38/年；.com 新注册约 ¥88、续费约 ¥95/年。单域名可用于 Web 和 /api；以选择名称、后缀及实际订单为准。免费 ACME TLS 证书可由 Caddy 自动续期。

- [腾讯云轻量套餐价格](https://cloud.tencent.com/document/product/1207/73452)
- [腾讯云域名价格](https://buy.cloud.tencent.com/domain/price?from=dnspodEntrance&position=price-overview&type=new)
- [腾讯云备案资源要求](https://cloud.tencent.com/document/product/1207/45756)
- [阿里云高校学生权益](https://university.aliyun.com/buycenter)：在校生可认证查看当前权益和具体适用实例，券、库存、叠加条件以下单为准。低内存特价实例不适合完整 CTA 和模型转换工作负载。

## 一次部署，两个端使用

1. 完成云平台和域名实名认证；选择中国大陆可备案区域的 Linux 实例，核对备案资源时长条件。
2. 注册域名，按云平台流程办理网站 ICP 备案，设置 DNS A 记录指向公网 IP；不要用 IP 绕过域名及备案。依据平台指引完成适用的其他备案（如公安联网备案）。
3. 在服务器安装 Docker Engine 和 Compose，拉取发布代码，按 [部署手册](../deploy/DEPLOY.md) 配置私有环境、初始账户、持久数据卷及权重。放通 80/443、仅允许可信来源的 SSH，勿开放内部 API/数据库端口。完成首次构建和 HTTPS 检查。
4. 在微信公众平台申请/确认正式小程序 AppID，确认主体、类别、资质及小程序备案。将已备案的 HTTPS 域名配置为 request / uploadFile / downloadFile 等实际所需合法域名，按 [小程序部署指南](miniprogram-deploy.md) 生成发布构建，真机测试后提交微信审核。
5. 测试 Web 登录、病例授权、任务、重建、报告；再通过手机使用同一云 API 验证实际流程。公网登录页不等于匿名访问病例；开启实名或受控研究账户。
6. 验证重启、健康检查、日志、磁盘空间和定期异地加密备份；实际执行一次恢复演练。SQLite 可服务初期低并发单实例；后续规模扩大再设计 PostgreSQL、私有对象存储和独立任务队列迁移。数据库迁移并不自动迁移影像。

大陆网站和微信端应按实际用途核实备案、医疗业务类别和相关资质。香港主机并不能解决微信域名备案要求。科研展示不等于取得医疗器械或线上诊疗资格；对真实健康信息严禁公开展示或随意传输至外部助手。

官方资料：[工信部 APP 备案通知](https://www.miit.gov.cn/zwgk/zcwj/wjfb/tz/art/2023/art_920db564162e4312916a01bed6540ad8.html) · [工信部备案解读](https://www.miit.gov.cn/zwgk/zcjd/art/2023/art_39b4f1acc36745b98478e0ec3e07128d.html) · [微信小程序网络要求](https://developers.weixin.qq.com/miniprogram/dev/framework/ability/network.html) · [个人信息保护法](https://www.cac.gov.cn/2021-08/20/c_1631050028355286.htm) · [Caddy 自动 HTTPS](https://caddyserver.com/docs/automatic-https)。
