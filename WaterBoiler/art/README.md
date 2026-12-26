# 沸水器的贴图

贴图和动作都由这里的脚本画出来，不含游戏原版素材。样子已定稿（2026-12-27），要改先问用户。需要 Python（numpy、scipy、Pillow）。

```powershell
python pack.py            # 重画并打包到 ../Mod Configs/anim/assets/water_boiler/
python pack.py --preview  # 只重画 preview/ 里的预览图
```

- `design.py`：每个部件的样子，颜色和位置都在开头。
- `motion.py`：每个动作的每一帧，动作名要和 `Boiler.cs` 里播放的一致。
- `ink.py`：画笔（描边、阴影、划痕）。

200 单位是一格，y 向下，地面在 y=0。

水位表（`meter`）画在机身后面，从玻璃窗的洞里透出来。水只用灰白色，颜色由游戏按液体种类染。只要有水，至少显示到 35%（`Boiler.cs` 的 `MinVisibleLevel`），这样工作时的气泡总在水里。

安装时把 `Mod Configs` 里的 `anim` 文件夹和 `WaterBoiler.dll` 一起放进模组目录，少了它建筑没有贴图。
