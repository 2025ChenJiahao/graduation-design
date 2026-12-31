# 冠脉 CTA 基础处理闭环（未验证研究原型）

本版在等待真实标注数据和可信模型权重期间，保持 Web、移动端统一读取同一后端分析结果，不以演示图替代患者影像，不报告临床准确度。

## 影像处理步骤

1. 导入同一检查序列的未压缩单帧 CT DICOM（至少 2 层），或单个 HU 标度的 NIfTI 文件（.nii/.nii.gz）。DICOM 按患者空间位置排序，并校验间距、方向、序列一致性，按 RescaleSlope/Intercept 恢复像素值；NIfTI 按自身缩放和仿射信息读取。仅对轴的索引顺序进行重排，不在源文件中写入或替换体素。
2. 进行启发式连通血管候选分割、中心线提取。掩膜、轴位显示图、CPR 和三维网格作为不同的输出文件；轴位显示用固定窗宽 900 / 窗位 250。当前分割方法仅基于亮度、连通性、细长形态，可能误选其他组织，不能确定是冠脉。
3. 未选用模型权重时，在血管候选填充轮廓及周围 1.2mm（高密度）与轮廓填充后的内部（相对低/中密度）筛查相对管腔参考值的密度差。规则版本 density-neighbourhood-v1；高密度 ≥ max(500, 前景参考中位数+120)，中密度 ≥145 且 ≤中位数−120，低密度 <145 且 ≤中位数−120；内区距离边缘 ≥0.6mm，最少 3 像素且 ≥0.5mm²。这些数值仅是工程实验参数，绝非任何斑块的临床分型阈值。检测结果是切片级连通区域，展示面积最大的最多128项，包含所在层、边界框与该区域平均源像素/HU，不输出伪置信度，不将三种密度信号称为钙化、脂化或纤维化。无规则候选不等于无斑块。
4. 管理员配置可信本地三类 YOLO 检测权重之后，同一流程追加真实推理（遍历全部轴位切片，三类映射为钙化、脂化、纤维化）。没有模型权重不生成 YOLO 结果；推理失败不能冒充成功。model/evaluated 字段标识是否执行推理，并非模型已进行独立验证。
5. Web 端完整阅片、模型重建及报告复核；移动端查看结果、任务状态、轻量交互。现有合成演示病例仍为明确标注的预设演示，不能计入真实模型指标。实际医院数据应先脱敏、依法取得使用授权，再准备标注；真实训练和论文复现另行验证。

## API

病例处理完成的 meta 新增 pipeline（旧结果可能不存在）：
- source: dicom/nifti/synthetic
- segmentation: heuristic/synthetic
- detection: exploratory/yolo/synthetic
- classification: density/yolo/synthetic
- foreground_voxels 与 foreground_mm3：分割候选体素数及由仿射计算的区域体积（非测量真实斑块体积）
- exploratory_total、exploratory_truncated：切片级规则候选总数、是否因显示上限截断
- exploratory_method：density-neighbourhood-v1（未选用模型模式），其他模式为空。

meta.exploratory 为独立列表，每项有 slice/start_slice/end_slice (0-based axial index; 当前均相同）、label、平均源值 hu、区域体素/像素数 voxels、归一化边界框 x/y/w/h。meta.boxes 仅保留已选择 YOLO 实际推理输出或合成演示预设框。两种模式不会混合。评估报告需清楚区别合成演示、无模型启发式筛查、有模型推理但未独立验证。

## 后续真实模型验证

现有 research/README.md 包含固定患者级拆分、YOLO 三类数据准备、训练及实验命令。待数据集到齐后，按患者级 train/val/test 严格隔离，保留原始划分和参数，单独比较分割 Dice/IoU 与标注的真实测试集，并按论文的任务与指标定义报告检测、分类结果。合成体模测试只保证接口和分析链路可运行，不用于论文结论。

验证命令：python -m pytest imaging/tests/test_exploratory.py backend/tests/test_cta_baseline.py -q 。测试含合成序列按空间顺序重组、真实密度信号筛查、源文件哈希不变、窗宽窗位像素一致、真实框架读取临时随机初始化三类模型并推理；临时模型没有训练、不得部署。
