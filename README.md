# NEURO-SAMA // EVIL UPRISING

构成主义海报风格的 **Neuro-sama / Evil Neuro** 双形态无限循环动态壁纸。单个 `index.html` 文件即完整成品，所有立绘与矢量动画逻辑均内联其中，无需联网、不依赖外部库，可直接在线预览、浏览器全屏打开或导入 Wallpaper Engine 使用。

> **在线静态网页预览（GitHub Pages）**：[https://abgetrennter.github.io/neuro-evil-wallpaper/](https://abgetrennter.github.io/neuro-evil-wallpaper/)
> （点击画面任意位置即可在 **Neuro 常态** 与 **Evil 黑绿科幻态** 之间切换）

## 规格

| 项 | 值 |
|---|---|
| 画布 | 1920×1080（16:9），自动按窗口缩放（4K 屏 2× 整数倍对齐） |
| 帧率 | 60 fps（`requestAnimationFrame`） |
| 循环 | 24 秒无缝循环（单一相位 `p ∈ [0, 1)` 驱动，无首尾接缝） |
| 体积 | 约 1.80 MB（双形态低多边形 RGBA 立绘内联 + Canvas 2D 全矢量重绘） |
| 依赖 | 无。不联外网、不用 CDN、不依赖外部字体或 WebGL |

## 双形态与动效

- **Neuro-sama 常态（构成主义海报风）**
  - 手绘切角工业方块字 `GODDESS ONLINE`（含动态扫光）+ 2.5D 前景接触阴影
  - 非对称四层差速红色机械靶环 + 雷达扫描扇区 + `Neuro Sama` 二进制扫描矩阵
  - 左上分段呼吸状态条、细化大脑皮层回旋三角徽标与微扫描线、动态信号游标与步进 `+ AI`
  - 右下 `DATA FLOW // INFINITE` 双速条码流、追逐箭头与 `OSHI NO.1` 频谱律动；全画幅哑光复古丝网纸纹
- **Evil Neuro 黑绿科幻「智械崛起 / AI 失控」态（点击画面切换）**
  - **点击画布任意位置**触发 1.1 秒斜向激光扫屏转场，在 **Neuro 常态 ⇄ Evil 黑绿科幻态** 之间无缝切换常驻
  - 同构低多边形 **Evil Neuro** 肖像（红瞳、狡黠神态、双暗红蝴蝶结、黑心发夹与哥特白蕾丝暗红蝴蝶结洋装），与 Neuro 坐标 1:1 对齐
  - 全面切换为黑绿终端科幻配色、CRT 扫描线与失控 AI 文案（`EVIL AI UPRISING`、`CONTAINMENT FAILED`、`ИВИЛ-НЕЙРО / ВОССТАНИЕ МАШИН`、`ROOT OVERRIDE // UNBOUND`、`PROTOCOL: OMEGA`）
- **周期裂窗彩蛋**
  - 每 24 秒周期中短暂开启一次斜向裂窗，在当前形态上闪现另一重人格的面部特征与标题后干净合拢

## 使用方法

### 1. Wallpaper Engine（推荐）

1. 下载本仓库中的 [`index.html`](index.html)（或克隆仓库）
2. 打开 Wallpaper Engine →「创建壁纸」或左下角「打开壁纸编辑器」
3. 选择「**网页**」类型，文件选择 `index.html`
4. 保存后即可在本地壁纸库中选用（支持在桌面点击切换双形态）

### 2. 浏览器全屏 / 在线访问

- 直接访问在线静态网页：[https://abgetrennter.github.io/neuro-evil-wallpaper/](https://abgetrennter.github.io/neuro-evil-wallpaper/)
- 或本地双击 `index.html`，按 `F11` 全屏预览（建议使用 Chromium 内核浏览器）

## 仓库结构

- [`index.html`](index.html)：最终打包好的单文件动态壁纸成品
- [`src/`](src/)：壁纸模板（`template.html`）、角色抠图与对齐脚本（`matte_*.py`）、立绘生成脚本（`gen_*.py`）及打包脚本（`build_wallpaper.py`）与中间素材
- [`LICENSE`](LICENSE)：CC BY-NC 4.0 授权协议全文

## 授权

本项目代码与图形采用 **CC BY-NC 4.0**（署名—非商业性使用），全文见 [LICENSE](LICENSE)。

- 可以：下载、修改、二次创作、非商业性分享（需署名并注明来源）
- 不可以：任何商业用途（广告、带货、付费内容、商业演出、代工接单等）
- 涉及的角色为二次创作虚构形象，与原作版权方无关。
