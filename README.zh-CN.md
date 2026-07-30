# LootLint

[English](README.md)

[![CI](https://github.com/KanadeK/lootlint/actions/workflows/ci.yml/badge.svg)](https://github.com/KanadeK/lootlint/actions/workflows/ci.yml)
[![Security](https://github.com/KanadeK/lootlint/actions/workflows/security.yml/badge.svg)](https://github.com/KanadeK/lootlint/actions/workflows/security.yml)
[![Release](https://img.shields.io/github/v/release/KanadeK/lootlint)](https://github.com/KanadeK/lootlint/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-f0b35a.svg)](LICENSE)

> 让随机奖励可复现、可审查，并且能安全地进入版本发布流程。

LootLint 是一个跨引擎的战利品表运行时、蒙特卡洛模拟器和 CI 回归闸门。它不是
“掉率表格界面”：命令行与 Python API 会执行相同的嵌套抽取、无放回抽取、数量范围、
软保底和硬保底逻辑，并可以寻找反例种子、逐步回放每一次权重选择。

它没有运行时依赖，不需要账号或后端，不上传游戏数据，也不包含遥测。

![LootLint 真实模拟报告](docs/assets/demo-report.svg)

## 一分钟验收

需要 Python 3.11+ 和 [uv](https://docs.astral.sh/uv/)：

```console
uv sync --all-groups
uv run lootlint validate examples/roguelike/loot.toml
uv run lootlint audit examples/roguelike/loot.toml
uv run lootlint audit examples/broken-pity/loot.toml --players 300 --rolls 80
```

前三条命令应成功；最后一条使用故意破坏的配置，应以退出码 `1` 报告命中率、p99、
最长空窗和硬保底违规。完整验收：

```console
uv run python scripts/verify.py
uv run python scripts/package_release.py
uv run python scripts/release_check.py
```

每类失败的定位与恢复命令见[故障修复手册](docs/TROUBLESHOOTING.md)，完整预期见
[验收清单](docs/ACCEPTANCE.md)。

## 真实功能

- 加权物品、嵌套表和显式空掉落；
- 单次多抽、数量区间、有放回或无放回；
- 逐次增加权重的软保底，以及指定次数必中的硬保底；
- 每名玩家独立且稳定的 SplitMix64 随机流；
- 每次抽取命中率、数量、Wilson 95% 区间、首次命中 p50/p90/p95/p99、
  未命中玩家比例和最长空窗；
- 由项目自己声明、会让 CI 失败的体验预算；
- 基线与候选配置使用相同玩家种子的配对回归；
- 反例种子搜索，以及包含票号、调整后权重和保底状态的精确回放凭据；
- 控制台、JSON、Markdown、单文件 HTML 与 SARIF 输出。

## 安装与初始化

从 GitHub Release 安装独立 wheel：

```console
pipx install https://github.com/KanadeK/lootlint/releases/download/v0.1.0/lootlint-0.1.0-py3-none-any.whl
lootlint --version
```

创建一份可运行的完整配置：

```console
lootlint init loot.toml --preset roguelike
lootlint audit loot.toml --format html --output loot-report.html
```

还可以选择 `--preset gacha`。预设并非空模板：包含物品、嵌套奖池、空掉落、软硬
保底、模拟负载和尾部预算。

## 常用命令

| 命令 | 行为 |
| --- | --- |
| `validate` | 检查引用、环、重复条目、权重、数量、保底目标、不可达内容和选择器 |
| `simulate` | 执行独立玩家模拟并输出掉落与尾部指标 |
| `audit` | 校验、模拟并执行配置中声明的预算 |
| `compare` | 用成对种子比较基线和候选的命中率及 p99 漂移 |
| `hunt` | 搜索满足指定连续未命中的种子并保存完整轨迹 |
| `replay` | 对比每个掉落、票号、权重和保底状态 |
| `init` | 生成完整的 roguelike 或 gacha 起始配置 |
| `schema` | 导出内置 v1 JSON Schema |

完整格式见[v1 规范](docs/SPECIFICATION.md)，稳定规则编号见[规则目录](docs/RULES.md)。

## 在 GitHub Actions 中使用

仓库包含可复用的复合 Action：

```yaml
- uses: KanadeK/lootlint@v0.1.0
  with:
    spec: game-data/loot.toml
```

也可以直接生成 SARIF：

```console
lootlint audit game-data/loot.toml --format sarif --output lootlint.sarif
```

## 边界

LootLint 能回答“承诺的硬上限是否真的生效”“最倒霉的模拟玩家经历了什么”
“本次配置是否悄悄改变掉率或首次命中尾部”“哪个种子能精确复现”。它不会把某个
概率武断地判为好玩、道德或适合商业化，也不是完整的游戏经济模型。阈值由游戏团队
拥有，工具只提供可复现证据。

架构、随机性兼容规则、调研与路线图分别见：

- [架构](docs/ARCHITECTURE.md)
- [确定性契约](docs/DETERMINISM.md)
- [项目调研与差异化](docs/RESEARCH.md)
- [路线图](docs/ROADMAP.md)

LootLint 使用 [MIT License](LICENSE)。参与开发前请阅读
[贡献指南](CONTRIBUTING.md)和[行为准则](CODE_OF_CONDUCT.md)。
