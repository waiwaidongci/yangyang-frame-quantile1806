from src.domain.rig_project import demo_rig_rows
from src.domain.rig_settings import RIG_COLUMNS


def _shift(rows, shift_id):
    return [{**row, 'shift_id': shift_id} for row in rows]


def test_full_workflow_import_evaluate_signoff_and_evidence(client, auth_headers):
    headers = auth_headers['admin']
    payload = {'rows': demo_rig_rows()}
    created = client.post('/api/rig-batches', json=payload, headers=headers)
    assert created.status_code == 201, created.text
    batch = created.json()
    batch_id = batch['id']
    assert batch['decision'] is None

    detail = client.get(f'/api/rig-batches/{batch_id}', headers=headers)
    assert detail.status_code == 200
    result = detail.json()['result']
    assert result['evaluation']['signable'] is True
    assert [table['key'] for table in result['tables']] == [
        'rig_lens_savings', 'rig_scene_savings', 'rig_decision']

    signoff = client.post(f'/api/rig-batches/{batch_id}/signoff',
                          json={'decision': 'approved', 'note': 'P10 大于零，同意签发挪架方案。'},
                          headers=headers)
    assert signoff.status_code == 201, signoff.text
    body = signoff.json()
    assert body['decision'] == 'approved'
    assert body['p10_net_saving_minutes'] > 0
    assert body['combined_batch_ids'] == [batch_id]

    evidence = client.get(f'/api/rig-batches/{batch_id}/signoff', headers=headers)
    assert evidence.status_code == 200
    snapshot = evidence.json()['evidence']
    assert snapshot['batch_checksum'] == batch['checksum']
    assert snapshot['evaluation']['signable'] is True


def test_retry_does_not_duplicate_signoff(client, auth_headers):
    headers = auth_headers['admin']
    created = client.post('/api/rig-batches', json={'rows': _shift(demo_rig_rows(), 'S-RETRY')},
                          headers=headers)
    batch_id = created.json()['id']
    first = client.post(f'/api/rig-batches/{batch_id}/signoff',
                        json={'decision': 'approved', 'note': '首次签发。'}, headers=headers)
    assert first.status_code == 201
    second = client.post(f'/api/rig-batches/{batch_id}/signoff',
                         json={'decision': 'approved', 'note': '重试不应重复签发。'}, headers=headers)
    assert second.status_code == 409
    # 运行结果仍可查签发时的试擦依据。
    evidence = client.get(f'/api/rig-batches/{batch_id}/signoff', headers=headers)
    assert evidence.status_code == 200
    assert evidence.json()['note'] == '首次签发。'


def test_under_ten_scenes_cannot_be_approved_but_can_reject(client, auth_headers):
    headers = auth_headers['admin']
    small = [row for row in demo_rig_rows() if row['scene_id'] in ('RA-R01', 'RA-R02')]
    batch_id = client.post('/api/rig-batches', json={'rows': _shift(small, 'S-SMALL')},
                           headers=headers).json()['id']
    blocked = client.post(f'/api/rig-batches/{batch_id}/signoff',
                          json={'decision': 'approved', 'note': '想强行通过。'}, headers=headers)
    assert blocked.status_code == 422
    rejected = client.post(f'/api/rig-batches/{batch_id}/signoff',
                           json={'decision': 'rejected', 'note': '完整场次不足，驳回方案。'},
                           headers=headers)
    assert rejected.status_code == 201
    assert rejected.json()['decision'] == 'rejected'


def test_same_shift_pools_signed_batches_and_charges_move_once(client, auth_headers):
    headers = auth_headers['admin']
    base = demo_rig_rows()
    first_scenes = sorted({row['scene_id'] for row in base})[:10]
    first_rows = _shift([row for row in base if row['scene_id'] in first_scenes], 'S-POOL')
    first_id = client.post('/api/rig-batches', json={'rows': first_rows},
                           headers=headers).json()['id']
    assert client.post(f'/api/rig-batches/{first_id}/signoff',
                       json={'decision': 'approved', 'note': '首批十个场次签发。'},
                       headers=headers).status_code == 201

    second_rows = _shift([row for row in base if row['scene_id'] not in first_scenes], 'S-POOL')
    second_id = client.post('/api/rig-batches', json={'rows': second_rows},
                            headers=headers).json()['id']
    pooled = client.post(f'/api/rig-batches/{second_id}/signoff',
                         json={'decision': 'approved', 'note': '连同本班已签方案合并计算。'},
                         headers=headers)
    assert pooled.status_code == 201, pooled.text
    assert pooled.json()['combined_batch_ids'] == [first_id, second_id]
    # 合并后完整场次比第二批自身更多。
    assert pooled.json()['complete_scene_count'] >= 10


def test_role_permissions(client, auth_headers):
    analyst = auth_headers['analyst']
    viewer = auth_headers['viewer']
    admin = auth_headers['admin']
    created = client.post('/api/rig-batches', json={'rows': _shift(demo_rig_rows(), 'S-ROLE')},
                          headers=analyst)
    assert created.status_code == 201
    batch_id = created.json()['id']

    # 查阅员只读，不能导入也不能签发。
    assert client.post('/api/rig-batches', json={'rows': _shift(demo_rig_rows(), 'S-DENY')},
                       headers=viewer).status_code == 403
    assert client.post(f'/api/rig-batches/{batch_id}/signoff',
                       json={'decision': 'approved', 'note': '越权签发。'},
                       headers=analyst).status_code == 403

    assert client.get('/api/rig-batches', headers=viewer).status_code == 200
    assert client.get('/api/rig-batches', headers=admin).status_code == 200


def test_export_tables_are_csv(client, auth_headers):
    headers = auth_headers['admin']
    batch_id = client.post('/api/rig-batches', json={'rows': _shift(demo_rig_rows(), 'S-EXPORT')},
                           headers=headers).json()['id']
    response = client.get(f'/api/rig-batches/{batch_id}/export/rig_scene_savings', headers=headers)
    assert response.status_code == 200
    assert response.headers['content-type'].startswith('text/csv')
    header_line = response.text.splitlines()[0].lstrip('﻿')
    assert header_line.split(',')[:2] == ['shift_id', 'scene_id']


def test_invalid_rows_are_rejected(client, auth_headers):
    headers = auth_headers['analyst']
    bad = [{key: value for key, value in zip(RIG_COLUMNS,
          ('S-BAD', 'C1', 'L1', 'M1', 20, 10, ''))}]
    response = client.post('/api/rig-batches', json={'rows': bad}, headers=headers)
    assert response.status_code == 422
    assert '挪架耗时' in response.json()['detail']


def test_unauthenticated_access_denied(client):
    assert client.get('/api/rig-batches').status_code == 401
