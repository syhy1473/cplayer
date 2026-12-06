# 纯净播放器

一个只有三件事的本地音乐播放器：**封面、歌词、进度条**。没有频谱、没有花哨动画、没有联网。

![界面](shots/14_exe_grab.png)

## 直接用（不用装 Python）

```
dist\纯净播放器\纯净播放器.exe
```

双击即可，**没有黑色命令行窗口**。整个 `纯净播放器` 文件夹一起拷到别处也能用（可以把 exe 发送快捷方式到桌面）。

## 从源码运行

```bat
cd C:\fullmusic\Player
python main.py
```

需要 Python 3.9+、PySide6、mutagen（已在本机装好）。

也可以直接把文件或文件夹拖进来，或者：

```bat
python main.py "D:\音乐\某首歌.flac"
```

## 能做什么

| 功能 | 说明 |
| --- | --- |
| 封面 | 优先读内嵌封面（MP3 的 APIC、FLAC 的 picture、M4A 的 covr）；没有就找同目录的 `cover.jpg` / `folder.jpg` / `front.jpg` / `album.jpg` / `artwork.jpg`；再没有就显示占位图 |
| 歌词 | 优先读内嵌歌词（MP3 的 USLT、FLAC 的 LYRICS/UNSYNCEDLYRICS/SYNCEDLYRICS、M4A 的 ©lyr）；没有就找同名 `.lrc` / `.txt`。有时间轴就逐行高亮并自动居中滚动，没有时间轴就整段居中显示 |
| 进度条 | 点击轨道任意位置直接跳转，也可以按住拖动；显示当前时间 / 总时长 |
| 播放列表 | 拖入文件或文件夹，双击播放，右键可以移除或在资源管理器中定位 |
| 格式 | FLAC、MP3，顺带支持 M4A、OGG、WAV、AAC、OPUS |
| 伪装扩展名 | 文件名写的是 FLAC、实际是 MP3 也能正常播放，列表里会用黄点提示"扩展名是 FLAC，实际内容是 MP3" |

## 快捷键

| 按键 | 作用 |
| --- | --- |
| 空格 | 播放 / 暂停 |
| Ctrl + ← / → | 上一首 / 下一首 |
| Ctrl + O | 添加文件 |
| Ctrl + Shift + O | 添加文件夹 |
| ↑ / ↓ | 音量 ±5 |

## 目录结构

```
Player/
├─ main.py                 入口（--selftest 自检 / --grab-to= 截图 / --log-to= 写日志）
├─ Player.spec             PyInstaller 打包配置
├─ icon.ico / icon.png     图标
├─ app/
│  ├─ media.py             格式探测、标签/封面/歌词读取
│  ├─ lyrics.py            LRC 解析与当前行定位
│  ├─ library.py           后台线程读取文件，不卡界面
│  └─ ui/
│     ├─ main_window.py    主窗口与播放控制
│     ├─ widgets.py        封面控件、歌词控件
│     ├─ playlist.py       播放列表条目绘制
│     ├─ slider.py         可点击跳转的进度条
│     └─ theme.py          深色样式表
├─ dist/纯净播放器/         打包好的程序
├─ music_test/             演示 / 自检用的样本（可以直接删）
└─ shots/                  截图
```

## 重新打包

```bat
cd C:\fullmusic\Player
python -m PyInstaller --noconfirm Player.spec
```

产物在 `dist\纯净播放器\`。用的是 onedir 形式而不是单文件：单文件版每次启动都要把自己解压到系统临时目录，既慢又会受 TEMP 目录权限影响，onedir 直接跑，干净利落。

## 几点说明

- 解码交给系统自带的 Qt Multimedia（FFmpeg 后端），所以播放能力取决于本机的 FFmpeg 组件；本机已自带，无需另装。
- 列表不写盘，重开程序是空的——"纯净"的意思就是不留下任何东西。
- 自检：`python main.py --selftest`，会把 `music_test/` 里每首歌的实际格式、封面、歌词情况打出来；打包后的 exe 同样支持 `纯净播放器.exe --selftest --log-to=日志路径`。
