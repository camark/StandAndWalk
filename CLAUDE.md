# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概览

“起来走走”是一个中文 Windows 桌面久坐提醒：默认每 45 分钟弹出 Canvas 绘制的走路卡通小人。支持 15/30/45/60 分钟间隔、暂停、单次延后 5 分钟和最小化桌面倒计时条。

运行时仅使用 Python 3.10+ 标准库（Tkinter、`ctypes`、`winreg`）；PyInstaller 只用于构建。目标平台是 64 位 Windows 10/11，不是 Web 或系统托盘服务。

## 常用命令

在仓库根目录运行；除特别说明外使用 Windows Python。

```bash
# 启动主程序 / 立即预览提醒
python walk_reminder.py
python walk_reminder.py --test
python walk_reminder.py --minutes 30

# 全部单元测试 / 单个测试
python -m unittest -v
python -m unittest -v test_walk_reminder.ReminderClockTests.test_pause_preserves_remaining_time

# 语法检查
python -m py_compile walk_reminder.py test_walk_reminder.py

# 真实 Tk 窗口上的交互验收，完成后自动退出
python walk_reminder.py --smoke-test
```

`--smoke-test` 会显示并操作窗口，覆盖提醒创建、动画路径、延后提醒、暂停/继续、间隔切换、最小化/恢复和开机自动运行选项。它不是无界面单元测试；应在交互式 Windows 桌面会话中运行，先关闭正常运行的程序实例。成功时退出码为 0，并输出 `SMOKE OK`。

没有配置独立的 linter、formatter、依赖锁定文件或 CI。构建工具仅在需要时安装：

```bash
python -m pip install pyinstaller
```

### 构建绿色版 exe

在 Windows `cmd.exe` 中运行：

```bat
build_exe.bat
```

该脚本覆盖 `dist/起来走走.exe`，中间文件和 spec 写入被 Git 忽略的 `build/`。使用绝对图标路径；不要省略 `--icon` 参数中的完整 `app.ico` 路径。

修改源码后，如需交付绿色版，必须重新构建并验收**打包后的 exe**，不能只运行源码测试：

```bash
"dist/起来走走.exe" --smoke-test
```

此命令将控制台附加到 GUI 程序以读取验收输出。普通双击 `dist/起来走走.exe` 不需要 Python，默认从 45 分钟开始计时。exe 没有商业代码签名。

## 架构与状态流

核心实现集中在 `walk_reminder.py`，分为三层：

- **`ReminderClock`**：与 Tk 无关的单调时钟倒计时。`tick()` 根据实际流逝时间扣减，到零只触发一次；暂停保留剩余整秒。单元测试通过 patch `walk_reminder.time.monotonic` 控制时间，因此修改计时时不要用 `datetime.now()` 或墙钟替代它。
- **`Walker`**：纯 Tk Canvas 矢量人物，每帧重画，没有图片帧、精灵资源或动画依赖。动作由 `time.monotonic()` 计算，`WalkReminder.walker_x()` 决定走入、停留和离开的路径；它不是实时桌面宠物，只出现在应用窗口内。
- **`WalkReminder`**：唯一的界面与流程协调器，拥有主窗口、提醒 `Toplevel` 和最小化小条。`_tick()` 通过 `root.after(80, ...)` 同时推进计时和动画；Tk 回调都留在主线程。

### 必须保持的提醒行为

- 到时间后停止倒计时，提醒窗口最多保留 120 秒，然后自动开始下一轮。
- “我走完啦”立即关闭提醒并恢复所选间隔。
- “5 分钟后再提醒”和关闭提醒窗口都调用 `snooze()`：本轮只倒数 5 分钟，但保留用户所选间隔供之后恢复；不要把 5 分钟误存为长期间隔。
- 修改间隔会重新开始本轮计时。
- 最小化不是退出：主窗口隐藏并显示桌面倒计时小条；单击小条恢复，右键菜单可暂停或退出。主窗口右上角 × 才完全退出。
- 提醒与主窗口共享 `topmost_enabled`；提示音使用 Windows `MessageBeep`，没有额外音频文件。
- 主窗口的“开机启动”默认关闭，通过 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` 的 `WalkReminder` 值开关；打包版记录 `sys.executable`，源码版记录 `pythonw.exe` 和脚本绝对路径。程序移动后再次启动会更新已有启动命令；不要改成需要管理员权限的全局启动项。交互验收必须 mock 注册表写入。

### Windows 与打包边界

`main()` 负责单实例互斥体、DPI 初始化和 Tk scaling。**DPI 设置必须发生在 `tk.Tk()` 之前。** `acquire_single_instance()` 在 PyInstaller frozen 子进程中跳过本地检查，避免把打包启动器父子进程误判为重复实例；改变启动流程时保留这一区分。

除命令行开关外，打包程序支持两个测试环境变量，用于绕过部分启动器不传递参数的情况：

```bash
WALK_REMINDER_PREVIEW=1 dist/起来走走.exe
WALK_REMINDER_SMOKE_TEST=1 dist/起来走走.exe
```

实际在 Bash 中运行打包程序验收时，可分别使用 `WALK_REMINDER_PREVIEW=1` 或 `WALK_REMINDER_SMOKE_TEST=1` 作为命令前缀。验收完成应退出；仅启动正常程序不会自动关闭。

## 测试范围

- `test_walk_reminder.py`：倒计时、边界到零、暂停/继续、重置、长时间休眠、非法间隔参数，以及模拟注册表的开机自动运行读写。
- `run_smoke_test()`：真实 Tk 交互验收，并检查人物移动路径和开机自动运行选项的点击路径。
- `launch.vbs` 只是使用 `pyw.exe`/`pythonw.exe` 的源码启动器，不参与 exe 运行。
- `dist/起来走走.exe` 是被 Git 跟踪的交付产物；`build/`、`__pycache__/` 和临时预览截图不提交。
