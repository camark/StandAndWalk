# 起来走走 · StandAndWalk

一个温暖的 Windows 桌面久坐提醒。默认每 45 分钟，卡通小人会迈步走进提醒窗口，提示你起身活动。

## 直接使用（绿色版）

下载 **`dist/起来走走.exe`**，双击运行即可。单文件约 11 MB，不需要安装 Python，也不需要安装依赖。

- 默认 45 分钟提醒一次，可切换为 15、30、45、60 分钟。
- 小人从左边走入，短暂停留后向右边走去。
- **“我走完啦，重新计时”**：开始下一轮；不操作也会在 2 分钟后自动重新计时。
- **“5 分钟后再提醒”**：只延后一次，之后恢复原来的间隔。
- 主窗口底部 **“预览提醒”**：不用等待，立即查看卡通小人。
- **最小化**后，屏幕右下角保留小倒计时条；单击恢复，右键可暂停或退出。
- 主窗口右上角 **×** 为完全退出；退出后不会再提醒。
- 提示音遵循 Windows 系统声音设置，可取消勾选“提示音”。
- 同一个用户只运行一个实例，避免重复弹出多个提醒。

> 成品适用于 64 位 Windows 10/11。exe 没有商业代码签名，如果 SmartScreen 首次提示，请核对来源后选择“更多信息”→“仍要运行”。

### 开机自动启动（可选）

按 `Win + R`，输入 `shell:startup`，将 `起来走走.exe` 的快捷方式放进打开的“启动”文件夹即可。

## 从源码运行

需要 Python 3.10 或更新版本，只使用 Python 标准库。

```bash
python walk_reminder.py
```

也可以双击 `launch.vbs`，不显示黑色命令行窗口。

- `python walk_reminder.py --test`：立即预览提醒。
- `python walk_reminder.py --minutes 30`：使用 30 分钟提醒间隔。

## 构建与测试

```bash
python -m pip install pyinstaller
build_exe.bat
python -m unittest -v
python walk_reminder.py --smoke-test
```

`--smoke-test` 会在真实 Tk 窗口上自动验收主要交互并退出，包括提醒创建、动画路径、稍后提醒、暂停继续、间隔切换、最小化和恢复。

## 文件

- `dist/起来走走.exe`：可直接运行的绿色单文件成品
- `walk_reminder.py`：程序、卡通动画和计时逻辑
- `app.ico`：应用图标
- `build_exe.bat`：一键打包脚本
- `launch.vbs`：源码的无控制台窗口启动器
- `test_walk_reminder.py`：计时逻辑测试
