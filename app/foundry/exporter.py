"""Transactional directory exports with a documented affine transformation."""
import json
import logging
import shutil
import tempfile
from pathlib import Path, PurePosixPath

from PIL import Image

from app.foundry.adapters import adapter_for, coordinate_rounding_error
from app.foundry.alignment import Alignment, alignment_for
from app.foundry.scene_model import SceneModel
from app.utils.paths import resource_path


def validate_asset_folder(folder: str) -> str:
    if not folder or folder.startswith("/") or any(c in folder for c in "\\:#?%\x00"):
        raise ValueError("资源路径应是 Foundry User Data 下的相对目录，例如 uploads/map-forge/demo。")
    if any(part in ("", ".", "..") for part in folder.split("/")):
        raise ValueError("资源目录不能含空段、. 或 ..。")
    return PurePosixPath(folder).as_posix()


def _write_image(scene: SceneModel, plan: Alignment, directory: Path, optimized: bool, quality: int) -> str:
    if not optimized and plan.unchanged:
        name = f"map.{scene.image.extension}"
        (directory / name).write_bytes(scene.image.data)
        return name
    name = "map.webp" if optimized else "map.png"
    with scene.image.open() as source:
        image = source.convert("RGBA")
        if plan.scale != 1:
            image = image.resize((source.width * plan.scale, source.height * plan.scale), Image.Resampling.LANCZOS)
        if plan.width != image.width or plan.height != image.height or plan.left or plan.top:
            canvas = Image.new("RGBA", (plan.width, plan.height), (0, 0, 0, 0))
            canvas.paste(image, (plan.left, plan.top))
            image = canvas
        if optimized:
            image.save(directory / name, "WEBP", quality=quality, method=4)
        else:
            image.save(directory / name, "PNG")
            (directory / f"original.{scene.image.extension}").write_bytes(scene.image.data)
    return name


def export_scene(scene: SceneModel, target: Path, asset_folder: str, version: int = 14,
                 optimized: bool = True, quality: int = 94) -> Path:
    folder = validate_asset_folder(asset_folder)
    adapter = adapter_for(version)
    if not 70 <= quality <= 100:
        raise ValueError("WebP 质量须为 70–100。")
    if target.exists():
        raise FileExistsError("导出目录已经存在，请选择一个新目录以保留之前的导出。")
    plan = alignment_for(scene)
    rounding_error = coordinate_rounding_error(scene, plan)
    target = target.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".map-forge-export-", dir=target.parent)).resolve()
    try:
        assets = staging / "assets"
        assets.mkdir()
        name = _write_image(scene, plan, assets, optimized, quality)
        data = adapter.convert(scene, plan, f"{folder}/{name}")
        def write_json(name: str, payload: dict) -> None:
            (staging / name).write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        write_json("scene.json", data)
        write_json("transform.json", {"transformVersion": 1, **plan.to_dict(), "originalGrid": scene.grid.to_dict(),
                                      "wallCoordinateRounding": "nearest integer pixel",
                                      "wallCoordinateMaxErrorPx": rounding_error})
        write_json("scene-model.json", {"sceneModelVersion": 1, "name": scene.name,
                                        "width": scene.image.width, "height": scene.image.height,
                                        "grid": scene.grid.to_dict(), "walls": [w.to_dict() for w in scene.walls],
                                        "importMetadata": scene.image.metadata})
        (staging / "validate-scene.js").write_bytes(resource_path("resources/validate-scene.js").read_bytes())
        instructions = f"""FVTT Map Forge · Foundry {version} 导入包

1. 将 assets 目录内的文件上传 / 复制到 Foundry User Data 下的：
   {folder}/
   背景文件路径必须是：{folder}/{name}
2. 启动 Foundry {version}，在场景目录中新建一个空白 Scene。
3. 右键该场景 → Import Data / 导入数据 → 选择本包 scene.json。
4. 打开场景；检查地图背景、网格及墙 / 门 / 暗门。
   v14 的背景在 Map 层。不要在导入后使用缩放场景来纠正网格。
   tokenVision 开启；需要观察墙的阻挡效果时，请在 Foundry 中自行放置
   有视野的 Token 并按你的场景需求设置照明。

可选验证：在 Foundry 的浏览器控制台粘贴 validate-scene.js 内容，选择
scene.json。该脚本仅构造内存对象并检查结构，不写入世界。

坐标变换（全部已应用到导出图像和墙）：
  导出 X = 原图 X × {plan.scale} + {plan.left}
  导出 Y = 原图 Y × {plan.scale} + {plan.top}
  原图：{scene.image.width} × {scene.image.height}
  导出：{plan.width} × {plan.height}，每格 {plan.grid_size} px
  墙坐标最大取整误差：{rounding_error:g} 导出像素
补边用于对齐网格，右 / 下边补齐整格；不存在额外的 Scene padding。
Foundry 墙坐标必须是整数。工作台新绘制墙使用整数像素；若外部项目含有
小数坐标，则导出按最近像素取整，原始小数仍保存在 scene-model.json。
变换明细见 transform.json；原始结构数据见 scene-model.json。
原图 / 无损模式在需要补边时输出 PNG，并另存原图字节为 original.*。
程序已按官方 v13/v14 文档核对字段并测试坐标换算，尚未在你的 Foundry
安装中实测导入。若导入报错，请保留此包和具体错误消息。
"""
        (staging / "导入说明.txt").write_text(instructions, encoding="utf-8-sig")
        staging.rename(target)
    finally:
        if staging.exists():
            # Delete only the resolved temporary directory created above.
            if staging.parent != target.parent or not staging.name.startswith(".map-forge-export-"):
                raise RuntimeError("Unsafe temporary export cleanup path")
            shutil.rmtree(staging)
    logging.getLogger(__name__).info("Exported Foundry %d to %s with transform %s", version, target, plan)
    return target
