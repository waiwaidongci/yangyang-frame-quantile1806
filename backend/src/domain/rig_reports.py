"""挪支架试擦的导出表：逐镜头净省时、逐场净省时与 P10 签发口径。"""

from .rig_settings import RIG_FIELDS, MIN_COMPLETE_SCENES, P10_PERCENTILE


def table(key: str, title: str, labels: dict[str, str], rows: list[dict]) -> dict:
    return {"key": key, "title": title, "columns": list(labels), "labels": labels, "rows": rows}


def lens_table(lens_rows: list[dict]) -> dict:
    labels = {
        "shift_id": RIG_FIELDS["shift_id"],
        "scene_id": RIG_FIELDS["scene_id"],
        "lens_id": RIG_FIELDS["lens_id"],
        "move_count": "涉及挪架批次数",
        "before_minutes": RIG_FIELDS["before_minutes"],
        "after_minutes": RIG_FIELDS["after_minutes"],
        "allocated_move_minutes": "合用分摊挪架耗时（分钟）",
        "net_saving_minutes": "镜头净省时（分钟）",
    }
    return table("rig_lens_savings", "同镜头合用试擦净省时", labels, lens_rows)


def scene_table(scene_rows: list[dict]) -> dict:
    labels = {
        "shift_id": RIG_FIELDS["shift_id"],
        "scene_id": RIG_FIELDS["scene_id"],
        "lens_count": "试擦镜头数",
        "net_saving_minutes": "整场净省时（分钟）",
        "min_lens_saving_minutes": "场内最省镜头净省时（分钟）",
        "complete": "完整试擦场次",
    }
    rows = [{**row, "complete": "是" if row["complete"] else "否"} for row in scene_rows]
    return table("rig_scene_savings", "各场净省时与完整试擦口径", labels, rows)


def decision_table(evaluation: dict) -> dict:
    rows = [
        {"item": "p10_percentile", "description": "签发分位", "value": P10_PERCENTILE},
        {"item": "min_complete_scenes", "description": "承诺所需最少完整场次", "value": MIN_COMPLETE_SCENES},
        {"item": "complete_scene_count", "description": "本次完整试擦场次数", "value": evaluation["complete_scene_count"]},
        {"item": "p10_net_saving_minutes", "description": "各场净省时 P10（分钟）",
         "value": evaluation["p10_net_saving_minutes"]},
        {"item": "eligible", "description": "是否凑齐承诺场次", "value": "是" if evaluation["eligible"] else "否"},
        {"item": "signable", "description": "是否满足签发", "value": "是" if evaluation["signable"] else "否"},
        {"item": "reason", "description": "签发口径说明", "value": evaluation["reason"]},
    ]
    return table("rig_decision", "挪支架 P10 签发依据", {"item": "口径项", "description": "含义", "value": "取值"}, rows)


def rig_tables(evaluation: dict) -> list[dict]:
    return [lens_table(evaluation["lens_rows"]), scene_table(evaluation["scene_rows"]),
            decision_table(evaluation)]
