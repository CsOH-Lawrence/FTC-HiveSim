# NOTICE

## 商标与赛事内容

FIRST®、FIRST® Tech Challenge、BIOBUZZ 及相关名称、规则、场地设计归
**FIRST** 所有。本项目是非官方的训练/分析工具，**未获 FIRST 认可或背书**。
规则数值以实现时的公开手册（TU09）为准；赛事方更新规则后请以官方版本复核。

## 场地 CAD 与器材数据

- `src/biobuzz_sim/assets/field/**` 是由官方比赛场地 CAD 派生的减面网格，
  版权归 FIRST / 场地方所有，**仅用于几何还原**，不得用于商业用途。
- 原始 STEP 文件不在本仓库内，请自行从官方渠道获取。
- POLLEN / NECTAR 质量取自 AndyMark 产品页
  （am-5851 0.055 lb、am-5852 0.091 lb），商品与数据归 AndyMark 所有。

## 第三方软件

MuJoCo（Apache-2.0）、NumPy（BSD）、PyYAML（MIT）、Pillow（HPND）、
trimesh（MIT）、fast-simplification（MIT）。

## 参考资料

HIVE 标定方法参考了同赛季开源实现
[`caryden/ftc-biobuzz-sim`](https://github.com/caryden/ftc-biobuzz-sim)（MIT）
的公开文档。本仓库未复制其代码。
