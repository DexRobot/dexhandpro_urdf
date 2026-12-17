# scripts/ — 参数管理与校验脚本

[English](README_EN.md) | **中文**

DexHand021pro URDF / MJCF 包的参数管理脚本。

## 为什么要有这些脚本

`urdf/` 由 SolidWorks SW2URDF 导出器生成，只带结构：`<limit>` 的 effort/velocity
永远是 `0`，而 damping、friction、驱动增益在 CAD 里根本不存在。手工改 `urdf/`
能用，直到下一次导出把它覆盖掉。

`params/joints.yaml` 是这些参数的唯一来源。下面的脚本把它们写进生成的模型文件，
所以重新导出后只需重跑脚本即可恢复参数，无需人工比对。

```
params/joints.yaml ──apply_params_to_urdf.py──> urdf/*.urdf     (effort, velocity, limits)
                   ──apply_params_to_mjcf.py────> mujoco/*.xml    (range, ctrlrange, kp, kv, damping)
                   ──validate_models.py─────────> 校验三者是否一致
```

## 用法

```bash
python scripts/validate_models.py            # 完整检查，有 error 时退出码 1
python scripts/validate_models.py --quiet    # 只打印问题
python scripts/validate_models.py --strict   # warning 也算失败（适合 CI）

python scripts/apply_params_to_urdf.py         # dry run：显示会改什么
python scripts/apply_params_to_urdf.py --write # 写入

python scripts/apply_params_to_mjcf.py                              # dry run
python scripts/apply_params_to_mjcf.py --write                      # range、ctrlrange、kp、kv
python scripts/apply_params_to_mjcf.py --damping --write            # 加上 damping/frictionloss
python scripts/apply_params_to_mjcf.py --damping --prune-classes --write

python scripts/generate_isaac_bundle.py                    # 生成 isaac/（给 Isaac Sim 用）
python scripts/generate_isaac_bundle.py --absolute         # 用 file:// URL 代替相对路径
python scripts/generate_isaac_bundle.py --check            # 检查现有的 isaac/ 是否有效
```

`generate_isaac_bundle.py` 更新 `isaac/` 下的 URDF 副本（只改了网格路径）、
`drive_config.json`（stiffness/damping，URDF 带不了的）和
`contact_excludes.json`；它不会重写手写脚本 `verify_isaac.py` /
`setup_self_collision.py` 以及 `*_configured.usd`。导入步骤与驱动配置清单
见 `isaac/README.md`。

改了 `params/joints.yaml` 或模型后，如需刷新成品 USD，在 Isaac Sim 5.1.0 上重新运行：

```bash
D:\IsaacSim\python.bat isaac\verify_isaac.py --side <left|right> --self-collision --dx12 --save-usd isaac\DexHand021pro_<left|right>_configured.usd
```

所有脚本默认以包根目录（脚本的上一级目录）为目标；对别的 checkout 跑用
`--root DIR`。`apply_params_to_urdf.py` 和 `apply_params_to_mjcf.py` 默认 dry-run，
只重写值真的有变化的行，diff 保持可读。两者都是幂等的。

## validate_models.py 检查什么

| 检查项 | 内容 |
| --- | --- |
| `xml` | 所有 URDF / MJCF 都是良构 XML |
| `tree` | 恰好一个根 link、无环、无孤立 link、关节类型已知 |
| `inertia` | 质量 > 0；惯量正定且满足三角不等式 |
| `mesh` | 引用的每个 mesh 文件都存在 |
| `params` | URDF limit == MJCF range == 执行器 ctrlrange == params/joints.yaml |
| `drive` | 报告还留在 effort=0 velocity=0 的关节 |
| `mjcf` | 没有任何关节引用的 default class（其值并未生效） |
| `config` | `controller_joint_names` 与两份 URDF 一致、顺序一致 |
| `mujoco` | 两份 MJCF 能编译（`--no-mujoco` 跳过） |

## 参数怎么存

