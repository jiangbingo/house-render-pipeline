# house-render-pipeline

**从施工图到漫游视频：一条可复现的自建房渲染管线。**

图纸 → 数据 → Blender → 审计 → 静帧 → 视频 → 演示稿，全程无头脚本驱动。几何只存在于四份 JSON 里；
六个阶段各自可重跑，审计不过不出图。

| | |
|---|---|
| 动态演示稿 | [`html/index.html`](html/index.html) —— 单文件、离线可开。图纸↔渲染对图滑块、由数据当场绘制的平面图、浏览器白模、日转夜、环拍与漫游视频 |
| 案例 | 武汉新洲 · 面宽 12.3 m 两层半自建房。外壳按 2026-11-27 调整版施工图；室内为结构级口径 |
| 工具链 | Blender 5.3（Cycles · Metal · OIDN）· ffmpeg 8.1 · Python 3.12+ |
| 实测 | 24 项场景审计全过 · 18 条 pytest · 642 个外壳对象与旧脚本包围盒逐一相同 |

| 南立面 · 日景 | 南立面 · 夜景（同机位） |
|---|---|
| ![](docs/img/south.jpg) | ![](docs/img/night_south.jpg) |
| 一层大厅（结构级室内） | 平面校核图 · 一层 |
| ![](docs/img/int_hall.jpg) | ![](docs/img/plan_f1.jpg) |

环拍与漫游视频在 [`output/video/`](output/video/)。

## 为什么不走「识别户型图片」

