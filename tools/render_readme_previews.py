#!/usr/bin/env python3
"""Render zero-pose MuJoCo mesh previews used by README.md."""

from __future__ import annotations

import struct
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "docs" / "images"
MODELS = {
    "right_hand.png": ROOT / "mujoco" / "DexHand021pro_urdf_right.xml",
    "left_hand.png": ROOT / "mujoco" / "DexHand021pro_urdf_left.xml",
}
IMAGE_SIZE = (1000, 1000)


def parse_vector(value: str, size: int) -> np.ndarray:
    values = np.fromstring(value, sep=" ", dtype=float)
    if values.size != size:
        raise ValueError(f"Expected {size} values, got {value!r}")
    return values


def quaternion_matrix(quat: np.ndarray) -> np.ndarray:
    quat = quat / np.linalg.norm(quat)
    w, x, y, z = quat
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )


def transform_matrix(element: ET.Element) -> np.ndarray:
    transform = np.eye(4)
    transform[:3, 3] = parse_vector(element.get("pos", "0 0 0"), 3)
    if "quat" in element.attrib:
        transform[:3, :3] = quaternion_matrix(parse_vector(element.attrib["quat"], 4))
    return transform


def read_binary_stl(path: Path) -> tuple[np.ndarray, np.ndarray]:
    with path.open("rb") as stream:
        stream.read(80)
        triangle_count = struct.unpack("<I", stream.read(4))[0]
        data = np.frombuffer(stream.read(triangle_count * 50), dtype=np.uint8)
    records = data.reshape(triangle_count, 50)
    floats = records[:, :48].copy().view("<f4").reshape(triangle_count, 12)
    normals = floats[:, :3].astype(float)
    vertices = floats[:, 3:].reshape(triangle_count, 3, 3).astype(float)
    return vertices, normals


def load_meshes(root: ET.Element, xml_path: Path) -> dict[str, Path]:
    mesh_dir = xml_path.parent / root.find("compiler").get("meshdir", "")
    return {mesh.get("name"): mesh_dir / mesh.get("file") for mesh in root.findall("./asset/mesh")}


def collect_triangles(
    body: ET.Element,
    parent_transform: np.ndarray,
    meshes: dict[str, Path],
    triangles: list[tuple[np.ndarray, np.ndarray, np.ndarray]],
) -> None:
    body_transform = parent_transform @ transform_matrix(body)
    for geom in body.findall("geom"):
        if geom.get("type") != "mesh" or geom.get("group") == "3":
            continue
        vertices, normals = read_binary_stl(meshes[geom.get("mesh")])
        geom_transform = body_transform @ transform_matrix(geom)
        world_vertices = vertices @ geom_transform[:3, :3].T + geom_transform[:3, 3]
        world_normals = normals @ geom_transform[:3, :3].T
        color = parse_vector(geom.get("rgba", "0.7 0.7 0.7 1"), 4)[:3]
        triangles.extend((triangle, normal, color) for triangle, normal in zip(world_vertices, world_normals))
    for child in body.findall("body"):
        collect_triangles(child, body_transform, meshes, triangles)


def render(xml_path: Path, output_path: Path) -> None:
    root = ET.parse(xml_path).getroot()
    meshes = load_meshes(root, xml_path)
    triangles: list[tuple[np.ndarray, np.ndarray, np.ndarray]] = []
    for body in root.findall("./worldbody/body"):
        collect_triangles(body, np.eye(4), meshes, triangles)

    vertices = np.concatenate([triangle for triangle, _, _ in triangles])
    center = (vertices.min(axis=0) + vertices.max(axis=0)) / 2
    extent = np.max(vertices.max(axis=0) - vertices.min(axis=0))
    # Look straight at the palm. Model +Y is the finger direction, so -Y is
    # mapped to screen-down to keep fingertips at the top of the preview.
    view_rotation = np.array(
        [
            [1, 0, 0],
            [0, -1, 0],
            [0, 0, -1],
        ]
    )
    light_direction = np.array([-0.35, 0.45, 0.82])
    light_direction /= np.linalg.norm(light_direction)
    width, height = IMAGE_SIZE
    scale = min(width, height) * 0.72 / extent
    rendered = []
    for triangle, normal, color in triangles:
        camera_vertices = (triangle - center) @ view_rotation.T
        points = camera_vertices[:, :2] * scale + np.array([width / 2, height / 2])
        depth = camera_vertices[:, 2].mean()
        intensity = 0.28 + 0.72 * max(0, float(np.dot(normal / np.linalg.norm(normal), light_direction)))
        shaded = tuple(np.clip(color * intensity * 255, 0, 255).astype(np.uint8))
        rendered.append((depth, [tuple(point) for point in points], shaded))

    image = Image.new("RGB", IMAGE_SIZE, (242, 245, 248))
    draw = ImageDraw.Draw(image)
    for _, points, color in sorted(rendered, key=lambda item: item[0]):
        draw.polygon(points, fill=color)
    draw.rectangle((0, 0, width - 1, height - 1), outline=(180, 190, 200), width=2)
    image.save(output_path, optimize=True)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for output_name, xml_path in MODELS.items():
        render(xml_path, OUTPUT_DIR / output_name)


if __name__ == "__main__":
    main()