`params/joints.yaml` 里每个关节带 `lower` / `upper`、一个 `velocity` 对和一个
`source` 标记：

```yaml
  - suffix: if_mpr_joint
    class: finger_proximal
    lower: -0.0523598776
    upper: 1.41371669
    velocity: {flex: 127.0, extend: 128.8}   # deg/s, from the bench test
    source: measured                          # measured | derived | unknown
```

**速度有方向性，但 URDF 没有。** 台架测试分别测弯曲（closing）和伸展（opening），
两者不同——拇指上最多差 2.4 倍。URDF 的 `<limit velocity>` 只有一个数，MuJoCo
根本没有关节速度上限，Isaac 的 drive `maxVelocity` 也是单个标量。写哪个数由
`velocity_policy` 决定：

| policy | 含义 |
| --- | --- |
| `min`（默认） | 保守：永远不超过真机，但慢方向会被低估 |
| `max` | 乐观：可能超过真机 |
| `mean` | 折中 |

可用 `--velocity-policy` 单次覆盖。方向相关的限值应该放在控制器里，而不是模型文件里。

**`source` 很重要。** `measured` 来自测试表；`derived` 是在这里推导的（每种推导见
`joints.yaml` 里的注释）；`unknown` 表示缺值，`apply_params_to_urdf.py` 对该关节
不动 URDF。`validate_models.py` 会以 INFO 列出 derived 的关节，让它们保持可见（不影响 `--strict`）。

**固件耦合。** 真机上四指远端组（`pip` + `dip`）由 SDK 用一个目标值下达：
`pip` 先动、堵转后 `dip` 继续。在 URDF / MJCF 模型里它们是两个独立的关节，
各有自己的限位与实测速度，可以分别控制。

## 范围：哪些关节属于这个包

`arm_joint5`（前臂自转，在安装法兰处）标记为 `scope: external`。它属于宿主
机械臂，不属于这只手：

- 两根腕部推杆在它下游，推杆行程 92 mm，而驱动这个关节需要 205 mm
- 手指电机也无法驱动它

所以它有意保留为 `effort=0 velocity=0`。手装到机械臂上之后，由臂的控制器驱动它、
由臂的 URDF 提供限值。`validate_models.py` 把它报为 out of scope 而不是缺值。
独立的 MJCF 仍然给它留了 position actuator，这样手可以单独摆姿。

## 已知限制与暂定值

1. **手指 `effort` 为推导值（暂定）。** 关节减速比未在规格中给出，`effort = 1.5 N*m`
   由 `0.3135 N*m * (810 deg/s / 实测关节速度)` 推得，跨关节在 0.8–2.0 N*m 之间
   （取决于把哪个方向当作空载基准）。弯曲和伸展速度接近的关节推得较一致
   （`mpp` 2.0、`tf_cmr` 1.0）；其余因测量时电流限制在 100 mA，取值有区间。
   拿到实际减速比（或关节力矩规格）后即可给出精确值。
2. **MJCF 的 damping class 目前未被引用。** `arm_dam_fri`（0.6）和 `fig_dam_fri`（0.3）
   定义了但没有任何关节引用，所以只有根默认的 `damping=0.1` 生效，`frictionloss`
   未生效。`apply_params_to_mjcf.py --damping` 会把预定的值逐关节显式写上。这会改变
   仿真行为，所以是可选开关。

## 腕部关节是推杆驱动且耦合的

`arm_joint6` 和 `arm_joint7` 由 `arm_link5` 里两根关于臂轴对称布置的直线推杆驱动。
这个映射是差动的，不是一一对应的：

```
tau6 = 33 mm * (F1 + F2)      # 共模驱动 pitch
tau7 = 29 mm * (F2 - F1)      # 差模驱动 yaw
```

力臂（33 mm / 29 mm）是从模型几何推出来的。所以这两个关节不能同时达到各自最大
力矩，真实的控制输入是两根推杆的力。如果 Isaac 需要这种保真度，应该建模推杆
而不是关节。
