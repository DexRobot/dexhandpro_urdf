# DexHand021pro 灵巧手模型包（URDF / MuJoCo / Isaac Sim）

[English](README_EN.md) | **中文**

DexHand021pro 左右手的机器人描述包：URDF 模型、MuJoCo MJCF 模型、Isaac Sim 导入文件、STL 网格和 ROS 配置。

- 每只手 **23 个可动旋转关节**：3 个腕/臂关节（`arm_joint5/6/7`）+ 20 个手指关节（5 指 × 4）
- 另有 10 个固定触觉链接（`*_tac_link`）
- 关节限位、力矩（effort）、速度（velocity）均已填入 URDF；驱动增益（kp/kv）在 MuJoCo XML 执行器、`params/joints.yaml` 与 `isaac/drive_config.json` 中

## 按用途选文件

| 用途                   | 用什么                                                                           |
| ---------------------- | -------------------------------------------------------------------------------- |
| ROS / RViz             | `urdf/`（Gazebo 需自行补 transmission，见下文）                                  |
| MuJoCo                 | `mujoco/`                                                                        |
| Isaac Sim              | `isaac/`（步骤见 [`isaac/README.md`](isaac/README.md)）                          |
| 修改力矩 / 速度 / 增益 | `params/joints.yaml` + `scripts/`（见 [`scripts/README.md`](scripts/README.md)） |

## 模型预览

| 左手                                        | 右手                                       |
| ------------------------------------------- | ------------------------------------------ |
| ![右手零位预览](docs/images/right_hand.png) | ![左手零位预览](docs/images/left_hand.png) |

图片由仓库中的 MuJoCo XML 和 STL 网格在零位姿下生成，仅用于文档预览。

## 目录结构

```text
.
├── urdf/                                # URDF（ROS 使用 package:// 网格路径）
│   ├── DexHand021pro_urdf_right.urdf
│   └── DexHand021pro_urdf_left.urdf
├── mujoco/                              # MuJoCo MJCF（含位置执行器与光源）
│   ├── DexHand021pro_urdf_right.xml
│   └── DexHand021pro_urdf_left.xml
├── isaac/                               # Isaac Sim 导入文件、配置脚本与成品 USD
│   ├── DexHand021pro_urdf_right.urdf    # 网格路径改为相对路径的 URDF
│   ├── DexHand021pro_urdf_left.urdf
│   ├── drive_config.json                # 各关节 stiffness / damping / maxForce / maxVelocity
│   ├── contact_excludes.json            # 自碰撞排除对（每手 168 对）
│   ├── verify_isaac.py                  # 无头验证/生成脚本：导入 → 自碰撞/驱动 → 零位测试（--save-usd）
│   ├── setup_self_collision.py          # 导入后自碰撞设置（开自碰撞 / Mesh 碰撞体 / 过滤对 / contactOffset）
│   ├── DexHand021pro_left_configured.usd   # 配置好的成品资产（左/右手各一，File → Open 可用）
│   ├── DexHand021pro_right_configured.usd
│   ├── README.md                        # Isaac 导入与驱动配置清单（中文）
│   └── README_EN.md                     # 英文版
├── params/joints.yaml                   # 参数唯一来源：effort / velocity / kp / kv / 阻尼
├── scripts/                             # 参数校验与生成脚本（见 scripts/README.md）
├── meshes/                              # STL 网格（视觉 + 碰撞），66 个
├── config/
│   ├── joint_names_021pro_Ass_urdf.yaml # ROS 控制器关节名清单（46 个）
│   └── display.rviz                     # display.launch.py 加载的 RViz 配置
├── launch/
│   └── display.launch.py                # ROS 2：在 RViz 2 中查看单手
├── docs/images/                         # README 预览图
└── tools/
    ├── view.sh                          # 包装：tools/view.sh [left|right]
    ├── ros2_env.sh                      # 把本目录注册到 ament 索引（免 colcon）
    └── render_readme_previews.py        # 重新生成预览图
```

## 模型说明

### 左右手文件

