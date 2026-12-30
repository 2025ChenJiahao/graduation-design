# 脉图 V0.3 · 设计与交互规格

## 观察记录

基线为当前源码构建的 V0.2，在隔离演示库逐页操作，见[本轮改版前截图](../release/v0.3-before/)。重点解决首屏病例被宣传区挤出、横排模块欠缺位置线索、图谱依赖静态缩略图、三维模型缺乏拆分能力的问题。

[抖音短链](https://v.douyin.com/yd8aYGWGX0Y/)未能播放。查阅了 [Awwwards](https://www.awwwards.com/)、[One Page Love](https://onepagelove.com/)、[Dark Mode Design](https://www.darkmodedesign.com/) 和 [MotionSites 分类](https://motionsites.org/motion)。[Bento](https://bentogrids.com/) 无可读正文，[另一 MotionSites 地址](https://motionsites.co/) 在浏览器超时。未使用付费内容、接入外部 MCP 或上传工作站数据。

在独立 Edge 会话中，以 1200 × 800 观察首屏、移动指针、等待约 600 ms，再滚动 645 px 对比。以下区分公开页面、录制预览和本项目自定的规则。无第三方资产进入产品。

|参考与实际所见|取舍与实现|
|---|---|
|[Matteron 目录](https://www.lapa.ninja/post/matteron/)和[原站](https://matteron.com/)。目录可读，浏览器遇到验证，原站只出现颗粒底，无法确认完整时间线|保留需求中指定的非对称三维主角和遮罩揭示。用可见的 Stride 预览校准主体大小和转场|
|[HabitKit](https://habitkit.app/) 的 74px 粗体标题、滚动后保持可见的导航、三台手机中用密集的小色块表示记录|压缩成有文字和数字的病例状态条，一格对应一个真实病例，点选筛选任务。数量较少时留空，不造趋势。管理端用实际完成数、失败数做分段|
|[Runner](https://www.navbar.gallery/navbar/runner) 公开桌面、移动截图里的窄侧栏、细线和小方块，原站超时|医生和管理按工作语义分组，当前项有方块和 aria-current。阅片优先保留横向导航给影像让宽，小屏可滚动|
|[Stride](https://motionsites.org/prompts/stride-3d-protein-bar-landing-page) 暖色包裹斜向产品，预览与公开说明强调同一主体穿过章节|入口固定登录区，心脏随原生滚动从全貌转到冠脉近景。移除强制等待和全屏开场|
|[Tidewell](https://motionsites.org/prompts/tidewell-pastel-coastal-card-scroll-story) 公开动图从行内小图过渡到展开的图片，说明中有镜头推进|图谱的旁白滚过同一舞台，变换观察轴、展开结构、聚焦局部。提供直接跳转|
|[Noa Velden](https://motionsites.org/prompts/noa-velden-ink-reveal-designer-portfolio) 预览的墨迹边缘与行悬停反色|只在展品入口做局部揭示，工作列表整行轻着色，键盘焦点同样明确。指针不接管系统光标|

## 给本轮实现的设计 Prompt

为「脉图 ArteryLab」设计一个高级医学展览馆与精密影像工作站。左侧约 64% 是深松石绿 #102923 的摄影棚，主角为带细小沟纹、暖边光和分支层次的红陶心脏，背景只有柔光和地面投影。以展品编号、衬线短标题和图注构成前景。右侧暖瓷白 #f8f7f2 上的账号密码始终可操作。区分当前展品和进入工作站的操作。禁止外来字体、广告式数据、发光描边、装饰仪表盘。

进入工作区后收敛为暖白纸面、石墨 #172323、墨绿 #245641、灰绿分隔线。模块名 28–34px / 1.25，展陈标题本地 ArteryLab Editorial 36–66px / 1.16、600、字距 .02em。正文 ArteryLab Text 14px / 1.6、400–500，西文 Instrument Sans，编号等宽 11px / 1.4、字距 .12em，计数 28–36px 等宽数字。病例名称优先，显示真实阶段和快捷操作。深色阅片图像置于中性黑，外框、工具、复核区逐级提亮，绿色表示当前操作，琥珀标记候选。管理端保留暗底，突出操作对象、时间、失败和筛选条件。

## 时间与输入

- 颜色、焦点和按钮反馈 160–200ms。模块切换从下方 6px 淡入 320ms。缓动 cubic-bezier(.22,.7,.23,1)。影像、切层、测量及患者模型禁止自动运镜。
- 入口遮罩约 900ms，首屏滚动进度 0–1 驱动视距与偏航，登录区保持静止。章节导演模式只响应滚动，不拦滚轮。用户主动操作后优先轨道控制，重置可返回。展品相机约 650ms，切片层数离散变化。
- 触摸小屏改为纵向内容，缩短展区，表格只在自身滚动。Tab/Enter、箭头、可见焦点、原生对话框 Esc。减少动态时取消过渡、视差和自动旋转，提供静态预览与按钮直达。仅用 CSS 和已有 Three.js。
- [Johns Hopkins 冠脉分支](https://www.hopkinsmedicine.org/health/conditions-and-diseases/coronary-heart-disease)、[血管壁层次](https://pmc.ncbi.nlm.nih.gov/articles/PMC6139627/)、[NCBI 斑块](https://www.ncbi.nlm.nih.gov/books/NBK534258/)用于核对结构关系。曲面、颜色、分支数量和切片为教学抽象，无定量解剖或诊断含义。
