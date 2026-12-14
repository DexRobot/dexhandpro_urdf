#!/usr/bin/env bash
# Convenience wrapper around launch/display.launch.py.
#
#     tools/view.sh                 # left hand
#     tools/view.sh right           # right hand
#     tools/view.sh side:=right     # launch arguments are passed through too
#     tools/view.sh left gui:=false # ...so you can mix both forms
#
# Activate a ROS 2 environment that provides rviz2, robot_state_publisher and
# joint_state_publisher_gui first; this script only locates its own repository
# and registers it with the ament index (see tools/ros2_env.sh).

set -e

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if ! command -v ros2 >/dev/null 2>&1; then
  echo "ros2 not found in PATH — activate your ROS 2 environment first" >&2
  exit 1
fi

# Accept a bare "left"/"right" as shorthand for "side:=left"/"side:=right".
if [ "${1:-}" = "left" ] || [ "${1:-}" = "right" ]; then
  set -- "side:=$1" "${@:2}"
fi

# shellcheck source=ros2_env.sh
. "$repo/tools/ros2_env.sh"

exec ros2 launch 021pro_Ass_urdf display.launch.py "$@"
