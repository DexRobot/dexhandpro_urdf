# isaac/ — Isaac Sim 导入文件

[English](README_EN.md) | **中文**

`DexHand021pro_urdf_*.urdf`、`drive_config.json`、`contact_excludes.json` 由 `scripts/generate_isaac_bundle.py` 从 `urdf/` 和 `params/joints.yaml` 生成（改动后重新运行生成）；`verify_isaac.py`、`setup_self_collision.py` 为手写脚本；`*_configured.usd` 由 `verify_isaac.py --self-collision --save-usd` 在 Isaac Sim 5.1.0 上生成。

已在 **Isaac Sim 5.1.0**（Windows，standalone）上验证。下面的属性名与单位均为该版本的实际结果。

| 文件 | 说明 |
| --- | --- |
| `DexHand021pro_urdf_right.urdf` / `_left.urdf` | `urdf/` 的副本，仅改写了网格路径，其余完全相同 |
| `drive_config.json` | 每个关节的 stiffness、damping、maxForce、maxVelocity 与限位 |
| `contact_excludes.json` | MJCF 中的接触排除对（每手 168 对） |
| `verify_isaac.py` | 无头检查：导入 → 设驱动 → 零位保持测试（`--self-collision` 开启自碰撞） |
| `setup_self_collision.py` | 导入后自碰撞设置：开启 articulation 自碰撞、将 Mesh 提升为碰撞体、应用排除对、调小 contactOffset |
| `DexHand021pro_left_configured.usd` / `DexHand021pro_right_configured.usd` | 配置好的 Isaac 资产（自碰撞与驱动增益已写入），File → Open 直接使用；由 `verify_isaac.py --self-collision --save-usd` 在 Isaac Sim 5.1.0 生成，单文件自包含 |

**直接使用**：在 Isaac Sim 中 **File → Open** 选择 `DexHand021pro_left_configured.usd`（或 `_right_configured.usd`）即可，自碰撞与驱动增益已写入；下面是从 URDF 手工导入 / 重新生成的流程。

## 为什么有一份独立的 URDF 副本

`urdf/` 用 `package://021pro_Ass_urdf/meshes/x.STL` 引用网格，这是 ROS 约定：需要 ament 索引或 `ROS_PACKAGE_PATH` 才能解析，而 Isaac 的 URDF 导入器不是 ROS 工具。这里的文件改用 `../meshes/x.STL`——相对于 URDF 自身目录，导入器能解析（5.1.0 已验证）。如果你的版本不能解析，可以用绝对 URL 重新生成：

```bash
python scripts/generate_isaac_bundle.py --absolute
```

它会写出 `file:///D:/.../meshes/x.STL`。这些路径因机器而异，所以提交进仓库的应是相对路径版本。

## 导入（GUI）

Isaac Sim 菜单 **File → Import…**，选择 `isaac/DexHand021pro_urdf_right.urdf`（或 `_left`）。验证时使用的导入选项：

| 选项 | 取值 | 原因 |
| --- | --- | --- |
| Fix Base | 勾选 | 手固定在空间中 |
| Merge Fixed Joints | **不勾选** | 保留 10 个固定触觉链接（共 34 个 link） |
| Self Collision | 不勾选 | 默认关闭；需要指间/指掌碰撞时按下文「自碰撞」配置（不要只勾选该项，否则会抖动/卡死） |
| Default Drive Type | **Force** | 默认是 Acceleration；下文脚本也会显式再设一次 |

导入器会为每个固定触觉关节打一条警告，如 `r_tf_pip_tac_joint: Joint Axis is not body aligned with X, Y or Z primary axis`。无害——它是固定关节，没有轴。

如果 GUI 启动时在 `rtx.scenedb.plugin` 崩溃，切到 DirectX 12（以安装目录 `D:\IsaacSim` 为例）：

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

注意：`arm_joint5` 的 URDF `effort=0 velocity=0` 被导入器写成 float 上限（`3.4028e+38`，等同不限制），而不是 0。

## 驱动关节

来自 `isaac/drive_config.json`（kp 与 maxForce 取自 `params/joints.yaml`；damping 用它的 `isaac_damping`，不是 MuJoCo 的 `kv`）：

