"""校验挪支架试擦记录，并按同镜头合用做法归并一次省时。"""

import math
import re
from collections import defaultdict

from .rig_settings import RIG_COLUMNS, RIG_FIELDS

CODE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


def parse_code(value, key: str, line: int) -> str:
    if isinstance(value, str) and CODE.fullmatch(value.strip()):
        return value.strip()
    raise ValueError(f"第 {line} 条的{RIG_FIELDS[key]}须为 1 至 64 位编号，以英文字母或数字开头。")


def parse_minutes(value, key: str, line: int) -> float:
    message = f"第 {line} 条的{RIG_FIELDS[key]}须为 0.01 至 1440 之间的数值。"
    if type(value) not in (int, float, str):
        raise ValueError(message)
    try:
        parsed = float(value)
    except (ValueError, OverflowError) as error:
        raise ValueError(message) from error
    if not math.isfinite(parsed) or not 0.01 <= parsed <= 1440:
        raise ValueError(message)
    return parsed


def blank(value) -> bool:
    return value is None or isinstance(value, str) and not value.strip()


def normalize_rig_rows(rows: list[dict]) -> list[dict]:
    """把试擦录入归并为每条“镜头 × 挪架批次”一行的标准记录。"""
    seen = set()
    shifts = set()
    normalized = []
    for line, raw in enumerate(rows, start=1):
        if not isinstance(raw, dict) or raw.keys() != set(RIG_COLUMNS):
            raise ValueError(f"第 {line} 条的列须与模板一致，包含 {', '.join(RIG_COLUMNS)}。")
        shift = parse_code(raw["shift_id"], "shift_id", line)
        scene = parse_code(raw["scene_id"], "scene_id", line)
        lens = parse_code(raw["lens_id"], "lens_id", line)
        move = parse_code(raw["rig_move_id"], "rig_move_id", line)
        shifts.add(shift)
        identity = (shift, scene, lens, move)
        if identity in seen:
            raise ValueError(f"第 {line} 条的镜头 {lens} 在挪架批次 {move} 中重复登记。")
        seen.add(identity)
        for field in ("before_minutes", "after_minutes", "move_minutes"):
            if blank(raw[field]):
                raise ValueError(f"第 {line} 条的{RIG_FIELDS[field]}不能为空，完整试擦需含挪前、挪后与挪架耗时。")
        normalized.append({
            "shift_id": shift,
            "scene_id": scene,
            "lens_id": lens,
            "rig_move_id": move,
            "before_minutes": parse_minutes(raw["before_minutes"], "before_minutes", line),
            "after_minutes": parse_minutes(raw["after_minutes"], "after_minutes", line),
            "move_minutes": parse_minutes(raw["move_minutes"], "move_minutes", line),
        })
    if not normalized:
        raise ValueError("试擦台账没有记录。")
    if len(shifts) > 1:
        raise ValueError("一次试擦台账只能属于同一个班次，请按班次分别导入。")
    return normalized


def pool_shift_records(batches: list[list[dict]]) -> list[dict]:
    """合并同班多个批次：同一次挪架只扣一次，同镜头同挪架批次去重并核对口径。"""
    merged = {}
    for batch in batches:
        for record in batch:
            identity = (record["shift_id"], record["scene_id"], record["lens_id"], record["rig_move_id"])
            previous = merged.get(identity)
            if previous is not None and previous != record:
                raise ValueError(
                    f"镜头 {record['lens_id']} 在挪架批次 {record['rig_move_id']} 的试擦口径与已签方案冲突，"
                    "请统一挪前、挪后与挪架耗时后再签发。")
            merged.setdefault(identity, record)
    return [merged[key] for key in sorted(merged)]


def move_costs(records: list[dict]) -> dict[tuple[str, str], float]:
    """同一次挪架只扣一次：挪架耗时在该批次涉及的不同镜头间均摊。"""
    totals = {}
    lenses = defaultdict(set)
    for record in records:
        key = (record["shift_id"], record["rig_move_id"])
        totals[key] = record["move_minutes"]
        lenses[key].add(record["lens_id"])
    return {key: totals[key] / len(lenses[key]) for key in totals}


def lens_savings(records: list[dict]) -> list[dict]:
    """同一镜头按合用做法计一次省时，输出逐镜头净省时。"""
    costs = move_costs(records)
    grouped = defaultdict(list)
    for record in records:
        grouped[(record["shift_id"], record["scene_id"], record["lens_id"])].append(record)
    rows = []
    for (shift, scene, lens), entries in sorted(grouped.items()):
        before = sum(entry["before_minutes"] for entry in entries)
        after = sum(entry["after_minutes"] for entry in entries)
        # 同一镜头在同一挪架批次只摊一次挪架成本。
        move_keys = {(entry["shift_id"], entry["rig_move_id"]) for entry in entries}
        allocated = sum(costs[key] for key in move_keys)
        net = before - after - allocated
        rows.append({
            "shift_id": shift,
            "scene_id": scene,
            "lens_id": lens,
            "move_count": len({entry["rig_move_id"] for entry in entries}),
            "before_minutes": round(before, 6),
            "after_minutes": round(after, 6),
            "allocated_move_minutes": round(allocated, 6),
            "net_saving_minutes": round(net, 6),
        })
    return rows
