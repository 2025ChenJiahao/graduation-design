from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Username = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[\w.-]{1,64}$")]
Secret = Annotated[str, Field(min_length=1, max_length=256)]
Role = Literal["doctor", "admin"]
Unit = Annotated[float, Field(ge=0, le=1)]
Positive = Annotated[float, Field(gt=0)]


class Credentials(BaseModel):
    username: Username
    password: Secret


class NewUser(Credentials):
    role: Role
    password: str = Field(min_length=8, max_length=256)


class Activation(BaseModel):
    active: bool = Field(strict=True)


class ModelSelection(BaseModel):
    name: str | None = Field(max_length=255)


class ReportBody(BaseModel):
    content: str = Field(min_length=1, max_length=50000, pattern=r"\S")


class Box(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    slice: int = Field(ge=0)
    label: str = Field(min_length=1, max_length=64)
    confidence: Unit
    x: Unit
    y: Unit
    w: Positive
    h: Positive


class ExploratoryCandidate(BaseModel):
    """Unvalidated density signal from a single axial slice, never a YOLO box."""
    model_config = ConfigDict(allow_inf_nan=False)
    slice: int = Field(ge=0)
    start_slice: int = Field(ge=0)
    end_slice: int = Field(ge=0)
    label: Literal["高密度信号", "中密度信号", "低密度信号"]
    hu: float
    voxels: int = Field(gt=0)
    x: Unit
    y: Unit
    w: Positive
    h: Positive


class Pipeline(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    source: Literal["dicom", "nifti", "synthetic"]
    segmentation: Literal["heuristic", "synthetic"]
    detection: Literal["exploratory", "yolo", "synthetic"]
    classification: Literal["density", "yolo", "synthetic"]
    foreground_voxels: int = Field(ge=0)
    foreground_mm3: float = Field(ge=0)
    exploratory_total: int = Field(ge=0)
    exploratory_truncated: bool
    exploratory_method: Literal["density-neighbourhood-v1"] | None


class Meta(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    depth: int = Field(gt=0)
    spacing: tuple[Positive, Positive, Positive]
    center: int = Field(ge=0)
    boxes: list[Box]
    evaluated: bool
    model: str | None
    pipeline: Pipeline | None = None
    exploratory: list[ExploratoryCandidate] = Field(default_factory=list, max_length=128)

    @model_validator(mode="after")
    def check_ranges(self) -> Self:
        if self.center >= self.depth or any(
            b.slice >= self.depth or b.x + b.w > 1.00001 or b.y + b.h > 1.00001
            for b in [*self.boxes, *self.exploratory]
        ) or any(b.start_slice != b.slice or b.end_slice != b.slice for b in self.exploratory):
            raise ValueError("影像坐标越界")
        p = self.pipeline
        if p:
            if p.foreground_voxels > self.width * self.height * self.depth:
                raise ValueError("分割体素数越界")
            if (p.exploratory_total < len(self.exploratory)
                    or p.exploratory_truncated != (p.exploratory_total > len(self.exploratory))):
                raise ValueError("规则信号计数不一致")
            if p.source == "synthetic":
                if (p.segmentation, p.detection, p.classification) != ("synthetic",) * 3 or self.evaluated or self.model:
                    raise ValueError("演示不得作为推理结果")
            elif p.segmentation != "heuristic" or (p.detection, p.classification) not in (("exploratory", "density"), ("yolo", "yolo")):
                raise ValueError("研究流程状态不一致")
            if p.detection == "exploratory":
                if self.evaluated or self.model or self.boxes or p.exploratory_method is None:
                    raise ValueError("规则信号不得作为斑块检测结果")
            elif (self.exploratory or p.exploratory_total or p.exploratory_method is not None
                    or (p.detection == "yolo" and (not self.evaluated or not self.model))):
                raise ValueError("推理与规则信号必须分开")
        elif self.exploratory:
            raise ValueError("规则信号缺少流程信息")
        return self
