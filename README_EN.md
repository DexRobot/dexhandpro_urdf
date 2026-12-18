# DexHand021pro Dexterous Hand Model Package (URDF / MuJoCo / Isaac Sim)

**English** | [中文](README.md)

Robot description package for the DexHand021pro left and right hands: URDF models, MuJoCo MJCF models, Isaac Sim import files, STL meshes and ROS configuration.

- **23 actuated revolute joints** per hand: 3 wrist/arm joints (`arm_joint5/6/7`) + 20 finger joints (5 fingers × 4)
- 10 fixed tactile links (`*_tac_link`) per hand
- Joint limits, effort and velocity are filled in the URDF; drive gains (kp/kv) live in the MuJoCo XML actuators, `params/joints.yaml` and `isaac/drive_config.json`

## Pick the files by use case

| Use case                       | What to use                                                                            |
| ------------------------------ | -------------------------------------------------------------------------------------- |
| ROS / RViz                     | `urdf/` (Gazebo needs transmission added — see below)                                  |
| MuJoCo                         | `mujoco/`                                                                              |
| Isaac Sim                      | `isaac/` (steps in [`isaac/README_EN.md`](isaac/README_EN.md))                         |
| Edit effort / velocity / gains | `params/joints.yaml` + `scripts/` (see [`scripts/README_EN.md`](scripts/README_EN.md)) |

## Model Previews

| Left hand                                                   | Right hand                                                |
| ----------------------------------------------------------- | --------------------------------------------------------- |
| ![Right-hand zero-pose preview](docs/images/right_hand.png) | ![Left-hand zero-pose preview](docs/images/left_hand.png) |

Generated from the MuJoCo XML and STL meshes at the zero pose; documentation preview only.

## Repository Layout

```text
.
├── urdf/                                # URDF (package:// mesh paths, for ROS)
│   ├── DexHand021pro_urdf_right.urdf
│   └── DexHand021pro_urdf_left.urdf
├── mujoco/                              # MuJoCo MJCF (position actuators + lights)
│   ├── DexHand021pro_urdf_right.xml
│   └── DexHand021pro_urdf_left.xml
├── isaac/                               # Isaac Sim import files, setup scripts, ready-to-use USD
│   ├── DexHand021pro_urdf_right.urdf    # URDF with relative mesh paths
│   ├── DexHand021pro_urdf_left.urdf
│   ├── drive_config.json                # per-joint stiffness / damping / maxForce / maxVelocity
│   ├── contact_excludes.json            # self-collision exclude pairs (168 per hand)
│   ├── verify_isaac.py                  # headless check/generator: import -> self-collision/drives -> hold test (--save-usd)
│   ├── setup_self_collision.py          # post-import self-collision setup (self-collision / Mesh colliders / filtered pairs / contactOffset)
│   ├── DexHand021pro_left_configured.usd   # configured assets (left/right), File → Open
│   ├── DexHand021pro_right_configured.usd
│   ├── README.md                        # Isaac import + drive setup checklist (中文)
│   └── README_EN.md                     # same, in English
├── params/joints.yaml                   # single source of truth: effort / velocity / kp / kv / damping
├── scripts/                             # parameter tools (see scripts/README_EN.md)
├── meshes/                              # STL meshes (visual + collision), 66 files
├── config/
│   ├── joint_names_021pro_Ass_urdf.yaml # ROS controller joint-name list (46 names)
│   └── display.rviz                     # RViz config loaded by display.launch.py
├── launch/
│   └── display.launch.py                # ROS 2: view one hand in RViz 2
├── docs/images/                         # README previews
└── tools/
    ├── view.sh                          # wrapper: tools/view.sh [left|right]
    ├── ros2_env.sh                      # register this checkout with the ament index
    └── render_readme_previews.py        # rebuild preview images
```

## Model Description

### Left and right files

| Side  | URDF                                 | MuJoCo                                | Isaac Sim                             |
| ----- | ------------------------------------ | ------------------------------------- | ------------------------------------- |
| Right | `urdf/DexHand021pro_urdf_right.urdf` | `mujoco/DexHand021pro_urdf_right.xml` | `isaac/DexHand021pro_urdf_right.urdf` |
| Left  | `urdf/DexHand021pro_urdf_left.urdf`  | `mujoco/DexHand021pro_urdf_left.xml`  | `isaac/DexHand021pro_urdf_left.urdf`  |

Side prefixes: right hand `r_`, left hand `l_`.

Each model has 23 actuated revolute joints:

- 3 wrist/arm joints: `<side>_arm_joint5`, `<side>_arm_joint6`, `<side>_arm_joint7` (`<side>` is `l` or `r`)
- 20 finger joints: 4 joints each for thumb, index, middle, ring and little finger

