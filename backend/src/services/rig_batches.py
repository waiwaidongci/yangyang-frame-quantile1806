import hashlib
import json

from sqlalchemy import select

from src.domain.rig_project import analyze_rig
from src.domain.rig_records import normalize_rig_rows
from src.models.rig_batch import RigBatch
from src.models.rig_signoff import RigSignoff
from src.services.audit import record
from src.utils.time import utc_stamp


def batch_overview(batch, signoff=None):
    return {
        'id': batch.id,
        'shift_id': batch.shift_id,
        'checksum': batch.checksum,
        'count': len(batch.rows),
        'decision': signoff.decision if signoff else None,
        'created_at': batch.created_at,
    }


def list_batches(session):
    statement = select(RigBatch, RigSignoff).outerjoin(
        RigSignoff, RigBatch.id == RigSignoff.batch_id).order_by(RigBatch.id.desc())
    return [batch_overview(batch, signoff) for batch, signoff in session.execute(statement)]


def get_batch(session, batch_id) -> RigBatch:
    batch = session.get(RigBatch, batch_id)
    if batch is None:
        raise LookupError('找不到试擦批次')
    return batch


def add_batch(session, rows, owner) -> RigBatch:
    normalized = normalize_rig_rows(rows)
    shift_id = normalized[0]['shift_id']
    encoded = json.dumps(normalized, ensure_ascii=False, sort_keys=True, allow_nan=False).encode()
    batch = RigBatch(shift_id=shift_id, rows=normalized,
                     checksum=hashlib.sha256(encoded).hexdigest(),
                     created_by=owner, created_at=utc_stamp())
    session.add(batch)
    session.flush()
    return batch


def import_batch(session, payload, owner):
    batch = add_batch(session, payload.rows, owner)
    record(session, 'rig_batch.imported', batch.id, owner)
    session.commit()
    return batch_overview(batch)


def evaluate_batch(session, batch_id) -> tuple[RigBatch, dict]:
    batch = get_batch(session, batch_id)
    return batch, analyze_rig(batch.rows)
