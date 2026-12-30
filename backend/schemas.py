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

    @model_validator(mode="after")
    def check_ranges(self) -> Self:
        if self.center >= self.depth or any(
            b.slice >= self.depth or b.x + b.w > 1.00001 or b.y + b.h > 1.00001
            for b in self.boxes
        ):
            raise ValueError("影像坐标越界")
        return self
