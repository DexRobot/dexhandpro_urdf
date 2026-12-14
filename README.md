# DexHand021pro URDF and MuJoCo Models

DexHand021pro 的左右手机器人描述包，提供 URDF 模型、MuJoCo MJCF 模型、STL 网格和 ROS 配置。左右模型均包含 3 个腕/臂关节和 20 个手指关节；MuJoCo 模型额外提供位置执行器与场景光源。

## Model Previews

| Right hand | Left hand |
| --- | --- |
| ![Right-hand zero-pose model preview](docs/images/right_hand.png) | ![Left-hand zero-pose model preview](docs/images/left_hand.png) |

图片由仓库中的 MuJoCo XML 和 STL 网格在零位姿下生成，仅用于文档预览。

## Repository Layout

```text
.
├── urdf/
│   ├── DexHand021pro_urdf_right.urdf    # Right-hand URDF
│   └── DexHand021pro_urdf_left.urdf     # Left-hand URDF
├── mujoco/
│   ├── DexHand021pro_urdf_right.xml     # Right-hand MJCF
│   └── DexHand021pro_urdf_left.xml      # Left-hand MJCF
├── meshes/                               # STL visual and collision meshes
├── config/
│   ├── joint_names_021pro_Ass_urdf.yaml # ROS controller joint-name list
│   └── display.rviz                     # RViz config loaded by display.launch.py
├── launch/
│   ├── display.launch.py                # ROS 2: view one hand in RViz 2
│   ├── display.launch                   # ROS 1 template, see "URDF Usage"
│   └── gazebo.launch                    # ROS 1 template, see "URDF Usage"
├── docs/images/                          # README model previews
└── tools/
    ├── view.sh                          # Wrapper: tools/view.sh [left|right]
    ├── ros2_env.sh                      # Register this checkout with the ament index
    └── render_readme_previews.py        # Rebuild preview images from STL meshes
```

## Model Files

| Side | URDF | MuJoCo MJCF |
| --- | --- | --- |
| Right | `urdf/DexHand021pro_urdf_right.urdf` | `mujoco/DexHand021pro_urdf_right.xml` |
| Left | `urdf/DexHand021pro_urdf_left.urdf` | `mujoco/DexHand021pro_urdf_left.xml` |

The models use side-specific prefixes:

- Right hand: `r_`
- Left hand: `l_`

Each model has 23 actuated revolute joints:

- 3 arm/wrist joints: `<side>_arm_joint5`, `<side>_arm_joint6`, `<side>_arm_joint7`, where `<side>` is `l` or `r`.
- 20 finger joints: 4 joints for each of the thumb, index, middle, ring, and little fingers.

## Finger Joint Naming

Joint names are ordered from proximal to distal. Replace `<side>` with `r` or `l`.

| Finger | Proximal to distal joint suffixes |
| --- | --- |
| Thumb | `tf_cmp_joint`, `tf_cmr_joint`, `tf_mpr_joint`, `tf_pip_joint` |
| Index | `if_mpp_joint`, `if_mpr_joint`, `if_pip_joint`, `if_dip_joint` |
| Middle | `mf_mpp_joint`, `mf_mpr_joint`, `mf_pip_joint`, `mf_dip_joint` |
| Ring | `rf_mpp_joint`, `rf_mpr_joint`, `rf_pip_joint`, `rf_dip_joint` |
| Little | `lf_mpp_joint`, `lf_mpr_joint`, `lf_pip_joint`, `lf_dip_joint` |

For example, the right index finger is `r_if_mpp_joint`, `r_if_mpr_joint`, `r_if_pip_joint`, and `r_if_dip_joint`.

Both hands use `<side>_<finger>_<segment>_tac_joint` for fixed tactile joints and `<side>_<finger>_<segment>_tac_link` for tactile links (MuJoCo bodies), for example `l_if_dip_tac_joint` and `l_if_dip_tac_link`. The index, middle, ring, and little fingers use `mpr_tac_joint` / `mpr_tac_link` for the pad mounted on `mpr_link`, and `dip_tac_joint` / `dip_tac_link` for the pad mounted on `dip_link`, with the appropriate side and finger prefixes. Each referenced STL filename matches its link name plus `.STL`; URDF mesh paths and MuJoCo mesh assets reference those files.

## Finger Joint Limits

All finger limits below are specified from proximal to distal. URDF `limit lower/upper`, MuJoCo joint `range`, and MuJoCo position-actuator `ctrlrange` use radians.

