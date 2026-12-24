# R0-B · 一枚纽扣电池供电的蓝牙防丢板

[English overview](04_Docs/English.md)

我是 Kenobi，一名学生。我经常担心把书包落在教室，就试着做了一块能放进书包夹层的小板。板上用一颗 **nRF52832** 定时发出低功耗蓝牙广播，背面装 **CR2032**。自己在附近时，可以用手机扫描。离开蓝牙范围后，实验固件可以配合第三方客户端查询已有的位置报告。

**[看原理图](01_Hardware/Schematic.png) · [下载制板文件](01_Hardware/Gerber_R0-B.zip) · [查物料](02_BOM/说明.md) · [接线与烧录](04_Docs/装配与烧录.md) · [排查问题](04_Docs/问题与解决.md)**

<table>
<tr>
<td width="34%" align="center"><a href="04_Docs/images/R0-B-photo.jpg"><img src="04_Docs/images/R0-B-photo.jpg" width="100%" alt="早期五焊盘样板，经修整的实拍图"></a></td>
<td width="66%" align="center"><a href="01_Hardware/SWD.png"><img src="01_Hardware/SWD.png" width="100%" alt="当前四焊盘版 SWD 接线图，点击放大"></a></td>
</tr>
<tr><td align="center">早期五焊盘样板 · 实拍修整图</td><td align="center"><b>当前开源版 · 按这张四焊盘图接线</b></td></tr>
</table>

> **复刻前先看版本。** 早期样板已有蓝牙接收和 K3 运行记录。这次公开的是重新布局的四焊盘 PCB。新版已完成设计文件核对和固件离线测试，独立冷启动、续航和天线表现还要等新板实测。建议先做一块。

## 从一块空板到手机收到信号

| 想做什么 | 需要的资料 | 这一步看什么 |
| --- | --- | --- |
| 查看或修改电路 | [嘉立创 EDA 专业版工程](01_Hardware/R0-B.epro2) · [网表](01_Hardware/Schematic_Protel2.net) | 双层板，裸板约 25.53 × 18.03 mm。电池会伸出短边 |
| 制板和备料 | [Gerber 与钻孔](01_Hardware/Gerber_R0-B.zip) · [Excel 采购表](02_BOM/R0-B_BOM.xlsx) · [贴片坐标](02_BOM/CPL_EDA_mm.csv) | 正面 18 个安装位，背面 1 个电池扣。电池另购。下单前复核 BT1 和 C3 |
| 验证硬件 | [接线图](01_Hardware/SWD.png) · [装配与烧录](04_Docs/装配与烧录.md) · [测试 BIN](03_Firmware/prebuilt/test.bin) | 用 CMSIS-DAP 或 ST-Link 先备份。测试固件无需账号，手机搜索 `R0-BLE-TEST` |
| 试用查找功能 | [本机生成脚本](03_Firmware/provision.py) · [安卓导入步骤](04_Docs/装配与烧录.md) | 为每块板单独生成固件与导入包。核对报告来源和时间 |
| 反馈测试结果 | [早期样板实测](04_Docs/蓝牙实测.md) · [验证进度](04_Docs/验证记录.md) · [复刻反馈](CONTRIBUTING.md) | 记录供电、距离、朝向、接收机和观察时长 |

**参考复刻成本约 10 元／块**，沿用项目预估。实际金额随采购数量、替代料和打样优惠变化，请按自己的订单核算。

### 先在电脑上编译

Windows 下安装 Python 3.12 和 Arm GNU Toolchain 14.2.Rel1。打开仓库根目录的 PowerShell，确保 `arm-none-eabi-gcc` 可用，或按[工具安装说明](04_Docs/装配与烧录.md)指定目录。

```powershell
cd 03_Firmware
python build.py
Get-FileHash .\build\standalone\test\test.bin
Get-FileHash .\prebuilt\test.bin
```

两份测试镜像的 SHA-256 应一致。以上命令只在电脑上构建。第一次写板请先读[接线与备份步骤](04_Docs/装配与烧录.md)，尤其要区分空白芯片与有引导程序的旧板。

## 为什么改了天线走线

上一条视频里，有人问我，天线前面这段线为什么绕这么远？我把图放到同一比例，单独量了 L1 到 C11 的走线。旧版约 **9.73 mm**，把两个焊盘正对后只剩 **1.38 mm**。谢谢大家提醒我回头看这段布局。

![两版 L1 到 C11 的走线对比](04_Docs/RF-compare.png)

这段线缩短了约 86%。阻抗还要结合实际叠层计算，整机信号要在相同供电、距离和方向下复测。[这里记录了匹配网络、旧版 DRC 报错和处理过程](04_Docs/问题与解决.md)。

## 三个固件怎么选

| 源码 | 用途 | 一轮广播约间隔 | 标识变化 |
| --- | --- | --- | --- |
| [test](03_Firmware/src/test.c) | 通电、广播、复位检查 | 1 秒 | 每次启动生成随机地址和启动标识 |
| [K3](03_Firmware/src/k3.c) | 自有物品查找实验 | 2 秒 | 16 组，每小时切换 |
| [K4](03_Firmware/src/k4.c) | 比较不同切换周期 | 2 秒 | 64 组，每 15 分钟切换 |

K3、K4 都在 16 小时后重复，重新上电从第一组开始。同一套数据在手机上导入一次即可。更快切换标识不保证地图更新更快，有限轮换表也无法提供持续匿名性。

**如何判断位置是否更新？** 手机显示“在附近”说明本机扫到了蓝牙。查找实验依赖附近参与设备接收广播并上传报告，再由自己的客户端查询。看位置时请同时看来源和报告时间。板上没有卫星定位、蜂窝网络或 UWB，无法保证实时定位，也不能作为官方配件直接加入 iPhone 的“查找”物品列表。

只用于自己的物品或明确获得同意的场景。请离线保管 `private/`、`backups/` 和导入码。公开仓库只附无设备密钥的普通测试程序。

## 一起把下一版做好

如果这些图纸和排查记录帮到了你，欢迎点个 **Star**。我最想知道大家的板子断开调试器后能否稳定跑满 24 小时，以及装上电池和外壳后同一距离的信号变化。欢迎在 Issues 里选择“复刻和实测反馈”，按[模板](.github/ISSUE_TEMPLATE/replication.md)分享脱敏数据，也欢迎提交改进。

原创硬件和文档采用 **CC BY-SA 4.0**，原创软件采用 **MIT**。第三方头文件及工具保留各自条款，详见[授权与署名](LICENSE.md)。感谢 [OpenHaystack](https://github.com/seemoo-lab/openhaystack)、[Macless-Haystack](https://github.com/dchristl/macless-haystack) 和 [OpenTagViewer](https://github.com/wanderdev0/OpenTagViewer)。
