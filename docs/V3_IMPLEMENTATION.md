# V3 实施设计（2026-09-12，编码前记录）

## 基线与复用

V1/V2 基线：77 项 pytest 通过；11 项集成自检通过；实际 Qt 地图窗口、自动墙体检测与截图已验证（test-output/v3-baseline*）。Project 是单地图可变文档，MapImage 保留原始字节，SceneModel 是版本无关导出快照；项目 ZIP 原子保存，Jobs 提供异步、取消，QUndoStack 管理编辑。PDF 提取和渲染、原图像素地图工作台、网格、墙门、坐标对齐及 v13/v14 adapter 均复用。

## 模型与迁移

新建 app/document 独立子系统。Adventure 聚合 Document、Page、Block、Section、Asset、Entity、Relationship、Marker、Journal、SceneReference；UUID（或来源内容哈希派生 UUID）作为标识，名称可修改。每个候选保存 confidence/evidence/status；来源保留 document ID、PDF 名称、1-based 页码、PDF point 包围盒。地图 marker 使用原图像素，与 PDF point 明确分开。

V3 容器保留既有 project.json/map/grid/walls，追加 adventure manifest 和独立二进制成员（PDF、原始/处理图像、各地图）。旧 version=1（含 V2 metadata）按原语义读取；只含地图时保持旧格式。冒险支持多地图快照，当前地图仍由现有 Project 编辑。所有操作保存/恢复图关系；候选不会绕过审核自动成为导出关系。地图切换前同步当前编辑。

## 分析策略和风险

原始 spans/text 永久保留，另建结构顺序/语义格式；用全文字号统计、跨页重复边栏、列分隔和跨栏锚点识别标题及阅读顺序。页表格、矢量框、图像实例保留来源。精确字节去重优先，近似哈希只作审核证据。标题、编号、明确人名/地点词和图注联合评分；同名跨地点不强并，短别名只提示。

扫描件 OCR 是可选本地能力，缺依赖明确标记待审核；不上传原文。PDF 库全局串行锁，页面缓存可取消/恢复，缓存键含源 SHA256、分析版本及设置。旋转图像/拼图、异体标题、多语言和装饰布局容易误判，保留原图、页预览与手工裁剪/修正入口。

## 顺序及验证

按需求 17 个里程碑推进：1 模型来源；2 页布局；3 标题章节；4 资产/去重；5 分类；6 人物地点；7 区域；8 关系/归并；9 肖像链接；10 地图链接；11 标签/标记；12 冒险工作台；13 Journal；14 Scene/Note；15 Foundry 导出；16 持久化/缓存；17 综合回归/打包。

每步补对应确定性检查，运行回归并启动 Qt/集成门禁。原创测试 PDF 覆盖双栏、扫描页、编号区域、地图与肖像图注、表格和框文。Foundry Journal/Note 字段须核对现行接口资料；实际 Foundry 世界导入无环境时明确未验证。V1/V2 已发布产物保留，V3 单独构建。

## 非目标

不生成 Actor、Token、光照、RollTable，不改 Foundry 世界，不引入云依赖。识别置信度是启发式评分，不是统计准确率。

## 实现落点与设计细化

17 个阶段的实现和回归已完成。文档算法位于 `app/document/`，冒险 UI 位于 `app/ui/adventure_window.py`、`adventure_corrections.py`、`journal_dialog.py`；地图工作台和几何检测继续使用 V1/V2 实现。

容器最终采用 `projectVersion=3 + adventure + maps + resources`，每张地图在 maps 中保存原有 grid/walls/metadata，而不是增加一个必需的主地图；这样纯文字冒险也能保存。旧 version=1 读取器保持原样，冒险入口提供迁移。`Project` 仍是单地图编辑对象，`AdventureBundle` 聚合多张 Project；无需把 PDF 数据塞进每张地图。

审核撤销存储压缩图快照，不复制图像二进制；手工地图编辑仍使用原有差量 QUndoCommand。后台保存使用独立快照，完成时检查当前状态是否变化；地图与冒险窗口共享已创建地图对象。Scene/Journal/Note 关联在导出时由已审核关系解析，坐标使用既有 Alignment，裁剪记录用于先恢复地图相对坐标。

最终验收细节见 V3_VALIDATION.md 与 test-output/portable-v3-verification.json。只把实际有证据的测试范围记为通过，不把未运行的 OCR、真实长模组或 Foundry 世界验收写成完成。