| Finger | Joint 1 | Joint 2 | Joint 3 | Joint 4 |
| --- | --- | --- | --- | --- |
| Thumb | 3 to 86 deg<br>`0.0523598776` to `1.50098316` rad | -16 to 80 deg<br>`-0.279252680` to `1.39626340` rad | -16 to 86 deg<br>`-0.279252680` to `1.50098316` rad | -16 to 86 deg<br>`-0.279252680` to `1.50098316` rad |
| Index | -6 to 25 deg<br>`-0.104719755` to `0.436332313` rad | -3 to 81 deg<br>`-0.0523598776` to `1.41371669` rad | 0 to 91 deg<br>`0` to `1.58824962` rad | -6 to 81 deg<br>`-0.104719755` to `1.41371669` rad |
| Middle | -25 to 25 deg<br>`-0.436332313` to `0.436332313` rad | -3 to 81 deg<br>`-0.0523598776` to `1.41371669` rad | 0 to 91 deg<br>`0` to `1.58824962` rad | -6 to 81 deg<br>`-0.104719755` to `1.41371669` rad |
| Ring | -25 to 6 deg<br>`-0.436332313` to `0.104719755` rad | -3 to 81 deg<br>`-0.0523598776` to `1.41371669` rad | 0 to 91 deg<br>`0` to `1.58824962` rad | -6 to 81 deg<br>`-0.104719755` to `1.41371669` rad |
| Little | -25 to 4 deg<br>`-0.436332313` to `0.0698131701` rad | -3 to 81 deg<br>`-0.0523598776` to `1.41371669` rad | 0 to 91 deg<br>`0` to `1.58824962` rad | -6 to 81 deg<br>`-0.104719755` to `1.41371669` rad |

## URDF Usage

The URDF models reference meshes through `package://021pro_Ass_urdf/meshes/...`, so the package must be discoverable by whatever loads the model — on `ROS_PACKAGE_PATH` for a ROS 1 catkin workspace, or through the ament index for ROS 2. They can be opened in RViz, Gazebo, or any URDF-compatible robotics tool.

Validate both URDF files:

```bash
xmllint --noout \
  urdf/DexHand021pro_urdf_right.urdf \
  urdf/DexHand021pro_urdf_left.urdf
```

### RViz 2

Activate a ROS 2 environment that provides `rviz2`, `robot_state_publisher` and `joint_state_publisher_gui` (for example `source /opt/ros/humble/setup.bash`, or your conda/robostack environment), then run from the repository root:

```bash
source tools/ros2_env.sh
ros2 launch 021pro_Ass_urdf display.launch.py               # left hand
ros2 launch 021pro_Ass_urdf display.launch.py side:=right   # right hand
```

`tools/ros2_env.sh` only registers this checkout with the ament index so that the `package://` mesh paths resolve without a `colcon` install. It derives every path from its own location, so it works for any checkout under any directory name: on first use it creates a sibling `<repo-name>.ros2prefix/` directory, and deleting that directory undoes it completely.

`tools/view.sh` wraps those two commands, so it works from anywhere without `cd`:

```bash
tools/view.sh                 # left hand
tools/view.sh right           # right hand
tools/view.sh side:=right gui:=false
```

Arguments accepted by `display.launch.py`:

| Argument | Default | Meaning |
| --- | --- | --- |
| `side` | `left` | hand to display: `left` or `right` |
| `gui` | `true` | start `joint_state_publisher_gui` (draggable joint sliders) |
| `rviz_config` | `config/display.rviz` | RViz config file to load |

#### Stopping and troubleshooting

Stop a session with `Ctrl-C` in its terminal. Closing the RViz window ends it too, as does a `robot_state_publisher` that exits.

That last point matters: a `robot_state_publisher` left over from an earlier run keeps publishing `/robot_description`, which gives the topic two publishers and lets RViz latch the other hand than the one that was requested. If the model looks like the wrong side, check for leftovers:

```bash
ros2 topic info /robot_description   # Publisher count must be 1
ros2 node list                       # one /robot_state_publisher and one /rviz
```

If there are duplicates, stop the previous launch first (`Ctrl-C` in its terminal), or as a last resort:

```bash
pkill -f "ros2 launch"; pkill -f robot_state_publisher; pkill -x rviz2
```

### Using the URDF without a launch file

`display.launch.py` only wires up three nodes. To do the same by hand — or to feed the model to your own tooling — the pieces are:

```bash
source tools/ros2_env.sh

ros2 run robot_state_publisher robot_state_publisher \
  --ros-args -p robot_description:="$(cat urdf/DexHand021pro_urdf_left.urdf)"
ros2 run joint_state_publisher_gui joint_state_publisher_gui
rviz2
```

