# FVTT Map Forge V3

[English](#english) · [中文](#中文)

## English

FVTT Map Forge is an offline Windows desktop editor with a Chinese interface.
Prepare a single map or review an adventure PDF for Foundry VTT 13 or 14.

**This first GitHub release ships clean source and reproducible build scripts.**
Prebuilt downloads will follow standalone packaging and license notice verification.
The commands below describe a local build, with no V1 or V2 executables required.

### Run and test from source

From the checkout root in Windows PowerShell, use Python 3.12 (recommended).
Installation needs access to the pinned packages. Editing works offline.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m app.main
```

### Prepare an adventure

1. Press **Ctrl+Shift+A** and choose **分析冒险 PDF**. Search chapters, entities
   and assets. Use **查看来源** to locate evidence on the page. Correct labels,
   locations and marker positions before accepting links. Bulk approval at 90%
   uses a heuristic score, so check the results.
2. Open a map in **打开地图编辑器**. You can also open PNG, JPEG, WebP or PDF
   directly with **Ctrl+O**. Extract an embedded image or render and crop a page.
   Check the square grid size and offset, then draw walls, doors and secret
   doors with **W / D / S**. Press **I** and drag along a wall to insert a door.
   Review detected walls and doors individually. Only accepted geometry exports.
3. Return to **冒险分析** and generate Journals by location or paragraph. Compare
   drafts with the original, edit and approve them. Save the adventure as a
   portable `.fvttmap` containing the PDF, maps, annotations and review state.
   Share projects only if you have permission to share the embedded materials.
4. Choose **导出冒险包**, upload assets as directed and review the supplied macro
   before running it in Foundry to create Journals and Scenes with linked Notes.
   Only approved Journals and relationships export. For a single map use
   **Ctrl+E** and import `scene.json` into a new scene.

Scanned pages require manual review. Optional local Tesseract reads map labels
only. Complex layouts, Chinese headings, textured maps and cave or door detection
can produce errors. Synthetic fixtures do not establish accuracy on commercial
adventures or successful import into a live world. The app never writes directly
to a Foundry world or creates Actors, Tokens or RollTables.
See [validation](docs/V3_VALIDATION.md) and [schema references](docs/FOUNDRY_SCHEMA.md).

### Build and verify V3 on Windows

Start with a clean checkout and the environment above. Close the editor first.
Run each command only if the previous step succeeded.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/build_v3.ps1
.\.venv\Scripts\python.exe -m scripts.verify_portable --v3
.\.venv\Scripts\python.exe -m scripts.package_v3
```

The build creates `dist-v3/FVTTMapForgeV3.exe` and assembles `release-v3/`.
The verifier exercises the frozen app. Packaging checks its hash against the
report and writes `FVTTMapForge-V3-Windows.zip`. Review the
[third-party notices](THIRD_PARTY_NOTICES.md) before redistribution.
Project license: [AGPL-3.0-or-later](LICENSE).

## 中文

Windows 本地地图工作台，中文界面，可离线处理单张地图或整本冒险 PDF。

**GitHub 首发仅提供干净源码和可复现的构建脚本。** 独立打包及第三方许可声明核验完成后再提供预编译程序。下文的 EXE 和示例项目由本地构建生成，不依赖 V1、V2 的旧程序。

在源码根目录打开 PowerShell，按上方 [安装与测试命令](#run-and-test-from-source) 创建 Python 3.12 虚拟环境、安装依赖、运行测试并启动程序。尝试地图编辑可直接打开 `resources/demo-map.png`。冒险项目内含原 PDF，分享前请确认有权分发。

## V3 冒险分析

1. 点击 **冒险分析**（Ctrl+Shift+A）→ **分析冒险 PDF**；也可打开随包的 `冒险审核示例.fvttmap`。
2. 左侧查看章节、实体、素材和待审核队列，搜索支持人物、地点、编号与原文；选中后用“查看来源”核对 PDF 红框。
3. 素材“修改”可人工分类；“结构修正”可建立漏识别实体、改所属地点、编号、文字用途及标记坐标。
4. 审核地图↔地点、人物↔肖像、标记↔区域关系；可选中接受/拒绝或批量接受 ≥90%，并撤销。置信度是启发式排序。
5. 选择地图素材→“打开地图编辑器”，继续使用既有网格、墙门、裁剪与检测功能；点击“冒险分析”返回。同一冒险可保存多张地图。
6. “生成 / 查看 Journals”选择按地点或段落分组；中间结构稿可编辑，右侧保留原文。核对后接受 Journal 候选。
7. “保存冒险”将原 PDF、原图/处理图、关系、标记、Journals 与已创建地图写入同一个 `.fvttmap`。旧项目仍可直接打开，或在冒险窗口“打开项目”迁入 V3。
8. “导出冒险包”选择 Foundry 13/14。按包内说明上传 assets，用户主动运行导入宏创建 Journals 和 Scenes，保持 Notes 页面引用。仅已接受 Journal 和关系进入导出。

**当前边界：**V3 是本地启发式辅助转换。英语具名标题、明确地图图注与常见房间编号效果较可控；中文、复杂跨栏、装饰标题、无图注插画及扫描页需要人工修正。扫描页保留为图片与待审核提示，不自动全文 OCR。地图标签优先使用 PDF 原生文字；可选本地 Tesseract 标签 OCR 需另装并在界面选择可执行文件，发布包不含 OCR 引擎。背景移除仅处理与边缘连通的近似纯色，原图保留，适合平底插画，不等同人物精细抠图。

当前测试使用原创合成 PDF；尚未证明 128 页商业模组的准确率、处理时长或实际节省人工时间，也未在真实 Foundry 世界验收。详情见 [V3_VALIDATION.md](docs/V3_VALIDATION.md)。不生成 Actor、Token、RollTable，不连接或直接修改 Foundry 世界。

## V2 自动检测

1. 打开地图并核对网格，右侧选择地城 / 洞穴 / 清晰数字地图 / 扫描地图预设。
2. 点“检测墙体”，候选以绿 / 黄 / 灰表示高 / 中 / 低置信度，门候选为橙色虚线。
3. 在地图或列表中选择候选，接受选中、全部或 ≥80% 的墙；实验性门单独审核，
   可按门 / 暗门 / 普通墙接受。整批接受一次撤销即可恢复。
4. 使用“框选区域检测”重做局部；“查找已接受墙体的间隙”可定位、修复或忽略墙缝。
5. 按 **I**，沿已有墙拖出需要的门宽，自动拆成墙 / 门 / 墙；也可继续使用 V1 的手工工具。
6. 保存项目会保留待审核候选、置信度、设置和检测元数据。只有已接受墙体参与导出。

`自动检测审核示例.fvttmap` 可直接体验审核；`evaluation/` 提供原创测试地图。
“高级检测参数”调整最短段长、连接距离、简化程度、分析分辨率等；距离均为原图像素。
调试图不写入项目，避免膨胀；重开后导出诊断会依据保存参数重新生成图像。

**能力边界：**清晰结构图表现较好，复杂纹理图仍可能大量漏检；废墟缺口会产生假门，
门扇也可能被当成短墙。置信度是启发式排序，不是正确率。洞穴与门检测均为实验性，
请保留审核步骤。现有八张合成图不能证明商业地图上的准确率或实际节省时间；
实测数字见 [V2_EVALUATION.md](docs/V2_EVALUATION.md)。尚未完成真实 Foundry 世界导入验收。

## 操作流程

1. **打开文件**：PNG、JPG/JPEG、WEBP、PDF 或 `.fvttmap` 项目。
2. PDF 中可切换页码、预览、扫描内嵌图像；选择“提取原图”或高分辨率渲染。
   随后拖出需要保留的区域。不框选则使用整图。加密 PDF 会提示输入密码。
3. **自动估算网格**返回每格像素、偏移和置信度；核对后在左侧手动调整。
   选择“网格”工具可直接拖动偏移。每格距离与单位也可配置。
4. 选择墙、门或暗门工具，连续点击绘制。右键 / Enter 结束当前链。
   Escape 取消尚未放下的预览，已经落下的墙可撤销。
5. 选择工具点击墙段，Ctrl 点击多选。拖动白色端点改变几何；编辑菜单可
   转换墙 / 门 / 暗门，X 从中点拆分。Alt 临时关闭吸附。
6. Ctrl+S 保存 `.fvttmap`：图片与结构数据保存在一个 ZIP 容器中，可移动
   到其他电脑，不依赖源文件。再次打开时恢复图像、网格、墙、门与导入元数据。
7. Ctrl+E 导出，选择 Foundry **13 或 14**、原图 / 无损模式或 WebP 质量。
   窗口显示最终尺寸、补边和倍率。按包内说明上传图片并导入 `scene.json`。

普通地图项目处理一张地图；V3 冒险项目可集中保存多张地图及关系。
工作台“裁剪地图”会裁切越界墙并同步移动网格，支持撤销。

## 快捷键

| 快捷键 | 功能 |
| --- | --- |
| Ctrl+O / Ctrl+P | 打开文件 / PDF |
| Ctrl+S / Ctrl+Shift+S | 保存 / 另存为 |
| Ctrl+E | 导出场景包 |
| 滚轮 / 中键拖动 | 缩放 / 平移 |
| F / Ctrl+0 | 适应窗口 / 100% |
| V / H / G | 选择 / 平移 / 网格 |
| W / D / S | 墙 / 门 / 暗门 |
| I | 沿已有墙拖动插门 |
| Delete / X | 删除选中段 / 中点拆分 |
| Ctrl+Z / Ctrl+Y / Ctrl+Shift+Z | 撤销 / 重做 |
| Enter / 右键 / Escape | 结束墙链 / 取消当前预览 |

## Foundry 导入及坐标

导出包包含 `scene.json`、`assets/`、`transform.json`、`scene-model.json`、
`validate-scene.js` 与 `导入说明.txt`。请把 assets 内容复制到包内指定的
Foundry User Data 相对目录，然后在新场景上使用 **Import Data / 导入数据**。
原生 v14 背景写入 Level；v13 背景使用该版的 Scene 结构。

内部坐标始终是原图像素。由于 Foundry 没有同名的网格偏移字段，导出会按需
补透明边框，地图与墙使用同一平移。小于 20 px 的网格按整数倍率放大；
倍率、偏移、尺寸均在导出前显示并记录。原图 / 无损模式在有变换时生成
PNG，并额外保留输入图片字节；无变换时直接复制原图。WebP 默认质量 94。
Foundry 要求整数墙坐标，绘制、拆分和裁剪均使用整数地图像素。外部项目若
带有小数墙坐标，导出前显示实际取整误差（每坐标最多 0.5 输出像素），
原始小数保存在 scene-model.json 中。

字段已核对官方 API，并有坐标和图像一致性自动测试；**没有本机 Foundry
实例的实际导入验证**。可在 Foundry 控制台执行包内只读验证脚本，它仅在
内存中检查文档，不创建或修改世界。完整核对记录见
[docs/FOUNDRY_SCHEMA.md](docs/FOUNDRY_SCHEMA.md)。

## 边界与日志

- 网格估算的置信度是周期证据分数，不是准确率。淡线、被遮挡的
  网格和复杂建筑纹理可能需要人工校准；大图缩小分析可能有数像素误差。
- 预览最长边缓存为 3072 px，墙体分析默认最长边为 2400 px；不会因为平移 / 缩放
  反复复制原图。导入及导出上限 1.5 亿像素，超限会说明原因。
- 撤销历史最多 200 步，不写入项目。只在裁剪命令中保留旧 / 新压缩图片。
- PDF 全文图像扫描逐页隔离错误；单个损坏对象不会使整个应用退出。
- 日志：`%LOCALAPPDATA%\FVTT Map Forge\logs\forge.log`，最多 3 份轮转备份。
- 不包含 Actor / Token 生成、云 API、Foundry 实时连接或应用直接写入世界数据库。
  V3 支持 NPC 实体、Journal 候选与可选本地地图标签 OCR；范围和限制见上文。

## 开发与构建

关闭程序后，按[构建命令](#build-and-verify-v3-on-windows)依次构建、验证独立程序并打包。任一步失败即停止。最终生成 `FVTTMapForge-V3-Windows.zip`。

输出为 `dist-v3/FVTTMapForgeV3.exe`，发布目录为 `release-v3/`。PyInstaller 会打包 Python、Qt、OpenCV、
PyMuPDF 与 Pillow；不含 Web 服务或 WebEngine。目录职责：

```text
app/
  ui/         窗口、地图视图、交互、后台任务、撤销命令
  image/      图片加载、缓存、裁剪与几何变换
  pdf/        原图提取、页面渲染
  document/   冒险图、PDF 布局/原文、素材、实体、关系、Journal、缓存与 V3 容器
  grid/       网格模型与传统视觉检测
  analysis/   离线预处理、结构线、门、洞穴、拓扑与评估
  walls/      墙段模型、吸附、最近段、拆分
  project/    编辑文档、版本化容器与原子保存
  foundry/    中间场景、公共坐标变换、v13/v14 适配器
  utils/      纯几何、日志、资源路径
tests/        逻辑与真实 Qt 鼠标交互测试
resources/    原创合成地图、Foundry 只读验证脚本
scripts/      构建、测试素材、大图性能探针
docs/         里程碑、结构来源、验证证据
```

离线自检与截图（源代码版和 EXE 都支持）：

```powershell
.\FVTTMapForgeV3.exe --self-test selftest.json
.\FVTTMapForgeV3.exe 自动检测审核示例.fvttmap --detect-walls --smoke-test --screenshot smoke.png
.\FVTTMapForgeV3.exe 模组.pdf --adventure --smoke-test --screenshot adventure.png
```

项目以 AGPL-3.0-or-later 发布，许可证见 `LICENSE`，第三方库说明见
`THIRD_PARTY_NOTICES.md`。分发二进制文件前请核对第三方许可与对应源码。
