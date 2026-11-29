"""
BIOBUZZ 物理层 — 单位与坐标约定

PyBullet 默认使用米（m）、秒（s）、千克（kg）。
本模块统一单位换算，仿真内部全部使用米制，外部配置使用英寸（in）。

坐标约定（与 PyBullet 默认一致）：
- x 轴：场地长边（红方 ALLIANCE AREA 在 -x 方向，蓝方在 +x 方向）
- y 轴：场地短边
- z 轴：竖直向上，z=0 为地面（TILE 顶面）

手册尺寸（英寸）→ 米：1 in = 0.0254 m
"""

INCH_TO_M = 0.0254
M_TO_INCH = 1.0 / INCH_TO_M


def inch(value: float) -> float:
    """英寸 → 米"""
    return value * INCH_TO_M


def inch3(values) -> tuple:
    """英寸三元组 → 米三元组"""
    return tuple(v * INCH_TO_M for v in values)


# 场地（TU09 Section 9）
FIELD_W_IN = 144.0
FIELD_D_IN = 144.0
TILE_IN = 24.0

FIELD_W_M = inch(FIELD_W_IN)        # 3.6576 m
FIELD_D_M = inch(FIELD_D_IN)
TILE_M = inch(TILE_IN)

HALF_FIELD_W_M = FIELD_W_M / 2.0
HALF_FIELD_D_M = FIELD_D_M / 2.0

# 机器人（R102 / R105）
ROBOT_START_M = inch3((18.0, 18.0, 18.0))
ROBOT_EXPAND_M = inch3((18.0, 24.0, 29.0))

# SCORING ELEMENTS（9.8）
POLLEN_RADIUS_M = inch(2.8) / 2.0     # 1.4 in 半径
NECTAR_RADIUS_M = inch(3.6) / 2.0     # 1.8 in 半径

# 质量估算（聚乙烯球，密度约 0.95 g/cm³，后续实测标定）
# 体积 = 4/3 π r³
import math as _math
POLLEN_MASS_KG = 0.95e3 * (4 / 3) * _math.pi * (POLLEN_RADIUS_M ** 3)
NECTAR_MASS_KG = 0.95e3 * (4 / 3) * _math.pi * (NECTAR_RADIUS_M ** 3)

# 重力（PyBullet 默认）
GRAVITY_M_S2 = -9.81
