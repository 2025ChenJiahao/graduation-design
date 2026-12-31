"""Xiaomai: fast curated research guidance and explicitly opt-in model providers.

No case records, report contents, chat history or credentials are persisted here.
Custom requests use HTTPS, public-only DNS resolution and a pinned socket address;
redirects and proxies are not supported.
"""
import http.client
import ipaddress
import json
import re
import socket
import ssl
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from threading import BoundedSemaphore, Timer
from typing import Literal
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, SecretStr
from .accounts import Actor
from .security import custom_provider_enabled, production

router = APIRouter()
MODEL = "qwen2.5:0.5b"
MAX_RESPONSE = 65536
POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="xiaomai")
SLOTS = BoundedSemaphore(4)
SKILLS = {
    "auto": "自动匹配研究工作站问题。",
    "workflow": "指导导入脱敏序列、查看任务及切片定位，提供可操作的步骤。",
    "imaging": "解释轴位、窗宽窗位、分割、曲面重建及三维结构的科研含义。",
    "research": "解释训练、验证、类别、标注、指标以及可重复的研究流程；不捏造实验数据。",
    "review": "辅助阅读研究状态、人工复核和报告版本，说明证据局限。",
}
PROFILE = (
    "你是小脉，脉图冠脉 CTA 科研教学工作站的观察员。使用清楚、自然中文。"
    "优先给出实际可操作的步骤和原因；不确定时明确表示，不能编造界面功能、病例数据、"
    "性能指标、引用或论文结论。仅提供科研流程、影像处理概念与软件帮助。"
    "不作患者疾病判断、医学诊断、治疗、用药、手术或个体风险评估。不要索要可识别身份的信息。"
    "不要声称已经看到影像、执行检测或修改数据；不要要求用户信任未验证的推断。"
    "关于本系统，医生可导入同一序列 DICOM 或单个 NIfTI，分析后查看轴位、分割、三维、冠脉拉直，"
    "可保存人工报告版本；任务页显示后端状态。无适配权重时，基础规则流程输出高/中/低密度信号（未验证、切片级，不是斑块诊断）。斑块模型类别预设为钙化、脂化、纤维化，"
    "没有真实独立验证前不作临床判断。不要提及底层工具名称。"
)

class CustomProvider(BaseModel):
    endpoint: str = Field(min_length=8, max_length=300)
    model: str = Field(min_length=1, max_length=150)
    key: SecretStr = Field(min_length=1, max_length=2048)

