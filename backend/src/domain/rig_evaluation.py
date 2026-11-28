"""按场次汇总净省时，并以经验 P10 决定挪架方案是否值得签发。"""

from collections import defaultdict

from .rig_records import lens_savings
from .rig_settings import MIN_COMPLETE_SCENES, P10_PERCENTILE


def empirical_quantile(values, percentile: int) -> float:
    """取升序样本第 ceil(n × α) 项，与分位回归模块口径一致。"""
    ordered = sorted(values)
    rank = (len(ordered) * percentile + 99) // 100
    return ordered[rank - 1]


def scene_savings(records: list[dict]) -> list[dict]:
    """一场内的镜头试擦齐全才算完整场次，按场汇总净省时。"""
    lenses = lens_savings(records)
    grouped = defaultdict(list)
    for lens in lenses:
        grouped[(lens["shift_id"], lens["scene_id"])].append(lens)
    rows = []
    for (shift, scene), items in sorted(grouped.items()):
        net_values = [item["net_saving_minutes"] for item in items]
        rows.append({
            "shift_id": shift,
            "scene_id": scene,
            "lens_count": len(items),
            "net_saving_minutes": round(sum(net_values), 6),
            "min_lens_saving_minutes": round(min(net_values), 6),
            "complete": all(item["before_minutes"] > 0 and item["after_minutes"] > 0 for item in items),
        })
    return rows


def evaluate(records: list[dict]) -> dict:
    """返回逐镜头、逐场净省时与 P10 签发判断。"""
    lenses = lens_savings(records)
    scenes = scene_savings(records)
    complete = [scene for scene in scenes if scene["complete"]]
    eligible = len(complete) >= MIN_COMPLETE_SCENES
    values = [scene["net_saving_minutes"] for scene in complete]
    p10 = round(empirical_quantile(values, P10_PERCENTILE), 6) if values else None
    # 凑不齐十场完整试擦就不作承诺；P10 大于零才签。
    signable = eligible and p10 is not None and p10 > 0
    return {
        "shift_id": records[0]["shift_id"],
        "lens_rows": lenses,
        "scene_rows": scenes,
        "complete_scene_count": len(complete),
        "p10_percentile": P10_PERCENTILE,
        "p10_net_saving_minutes": p10,
        "eligible": eligible,
        "signable": signable,
        "reason": _reason(eligible, p10),
    }


def _reason(eligible: bool, p10) -> str:
    if not eligible:
        return f"完整试擦场次不足 {MIN_COMPLETE_SCENES} 场，按口径不作签发承诺。"
    if p10 is None:
        return "没有可用于计算 P10 的完整场次净省时。"
    if p10 > 0:
        return f"各场净省时 P10 为 {p10} 分钟，严格大于零，满足签发条件。"
    return f"各场净省时 P10 为 {p10} 分钟，不大于零，不予签发。"
