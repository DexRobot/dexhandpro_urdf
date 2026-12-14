#!/usr/bin/env bash
# Make this package resolvable through the ROS 2 ament index, so the
# `package://021pro_Ass_urdf/...` mesh paths inside the URDF work without
# installing the package with colcon.
#
# Source it — do not execute it:
#
#     source tools/ros2_env.sh
#
# It creates (or repairs) a sibling directory "<repo-name>.ros2prefix/" that
# holds the ament package marker and a symlink back to this repository, then
# prepends that directory to AMENT_PREFIX_PATH. Everything is derived from
# this script's own location, so it works in any checkout under any name.
# Re-running it is safe: the directory is rewritten to match wherever the
# checkout currently lives. Deleting "<repo-name>.ros2prefix/" undoes it.

if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  echo "ros2_env.sh must be sourced, not executed:  source tools/ros2_env.sh" >&2
  exit 1
fi

_ros2_env_repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
_ros2_env_prefix="$(dirname "$_ros2_env_repo")/$(basename "$_ros2_env_repo").ros2prefix"
_ros2_env_marker="$_ros2_env_prefix/share/ament_index/resource_index/packages/021pro_Ass_urdf"

# Rewritten on every run rather than only on first run: the symlink is absolute,
# so it goes stale if the checkout is moved or if a previously created prefix
# directory is copied along with it.
mkdir -p "$(dirname "$_ros2_env_marker")"
: > "$_ros2_env_marker"
ln -sfn "$_ros2_env_repo" "$_ros2_env_prefix/share/021pro_Ass_urdf"

case ":$AMENT_PREFIX_PATH:" in
  *":$_ros2_env_prefix:"*) ;;
  *) export AMENT_PREFIX_PATH="$_ros2_env_prefix${AMENT_PREFIX_PATH:+:$AMENT_PREFIX_PATH}" ;;
esac

unset _ros2_env_repo _ros2_env_prefix _ros2_env_marker
