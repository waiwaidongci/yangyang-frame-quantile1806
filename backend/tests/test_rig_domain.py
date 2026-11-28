import pytest

from src.domain.rig_evaluation import empirical_quantile, evaluate
from src.domain.rig_project import analyze_rig, demo_rig_rows
from src.domain.rig_records import lens_savings, normalize_rig_rows, pool_shift_records

COLUMNS = ("shift_id", "scene_id", "lens_id", "rig_move_id",
           "before_minutes", "after_minutes", "move_minutes")


def row(shift="S", scene="C1", lens="L1", move="M1", before=20.0, after=10.0, move_minutes=6.0):
    return dict(zip(COLUMNS, (shift, scene, lens, move, before, after, move_minutes)))


def ten_scene_rows():
    rows = []
    for index in range(1, 11):
        rows.append(row(scene=f"C{index:02d}", lens=f"L{index:02d}", move=f"M{index:02d}"))
    return rows


def test_empirical_quantile_uses_ceil_rank():
    assert empirical_quantile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 10) == 1
    assert empirical_quantile([5, 1, 3, 2, 4], 50) == 3


def test_shared_move_cost_charged_once_per_lens():
    records = normalize_rig_rows([
        row(lens="L1", move="M", move_minutes=10),
        row(lens="L2", move="M", move_minutes=10),
    ])
    savings = {item["lens_id"]: item for item in lens_savings(records)}
    # 同一次挪架只扣一次：10 分钟在两个镜头间均摊，每个镜头摊 5 分钟。
    assert savings["L1"]["allocated_move_minutes"] == 5.0
    assert savings["L1"]["net_saving_minutes"] == 20.0 - 10.0 - 5.0


def test_combined_use_lens_counts_one_saving_and_dedups_move():
    records = normalize_rig_rows([
        row(lens="L1", move="M1", before=30, after=12, move_minutes=8),
        row(lens="L1", move="M2", before=10, after=6, move_minutes=4),
    ])
    savings = lens_savings(records)
    assert len(savings) == 1  # 同一镜头按合用做法计一次省时
    item = savings[0]
    assert item["before_minutes"] == 40
    assert item["after_minutes"] == 18
    # M1 与 M2 各只涉及 L1，均全额摊给该镜头。
    assert item["allocated_move_minutes"] == 12.0
    assert item["net_saving_minutes"] == 40 - 18 - 12


def test_fewer_than_ten_complete_scenes_is_not_committed():
    result = analyze_rig(ten_scene_rows()[:9])
    assert result["evaluation"]["eligible"] is False
    assert result["evaluation"]["signable"] is False
    assert result["warnings"]


def test_ten_scenes_with_positive_p10_is_signable():
    result = analyze_rig(ten_scene_rows())
    assert result["evaluation"]["eligible"] is True
    assert result["evaluation"]["p10_net_saving_minutes"] > 0
    assert result["evaluation"]["signable"] is True


def test_non_positive_p10_blocks_signoff_even_with_ten_scenes():
    # 挪后比挪前还费时，净省时为负，P10 不大于零。
    rows = [row(scene=f"C{index:02d}", lens=f"L{index:02d}", move=f"M{index:02d}",
                before=10, after=20, move_minutes=5) for index in range(1, 11)]
    verdict = evaluate(normalize_rig_rows(rows))
    assert verdict["eligible"] is True
    assert verdict["p10_net_saving_minutes"] < 0
    assert verdict["signable"] is False


def test_zero_p10_is_strictly_not_signable():
    # 每场净省时恰好为零：挪前减挪后正好等于挪架耗时，P10 == 0 不得签发。
    rows = [row(scene=f"C{index:02d}", lens=f"L{index:02d}", move=f"M{index:02d}",
                before=16, after=10, move_minutes=6) for index in range(1, 11)]
    verdict = evaluate(normalize_rig_rows(rows))
    assert verdict["eligible"] is True
    assert verdict["p10_net_saving_minutes"] == 0
    assert verdict["signable"] is False


def test_pool_dedups_same_lens_move_across_batches():
    first = normalize_rig_rows([row(lens="L1", move="M1")])
    second = normalize_rig_rows([
        row(lens="L1", move="M1"),  # 与首批完全一致的同次挪架，去重
        row(lens="L2", move="M1"),
    ])
    pooled = pool_shift_records([first, second])
    assert len(pooled) == 2


def test_pool_rejects_conflicting_same_move_evidence():
    first = normalize_rig_rows([row(lens="L1", move="M1", before=20)])
    second = normalize_rig_rows([row(lens="L1", move="M1", before=22)])
    with pytest.raises(ValueError):
        pool_shift_records([first, second])


def test_demo_batch_is_deterministic_and_signable():
    assert demo_rig_rows() == demo_rig_rows()
    result = analyze_rig(demo_rig_rows())
    assert result["evaluation"]["signable"] is True
    assert result["evaluation"]["complete_scene_count"] >= 10