| 类别 | 关节 | kp（N·m/rad） | damping（N·m·s/rad） | maxForce |
| --- | --- | --- | --- | --- |
| `arm_wrist` | `arm_joint6/7` | 80 | 1.8 | 6.0 N·m |
| `finger_proximal` | `*_mpp`、`*_mpr`、`tf_cmp`、`tf_cmr`、`tf_mpr` | 30 | 0.1 | 1.5 N·m |
| `finger_distal` | `*_pip`、`*_dip`、`tf_pip` | 20 | 0.05 | 1.5 N·m |
| `arm_forearm` | `arm_joint5` | 80 | 1.8 | — |

`arm_joint5` 有意不提供 effort/velocity：它属于宿主机械臂（见 `scripts/README.md` 的 "Scope"）。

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

导入器 `Self Collision` 不勾选时，`physxArticulation:enabledSelfCollisions = False`。PhysX 的这个开关是 articulation 级的：同一个 articulation 内的所有 link 都不互相碰撞，因此手指之间会**穿模**（四指在零位时中指向左右摆会直接穿过相邻手指）。

只把它打开也不够，手会抖动或卡住，原因有两个：

1. 静止姿态下同指内部和 `arm_link5/6/7` 等零件有重叠（MJCF 的 168 对 `contact.exclude` 就是为此）。不滤掉这些对会产生很大的虚假接触力。
2. PhysX 的 `contactOffset` 默认是厘米量级，而相邻手指零位的表面间隙只有 **1.0 mm**（实测）。不调小的话，零位就把相邻手指判成接触——和 MuJoCo 之前 `margin=0.001` 误报接触是同一类问题。

正确的开启方式（`setup_self_collision.apply()` 全部完成）：

1. 把 articulation 的 `enabledSelfCollisions` 设为 `True`；
2. 处理 Isaac 5.1 导入器的结构：解实例化 `visuals`/`collisions` 引用，把挂在非几何 Xform wrapper 上的 `CollisionAPI` 对应的 STL `Mesh` 提升为真正的碰撞体（`CollisionAPI` + `MeshCollisionAPI` `convexHull`），并关闭 wrapper 的碰撞，避免 PhysX 忽略 Xform 上的碰撞 API 或产生重复碰撞体；
3. 按 `contact_excludes.json` 的 168 对给有效碰撞 prim 加 `UsdPhysics.FilteredPairsAPI`（双向）；
4. 给手的所有碰撞 prim 写 `physxCollision:contactOffset`（默认 0.0002 m）和 `restOffset`（默认 0）：两个碰撞 prim 的偏移相加约 0.4 mm < 1 mm 间隙，静止不误触，摆动真正碰上才碰撞。

用法（以下命令以 Isaac Sim 安装在 `D:\IsaacSim` 为例，按实际路径替换）：

```powershell
# 无头验证（同时开启自碰撞、应用排除、设置偏移）
D:\IsaacSim\python.bat isaac\verify_isaac.py --side right --self-collision --dx12
```

`--contact-offset` / `--rest-offset` 可覆盖默认值。GUI 导入后在 Isaac Sim 的 Script Editor（Window → Script Editor）里对当前 stage 应用：

```python
import sys
sys.path.insert(0, r"<仓库路径>\isaac")   # 替换为你的仓库目录
import omni.usd
import setup_self_collision as sc
print(sc.apply(omni.usd.get_context().get_stage(), side="right"))
```

注意：

- 导入窗口的 `Self Collision` 保持不勾选即可，自碰撞、过滤对、偏移由 `setup_self_collision.apply()` 统一设置。
- 如开启后仍有假碰撞或卡顿，检查碰撞近似：URDF 碰撞网格就是完整视觉网格（`arm_link5` 单个 6.1 万顶点），PhysX 对 mesh 用凸包/近似碰撞，碰撞体可能比视觉表面"胖"。必要时简化碰撞网格或做凸分解。

## 导入后核对

在 5.1.0 上导入 `DexHand021pro_urdf_right.urdf` 后的实测值：

