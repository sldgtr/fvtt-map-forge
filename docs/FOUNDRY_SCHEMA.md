# Foundry export contract, verified 2026-09-09

Official current API identifies version **14.365 Stable**. The official release
list identifies **14.367** as the latest stable release. We provide separate
v14 and v13 adapters; no claim of verification in an installed Foundry world is
made.

Verified official references:

- https://foundryvtt.com/releases/
- https://foundryvtt.com/api/classes/foundry.documents.BaseScene.html#defineSchema
- https://foundryvtt.com/api/classes/foundry.documents.BaseWall.html#defineSchema
- https://foundryvtt.com/api/classes/foundry.documents.BaseLevel.html#defineSchema
- https://foundryvtt.com/api/interfaces/foundry.documents.types.LevelData.html
- https://foundryvtt.com/api/interfaces/foundry.documents.types.LevelTexture.html
- https://foundryvtt.com/api/interfaces/foundry.documents.types.GridData.html
- https://foundryvtt.com/api/variables/CONST.WALL_DOOR_TYPES.html
- https://foundryvtt.com/api/variables/CONST.WALL_DOOR_STATES.html
- https://foundryvtt.com/api/variables/CONST.WALL_MOVEMENT_TYPES.html
- https://foundryvtt.com/api/variables/CONST.EDGE_SENSE_TYPES.html
- https://foundryvtt.com/api/variables/CONST.GRID_MIN_SIZE.html
- https://foundryvtt.com/api/v13/variables/CONST.GRID_MIN_SIZE.html
- https://foundryvtt.com/api/v13/classes/foundry.documents.BaseScene.html#defineSchema
- https://foundryvtt.com/api/v13/classes/foundry.documents.Scene.html#getDimensions

Supplemental constraint cross-check (community type definitions, not the core
implementation):
https://github.com/League-of-Foundry-Developers/foundry-vtt-types/blob/main/src/foundry/client/documents/wall.d.mts
and `scene.d.mts`, `level.d.mts` in the same directory. In particular Wall `c`
uses required, nonnullable **integer** NumberFields. The official high-level
API signatures alone do not expose this constraint.

## Mappings

Scene: `name`, `width`, `height`, `padding`, `grid`, `walls`, `active`,
`navigation`, `tokenVision`, `flags`. v13 uses `background.src`. v14 uses
`levels[]` with `_id`, `name`, `background.src`, and `initialLevel`; every wall
is assigned to that level through `levels`. Unspecified fields use Foundry's
own document defaults. No journal, token, actor, lighting or module generation.

Walls: `c = [x1,y1,x2,y2]`, `move/light/sight/sound = 20` (normal restriction),
`dir = 0` (both), `door = 0/1/2` (wall/door/secret), `ds = 0` (closed).
v14 sensory constants are named EDGE_SENSE_TYPES, not WALL_SENSE_TYPES.
New gestures, splitting and crop clipping use integer map pixels. An external
project may contain subpixel wall geometry; export quantizes that geometry to
nearest integer output pixels (maximum 0.5 px per coordinate), reports the actual
maximum in the dialog and transform.json, and preserves the original numbers in
scene-model.json. Normal editor geometry has zero export quantization error.

## Grid phase and coordinates

The schema has no arbitrary `grid.offset_x` or `grid.offset_y` fields. Rather
than depend on undocumented texture-offset behavior, the adapter creates an
aligned export image with a transparent border. Original image content is
translated by `left = (-offset_x) mod grid_size` and likewise for top. Every
wall endpoint receives exactly the same translation. Canvas extents are rounded
up to multiples of twice the grid size, with Scene padding set to zero, so
Foundry's documented whole-grid canvas padding does not introduce another shift.

Grid sizes below 20 px are explicitly upsampled by the smallest integer factor
that reaches 20 px (the official minimum in both v13 and v14). Image, grid,
offsets and walls all use that one factor.
The export dialog previews the exact scale, border and final dimensions; the
package includes `transform.json`. No fractional aspect-ratio resampling occurs.

"Original / lossless" export copies the original bytes when no alignment is
needed. If alignment is needed, it emits lossless PNG and additionally preserves
the input bytes as `assets/original.*`. Optimized export emits WebP at a
user-selected quality (default 94), without changing the coordinate transform.

Import `scene.json` into a new Scene using Foundry's Import Data command after
copying `assets` contents to the exact User Data relative path stated in the
package README. `validate-scene.js` performs optional in-memory validation in a
running Foundry client; it never creates or updates a world document.
# V3 Journal / Note 补充（2026-09-12）


- BaseJournalEntry：`_id/name/pages/ownership/flags`；JournalEntryPage：`type/text/title/sort/ownership`。
- JournalEntryPageTextData：`content` 为字符串，`format` 对应 `CONST.JOURNAL_ENTRY_PAGE_FORMATS.HTML=1`。
- BaseNote v13：`entryId/pageId/x/y/texture/iconSize/text/global`；v14 增加 `levels`，输出时与 Scene 地图层 ID 一致。
- Scene `journal` 关联地点 Journal；内部 UUID 在 adapter 中映射为稳定的 16 字符 ID，Notes 使用同一映射。
- Notes 坐标与地图/墙共同经过整数缩放、左/上补边；已裁剪地图先减去累计裁剪起点。
- 用户主动运行导入宏，以 `createDocuments(..., {keepId: true})` 先创建 Journals 再创建 Scenes。应用不操作世界；已有 ID 冲突时停止。

官方页面：
https://foundryvtt.com/api/v13/classes/foundry.documents.BaseJournalEntry.html
https://foundryvtt.com/api/v13/interfaces/foundry.documents.types.JournalEntryPageTextData.html
https://foundryvtt.com/api/v13/variables/CONST.JOURNAL_ENTRY_PAGE_FORMATS.html
https://foundryvtt.com/api/classes/foundry.documents.BaseNote.html

本地导出测试不等于实际 Foundry 世界验收。