| 侧  | URDF                                 | MuJoCo                                | Isaac Sim                             |
| --- | ------------------------------------ | ------------------------------------- | ------------------------------------- |
| 右  | `urdf/DexHand021pro_urdf_right.urdf` | `mujoco/DexHand021pro_urdf_right.xml` | `isaac/DexHand021pro_urdf_right.urdf` |
| 左  | `urdf/DexHand021pro_urdf_left.urdf`  | `mujoco/DexHand021pro_urdf_left.xml`  | `isaac/DexHand021pro_urdf_left.urdf`  |

模型使用侧别前缀：右手 `r_`，左手 `l_`。

每个模型包含 23 个可动旋转关节：

- 3 个腕/臂关节：`<side>_arm_joint5`、`<side>_arm_joint6`、`<side>_arm_joint7`（`<side>` 为 `l` 或 `r`）
- 20 个手指关节：拇指、食指、中指、无名指、小指各 4 个

### 手指关节命名

关节按"近端 → 远端"排列。把 `<side>` 替换为 `r` 或 `l`：

| 手指   | 近端 → 远端关节后缀                                            |
| ------ | -------------------------------------------------------------- |
| 拇指   | `tf_cmp_joint`、`tf_cmr_joint`、`tf_mpr_joint`、`tf_pip_joint` |
| 食指   | `if_mpp_joint`、`if_mpr_joint`、`if_pip_joint`、`if_dip_joint` |
| 中指   | `mf_mpp_joint`、`mf_mpr_joint`、`mf_pip_joint`、`mf_dip_joint` |
| 无名指 | `rf_mpp_joint`、`rf_mpr_joint`、`rf_pip_joint`、`rf_dip_joint` |
| 小指   | `lf_mpp_joint`、`lf_mpr_joint`、`lf_pip_joint`、`lf_dip_joint` |

例如右手食指为 `r_if_mpp_joint`、`r_if_mpr_joint`、`r_if_pip_joint`、`r_if_dip_joint`。

**触觉链接**：固定关节 `<side>_<finger>_<segment>_tac_joint`，链接 `<side>_<finger>_<segment>_tac_link`（MuJoCo 中为 body），例如 `l_if_dip_tac_joint` / `l_if_dip_tac_link`。四指的 `mpr_tac_*` 装在 `mpr_link` 上、`dip_tac_*` 装在 `dip_link` 上，前缀带侧别与手指。每个被引用的 STL 文件名等于其 link 名加 `.STL`；URDF 网格路径与 MuJoCo mesh 资产都引用这些文件。

### 关节限位

下表按"近端 → 远端"排列。URDF `limit lower/upper`、MuJoCo joint `range`、MuJoCo 执行器 `ctrlrange` 均为弧度。

| 手指   | 关节 1                                          | 关节 2                                         | 关节 3                                         | 关节 4                                         |
| ------ | ----------------------------------------------- | ---------------------------------------------- | ---------------------------------------------- | ---------------------------------------------- |
| 拇指   | 3 ~ 86°<br>`0.0523598776` ~ `1.50098316` rad    | -16 ~ 80°<br>`-0.279252680` ~ `1.39626340` rad | -16 ~ 86°<br>`-0.279252680` ~ `1.50098316` rad | -16 ~ 86°<br>`-0.279252680` ~ `1.50098316` rad |
| 食指   | -6 ~ 25°<br>`-0.104719755` ~ `0.436332313` rad  | -3 ~ 81°<br>`-0.0523598776` ~ `1.41371669` rad | 0 ~ 91°<br>`0` ~ `1.58824962` rad              | -6 ~ 81°<br>`-0.104719755` ~ `1.41371669` rad  |
| 中指   | -25 ~ 25°<br>`-0.436332313` ~ `0.436332313` rad | -3 ~ 81°<br>`-0.0523598776` ~ `1.41371669` rad | 0 ~ 91°<br>`0` ~ `1.58824962` rad              | -6 ~ 81°<br>`-0.104719755` ~ `1.41371669` rad  |
| 无名指 | -25 ~ 6°<br>`-0.436332313` ~ `0.104719755` rad  | -3 ~ 81°<br>`-0.0523598776` ~ `1.41371669` rad | 0 ~ 91°<br>`0` ~ `1.58824962` rad              | -6 ~ 81°<br>`-0.104719755` ~ `1.41371669` rad  |
| 小指   | -25 ~ 4°<br>`-0.436332313` ~ `0.0698131701` rad | -3 ~ 81°<br>`-0.0523598776` ~ `1.41371669` rad | 0 ~ 91°<br>`0` ~ `1.58824962` rad              | -6 ~ 81°<br>`-0.104719755` ~ `1.41371669` rad  |

