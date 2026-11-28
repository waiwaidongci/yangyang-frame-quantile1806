"""挪支架试擦台账的列、字段口径与签发阈值。"""

RIG_COLUMNS = (
    "shift_id", "scene_id", "lens_id", "rig_move_id",
    "before_minutes", "after_minutes", "move_minutes",
)
RIG_FIELDS = {
    "shift_id": "班次编号",
    "scene_id": "场次编号",
    "lens_id": "镜头编号",
    "rig_move_id": "挪架批次编号",
    "before_minutes": "挪前试擦工时（分钟）",
    "after_minutes": "挪后试擦工时（分钟）",
    "move_minutes": "挪架耗时（分钟）",
}
# 拿各场净省时取 P10，凑不齐十场完整试擦就不作承诺。
P10_PERCENTILE = 10
MIN_COMPLETE_SCENES = 10
RIG_SPEC = {
    "columns": list(RIG_COLUMNS),
    "fields": RIG_FIELDS,
    "p10_percentile": P10_PERCENTILE,
    "min_complete_scenes": MIN_COMPLETE_SCENES,
    "limitation": "净省时按同镜头合用做法计一次省时，同一次挪架只扣一次；不足十个完整场次时不作签发承诺。",
    "recommendation": "P10 严格大于零且完整试擦场次不少于十场时，方可签发挪架方案。",
}
