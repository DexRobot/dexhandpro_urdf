# isaac/ — Isaac Sim 导入文件

[English](README_EN.md) | **中文**

由 `scripts/make_isaac_urdf.py` 从 `urdf/` 和 `params/joints.yaml` 生成。改动两者之一后重新运行生成；不要手改这些文件。

已在 **Isaac Sim 5.1.0**（Windows，standalone）上验证。下面的属性名与单位均为该版本的实际结果。

| 文件 | 说明 |
| --- | --- |
| `DexHand021pro_urdf_right.urdf` / `_left.urdf` | `urdf/` 的副本，仅改写了网格路径，其余完全相同 |
| `drive_config.json` | 每个关节的 stiffness、damping、maxForce、maxVelocity 与限位 |
| `contact_excludes.json` | MJCF 中的接触排除对（每手 168 对） |
| `verify_isaac.py` | 无头检查：导入 → 设驱动 → 零位保持测试 |

## 为什么有一份独立的 URDF 副本

`urdf/` 用 `package://021pro_Ass_urdf/meshes/x.STL` 引用网格，这是 ROS 约定：需要 ament 索引或 `ROS_PACKAGE_PATH` 才能解析，而 Isaac 的 URDF 导入器不是 ROS 工具。这里的文件改用 `../meshes/x.STL`——相对于 URDF 自身目录，导入器能解析（5.1.0 已验证）。如果你的版本不能解析，可以用绝对 URL 重新生成：

```bash
python scripts/make_isaac_urdf.py --absolute
```

它会写出 `file:///D:/.../meshes/x.STL`。这些路径因机器而异，所以提交进仓库的应是相对路径版本。

## 导入（GUI）

Isaac Sim 菜单 **File → Import…**，选择 `isaac/DexHand021pro_urdf_right.urdf`（或 `_left`）。验证时使用的导入选项：

| 选项 | 取值 | 原因 |
| --- | --- | --- |
| Fix Base | 勾选 | 手固定在空间中 |
| Merge Fixed Joints | **不勾选** | 保留 10 个固定触觉链接（共 34 个 link） |
| Self Collision | 不勾选 | 见下文 |
| Default Drive Type | **Force** | 默认是 Acceleration；下文脚本也会显式再设一次 |

导入器会为每个固定触觉关节打一条警告，如 `r_tf_pip_tac_joint: Joint Axis is not body aligned with X, Y or Z primary axis`。无害——它是固定关节，没有轴。

如果 GUI 启动时在 `rtx.scenedb.plugin` 崩溃，切到 DirectX 12：

```powershell
D:\IsaacSim\isaac-sim.bat --/app/vulkan=false
```

（见于 RTX 5060 Laptop、驱动 616.56：Vulkan 启动即崩，DX12 正常。）

## 导入器读什么、不读什么

在导入后的 `r_if_mpr_joint`（`effort="1.5"`、`velocity="2.2166"` rad/s）和 `r_arm_joint6`（`effort="6"`、`velocity="3.6373"` rad/s）上实测：

| URDF | Isaac 属性 | 是否读取 | USD prim 上的单位 |
| --- | --- | --- | --- |
| `<limit effort>` | `drive:angular:physics:maxForce` | 是 | N·m（1.5 / 6.0） |
| `<limit velocity>` | `physxJoint:maxJointVelocity` | 是 | **度/秒**（if_mpr 为 127.0） |
| `<limit lower/upper>` | `physics:lowerLimit` / `upperLimit` | 是 | **度**（±0.654 rad 得到 ±37.47） |
| — | `drive:angular:physics:stiffness` | **否** | N·m/度 —— 默认 625 |
| — | `drive:angular:physics:damping` | **否** | N·m·s/度 —— 默认 0 |
| — | `drive:angular:physics:type` | **否** | 默认 `acceleration` |

所以导入后关节的限位、力矩上限、速度上限都是对的，但驱动类型和增益是默认值。导入后要修正标记"否"的这三行。

## 驱动关节

来自 `isaac/drive_config.json`（kp 与 maxForce 取自 `params/joints.yaml`；damping 用它的 `isaac_damping`，不是 MuJoCo 的 `kv`）：