腕/臂关节限位：`arm_joint5` ±3.1 rad，`arm_joint6` ±0.654 rad，`arm_joint7` ±0.52 rad。

## 参数与驱动

### 驱动参数

| 关节类别 | 关节                                           | effort（N·m） | kp（N·m/rad） | kv（N·m·s/rad） |
| -------- | ---------------------------------------------- | ------------- | ------------- | --------------- |
| 腕部     | `arm_joint6`、`arm_joint7`                     | 6.0           | 80            | 10              |
| 手指近端 | `*_mpp`、`*_mpr`、`tf_cmp`、`tf_cmr`、`tf_mpr` | 1.5           | 30            | 10              |
| 手指远端 | `*_pip`、`*_dip`、`tf_pip`                     | 1.5           | 20            | 10              |
| 臂侧     | `arm_joint5`                                   | —             | 80            | 10              |

- **velocity**：逐关节速度限值（实测或推导，见 `source`），写在 URDF `<limit velocity>` 中（rad/s；弯曲/伸展取较小值，见 `params/joints.yaml` 的 `velocity_policy`）
- **kp / kv**：不在 URDF 标准内，不能随 URDF 传递；MuJoCo 中已写在执行器上，Isaac Sim 中需按 `isaac/drive_config.json` 设置（其中 damping 用的是 `isaac_damping`，不是这里的 kv，原因见「在 Isaac Sim 中使用」）
- **`arm_joint5`**（前臂自转）属机械臂侧，本包不提供其 effort/velocity（URDF 中保持 0）

### 参数来源与维护

`params/joints.yaml` 是 effort / velocity / 增益的唯一来源，每个数值带 `source` 标记：`measured`（实测）、`derived`（推导）、`unknown`（未知）。修改流程：

```bash
# 1. 改 params/joints.yaml
python scripts/apply_params_to_urdf.py --write     # 注入 urdf/*.urdf（effort / velocity）
python scripts/apply_params_to_mjcf.py --write       # 同步 mujoco/*.xml（range / ctrlrange / kp / kv）
python scripts/generate_isaac_bundle.py         # 更新 isaac/ 的 URDF 副本与 JSON
python scripts/validate_models.py                # 校验四方一致（URDF / MJCF / config / params）
# 如需刷新成品 USD（Isaac Sim 5.1.0）：
# D:\IsaacSim\python.bat isaac\verify_isaac.py --side <left|right> --self-collision --dx12 --save-usd isaac\DexHand021pro_<left|right>_configured.usd
```

详见 [`scripts/README.md`](scripts/README.md)。

## 在 URDF / ROS 中使用

URDF 通过 `package://021pro_Ass_urdf/meshes/...` 引用网格，因此加载它的工具必须能解析这个包：ROS 1 catkin 工作区放在 `ROS_PACKAGE_PATH`，ROS 2 通过 ament 索引。可在 RViz 或任何兼容 URDF 的工具中加载；Gazebo 仿真的限制见下文「Gazebo」。

校验 URDF 的 XML 合法性：

```bash
xmllint --noout \
  urdf/DexHand021pro_urdf_right.urdf \
  urdf/DexHand021pro_urdf_left.urdf
```

### RViz 2

激活带 `rviz2`、`robot_state_publisher`、`joint_state_publisher_gui` 的 ROS 2 环境（如 `source /opt/ros/humble/setup.bash` 或 conda/robostack 环境），在仓库根目录运行：