### Finger joint naming

Joints are ordered proximal to distal. Replace `<side>` with `r` or `l`:

| Finger | Proximal to distal joint suffixes                              |
| ------ | -------------------------------------------------------------- |
| Thumb  | `tf_cmp_joint`, `tf_cmr_joint`, `tf_mpr_joint`, `tf_pip_joint` |
| Index  | `if_mpp_joint`, `if_mpr_joint`, `if_pip_joint`, `if_dip_joint` |
| Middle | `mf_mpp_joint`, `mf_mpr_joint`, `mf_pip_joint`, `mf_dip_joint` |
| Ring   | `rf_mpp_joint`, `rf_mpr_joint`, `rf_pip_joint`, `rf_dip_joint` |
| Little | `lf_mpp_joint`, `lf_mpr_joint`, `lf_pip_joint`, `lf_dip_joint` |

For example, the right index finger is `r_if_mpp_joint`, `r_if_mpr_joint`, `r_if_pip_joint`, `r_if_dip_joint`.

**Tactile links**: fixed joints `<side>_<finger>_<segment>_tac_joint`, links `<side>_<finger>_<segment>_tac_link` (bodies in MuJoCo), e.g. `l_if_dip_tac_joint` / `l_if_dip_tac_link`. For the four fingers, `mpr_tac_*` is mounted on `mpr_link` and `dip_tac_*` on `dip_link`, with the side and finger prefixes. Each referenced STL filename equals its link name plus `.STL`; URDF mesh paths and MuJoCo mesh assets reference those files.

### Joint limits

Listed proximal to distal. URDF `limit lower/upper`, MuJoCo joint `range` and actuator `ctrlrange` are in radians.

| Finger | Joint 1                                              | Joint 2                                             | Joint 3                                             | Joint 4                                             |
| ------ | ---------------------------------------------------- | --------------------------------------------------- | --------------------------------------------------- | --------------------------------------------------- |
| Thumb  | 3 to 86 deg<br>`0.0523598776` to `1.50098316` rad    | -16 to 80 deg<br>`-0.279252680` to `1.39626340` rad | -16 to 86 deg<br>`-0.279252680` to `1.50098316` rad | -16 to 86 deg<br>`-0.279252680` to `1.50098316` rad |
| Index  | -6 to 25 deg<br>`-0.104719755` to `0.436332313` rad  | -3 to 81 deg<br>`-0.0523598776` to `1.41371669` rad | 0 to 91 deg<br>`0` to `1.58824962` rad              | -6 to 81 deg<br>`-0.104719755` to `1.41371669` rad  |
| Middle | -25 to 25 deg<br>`-0.436332313` to `0.436332313` rad | -3 to 81 deg<br>`-0.0523598776` to `1.41371669` rad | 0 to 91 deg<br>`0` to `1.58824962` rad              | -6 to 81 deg<br>`-0.104719755` to `1.41371669` rad  |
| Ring   | -25 to 6 deg<br>`-0.436332313` to `0.104719755` rad  | -3 to 81 deg<br>`-0.0523598776` to `1.41371669` rad | 0 to 91 deg<br>`0` to `1.58824962` rad              | -6 to 81 deg<br>`-0.104719755` to `1.41371669` rad  |
| Little | -25 to 4 deg<br>`-0.436332313` to `0.0698131701` rad | -3 to 81 deg<br>`-0.0523598776` to `1.41371669` rad | 0 to 91 deg<br>`0` to `1.58824962` rad              | -6 to 81 deg<br>`-0.104719755` to `1.41371669` rad  |

Wrist/arm joint limits: `arm_joint5` ±3.1 rad, `arm_joint6` ±0.654 rad, `arm_joint7` ±0.52 rad.

## Parameters and Drives

### Drive parameters

| Joint class     | Joints                                         | effort (N·m) | kp (N·m/rad) | kv (N·m·s/rad) |
| --------------- | ---------------------------------------------- | ------------ | ------------ | -------------- |
| Wrist           | `arm_joint6`, `arm_joint7`                     | 6.0          | 80           | 10             |
| Finger proximal | `*_mpp`, `*_mpr`, `tf_cmp`, `tf_cmr`, `tf_mpr` | 1.5          | 30           | 10             |
| Finger distal   | `*_pip`, `*_dip`, `tf_pip`                     | 1.5          | 20           | 10             |
| Arm side        | `arm_joint5`                                   | —            | 80           | 10             |