| 检查项 | 预期 |
| --- | --- |
| 根 prim | `/a_21pro_Ass_urdf`（articulation root 为 `/a_21pro_Ass_urdf/root_joint`）；GUI 导入到含 `/World` 的 stage 时为 `/World/a_21pro_Ass_urdf` |
| 转动关节 | 23 |
| 固定关节 | 11（10 个触觉 + `root_joint`） |
| Link 数 | 34 |
| 总质量 | 3.202 kg（右）、3.193 kg（左）——其中 2.09 kg 是前臂 |
| 关节名 | 与该侧的 `config/joint_names_021pro_Ass_urdf.yaml` 一致 |
| 关节限位 | 如 `r_if_pip_joint` 0..91 度、`r_arm_joint6` ±37.47 度 |
| maxForce | 1.5 N·m（手指）、6.0 N·m（腕部） |
| maxJointVelocity | 如 `r_if_mpr_joint` 127.0 度/秒 |
| `arm_joint5` | `maxForce` / `maxJointVelocity` 为 float 上限 `3.4028e+38`（不限制；URDF 中 effort/velocity 为 0）——属机械臂侧，本包不驱动它；如需限制请在宿主侧或手工设置 |

## 无头检查

`verify_isaac.py` 导入 URDF、应用 `drive_config.json`、保持零位几秒钟，并报告每个关节的跟踪误差（在脚本旁写出 `verify_report.json`）：

```powershell
D:\IsaacSim\python.bat isaac\verify_isaac.py --side right --dx12
```

（命令以 Isaac Sim 安装在 `D:\IsaacSim` 为例，按实际路径替换。）

参数：`--side left|right`、`--visual`（用 GUI 代替无头）、`--hold-seconds N`、`--sweep`（再动一个关节并报告响应）、`--dx12`（向 Kit 传 `--/app/vulkan=false`）、`--no-collision`（诊断用）、`--self-collision`（开启自碰撞并应用排除对与 contactOffset，默认关闭）、`--contact-offset` / `--rest-offset`（配合 `--self-collision`，默认 0.0002 / 0 m）、`--save-usd PATH`（把已配置好自碰撞与驱动增益的 stage 另存为 `.usd`，供 GUI 直接打开）。

## 验证状态

在 Isaac Sim 5.1.0 上检查确认的内容：

- 导入成功；结构和质量与上表一致。
- `effort` → `maxForce`、`velocity` → `maxJointVelocity`（度/秒）映射正确；限位以度到达。
- 按上述方式设置驱动增益有效：`if_mpr` 目标 28.65 度，稳定在 28.74 度（误差 0.09 度）。
- 相对网格路径可以解析。
- **零位保持测试已通过**（按上面的增益，右手，保持 3 秒）：除 `r_tf_cmp_joint` 外最大误差 0.55 度（`r_arm_joint6`），手指均在 0.16 度以内。`r_tf_cmp_joint` 显示 +3.00 度是因为它的下限就是 3 度、目标 0 低于下限，不是跟踪误差。

  **注意**：Isaac 的 damping 必须用 `isaac_damping`，不能用 MuJoCo 的 `kv=10`——指节惯量很小，`kv=10` 会让 PhysX 的隐式 drive 饱和（有效刚度掉到 ~kp/25），重力把手指压出 3–18 度的下垂；调大 kp（×10）、maxForce（×20）或步率（×4）都无效。详见上文「驱动关节」。

## 本模型未覆盖的内容

- **腕部是两根直线推杆差动驱动两个关节**，不是两个独立电机：`tau6 = 33 mm * (F1 + F2)`，`tau7 = 29 mm * (F2 - F1)`。Isaac 的 articulation 模型无法表达，独立地命令 `arm_joint6` 与 `arm_joint7` 只是近似。真实的输入是两根推杆的力。
- **`pip` 与 `dip` 由固件顺序控制**：follower 只在 primary 堵转后才动。模型把它们当作两个独立关节，各有自己的限位和实测速度，可分别控制。
- **手指 `effort` 为推导（暂定）值**（0.8–2.0 N·m 区间，写入 1.5）：电机额定扭矩乘以由实测速度反推的传动比。指尖力精度大约在 2 倍以内。
- **触觉链接是刚体**，没有传感器模型，不会产生接触传感数据。
- **`arm_joint5`（前臂自转）属宿主机械臂**。它导入后 `effort=0 velocity=0`；安装到机械臂上时由臂的控制器驱动，限值由臂的 URDF 提供。