```bash
source tools/ros2_env.sh
ros2 launch 021pro_Ass_urdf display.launch.py               # 左手
ros2 launch 021pro_Ass_urdf display.launch.py side:=right   # 右手
```

`tools/ros2_env.sh` 只做一件事：把当前目录注册到 ament 索引，使 `package://` 网格路径无需 `colcon` 安装即可解析。所有路径都由脚本自身位置推导，任意目录名下都能用；首次使用时在旁边创建 `<repo-name>.ros2prefix/`，删掉它即可完全撤销。

`tools/view.sh` 是上面两条命令的包装，任意目录可用：

```bash
tools/view.sh                 # 左手
tools/view.sh right           # 右手
tools/view.sh side:=right gui:=false
```

`display.launch.py` 参数：

| 参数          | 默认                  | 含义                                                   |
| ------------- | --------------------- | ------------------------------------------------------ |
| `side`        | `left`                | 显示哪只手：`left` 或 `right`                          |
| `gui`         | `true`                | 是否启动 `joint_state_publisher_gui`（可拖动关节滑块） |
| `rviz_config` | `config/display.rviz` | 加载的 RViz 配置                                       |

#### 停止与排错

在终端按 `Ctrl-C` 结束会话；关闭 RViz 窗口或 `robot_state_publisher` 退出也会结束。

最后一点很重要：上一次运行残留的 `robot_state_publisher` 会继续发布 `/robot_description`，导致该话题有两个发布者，RViz 可能锁存到错误的那只手。若模型显示成了另一只手，检查残留：

```bash
ros2 topic info /robot_description   # Publisher count 必须为 1
ros2 node list                       # 应只有一个 /robot_state_publisher 和一个 /rviz
```

如果有重复，先停掉之前的 launch，或作为最后手段：

```bash
pkill -f "ros2 launch"; pkill -f robot_state_publisher; pkill -x rviz2
```

### 不通过 launch 文件使用 URDF

`display.launch.py` 只是串了三个节点。手动执行或喂给其他工具时，这几步是：

```bash
source tools/ros2_env.sh

ros2 run robot_state_publisher robot_state_publisher \
  --ros-args -p robot_description:="$(cat urdf/DexHand021pro_urdf_left.urdf)"
ros2 run joint_state_publisher_gui joint_state_publisher_gui
rviz2
```

RViz 里把 **Global Options → Fixed Frame** 设为 `world`，添加 **RobotModel** 显示（Description Topic 默认 `/robot_description`）。`config/display.rviz` 就是保存好的这个配置，`rviz2 -d config/display.rviz` 可跳过手动设置。

在 ROS 之外，`package://` 是障碍：不解析 ament 索引（或 ROS 1 的 `ROS_PACKAGE_PATH`）的工具找不到 STL。要么用 `colcon build` 正常安装，要么先把网格路径改成绝对 `file://` URL：

```bash
for side in left right; do
  sed "s|package://021pro_Ass_urdf/meshes/|file://$PWD/meshes/|g" \
    urdf/DexHand021pro_urdf_${side}.urdf > /tmp/DexHand021pro_urdf_${side}_absolute.urdf
done
```

（Isaac Sim 用户直接用 `isaac/` 下已改好路径的 URDF，无需此步。）

### Gazebo

URDF 不含 `<gazebo>` 或 `<transmission>` 元素，因此不能直接用于 Gazebo 仿真。

要在 Gazebo 中仿真，需补上 `<transmission>` 或 `gz_ros2_control` 等配置；或者直接使用 `mujoco/`、`isaac/` 中现成可跑的模型。

### 关节名清单（`config/`）

`config/joint_names_021pro_Ass_urdf.yaml` 提供 `controller_joint_names`：46 个可动关节名的平铺列表，左手 23 个在前、右手 23 个在后，顺序与各自 URDF 的可动关节一致。名字与 URDF 关节、MuJoCo 关节及位置执行器一致；每只手含带侧别前缀的 `arm_joint5/6/7` 与 20 个手指关节。

每手 10 个固定触觉关节（`*_tac_joint`）不在列表内。每个 URDF 只描述一只手，配置控制器时选取对应的 23 项。本仓库没有代码直接读取该文件，它是给下游工具用的参考数据。

