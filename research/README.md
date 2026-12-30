# 脉图 / ArteryLab · 冠脉 CTA 轴位检测实验

仅用于科研。合成示例只画几何图形并标记 DEMO，不含患者影像。训练一轮只能检查流程能否执行，不能据此报告临床性能或改进效果。

## 服务端接入

从项目根目录导入，模型和切片均取自本地。

```python
from pathlib import Path
from research.inference import predict

boxes = predict(Path("data/case/axial"), Path("weights/best.pt"))
```

- 只加载来源可信的本地 Ultralytics detect 检查点。不要把上传文件当作权重。固定类别编号依次为 0 钙化、1 脂化、2 纤维化。权重类别名可用上述中文、对应的 `calcified/lipid/fibrous` 或数字字符串。若使用数字名，须另行确认训练时的类别顺序。
- 输入为同一体数据的轴位 PNG，文件名从 `slice_0.png` 连续到 `slice_{depth-1}.png`，不补零。调用方须按体数据核对总层数，目录自身无法识别末尾缺片。窗宽、窗位、方向和裁剪范围应与训练一致。
- 按数字顺序每批最多 8 张。使用检查点记录的输入边长，缺省 640。置信度阈值 0.25，NMS IoU 0.70。返回字典含零基 `slice`、中文 `label`、`confidence` 和相对原图归一化的左上角 `x,y` 与宽高 `w,h`。
- 缺少权重、序列断号、解码或推理失败会抛出异常。调用方应保留失败原因及 `evaluated=false`。仅完整执行成功后设置 `evaluated=true`。空数组仅表示本次没有超过阈值的框。所有展示页面应传递病例的 `demo` 标志，禁止把合成权重用于真实病例。

## 数据准备

以下 PowerShell 命令在根目录运行。使用已有 Python 3.12 环境，不需要下载模型。输出目录须为新路径，重跑时改用新名称。

```powershell
$py = ".venv/Scripts/python.exe"
$r = ".runtime/arterylab-example"
& $py -m research.dataset demo "$r/demo" --seed 42
$ds = "$r/demo/frozen"
```

真实数据需先完成授权、脱敏和标注复核。为同一患者的不同检查提供相同匿名患者 ID，检查编号需全局唯一。CSV 使用 UTF-8 和以下固定表头，路径相对清单目录且不得越出该目录。

```csv
patient_id,study_id,slice,image,label
p001,s001,0,s001/slice_0.png,s001/slice_0.txt
p001,s001,1,s001/slice_1.png,s001/slice_1.txt
p001,s002,0,s002/slice_0.png,s002/slice_0.txt
```

每行对应一张已标注切片。仅接收单帧 8 位灰度或 RGB PNG。每张图需有独立 TXT，阴性片用空文件，未标注片不得作为阴性。每个目标一行，示例为 `0 0.5 0.4 0.03 0.02`。后四项为归一化的中心坐标和宽高，和服务返回的左上角坐标不同。校验会拒绝越界框、无效类别、重复框、重复路径、重复检查层号、跨患者复用检查编号或解码像素相同的图像。

```powershell
& $py -m research.dataset check data/manifest.csv
& $py -m research.dataset prepare data/manifest.csv "$r/patients" --seed 42
$ds = "$r/patients"
```

按排序后的患者 ID 用固定种子打乱，验证集和测试集各留约 15% 患者且至少一名，其余用于训练。所有复查、相邻层和衍生图必须沿用原患者 ID。只在划分完成后对训练集增强。至少需三名患者，训练集需覆盖三类，验证集和测试集各需阳性目标。保留 `split.json`，其中包含匿名 ID、类别计数、阴性片数、框和文件摘要。训练和评估前会复核划分与文件。原始清单与冻结副本均应受限保存。

精确像素查重无法识别重建、缩放、重新加窗或更换患者编号后的近重复数据。应在源系统核对跨中心患者映射，人工检查分布及近重复图像。切分未按类别分层，缺类的评估集不能支持该类结论。不得根据测试结果挑选种子。

## CPU 合成流程

使用上面的 `demo` 输出。在真实数据实验中请另设目录。

```powershell
$ds = "$r/demo/frozen"
foreach ($v in "baseline","p2") {
    & $py -m research.experiment train $ds "$r/$v" --variant $v --imgsz 128 --epochs 1 --batch 4 --device cpu
    & $py -m research.experiment evaluate $ds "$r/$v" --split val --device cpu
}
& $py -m research.plot "$r/chart" "$r/baseline/eval_val/metrics.json" "$r/p2/eval_val/metrics.json"
& $py -c "from pathlib import Path; from research.inference import predict; print('SYNTHETIC DEMO / NON-CLINICAL', predict(Path('$r/demo/demo0'), Path('$r/baseline/fit/weights/best.pt')))"
& $py -m pytest -q research
```

## 小目标消融

采用安装包自带的 YOLOv8n 架构 YAML，随机初始化，不加载预训练参数。标准模型输出 P3、P4、P5，P2 版本增加步长 4 的特征层并调整融合路径。以同一划分比较以下四组。

| 组 | variant | 输入边长 | 用途 |
|---|---|---:|---|
| A | baseline | 512 | 基线 |
| B | p2 | 512 | B 与 A 比较 P2 结构 |
| C | baseline | 768 | C 与 A 比较分辨率 |
| D | p2 | 768 | D 与 C 比较高分辨率下 P2 的作用，D 与 B 比较分辨率 |

```powershell
$ds = "$r/patients"
$reports = @()
foreach ($size in 512,768) {
    foreach ($v in "baseline","p2") {
        $run = "$r/exp-$v-$size"
        & $py -m research.experiment train $ds $run --variant $v --imgsz $size --epochs 100 --batch 4 --seed 42 --device cpu
        & $py -m research.experiment evaluate $ds $run --split val --device cpu
        $reports += "$run/eval_val/metrics.json"
    }
}
& $py -m research.plot "$r/validation" @reports
```

统一 AdamW、初始学习率 0.001、批量、训练轮数、种子及设备。关闭 AMP、拼图、翻转、颜色扰动、平移和缩放。显存不足时四组一起减小批量。可固定患者划分后更换多个训练种子，逐种子成组比较并报告波动。记录参数量及相同硬件下实测耗时，P2 结构同时改变模型容量和计算量。用验证集选模型，预先锁定阈值和最终方案后再对选定目录执行一次 `evaluate $ds $run --split test --device cpu`。请先把 `$run` 指向实际选定目录。

每次训练生成 `run.json`、`fit/results.csv` 及 `fit/weights/best.pt`。评估写入 `eval_val/metrics.json` 或 `eval_test/metrics.json`。作图生成 `comparison.csv`、`comparison.png`。

- Ultralytics 验证器以置信度 0.001 起算 AP，记录 mAP50、mAP50–95 及分类型 AP。缺少真值的类别记为 null，汇总均值只包含有真值的类别。
- 固定阈值评估与推理共用预测路径。每层按置信度降序，在同类未匹配真值中选最大 IoU，达到 0.50 记为命中。重复预测算误报，阴性切片计入每片误报数的分母。分母为零时记为 null。
- 小目标预定义为真值归一化面积小于 `(32/512)^2` 的框，四组使用同一判据。该指标是切片级小目标召回率，不代表三维病灶检出率、真实物理尺寸或患者级诊断效能。
