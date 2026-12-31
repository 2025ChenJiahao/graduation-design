// Offline teaching support: no token, server, external service or case details.
const guides = {
  workflow:'桌面工作站负责导入和分析。先将同一 CTA 检查的 DICOM 切片整理成一个序列，保留空间位置与层间距；也可导入 NIfTI 体数据。请先脱敏。建立病例后启动分析，在移动端下拉刷新病例进度。',
  imaging:'CTA 是增强 CT 的影像序列。每张切片提供二维像素，加上空间方向、层间距等信息可以组成三维体素。切片要按实际空间位置而非文件名排序。移动端的轴位预览仅用于教学和研究。',
  research:'基础分割与启发式候选是为了验证处理链路是否完整，不代表训练后的病变检测。密度信号分组不是斑块组织分类。后续需用人工标注数据训练、独立验证，按论文协议评价性能。',
  review:'进入病例详情即可切换切片、重建和报告三个视图。切片支持前后翻层、定位中心层和标框层；重建页只读取工作站已生成的渲染图，不会在手机重新建模。报告只显示已保存版本，修改须回 Web 工作站。'
}
function answer(question, skill) {
  const q=question.toLowerCase()
  if(/诊断|治疗|用药|确诊|病情|处方|patient|diagnos|treat|drug/.test(q)) {
    return {answer:'我可以协助科研操作和学习，但不能判断疾病、解读患者情况或给出诊疗建议。请找专业人员复核原始影像。',source:'离线安全指引'}
  }
  let chosen=skill
  if(/报告|重建|手机|预览|查阅/.test(q)) chosen='review'
  else if(/训练|分类|候选|评价|精度/.test(q)) chosen='research'
  else if(/体素|三维体|间距|切片|cta/.test(q) && !/导入|上传/.test(q)) chosen='imaging'
  else if(/导入|上传|进度|分析/.test(q)) chosen='workflow'
  return {answer:guides[chosen] || '离线助手只有四类内置学习指引。选择能力卡查看工作站操作、CTA 影像、研究流程或报告指南。',source:'离线内置科研指南'}
}
module.exports={answer}
