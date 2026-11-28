from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, constr

from src.constants.workflow import RigDecision


class RigBatchImport(BaseModel):
    model_config = ConfigDict(extra='forbid')
    rows: list[dict] = Field(min_length=1, max_length=5000)


class RigBatchInfo(BaseModel):
    id: int
    shift_id: str
    checksum: str
    count: int
    decision: str | None
    created_at: str


class RigSignoffCreate(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    decision: RigDecision
    note: Annotated[str, constr(min_length=4, max_length=1000)]


class RigSignoffInfo(BaseModel):
    id: int
    batch_id: int
    shift_id: str
    decision: str
    p10_net_saving_minutes: float | None
    complete_scene_count: int
    note: str
    created_at: str
    combined_batch_ids: list[int]
