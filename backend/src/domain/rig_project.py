"""挪支架试擦签发的领域入口与可复现演示数据。"""

from random import Random

from .rig_evaluation import evaluate
from .rig_records import normalize_rig_rows
from .rig_reports import rig_tables
from .rig_settings import RIG_COLUMNS, RIG_SPEC

__all__ = ["RIG_SPEC", "demo_rig_rows", "analyze_rig"]


def analyze_rig(rows: list[dict]) -> dict:
    records = normalize_rig_rows(rows)
    evaluation = evaluate(records)
    return {
        "summary": (
            f"班次 {evaluation['shift_id']} 共 {len(evaluation['lens_rows'])} 个镜头、"
            f"{evaluation['complete_scene_count']} 个完整试擦场次；"
            f"P10 净省时 {evaluation['p10_net_saving_minutes']} 分钟，"
            f"{'可签发' if evaluation['signable'] else '不予签发'}。"
        ),
        "metrics": {
            "完整试擦场次数": evaluation["complete_scene_count"],
            "P10 净省时（分钟）": evaluation["p10_net_saving_minutes"],
            "满足承诺场次": evaluation["eligible"],
            "可签发": evaluation["signable"],
        },
        "tables": rig_tables(evaluation),
        "evaluation": evaluation,
        "warnings": [] if evaluation["eligible"] else [evaluation["reason"]],
    }


def demo_rig_rows(seed: int = 20261128) -> list[dict]:
    """生成同一班次 12 个完整场次的挪架试擦，固定种子可复现。"""
    rng = Random(seed)
    rows = []
    shift = "RA-S01"
    for scene_index in range(1, 13):
        scene = f"RA-R{scene_index:02d}"
        move = f"M{scene_index:02d}"
        move_minutes = round(rng.uniform(6, 14), 2)
        for lens_index in range(1, rng.randint(2, 4) + 1):
            lens = f"{scene}-L{lens_index:02d}"
            before = round(rng.uniform(38, 72), 2)
            # 挪后普遍更省，保证演示可签发，但保留个别接近打平的镜头。
            after = round(before - rng.uniform(3, 16), 2)
            rows.append(dict(zip(RIG_COLUMNS, (
                shift, scene, lens, move, before, after, move_minutes))))
    return rows