| 类别 | 关节 | kp（N·m/rad） | damping（N·m·s/rad） | maxForce |
| --- | --- | --- | --- | --- |
| `arm_wrist` | `arm_joint6/7` | 80 | 1.8 | 6.0 N·m |
| `finger_proximal` | `*_mpp`、`*_mpr`、`tf_cmp`、`tf_cmr`、`tf_mpr` | 30 | 0.1 | 1.5 N·m |
| `finger_distal` | `*_pip`、`*_dip`、`tf_pip` | 20 | 0.05 | 1.5 N·m |
| `arm_forearm` | `arm_joint5` | 80 | 1.8 | — |

`arm_joint5` 故意没有 effort/velocity：它属于宿主机械臂（见 `scripts/README.md` 的 "Scope"）。

**damping 不是 MuJoCo 的 `kv`（10）**。PhysX 的 drive 是隐式弹簧-阻尼：指节惯量只有 1e-4 到 2e-5 kg·m²，kv=10 对应的阻尼比 ζ = kv / (2√(kp·I)) 高达 ~100–240，隐式 drive 会饱和——有效刚度掉到 ~kp/25，60 Hz 默认步长下重力把关节压出 3–18° 的偏差。`isaac_damping` 按 ζ ≈ 1 取值（2√(kp·I)）。加大 kp 或步率都救不回来，降 damping 可以（见「验证状态」）。

**USD 的角度单位是度**，所以 kp 和 damping 要除以 57.2958（已和 Isaac 自己的 `Articulation.set_gains` 代码核对，它存储的是 `1 / rad2deg(1 / kp)`）：

| | 存入的值 |
| --- | --- |
| `drive:angular:physics:type` | `force` |
| `drive:angular:physics:stiffness` | `kp / 57.2958` |
| `drive:angular:physics:damping` | `damping / 57.2958` |
| `drive:angular:physics:maxForce` | effort（N·m） |
| `drive:angular:physics:targetPosition` | **度** |
| `physxJoint:maxJointVelocity` | 度/秒（导入器已从 URDF 填好） |

5.1 中没有 `drive:angular:physics:maxVelocity` 属性——速度上限在关节上是 `physxJoint:maxJointVelocity`。

对打开的 stage 应用全部设置（`verify_isaac.py` 做的就是这件事）：

```python
import json
from pxr import UsdPhysics

RAD2DEG = 57.29577951308232
cfg = {j["suffix"]: j for j in json.load(open("isaac/drive_config.json"))["joints"]}
stage = omni.usd.get_context().get_stage()        # 或 pxr.Usd.Stage.Open(...)

for prim in stage.Traverse():
    name = prim.GetName()
    if len(name) < 3 or name[:2] not in ("l_", "r_") or name[2:] not in cfg:
        continue
    j = cfg[name[2:]]
    drive = UsdPhysics.DriveAPI.Get(prim, "angular")
    if drive is None:
        continue
    drive.CreateTypeAttr().Set("force")
    if j["stiffness"] is not None:
        drive.CreateStiffnessAttr().Set(j["stiffness"] / RAD2DEG)
    if j["damping"] is not None:
        drive.CreateDampingAttr().Set(j["damping"] / RAD2DEG)
    if j["effort_nm"] is not None:
        drive.CreateMaxForceAttr().Set(j["effort_nm"])
    drive.CreateTargetPositionAttr().Set(0.0)     # 度
```

## 自碰撞

Isaac/PhysX 不会让直接相连（父子）的 link 碰撞，但其他任意一对都会碰。静止姿态下这只手的很多零件互相穿插——这正是 MJCF 为每只手带 168 对 `contact.exclude` 的原因（开头几对是 `arm_link5`/`arm_link6`/`arm_link7`）。不带排除直接导入，这些对会产生很大的虚假接触力，手在第一步就抖动或炸开。

5.1.0 上导入器的 `Self Collision` 选项（关）已确认生效：`physxArticulation:enabledSelfCollisions` = False。用脚本设置：

```python
from pxr import PhysxSchema
PhysxSchema.PhysxArticulationAPI.Get(stage, root_path).CreateEnabledSelfCollisionsAttr(False)
```

之后如需开启碰撞，按工作量从小到大：

1. **保持自碰撞关闭。** 验证运动学、驱动增益和重力保持已经够用。
2. **开启并加排除**：按 `contact_excludes.json` 里的对（把 link 名换成导入后的 prim 路径）。
3. **从几何入手**：URDF 的碰撞网格就是完整视觉网格（`arm_link5` 单个 6.1 万顶点）。简化它们既能消除大部分穿插，也能加快接触检测。

