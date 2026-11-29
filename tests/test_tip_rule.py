"""翻转阈值回归测试（手册 §9.6：按载荷，不按球数）。"""
from __future__ import annotations

import pytest

from biobuzz_sim.config.params import load_physics_config


@pytest.fixture(scope="module")
def cfg():
    return load_physics_config()


def test_tip_mass_equals_eight_pollen(cfg):
    assert cfg.hive.tip_mass_kg == pytest.approx(8 * cfg.element.pollen_mass_kg)


def test_nectar_heavier_than_pollen(cfg):
    ratio = cfg.element.nectar_mass_kg / cfg.element.pollen_mass_kg
    assert 1.5 < ratio < 1.8          # 空心球：质量 ≈ 直径²


def test_threshold_counts(cfg):
    """8 POLLEN 刚好触发，7 POLLEN 不够；5 NECTAR 触发，4 不够。"""
    tip = cfg.hive.tip_mass_kg
    pol = cfg.element.pollen_mass_kg
    nec = cfg.element.nectar_mass_kg
    assert 7 * pol < tip <= 8 * pol
    assert 4 * nec < tip <= 5 * nec