class Question(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    skill: Literal["auto", "workflow", "imaging", "research", "review"] = "auto"
    provider: Literal["builtin", "local", "custom"] = "builtin"
    consent: bool = False
    custom: CustomProvider | None = None

SAFE_REPLY = "我不能从这张图判断疾病、严重程度或提供治疗建议。当前系统仅供科研教学，候选框是待复核的模型输出；请由专业人员结合原始影像及临床资料评估。"
PRIVATE_REPLY = "请先删除姓名、电话、身份证号、研究编号等身份信息，再以脱敏的通用问题提问。当前会话不会自动上传病例数据。"

def needs_clinician(q):
    return bool(re.search(
        r"诊断|确诊|治疗|用药|药物|处方|手术建议|病情|严重吗|有没有病|有没有斑块|"
        r"是否.*(?:患病|有病|有斑块|需要治疗)|是不是.*(?:病|斑块)|心梗|剂量|症状|狭窄程度|"
        r"diagnos|treatment|prescri|dosage|myocardial infarct|patient-specific", q, re.I
    ))

def possibly_identifying(q):
    # This is a conservative convenience check, not a de-identification service.
    return bool(re.search(r"身份证号|手机号|患者姓名|病历号|病例编号|病例号|当前病例|本病例|这个病例|患者|病人|姓名|身份证|"
                          r"住院号|住院记录|检查编号|病历内容|影像报告|检查报告|临床记录|影像结果|"
                          r"patient|medical record|record number|\bmrn\b|date of birth|\bdob\b|(?:\d[ -]?){17}[\dXx]|(?:\+?86[- ]?)?1[3-9]\d{9}|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", q, re.I))

def builtin(q):
    """Grounded content comes from implemented workflow and project research docs."""
    if needs_clinician(q):
        return SAFE_REPLY, "科研边界"
    if re.search(r"处理流程|完整流程|分割.*检测|检测.*分类|从.*导入.*报告", q, re.I):
        return (
            "一份 CTA 是按空间顺序排列的断层序列，而非拼成一张平面图。\n"
            "1. 导入：脱敏、同一 DICOM 序列或单份 NIfTI，保留体素间距与方向。\n"
            "2. 分割：生成候选冠脉区域（规则分割，未独立验证），逐层复核连续性与中心线。\n"
            "3. 检测与分类（模型未运行时标为未评估）：基础规则输出高、中、低密度信号（只用于未验证的切片级探索，不是斑块病变或数量）。启用适配检测权重才输出候选框、类别及置信度。\n"
            "4. 展示：轴位、冠脉拉直、三维网格用于空间观察。最后保存人工复核报告。合成体模仅检验流程，不能替代真实标注验证。"
        ), "工作站内置指南"
    if re.search(r"窗宽|窗位|对比度|调窗|太亮|太暗|\bWW\b|\bWL\b", q, re.I):
        return (
            "在轴位切片下方找到「预览窗」。\n"
            "• WW（窗宽）决定显示灰阶覆盖的强度范围，缩小数值会增加该范围内的对比。\n"
            "• WL（窗位）决定显示范围的中心位置；先调整窗宽，再拖动窗位。\n"
            "• 「窄窗」快速切换，「默认」恢复初始值。这里只对 −200 至 700 的 8 位预览近似调窗，无法恢复原始 DICOM HU 信息。"
        ), "工作站内置指南"
    if re.search(r"三维|3d|模型重建|建模|重建|网格|glb|渲染", q, re.I):
        return (
            "1. 先完成病例的影像分析。\n2. 切换「三维重建」，旋转、缩放当前分割网格。"
            "\n3. 可进一步生成可下载的三维模型与渲染预览。若没有网格，不会用教学模型代替病例结果。"
            "\n注意：需要完整 CTA 体数据和可靠分割；单张截图不能准确恢复个体冠脉结构。"
        ), "工作站内置指南"
    if re.search(r"cpr|拉直|曲面重建|中心线", q, re.I):
        return (
            "冠脉拉直（CPR）根据候选中心线重新采样体数据，在二维图上观察弯曲血管路径。\n"
            "先在三维或分割叠加视图核对中心线是否沿着目标区域，再切换「冠脉拉直」，结合轴位逐层复核。"
            "\n中心线偏离、分割断裂或方向信息错误都会影响重建；它是科研辅助视图，不是独立诊断。"
        ), "工作站内置指南"
    if re.search(r"导入|上传|文件|dicom|nifti|cta|体素|层间距", q, re.I):
        return (
            "在病例库选择「导入影像」，提交同一序列的 DICOM 或单个 NIfTI。"
            "\n1. 先取得科研授权、移除姓名等身份字段，检查序列完整、方向及空间间距。"
            "\n2. 输入脱敏研究编号，选择文件并导入。"
            "\n3. 进入新病例，点击「开始分析」，待任务完成后检查轴位、分割及三维结果。"
            "\nJPG/PNG 截图不能替代完整体数据。没有真实影像时可创建明确标注的合成演示病例。"
        ), "工作站内置指南"
    if re.search(r"分类|类别|钙化|脂化|纤维化|标签|置信度", q, re.I):
        return (
            "本项目研究标签固定为 0 钙化（calcified）、1 脂化（lipid）、2 纤维化（fibrous）。"
            "\nYOLO 检测输出由位置、类别和置信度组成；置信度不是临床患病概率。"
            "\n训练时应按患者划分数据，检查标签映射和重复数据；验证集评估每类 AP 与 mAP，独立测试前不报告真实临床准确率。"
            "\n没有权重时，规则方法仅将切片级信号区分为高、中、低密度；这些信号不等于上述斑块类别，不具有模型置信度或临床意义。"
        ), "研究流程知识库"
    if re.search(r"分割|候选|标框|检测|识别|yolo|mask", q, re.I):
        return (
            "分割用于估计目标区域及其边界；检测用于定位可能的斑块，通常输出框、类别与置信度。两者不是同一任务。"
            "\n轴位视图可打开「分割」叠加，并通过标记定位对应切片。"
            "\n建议逐层核对原图、分割连续性、中心线和候选框；候选框不等同于结论。未启用适配权重时，基础规则在分割邻域寻找高、中、低密度信号，只用于未验证的切片级探索，不是病变计数或阴性结论；真正检测输出必须来自启用的权重。"
        ), "工作站内置指南"
    if re.search(r"训练|论文|复现|数据集|标注|验证|测试集|指标|\bdice\b|\bmap\b|精度|召回|准确率|\biou\b",q,re.I):
        return (
            "建议按可复现的顺序推进：\n"
            "1. 冻结真实标注和类别映射，记录脱敏研究编号及患者级数据划分，防止同一患者跨训练/测试。"
            "\n2. 固定训练配置、随机种子、代码版本和环境；比较基线与改进版本，并保留日志和权重。"
            "\n3. 检测使用 mAP50、mAP50–95、分类型 AP 等指标；分割可比较 Dice、IoU。缺少真值的类别应注明。"
            "\n4. 在独立测试集报告实际结果和误差案例，不把合成数据或调参样本算作独立临床验证。"
        ), "研究流程知识库"
    if re.search(r"报告|复核|pdf|导出", q, re.I):
        return (
            "打开当前病例右侧「复核报告」。\n1. 结合轴位、分割和候选输出进行人工核对。"
            "\n2. 记录所见、人工复核意见及研究局限；注明是否合成演示、是否未评估。"
            "\n3. 保存报告版本。历史版本可查阅或作为新版本编辑，也可打印导出 PDF。"
            "\n报告不是临床诊断结论，不自动生成未经复核的判断。"
        ), "工作站内置指南"
    if re.search(r"快捷键|放大|缩小|切片|上一层|下一层|滚轮", q, re.I):
        return (
            "轴位中可滚动鼠标、拖动切片定位滑条或用左右方向键切换。"
            "\n1 / 2 / 3 切换轴位、三维、冠脉拉直；F 放大阅片区；Esc 退出。"
            "\n轴位 S 开关分割，+ / - 调整缩放，R 恢复显示设置。输入框内不会响应这些快捷键。"
        ), "工作站内置指南"
    if re.search(r"任务|进度|排队|处理失败|处理状态", q):
        return (
            "「分析任务」按后台状态显示待分析、排队、处理中、完成或失败。"
            "\n处理中可关闭等待界面，任务仍继续；失败时查看任务说明及输入是否为有效完整序列。"
            "\n不要将任务完成等同于模型已经完成真实独立验证。"
        ), "工作站内置指南"
    if re.search(r"你好|哈喽|hello|hi\b|你是谁|名字|谢谢|陪伴|技能|角色", q, re.I):
        return (
            "你好，我是小脉，冠脉 CTA 科研观察员。我有四项技能：流程导航、影像探索、研究方法、复核记录。"
            "\n试着问我「CTA 如何导入？」「分割和检测有什么区别？」「如何复现实验？」或「报告怎么保存？」。"
            "\n我不会替代临床诊断，也不会编造病例和实验结果。"
        ), "小脉角色卡"
    return None

def fallback(skill, reason=None):
    examples = {
        "auto": "导入 CTA、轴位调窗、检测与分类、复现实验或保存报告",
        "workflow": "导入同一序列 DICOM、分析任务进度、切片快捷键",
        "imaging": "窗宽窗位、分割与检测、中心线、冠脉拉直或三维重建",
        "research": "患者级划分、标注类别、Dice / IoU、mAP 与论文复现",
        "review": "人工复核流程、候选结果局限、保存报告版本",
    }
    prefix = reason + "\n" if reason else ""
    return {"answer": prefix + f"我还没有足够依据回答这个具体问题。可以试着改问：{examples[skill]}。"
                        "我会区分已实现功能、研究假设和未验证结果，不会编造答案。", "source": "工作站内置指南"}

def bounded_call(fn, timeout):
    if not SLOTS.acquire(blocking=False):
        raise TimeoutError()
    try:
        future = POOL.submit(fn)
    except BaseException:
        SLOTS.release()
        raise
    future.add_done_callback(lambda _: SLOTS.release())
    return future.result(timeout=timeout)

def local_chat(question, skill):
    payload = json.dumps({"model": MODEL, "system": PROFILE + SKILLS[skill], "prompt": question,
                          "stream": False, "options": {"num_predict": 192, "temperature": .2}}).encode()
    opener = build_opener(ProxyHandler({}))
    req = Request("http://127.0.0.1:11434/api/generate", data=payload,
                  headers={"Content-Type": "application/json"})
    with opener.open(req, timeout=4) as res:
        data = json.loads(res.read(MAX_RESPONSE))
    return str(data.get("response", "")).strip()[:1400]

def external_target(endpoint):
    try:
        u = urlsplit(endpoint.strip())
        hostname = (u.hostname or "").encode("idna").decode("ascii")
        if (u.scheme != "https" or not hostname or "." not in hostname or hostname.endswith(".")
                or u.port not in (None, 443) or u.username or u.password or u.query or u.fragment):
            raise ValueError()
        if not re.fullmatch(r"[a-z0-9.-]+", hostname, re.I):
            raise ValueError()
        path = u.path.rstrip("/")
        if not re.fullmatch(r"[a-zA-Z0-9_./~-]*", path) or "//" in path or ".." in path.split("/"):
            raise ValueError()
        if not path.endswith("/chat/completions"):
            path += "/chat/completions"
    except (ValueError, UnicodeError):
        raise ValueError("只接受公开 HTTPS API 基础地址或 chat/completions 地址。") from None
    infos = socket.getaddrinfo(hostname, 443, type=socket.SOCK_STREAM)
    ips = list(dict.fromkeys(row[4][0] for row in infos))
    if not ips:
        raise ValueError("无法解析接口。")
    for addr in ips:
        ip = ipaddress.ip_address(addr)
        if not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_loopback or ip.is_link_local or ip.is_unspecified:
            raise ValueError("自定义接口必须为公网 HTTPS 地址；内网和保留地址不允许访问。")
    return hostname, path, sorted(ips, key=lambda a: ipaddress.ip_address(a).version)[0]

class PinnedHTTPSConnection(http.client.HTTPSConnection):
    """Connect to the previously validated IP and use hostname TLS verification."""
    def __init__(self, hostname, ip):
        super().__init__(hostname, 443, timeout=5.5, context=ssl.create_default_context())
        self.ip = ip

    def connect(self):
        raw = socket.create_connection((self.ip, 443), self.timeout)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except BaseException:
            raw.close()
            raise

def custom_chat(question, skill, config):
    hostname, path, ip = external_target(config.endpoint)
    key = config.key.get_secret_value()
    if any(c in key for c in "\r\n") or not key.strip():
        raise ValueError("API 密钥格式无效。")
    # No case context or past messages are present. Only typed, opt-in user text goes out.
    payload = json.dumps({"model": config.model.strip(), "messages": [
        {"role": "system", "content": PROFILE + SKILLS[skill]},
        {"role": "user", "content": question}
    ], "stream": False, "max_tokens": 450, "temperature": .2}, ensure_ascii=False).encode()
    con = PinnedHTTPSConnection(hostname, ip)
    def interrupt():
        sock = con.sock
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
    timer = Timer(7.0, interrupt)
    timer.daemon = True
    timer.start()
    try:
        con.request("POST", path, body=payload, headers={"Content-Type": "application/json",
                                                        "Authorization": "Bearer " + key, "Accept": "application/json"})
        res = con.getresponse()
        # Never redirect or follow a provider-supplied URL.
        if res.status < 200 or res.status >= 300:
            raise ValueError("接口未返回成功响应")
        data = json.loads(res.read(MAX_RESPONSE))
        answer = data["choices"][0]["message"]["content"]
        return answer.strip().replace(key, "[密钥已隐藏]")[:1800] if isinstance(answer, str) else ""
    finally:
        timer.cancel()
        con.close()

@router.post("/companion/chat")
def companion_chat(body: Question, user: Actor):
    q = body.question.strip()
    if not q:
        raise HTTPException(422, "请输入问题")
    result = builtin(q)
    if result is not None:
        return {"answer": result[0], "source": result[1]}
    if body.provider == "builtin":
        return fallback(body.skill)
    if body.provider == "custom":
        if not custom_provider_enabled():
            return fallback(body.skill, "服务器未启用外部自定义接口，请联系管理员或使用内置指南。")
        if not body.consent or not body.custom:
            return fallback(body.skill, "没有启用本次自定义接口请求。")
        if possibly_identifying(q):
            return {"answer": PRIVATE_REPLY, "source": "隐私提示"}
        try:
            reply = bounded_call(lambda: custom_chat(q, body.skill, body.custom), 8)
            if reply:
                return {"answer": reply, "source": "自定义问答 · 待核实"}
        except (OSError, ValueError, KeyError, IndexError, TypeError, http.client.HTTPException, TimeoutError):
            pass
        return fallback(body.skill, "自定义接口暂未响应。请检查公开 HTTPS 地址、模型名称和密钥，或使用内置指南。")
    if production():
        return fallback(body.skill, "此服务器默认使用内置指南，不依赖本机问答模型。")
    try:
        reply = bounded_call(lambda: local_chat(q, body.skill), 5)
        if reply:
            return {"answer": reply, "source": "本机问答 · 待核实"}
    except (OSError, ValueError, TypeError, TimeoutError):
        pass
    return fallback(body.skill, "本机问答模型未在限定时间内响应，已切换内置指南。")