- **velocity**: per-joint value (measured or derived, see `source`), written to the URDF `<limit velocity>` (rad/s; the smaller of flexion/extension is used, see `velocity_policy` in `params/joints.yaml`)
- **kp / kv**: not part of the URDF standard, so they cannot travel with the URDF; they are set on the MuJoCo actuators and must be applied in Isaac Sim from `isaac/drive_config.json` (whose damping is `isaac_damping`, not this `kv` — see "Isaac Sim Usage")
- **`arm_joint5`** (forearm roll) belongs to the host robot arm; this package provides no effort/velocity for it (left at 0 in the URDF)

### Parameter source and maintenance

`params/joints.yaml` is the single source of truth for effort / velocity / gains. Every value carries a `source` tag: `measured`, `derived` or `unknown`. To change parameters:

```bash
# 1. edit params/joints.yaml
python scripts/apply_params_to_urdf.py --write     # inject urdf/*.urdf (effort / velocity)
python scripts/apply_params_to_mjcf.py --write       # sync mujoco/*.xml (range / ctrlrange / kp / kv)
python scripts/generate_isaac_bundle.py         # update URDF copies and JSON in isaac/
python scripts/validate_models.py                # verify URDF / MJCF / config / params agree
# to refresh the configured USDs (Isaac Sim 5.1.0):
# D:\IsaacSim\python.bat isaac\verify_isaac.py --side <left|right> --self-collision --dx12 --save-usd isaac\DexHand021pro_<left|right>_configured.usd
```

See [`scripts/README_EN.md`](scripts/README_EN.md) for details.

## URDF / ROS Usage

The URDFs reference meshes as `package://021pro_Ass_urdf/meshes/...`, so whatever loads them must resolve this package — on `ROS_PACKAGE_PATH` for a ROS 1 catkin workspace, or through the ament index for ROS 2. They can be loaded in RViz or any URDF-compatible tool; see "Gazebo" below for Gazebo's requirements.

Validate the XML:

```bash
xmllint --noout \
  urdf/DexHand021pro_urdf_right.urdf \
  urdf/DexHand021pro_urdf_left.urdf
```

### RViz 2

Activate a ROS 2 environment providing `rviz2`, `robot_state_publisher` and `joint_state_publisher_gui` (e.g. `source /opt/ros/humble/setup.bash` or a conda/robostack environment), then from the repository root:

```bash
source tools/ros2_env.sh
ros2 launch 021pro_Ass_urdf display.launch.py               # left hand
ros2 launch 021pro_Ass_urdf display.launch.py side:=right   # right hand
```

`tools/ros2_env.sh` only registers this checkout with the ament index so that `package://` mesh paths resolve without a `colcon` install. All paths are derived from the script's own location, so it works under any directory name; on first use it creates a sibling `<repo-name>.ros2prefix/`, and deleting that directory undoes it completely.

`tools/view.sh` wraps those two commands, usable from anywhere:

```bash
tools/view.sh                 # left hand
tools/view.sh right           # right hand
tools/view.sh side:=right gui:=false
```

`display.launch.py` arguments:

| Argument      | Default               | Meaning                                                     |
| ------------- | --------------------- | ----------------------------------------------------------- |
| `side`        | `left`                | hand to display: `left` or `right`                          |
| `gui`         | `true`                | start `joint_state_publisher_gui` (draggable joint sliders) |
| `rviz_config` | `config/display.rviz` | RViz config file to load                                    |

#### Stopping and troubleshooting

Stop a session with `Ctrl-C`; closing the RViz window or a `robot_state_publisher` that exits also ends it.

That last point matters: a `robot_state_publisher` left over from an earlier run keeps publishing `/robot_description`, giving the topic two publishers and letting RViz latch the other hand than the one requested. If the model shows the wrong side, check for leftovers:

```bash
ros2 topic info /robot_description   # publisher count must be 1
ros2 node list                       # one /robot_state_publisher and one /rviz
```

If there are duplicates, stop the previous launch first, or as a last resort:

```bash
pkill -f "ros2 launch"; pkill -f robot_state_publisher; pkill -x rviz2
```

### Using the URDF without a launch file

`display.launch.py` only wires up three nodes. To do the same by hand, or to feed the model to your own tooling:

```bash
source tools/ros2_env.sh

ros2 run robot_state_publisher robot_state_publisher \
  --ros-args -p robot_description:="$(cat urdf/DexHand021pro_urdf_left.urdf)"
ros2 run joint_state_publisher_gui joint_state_publisher_gui
rviz2
```

In RViz set **Global Options → Fixed Frame** to `world` and add a **RobotModel** display (Description Topic defaults to `/robot_description`). `config/display.rviz` is exactly that configuration saved, so `rviz2 -d config/display.rviz` skips the manual steps.