### ROS 1 catkin

把本仓库放入/链接到 catkin 工作区的 `src/`，然后：

```bash
catkin_make
source devel/setup.bash
```

包名为 `021pro_Ass_urdf`。

## 在 MuJoCo 中使用

MJCF 文件设置：

```xml
<compiler angle="radian" meshdir="../meshes/"/>
```

所有 joint `range` 与执行器 `ctrlrange` 均为弧度。23 个可动关节各有一个 `<position>` 执行器（`ctrllimited="true"`），控制范围与关节范围一致。

两个 MJCF 在 `worldbody` 下各有两盏方向光：

- `key_light`：主光，开启阴影
- `fill_light`：补光，强度较低

用 MuJoCo viewer 打开：

```bash
simulate mujoco/DexHand021pro_urdf_right.xml
simulate mujoco/DexHand021pro_urdf_left.xml
```

`simulate` 不在 `PATH` 上时，用 MuJoCo 应用打开任一 XML 即可。

校验 XML：

```bash
xmllint --noout \
  mujoco/DexHand021pro_urdf_right.xml \
  mujoco/DexHand021pro_urdf_left.xml
```

## 在 Isaac Sim 中使用

`isaac/` 提供 Isaac Sim 可直接导入的模型、配置脚本与成品 USD。**最简方式**：在 Isaac Sim 中 **File → Open** 选择 `isaac/DexHand021pro_left_configured.usd`（左）或 `isaac/DexHand021pro_right_configured.usd`（右），自碰撞与驱动增益已写入，可直接使用；下面是从 URDF 手工导入与重新生成的流程。

| 文件                                                                | 说明                                                                                                                                                                     |
| ------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `isaac/DexHand021pro_urdf_right.urdf` / `_left.urdf`                | 与 `urdf/` 的唯一区别是网格路径：`package://...` 改为相对路径 `../meshes/...`（Isaac 的 URDF 导入器不是 ROS 工具，不解析 `package://`）                                  |
| `isaac/drive_config.json`                                           | 每个关节的 stiffness、damping、maxForce、maxVelocity 与限位                                                                                                              |
| `isaac/contact_excludes.json`                                       | 自碰撞排除对（取自 MJCF 的 contact exclude，每手 168 对）                                                                                                                |
| `isaac/verify_isaac.py`                                             | 无头验证脚本：导入 → 设驱动 → 零位保持测试（`--self-collision` 开启指间/指掌碰撞）                                                                                       |
| `isaac/setup_self_collision.py`                                     | 导入后自碰撞设置：开启 articulation 自碰撞、将 Mesh 提升为碰撞体、应用过滤对、调小 contactOffset                                                                         |
| `isaac/DexHand021pro_left_configured.usd` / `_right_configured.usd` | 配置好的 Isaac 资产（自碰撞与驱动增益已写入），Isaac Sim 中 File → Open 直接使用；由 `verify_isaac.py --self-collision --save-usd` 在 Isaac Sim 5.1.0 生成，单文件自包含 |
| `isaac/README.md` / `README_EN.md`                                  | 导入步骤、驱动配置清单、已知限制（中文 / English）                                                                                                                       |

### 导入

Isaac Sim 菜单 **File → Import…**，选择 `isaac/DexHand021pro_urdf_right.urdf`（或 `_left`）。导入窗口建议：

- **Fix Base**：勾选（手固定在空间中）
- **Merge Fixed Joints**：取消勾选（保留 10 个触觉固定关节，共 34 个 link）
- **Self Collision**：不勾选（需要指间碰撞时按 `isaac/README.md`「自碰撞」配置；不要只勾选该项，否则会抖动/卡死）
- **Default Drive Type**：选 **Force**

### 关节驱动参数

URDF `<limit>` 的 `effort` / `velocity` 由导入器映射为 drive 的 `maxForce` / `maxVelocity`（`velocity` 被读为 **度/秒**）。

