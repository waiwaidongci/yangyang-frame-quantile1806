from sqlalchemy import JSON, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.config.database import Base


class RigSignoff(Base):
    __tablename__ = 'rig_signoffs'

    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey('rig_batches.id'), unique=True, index=True)
    shift_id: Mapped[str] = mapped_column(String(64), index=True)
    reviewer_id: Mapped[int] = mapped_column(ForeignKey('accounts.id'))
    decision: Mapped[str] = mapped_column(String(16))
    p10_net_saving_minutes: Mapped[float | None] = mapped_column(nullable=True)
    complete_scene_count: Mapped[int] = mapped_column()
    # 运行结果可查签发时的试擦依据：冻结签发当时的评估快照。
    evidence: Mapped[dict] = mapped_column(JSON)
    note: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(String(32))