Outside ROS, `package://` is the stumbling block: a tool that does not resolve the ament index (or ROS 1 `ROS_PACKAGE_PATH`) will not find the STL meshes. Either install the package with `colcon build`, or rewrite the mesh paths to absolute `file://` URLs:

```bash
for side in left right; do
  sed "s|package://021pro_Ass_urdf/meshes/|file://$PWD/meshes/|g" \
    urdf/DexHand021pro_urdf_${side}.urdf > /tmp/DexHand021pro_urdf_${side}_absolute.urdf
done
```

(Isaac Sim users should use the URDFs in `isaac/`, which already have resolvable mesh paths.)

### Gazebo

The URDFs carry no `<gazebo>` or `<transmission>` elements, so they cannot be simulated in Gazebo as-is.

To simulate in Gazebo, add `<transmission>` or `gz_ros2_control` configuration; otherwise use the ready-to-run models in `mujoco/` or `isaac/`.

### Joint name list (`config/`)

`config/joint_names_021pro_Ass_urdf.yaml` provides `controller_joint_names`: a flat list of 46 actuated joint names, 23 for the left hand followed by 23 for the right hand, in each URDF's movable-joint order. The names match the URDF joints, MuJoCo joints and position actuators; each hand includes `arm_joint5/6/7` with its side prefix plus 20 finger joints.

The 10 fixed tactile joints per hand (`*_tac_joint`) are excluded. Each URDF describes a single hand, so select the matching 23 entries when configuring a controller. Nothing in this repository reads the list directly; it is reference data for downstream tooling.

### ROS 1 catkin

Place or link this repository in a catkin workspace `src/`, then:

```bash
catkin_make
source devel/setup.bash
```

The package name is `021pro_Ass_urdf`.

## MuJoCo Usage

The MJCF files set:

```xml
<compiler angle="radian" meshdir="../meshes/"/>
```

All joint `range` and actuator `ctrlrange` values are radians. Each of the 23 movable joints has a `<position>` actuator with `ctrllimited="true"`; the control range matches the joint range.

Both MJCF files include two directional lights under `worldbody`:

- `key_light`: main light with shadows enabled
- `fill_light`: lower-intensity fill light

Open a model with the MuJoCo viewer:

```bash
simulate mujoco/DexHand021pro_urdf_right.xml
simulate mujoco/DexHand021pro_urdf_left.xml
```

If `simulate` is not on `PATH`, open either XML from the MuJoCo application.

Validate the XML:

```bash
xmllint --noout \
  mujoco/DexHand021pro_urdf_right.xml \
  mujoco/DexHand021pro_urdf_left.xml
```

## Isaac Sim Usage

`isaac/` provides Isaac Sim-ready model files, setup scripts and ready-to-use USD assets. **Quick start**: in Isaac Sim choose **File → Open** and pick `isaac/DexHand021pro_left_configured.usd` (left) or `isaac/DexHand021pro_right_configured.usd` (right) — self-collision and drive gains are already written. The sections below cover importing from the URDF and regenerating the assets.