**stiffness（kp）和 damping 不在 URDF 标准里**，导入器不会读这两项，需导入后自行设置。数值在 `isaac/drive_config.json`（kp 来自 `params/joints.yaml`；damping 用其中的 `isaac_damping`，**不是** MuJoCo 的 `kv`）：

| 关节类别 | 关节                               | kp（N·m/rad） | damping（N·m·s/rad） | maxForce（N·m） |
| -------- | ---------------------------------- | ------------- | -------------------- | --------------- |
| 腕部     | `arm_joint6/7`                     | 80            | 1.8                  | 6.0             |
| 手指近端 | `*_mpp`、`*_mpr`、`tf_cmp/cmr/mpr` | 30            | 0.1                  | 1.5             |
| 手指远端 | `*_pip`、`*_dip`、`tf_pip`         | 20            | 0.05                 | 1.5             |

**damping 不能用 MuJoCo 的 `kv=10`**：PhysX 的 drive 是隐式弹簧-阻尼，指节惯量只有 1e-4~2e-5 kg·m²，kv=10 的阻尼比 ζ = kv/(2√(kp·I)) 高达 ~100–240，隐式 drive 会饱和——有效刚度掉到 ~kp/25，60 Hz 下重力把关节压出 3–18° 的偏差。上表 damping 按 ζ≈1 取。详见 `isaac/README.md`。

注意 USD drive 属性中的角度单位是**度**：`stiffness` 填 `kp / 57.2958`、`damping` 填 `damping / 57.2958`；`targetPosition` 也填度。`arm_joint5` 属机械臂侧，本包不提供 effort/velocity。

无头验证（如遇 Vulkan 启动崩溃，加 `--dx12`；以下命令以 Isaac Sim 安装在 `D:\IsaacSim` 为例，按实际路径替换）：

```bash
D:\IsaacSim\python.bat isaac\verify_isaac.py --side right --dx12
# 需要手指之间/手指与手掌碰撞时：
D:\IsaacSim\python.bat isaac\verify_isaac.py --side right --self-collision --dx12
```

详细步骤与自碰撞处理见 [`isaac/README.md`](isaac/README.md)。

## 与真机的差异与已知限制

- **腕部差动**：`arm_joint6/7` 由前臂内两根推杆差动驱动（`tau6 = 33mm * (F1 + F2)`，`tau7 = 29mm * (F2 - F1)`），模型里是两个独立旋转关节，二者不能同时达到各自最大力矩。
- **四指远端固件顺序**：`pip` / `dip` 由手内固件顺序控制（primary 堵转后 follower 才动）。模型按两个独立的关节处理，各有自己的限位和实测速度，可分别控制。
- **`arm_joint5`（前臂自转）属机械臂侧**：推杆在它下游，本包不提供其 effort/velocity（URDF 中保持 0）。
- **触觉链接 `*_tac_link` 是刚体**，无传感器模型。
- **数值来源**：`velocity` 来自关节速度测量（部分为推导值，见 `source`）；手指 `effort` 为推导值（0.8~2.0 N·m 区间取 1.5）；腕部 `effort` 6.0 N·m 为几何推导。详见 `params/joints.yaml` 的注释与 `source` 字段。
- **碰撞网格等于视觉网格**（`arm_link5` 约 6.1 万顶点），大型场景建议先简化碰撞体。

## 其他说明

- 左右手网格是两套独立的 STL，不可互相替换。
- 修改运动学后需保持 URDF 限位、MuJoCo 关节 range 与执行器 ctrlrange 一致；`params/joints.yaml` 是 effort / velocity / 增益的唯一来源，改完按上文"参数来源与维护"重新生成并校验。
- 触觉链接（`*_tac_link`）是固定链接，不计入 23 个可动关节。

## 重新生成预览图

`tools/render_readme_previews.py` 是离线渲染脚本，读取 MuJoCo body 层级与引用的二进制 STL，无需安装 MuJoCo 即可生成上面两张 PNG。

依赖：Python 3、`numpy`、`Pillow`。

```bash
python3 tools/render_readme_previews.py
```

生成文件：

```text
docs/images/right_hand.png
docs/images/left_hand.png
```