In RViz set **Global Options → Fixed Frame** to `world` and add a **RobotModel** display; its Description Topic defaults to `/robot_description`. `config/display.rviz` is exactly that configuration saved, so `rviz2 -d config/display.rviz` skips the manual steps.

Outside ROS, `package://` is the stumbling block: a tool that does not resolve the ament index (or `ROS_PACKAGE_PATH` on ROS 1) will not find the STL meshes. Either install the package properly with `colcon build`, or rewrite the mesh paths to absolute `file://` URLs first:

```bash
for side in left right; do
  sed "s|package://021pro_Ass_urdf/meshes/|file://$PWD/meshes/|g" \
    urdf/DexHand021pro_urdf_${side}.urdf > /tmp/DexHand021pro_urdf_${side}_absolute.urdf
done
```

### Gazebo

The URDFs carry no `<gazebo>` or `<transmission>` elements, and all 23 actuated joints declare `effort="0" velocity="0"` — so they cannot be simulated or driven as-is; a model spawned from them would be inert. `launch/gazebo.launch` is the exporter's ROS 1 template and does not match this repository either (it spawns `urdf/021pro_Ass_urdf.urdf`, which does not exist).

To simulate a hand, either add the missing pieces (non-zero `effort`/`velocity`, `<gazebo>` damping, `<transmission>` or `gz_ros2_control`), or use the MuJoCo models in `mujoco/`, which already ship with position actuators and a ready-to-run scene.

### Joint name list (`config/`)

`config/joint_names_021pro_Ass_urdf.yaml` provides `controller_joint_names`, a flat list of 46 actuated joint names: 23 for the left hand followed by 23 for the right hand, in each URDF's movable-joint order. The names match the URDF joints, MuJoCo joints, and position actuators. Each hand includes `arm_joint5`, `arm_joint6`, `arm_joint7` with its side prefix, plus 20 finger joints.

The 10 fixed tactile joints per hand (`*_tac_joint`) are excluded. Each URDF describes a single hand, so select the corresponding 23 entries when configuring a controller for one hand. Nothing in this repository reads the list directly; it is reference data for downstream tooling.

### ROS 1 catkin

Place or link this repository in a catkin workspace `src/`, then build:

```bash
catkin_make
source devel/setup.bash
```

The package metadata is named `021pro_Ass_urdf`.

Note that `launch/display.launch` and `launch/gazebo.launch` are the ROS 1 templates emitted by the SolidWorks exporter rather than working launch files: both expect `urdf/021pro_Ass_urdf.urdf` and `urdf.rviz`, neither of which exists here (`urdf/` holds `DexHand021pro_urdf_left.urdf` and `DexHand021pro_urdf_right.urdf`). Edit them before use, or use `display.launch.py` instead.

## MuJoCo Usage

The MuJoCo files are MJCF XML files and set:

```xml
<compiler angle="radian" meshdir="../meshes/"/>
```

Therefore all joint `range` and actuator `ctrlrange` values are radians. Each of the 23 movable joints has a `<position>` actuator with `ctrllimited="true"`; the actuator control range matches the corresponding joint range.

Both MJCF files include two directional lights under `worldbody`:

- `key_light`: main light with shadows enabled.
- `fill_light`: lower-intensity fill light for readable shaded geometry.

Open a model with the MuJoCo viewer:

```bash
simulate mujoco/DexHand021pro_urdf_right.xml
simulate mujoco/DexHand021pro_urdf_left.xml
```

If the `simulate` executable is not on `PATH`, open either XML file from the MuJoCo application. In VS Code, the XML files can be edited directly; a MuJoCo viewer extension can be used for in-editor 3D preview.

Validate both MJCF files as XML:

```bash
xmllint --noout \
  mujoco/DexHand021pro_urdf_right.xml \
  mujoco/DexHand021pro_urdf_left.xml
```

## Regenerate Documentation Images

`tools/render_readme_previews.py` is a lightweight offline renderer that reads the MuJoCo body hierarchy and the referenced binary STL files. It generates the two PNG files shown above without requiring a MuJoCo installation.

Requirements: Python 3, `numpy`, and `Pillow`.

```bash
python3 tools/render_readme_previews.py
```

Generated files:

```text
docs/images/right_hand.png
docs/images/left_hand.png
```

## Notes

- The right and left meshes are distinct STL assets; do not substitute one side's mesh set for the other.
- Keep URDF limits, MuJoCo joint ranges, and MuJoCo actuator control ranges synchronized when changing hand kinematics.
- Tactile links (`*_tac_link`) are fixed links and are not included in the 23 controllable joint count.