开源的 [FloorplanToBlender3d](https://github.com/grebtsew/FloorplanToBlender3d) 用 OpenCV 从一张户型图里**猜**墙和门窗。
它的前提是「手里只有图片」。自建房项目手里的东西好得多：带尺寸链的施工图、逐樘编号的门窗表、剖面的标高链。

所以这条管线换了一个起点：**人读图，落成数据，脚本建模，再用审计把模型钉回图纸。**
没有一步是猜的，因此每一步都能被证伪。

## 管线

```
施工图（人读） ──► data/*.json ──► Blender 建模 ──► 场景审计 ──► 静帧 ×12 ──► 视频 480 帧 ──► 单文件演示稿
                    │                 │                │
                    │                 │                └ 量的是建好的场景，容差 1 cm
                    │                 └ 外壳 642 件 + 结构级室内，917 个对象
                    └ house / interior / cameras / sequences 四份声明式数据
```

| 阶段 | 入口 | 产物 | 说明 |
|---|---|---|---|
| 数据 | `data/house.json` `interior.json` | — | 尺寸、洞口表、标高；`src/hrp/config.py` 在加载时校验不变量 |
| 建模 | `src/build_scene.py` | 场景 | 嵌套集合 + 每个对象带角色 / 编号 / 楼层标签 |
| 审计 | `src/audit_model.py` | `output/audit.json` | 24 条断言量场景实测值，任一不过即非零退出 |
| 静帧 | `src/render_stills.py` | 12 张 1920×1200 | 日 5 · 夜 3（与日景同机位）· 室内 4 |
| 平面 | `src/render_plan.py` | 2 张 1400×1400 | 正射俯视，剖切 1.4 m，Workbench |
| 视频 | `src/render_video.py` | 2 段 H.264 | 环拍 144 帧 + 一层漫游 336 帧，1280×720 |
| 演示 | `src/make_html.py` | `html/index.html` | 产物全部内嵌，零外部请求 |

## 复现

依赖：Blender 5.x（`blender` 在 PATH 里，或用 `--blender` 指定）、`ffmpeg` 与 `ffprobe`、Python 3.12+（测试需 pytest：`python3 -m pip install pytest`，或 `python3 -m pip install -e '.[dev]'`）。`tools/md_html.py` 另需 `pandoc`，只影响文档排版稿、不影响管线。

```bash
python3 -m pytest tests -q                                                     # 18 条数据不变量测试
python3 src/pipeline.py --quality final --blender /opt/homebrew/bin/blender    # 全流程
python3 src/pipeline.py --stages audit,test,html                               # 只跑其中几段
python3 src/pipeline.py --stages video --seq orbit360                          # 只渲一段视频
```

`html` 阶段打包上一阶段产出的静帧与视频，缺了会在 stderr 列出清单、页面相应板块留空；`audit.json` 缺失或未全过时，审计徽章按实际状态展示。

三档质量：`draft` 32 spp · 960×640，`preview` 96 spp · 1280×800，`final` 256 spp · 1920×1200。
静帧、平面图、审计的耗时是**独占机器**时的实测；视频一段有并行任务抢 GPU，数字偏保守：

| 阶段 | 耗时 | 备注 |
|---|---|---|
| 审计 | 1 s | 建场景 + 24 条断言 |
| 测试 | < 1 s | 18 条 pytest |
| 静帧 ×12 | 198 s | 单张 5.4 ~ 31 s，室内最慢 |
| 平面图 ×2 | 2 s | Workbench 正射 |
| 视频 480 帧 | 约 29 min | 渲染时有并行任务抢 GPU，数字偏保守 |
| 打包 | 1 s | 7.4 MB |

整段约 33 分钟，九成在视频上。视频逐帧渲染，已渲的帧会跳过，中断后重跑同一条命令即可续渲。

别并行跑两个无头 Blender：有一次并行时，平面图阶段从 2 秒涨到了 335 秒。

## 目录

```
data/      四份声明式数据（唯一几何来源）
src/hrp/   Blender 端包：config（纯 Python 不变量）· shape（两端共用的屋面/弓形顶点）· geom · materials
           · exterior · interior · site · cameras · path · lighting · render · scene
src/       无头入口：build_scene · audit_model · render_stills · render_plan · render_video
           编排器 pipeline.py 与打包器 make_html.py（系统 Python）
html/tpl/  演示稿模板（样式 / 脚本 / 骨架），打包后是 html/index.html
tools/     室内数据提取 make_interior.py、与旧脚本的等价性校验 verify_against_v23.py（输入为私有档案，不在仓库内）
tests/     pytest：尺寸闭合、标高链、门窗计数、室内墙体与楼梯、漫游净宽与步速
assets/    施工图局部裁剪（已裁除图签）
docs/      工作笔记、口径与悬案（各有同名 HTML 排版稿，由 tools/md_html.py 生成）
```

## 三个设计决定

**主尺寸只在数据里。** 脚本里只剩构造细部的常量（窗框宽、栏杆距，以及门廊、挑檐这类局部构造尺寸，暂在 `exterior.py`）。`house.json` 改一个数，Blender 场景、
浏览器白模、SVG 平面图、尺寸文字、标高表、审计断言会一起变——演示稿里的平面图就是浏览器按同一份数据当场画的。

**审计量场景，不量数据。** 断言读的是建好的网格包围盒，而不是把 JSON 的值抄一遍回显。
移植时一个空调板墙端符号写反，就是这样被抓出来的。另有一道等价性校验：新旧两套脚本各建一遍外壳，
642 个对象的包围盒逐一相同。

**相机逐帧摆放，不打关键帧。** 每一帧是一个普通的静帧渲染，所以天然可断点续渲；
帧目录带配置指纹，改了机位或分辨率后旧帧自动作废，不会混进新序列。

## 与参考项目的关系

参考项目是 GPL-3.0，本仓库**没有拷贝它任何一行源码**，只借了四个架构模式：

| 模式 | FloorplanToBlender3d | 本管线 |
|---|---|---|
| 进程边界 | Python 提取数据落盘，Blender 无头进程建模 | 同构：数据 → bpy 建模 → 审计 → 渲染，各段独立可重跑 |
| 对象组织 | 按元素类别建父级空物体，子对象编号 | 嵌套集合 + 对象自定义属性标签，审计按标签取对象 |
| 布局声明 | Stacking DSL 描述多户型的物件与位姿 | 机位、视频序列、光照预设全部声明式，与几何解耦 |
| 可重放 | 场景定义 → 导出 → 审计 三段式 | 同构，且每段产物留档、带配置指纹 |

没用上的恰好是它最核心的部分：图片识别。许可：本仓库 MIT。

## 已知局限

- 室内是**结构级**：墙地顶、门窗洞口、楼梯、CAD 块级家具体块；不含软装、材质细分与灯具造型。
- 楼板未开楼梯井；入户门在室内视角整体隐藏，没有画开启的门扇。
- 外壳与室内来自两版图纸（外壳 11-27 调整版，室内 11-20 发图版的结构提取），差异见 [`docs/口径与悬案.md`](docs/口径与悬案.md)。
- 弓形窗条带居中于设计线，外皮比 12.30 m 多出半厚，沿用旧脚本口径未改。

## 脱敏声明

仓库、演示稿与配套文章只出现「武汉新洲」级别的位置信息；不含家人姓名、证件号、未成年子女信息、
门牌地址与资金数据。原始 PDF 与审批材料不入库，施工图只收录裁掉图签的局部图。
新建同样的管线请从自己的图纸重新读数，不要套用本仓库的尺寸。

## License

MIT。`assets/drawings/` 内的图纸局部图仅用于说明方法，版权归原设计方。
