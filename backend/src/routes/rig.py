from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from src.controllers.dependencies import Actor, Admin, Db, Writer
from src.schemas.rig import RigBatchImport, RigBatchInfo, RigSignoffCreate, RigSignoffInfo
from src.services import rig_batches, rig_signoffs
from src.utils.csv_files import write_rows

router = APIRouter(prefix='/rig-batches')


@router.get('', response_model=list[RigBatchInfo])
def list_all(session: Db, actor: Actor):
    return rig_batches.list_batches(session)


@router.post('', response_model=RigBatchInfo, status_code=201)
def import_batch(payload: RigBatchImport, session: Db, actor: Writer):
    return rig_batches.import_batch(session, payload, actor.id)


@router.get('/{batch_id}')
def detail(batch_id: int, session: Db, actor: Actor):
    batch, result = rig_batches.evaluate_batch(session, batch_id)
    _, signoff = rig_signoffs.get_signoff(session, batch_id)
    return {**rig_batches.batch_overview(batch), 'result': result,
            'signoff': rig_signoffs.signoff_info(signoff)}


@router.post('/{batch_id}/signoff', response_model=RigSignoffInfo, status_code=201)
def signoff(batch_id: int, payload: RigSignoffCreate, session: Db, actor: Admin):
    return rig_signoffs.submit(session, batch_id, payload, actor)


@router.get('/{batch_id}/signoff')
def signoff_evidence(batch_id: int, session: Db, actor: Admin):
    _, signoff = rig_signoffs.get_signoff(session, batch_id)
    if signoff is None:
        raise HTTPException(404, '该批次尚未签发，没有签发依据可查。')
    return rig_signoffs.signoff_info(signoff) | {'evidence': signoff.evidence}


@router.get('/{batch_id}/export/{key}')
def export(batch_id: int, key: str, session: Db, actor: Actor):
    batch, result = rig_batches.evaluate_batch(session, batch_id)
    for report in result['tables']:
        if report['key'] == key:
            return Response(
                write_rows(report['columns'], report['rows']), media_type='text/csv',
                headers={'Content-Disposition': f'attachment; filename="rig-{batch.id}-{report["key"]}.csv"'})
    raise LookupError('找不到试擦结果表')