| File                                                                | Purpose                                                                                                                                                                                                |
| ------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `isaac/DexHand021pro_urdf_right.urdf` / `_left.urdf`                | Identical to `urdf/` except mesh paths: `package://...` replaced by relative `../meshes/...` (Isaac's URDF importer is not a ROS tool and does not resolve `package://`)                               |
| `isaac/drive_config.json`                                           | Per-joint stiffness, damping, maxForce, maxVelocity and limits                                                                                                                                         |
| `isaac/contact_excludes.json`                                       | Self-collision exclude pairs (from the MJCF contact excludes, 168 per hand)                                                                                                                            |
| `isaac/verify_isaac.py`                                             | Headless check: import -> drives -> hold test (`--self-collision` enables finger/palm self-collision)                                                                                                  |
| `isaac/setup_self_collision.py`                                     | Post-import self-collision setup: enable articulation self-collision, promote Mesh colliders, apply filtered pairs, shrink contactOffset                                                               |
| `isaac/DexHand021pro_left_configured.usd` / `_right_configured.usd` | Ready-to-use Isaac assets (self-collision and drive gains baked in) — File → Open directly; generated on Isaac Sim 5.1.0 by `verify_isaac.py --self-collision --save-usd`, self-contained single files |
| `isaac/README.md` / `README_EN.md`                                  | Import steps, drive setup checklist, known limitations (中文 / English)                                                                                                                                |

### Import

Isaac Sim menu **File → Import…**, choose `isaac/DexHand021pro_urdf_right.urdf` (or `_left`). In the import dialog:

- **Fix Base**: checked (hand fixed in space)
- **Merge Fixed Joints**: unchecked (keeps the 10 fixed tactile joints, 34 links)
- **Self Collision**: unchecked (for finger-finger contact use the setup in `isaac/README_EN.md`, "Self-collision"; do not just tick the box — the hand jitters/jams)
- **Default Drive Type**: **Force**

### Joint drive parameters

The URDF `<limit>` `effort` / `velocity` are mapped by the importer to the drive's `maxForce` / `maxVelocity` (`velocity` is read as **degrees/second**).

**stiffness (kp) and damping are not part of the URDF standard**, so the importer does not read them — set them after import. The values are in `isaac/drive_config.json` (kp from `params/joints.yaml`; damping is its `isaac_damping`, **not** the MuJoCo `kv`):

| Joint class     | Joints                             | kp (N·m/rad) | damping (N·m·s/rad) | maxForce (N·m) |
| --------------- | ---------------------------------- | ------------ | ------------------- | -------------- |
| Wrist           | `arm_joint6/7`                     | 80           | 1.8                 | 6.0            |
| Finger proximal | `*_mpp`, `*_mpr`, `tf_cmp/cmr/mpr` | 30           | 0.1                 | 1.5            |
| Finger distal   | `*_pip`, `*_dip`, `tf_pip`         | 20           | 0.05                | 1.5            |

**Do not use the MuJoCo `kv=10` as damping here**: PhysX's drive is an implicit spring-damper, and with the finger inertia (1e-4 to 2e-5 kg·m²) kv=10 gives a damping ratio ζ = kv/(2√(kp·I)) of ~100–240 — the implicit drive saturates, the effective stiffness drops to ~kp/25, and gravity sags the joints 3–18° at 60 Hz. The damping above is chosen for ζ≈1. See `isaac/README.md`.

Note that USD drive attributes use **degrees**: set `stiffness` to `kp / 57.2958` and `damping` to `damping / 57.2958`; `targetPosition` is also in degrees. `arm_joint5` belongs to the host arm and has no effort/velocity in this package.

Headless check (add `--dx12` if Vulkan crashes on startup; the commands assume Isaac Sim is installed in `D:\IsaacSim` — adjust to your installation path):

```bash
D:\IsaacSim\python.bat isaac\verify_isaac.py --side right --dx12
# when finger-finger / finger-palm contact is needed:
D:\IsaacSim\python.bat isaac\verify_isaac.py --side right --self-collision --dx12
```

See [`isaac/README_EN.md`](isaac/README_EN.md) for details and self-collision handling.

## Model vs Hardware and Known Limitations

- **Wrist differential**: `arm_joint6/7` are driven differentially by two linear pushers inside the forearm (`tau6 = 33mm * (F1 + F2)`, `tau7 = 29mm * (F2 - F1)`). The model treats them as two independent revolute joints; they cannot both reach their individual maximum torque at the same time.
- **Four-finger distal firmware sequencing**: `pip` / `dip` are sequenced by hand firmware (the follower moves only after the primary stalls). The model treats them as two independent joints, each with its own limit and measured speed, commandable separately.
- **`arm_joint5` (forearm roll) belongs to the host robot arm**: the pushers sit downstream of it, so this package provides no effort/velocity (left at 0 in the URDF).
- **Tactile links `*_tac_link` are rigid bodies**, with no sensor model.
- **Value provenance**: `velocity` comes from joint speed measurements (some derived, see `source`); finger `effort` is derived (1.5 N·m, from the 0.8–2.0 N·m range); wrist `effort` 6.0 N·m is derived from geometry. See the comments and `source` field in `params/joints.yaml`.
- **Collision meshes equal visual meshes** (`arm_link5` is about 61k vertices); simplify them first for large scenes.

## Notes

- The left and right meshes are distinct STL assets; do not substitute one side's mesh set for the other.
- Keep URDF limits, MuJoCo joint ranges and actuator ctrlranges in sync when changing kinematics; `params/joints.yaml` is the single source of truth for effort / velocity / gains — edit it, then regenerate and validate as described under "Parameter source and maintenance".
- Tactile links (`*_tac_link`) are fixed links and are not included in the 23 controllable joint count.

## Regenerate Documentation Images

`tools/render_readme_previews.py` is an offline renderer that reads the MuJoCo body hierarchy and the referenced binary STL files; it generates the two PNGs above without a MuJoCo installation.

Requirements: Python 3, `numpy`, `Pillow`.

```bash
python3 tools/render_readme_previews.py
```

Generated files:

```text
docs/images/right_hand.png
docs/images/left_hand.png
```
