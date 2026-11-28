from fastapi import HTTPException
from sqlalchemy import select

from src.constants.workflow import RigDecision
from src.domain.rig_project import analyze_rig
from src.domain.rig_records import pool_shift_records
from src.models.rig_batch import RigBatch
from src.models.rig_signoff import RigSignoff
from src.services.audit import record
from src.utils.time import utc_stamp


def signoff_info(signoff):
    if signoff is None:
        return None
    return {
        'id': signoff.id,
        'batch_id': signoff.batch_id,
        'shift_id': signoff.shift_id,
        'decision': signoff.decision,
        'p10_net_saving_minutes': signoff.p10_net_saving_minutes,
        'complete_scene_count': signoff.complete_scene_count,
        'note': signoff.note,
        'created_at': signoff.created_at,
    }


def shift_evaluation(session, current_batch: RigBatch):
    """把本班已签方案与当前批次合并，按同镜头合用做法重算一次 P10。"""
    signed = session.scalars(select(RigBatch).join(
        RigSignoff, RigSignoff.batch_id == RigBatch.id).where(
        RigBatch.shift_id == current_batch.shift_id, RigBatch.id != current_batch.id)).all()
    pooled = pool_shift_records([batch.rows for batch in signed] + [current_batch.rows])
    return analyze_rig(pooled), [batch.id for batch in signed]


def submit(session, batch_id, payload, actor):
    # 锁住当前批次行，串行化同一批次的并发签发。
    batch = session.scalar(select(RigBatch).where(RigBatch.id == batch_id).with_for_update())
    if batch is None:
        raise LookupError('找不到试擦批次')
    if session.get(RigSignoff, batch_id) is not None:
        # 重试不重复签发。
        raise HTTPException(409, '该试擦批次已签发，重试不会重复签发，可查阅既有签发依据。')

    # 两人同时提交时锁住同班其余批次，保证“把本班已签方案一起算”的合并口径一致。
    session.scalars(select(RigBatch).where(
        RigBatch.shift_id == batch.shift_id, RigBatch.id != batch_id)
        .order_by(RigBatch.id).with_for_update()).all()

    try:
        evaluation, signed_batch_ids = shift_evaluation(session, batch)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    verdict = evaluation['evaluation']
    # 凑不齐十场完整试擦就不作承诺；P10 大于零才签。
    approved = payload.decision == RigDecision.APPROVED
    if approved and not verdict['signable']:
        raise HTTPException(422, verdict['reason'])

    decision = RigDecision.APPROVED if approved else RigDecision.REJECTED
    signoff = RigSignoff(
        batch_id=batch.id, shift_id=batch.shift_id, reviewer_id=actor.id, decision=decision,
        p10_net_saving_minutes=verdict['p10_net_saving_minutes'],
        complete_scene_count=verdict['complete_scene_count'],
        evidence={
            'batch_checksum': batch.checksum,
            'combined_batch_ids': [*signed_batch_ids, batch.id],
            'evaluation': evaluation['evaluation'],
            'tables': evaluation['tables'],
        },
        note=payload.note, created_at=utc_stamp())
    session.add(signoff)
    record(session, 'rig_signoff.' + decision, batch.id, actor.id)
    session.commit()
    return {**signoff_info(signoff), 'combined_batch_ids': [*signed_batch_ids, batch.id]}


def get_signoff(session, batch_id):
    batch = session.get(RigBatch, batch_id)
    if batch is None:
        raise LookupError('找不到试擦批次')
    signoff = session.scalar(select(RigSignoff).where(RigSignoff.batch_id == batch_id))
    return batch, signoff