## 导入后核对

在 5.1.0 上导入 `DexHand021pro_urdf_right.urdf` 后的实测值：

| 检查项 | 预期 |
| --- | --- |
| 根 prim | `/a_21pro_Ass_urdf`（articulation root 为 `/a_21pro_Ass_urdf/root_joint`） |
| 转动关节 | 23 |
| 固定关节 | 11（10 个触觉 + `root_joint`） |
| Link 数 | 34 |
| 总质量 | 3.202 kg（右）、3.193 kg（左）——其中 2.09 kg 是前臂 |
| 关节名 | 与该侧的 `config/joint_names_021pro_Ass_urdf.yaml` 一致 |
| 关节限位 | 如 `r_if_pip_joint` 0..91 度、`r_arm_joint6` ±37.47 度 |
| maxForce | 1.5 N·m（手指）、6.0 N·m（腕部） |
| maxJointVelocity | 如 `r_if_mpr_joint` 127.0 度/秒 |
| `arm_joint5` | maxForce 与 maxJointVelocity 均为 0 —— 预期如此 |

## 无头检查

`verify_isaac.py` 导入 URDF、应用 `drive_config.json`、保持零位几秒钟，并报告每个关节的跟踪误差（在脚本旁写出 `verify_report.json`）：

```powershell
D:\IsaacSim\python.bat isaac\verify_isaac.py --side right --dx12
```

参数：`--side left|right`、`--visual`（用 GUI 代替无头）、`--hold-seconds N`、`--sweep`（再动一个关节并报告响应）、`--dx12`（向 Kit 传 `--/app/vulkan=false`）、`--no-collision`（诊断用）。

## 验证状态

在 Isaac Sim 5.1.0 上检查确认的内容：

- 导入成功；结构和质量与上表一致。
- `effort` → `maxForce`、`velocity` → `maxJointVelocity`（度/秒）映射正确；限位以度到达。
- 按上述方式设置驱动增益有效：`if_mpr` 目标 28.65 度，稳定在 28.74 度（误差 0.09 度）。
- 相对网格路径可以解析。
- **零位保持测试已通过**（按上面的增益，右手，保持 3 秒）：除 `r_tf_cmp_joint` 外最大误差 0.55 度（`r_arm_joint6`），手指均在 0.16 度以内。`r_tf_cmp_joint` 显示 +3.00 度是因为它的下限就是 3 度、目标 0 低于下限，不是跟踪误差。该测试此前是失败的：用 MuJoCo 的 `kv=10` 作 damping 时，`*_pip` 剩 +13..+18 度、`*_mpr` +3.4..+5.4 度。原因是过大的 damping 让 PhysX 的隐式 drive 饱和（有效刚度 0.76，而非 20 N·m/rad）；把 damping 降到 `isaac_damping` 的值后解决（kd 0.1 → 0.44 度，kd 0 → 0.06 度），而 kp ×10、maxForce ×20 或步率 ×4 都无效。

## 本模型未覆盖的内容

- **腕部是两根直线推杆差动驱动两个关节**，不是两个独立电机：`tau6 = 33 mm * (F1 + F2)`，`tau7 = 29 mm * (F2 - F1)`。Isaac 的 articulation 模型无法表达，独立地命令 `arm_joint6` 与 `arm_joint7` 只是近似。真实的输入是两根推杆的力。
- **`pip` 与 `dip` 由固件顺序控制**：follower 只在 primary 堵转后才动。模型把它们当作两个限位相同的独立关节。因此台架测试中四指远端组的速度在 `params/joints.yaml` 里被减半（`source: derived`）——该假设有标注，未证实。
- **手指 `effort` 是推导值**（0.8–2.0 N·m 区间，写入 1.5）。它来自电机额定扭矩乘以由实测速度反推的传动比，不是厂商数字。因此指尖力精度大约在 2 倍以内。
- **触觉链接是刚体**，没有传感器模型，不会产生接触传感数据。
- **`arm_joint5`（前臂自转）属宿主机械臂**。它导入后 `effort=0 velocity=0`；安装到机械臂上时由臂的控制器驱动，限值由臂的 URDF 提供。
