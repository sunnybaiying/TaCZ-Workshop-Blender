# TaCZ 工坊 · TaCZ Workshop for Blender

在 Blender 里制作 Minecraft 枪械动画。把绑定好的模型添加到 3D 游标，用随枪移动的控制面板给滑套、枪机、弹匣和镜盖插帧。支持同一场景中的多个副本分别换肤。

**仓库提供插件源码和本地构建工具。** 不含第三方模型、贴图或预构建的资产包。GitHub 的 Download ZIP 是源码包，需要先按下方步骤构建。

## 功能

| 型号 | 主要控制 |
| --- | --- |
| 永恒 .50 Z | 滑套、击锤、空挂联动、四种弹匣 |
| 格洛克 17 | 滑套与枪管联动、标准和加长弹匣 |
| AK-47 | 8 款贴图、枪机、保险 |
| M4A1-S | 9 款贴图、拉机柄与枪机联动、消音器 |
| 精密国际 AWM | 抬栓、后拉、完整拉栓、整套往返、前后镜盖和两脚架 |
| HK-416A5 | KS 枪托、Coyote 红点、四种弹匣、快慢机和防尘盖 |

独立配件包括斥候 4–10× 光学瞄具、Coyote 红点瞄具、KS 战术枪托、M4A1-S 消音器和 AWM 两脚架。斥候前后镜盖默认打开，可以分别插帧。另可单独添加弹匣、整弹、弹壳和弹头。

## 本地构建

已在 Windows、Python 3.10 和 Blender 5.3.1 上测试。构建脚本使用 Python 标准库和 Blender 自带的 Python，面板文字使用 Windows 字体 `C:/Windows/Fonts/msyhbd.ttc`。

准备自己有权使用的两份原始文件，无需解压。已测试的版本如下。

- TaCZ NeoForge 1.21.1，1.2.0-hotfix2（JAR）
- MCS2 Gunpack 1.0.4，AWP tacz1.1.4 hotfix3（ZIP）

在仓库根目录打开 PowerShell，把示例路径替换为实际文件路径。

```powershell
python build.py --blender "C:\Blender\blender.exe" --tacz "D:\Packs\tacz.jar" --mcs2 "D:\Packs\mcs2.zip" --test
```

构建过程按 [inputs.json](inputs.json) 读取资源，在临时目录生成六个绑定工程、拆分配件并打包。若提示找不到压缩包内的文件，请检查资源版本和目录层级。`--test` 会追加 43 个资产，检查贴图切换、镜盖、驱动器和保存后重新加载。

安装文件生成在 `dist/TaCZ_Workshop_1.2.0.zip`。再次成功构建会替换该文件。

## 使用

1. 在 Blender 偏好设置的插件菜单选择「从磁盘安装」，选生成的 ZIP 并启用 TaCZ 工坊。
2. 在 3D 视图按 **N → TaCZ**，点击型号添加模型。若只显示灰色，点击「原色预览」。
3. 在姿态模式选中滑块，按 **G** 拖动，**Alt G** 复位，**I** 插帧。青色圆环控制整枪，面板不参与渲染。
4. 选中枪身或骨架，在「贴图/模型控制」切换贴图和弹匣款式。备用弹匣默认隐藏，可单独控制插拔和位置。
5. 在「独立配件」或「弹匣与弹药」中添加独立对象。使用「选中总控」移动整个配件。

## 界面语言

插件界面与模型内容跟随 Blender 的界面语言：简体中文显示原文，Русский 显示俄语，其余语言（包括 English）显示英语。翻译表位于 [tacz_workshop/i18n.py](tacz_workshop/i18n.py)，以原始中文作为消息 ID。打包时会为技能表、骨骼、集合、材质、节点标签和自定义属性生成独立的 `assets/zh`、`assets/en`、`assets/ru` 资产副本，插件按当前界面语言加载对应副本，原始中文资产保持不变。

## 源码与资源

- [tacz_workshop](tacz_workshop) 包含 Blender 侧栏、操作符和资产目录。
- [rigs](rigs) 包含各型号的几何转换、材质、绑定和控制面板脚本。
- [bake.py](bake.py) 生成中文资产库，[localize.py](localize.py) 生成英文和俄文资产副本，[pack.py](pack.py) 打包，[test.py](test.py) 在三种语言下执行 Blender 集成测试。请通过根目录的 build.py 调用这些脚本。

本项目为非官方社区工具。仓库源码采用 [GPL-3.0](LICENSE)。TaCZ、MCS2 等第三方资源由各自作者提供，本项目不授予其再分发权。请勿直接提交原始资源包或本地生成的含资源安装包。

由GPT-6.3Astra协作完成
