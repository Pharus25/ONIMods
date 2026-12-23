# AiDupe：由 DeepSeek 当大脑的缺氧小人

| 部分 | 作用 |
|---|---|
| `Mod/` | 缺氧模组，是小人的身体：感知周围、执行决定、显示对话气泡 |
| `dsh-plugin/` | DeepSeek Harness 插件，是小人的大脑：唤醒 DeepSeek，保存记忆和目标 |

小人做完一件事、遇到危险或新的一天开始时，插件会唤醒 DeepSeek。DeepSeek 从游戏判定他当前能做的任务里选一件，寻路和动画仍由游戏完成。呼吸、吃饭、睡觉和红色警报等任务始终由原版处理。没有打开 dsh 时，他就是普通小人。

## 安装

需要 .NET SDK、DeepSeek Harness 桌面版 0.3.x（已用 0.3.0-rc.5 测试）和 DeepSeek API 密钥。桌面版自带运行环境，不需要另装 Node.js。

1. 关闭游戏，编译并安装模组：

   ```powershell
   dotnet build D:\VSRepos\ONIMods\AiDupe\Mod -c Release -p:Deploy=true
   ```

   游戏不在 `D:\SteamLibrary` 时，加上 `-p:ONIManagedDir="...\OxygenNotIncluded_Data\Managed"`。

2. 先打开一次 DeepSeek Harness，在 Settings → Models 填好 DeepSeek API 密钥，然后**完全退出**，包括托盘图标。

3. 安装插件，再重新打开 DeepSeek Harness：

   ```powershell
   & "$env:LOCALAPPDATA\Programs\DeepSeek Harness\resources\runtime\cli\bin\dsh.cmd" plugin --profile desktop add D:\VSRepos\ONIMods\AiDupe\dsh-plugin
   ```

   提示 peerDependencies 的 WARN 可以忽略。卸载时把 `add` 和后面的路径换成 `remove dsh-oni-dupe`。

4. 启动游戏，在模组列表启用 AI Dupe。建议先用存档副本测试。
5. 载入殖民地，选中一个小人，点“设为 AI 小人”。

玩的时候让 DeepSeek Harness 保持打开。dsh 里会出现“缺氧小人 名字”的会话，可以看到他的想法，也可以直接跟他聊天。

### 从 GitHub 安装插件

插件也可以直接从 GitHub 安装，用这条命令代替第 3 步的命令：

```powershell
& "$env:LOCALAPPDATA\Programs\DeepSeek Harness\resources\runtime\cli\bin\dsh.cmd" plugin --profile desktop add "github:Pharus25/ONIMods#path:/AiDupe/dsh-plugin"
```

- 地址必须带 `#path:/AiDupe/dsh-plugin`。只填仓库地址也会显示安装成功，但插件不会启用。
- 这样装的是下载好的副本，仓库更新后要重新运行命令才会更新。开发时请用第 3 步的本地路径，改完代码重启 dsh 就生效。
- 这里只安装 dsh 插件，缺氧模组仍要按第 1 步编译安装。

## 设置

可选。新建 `%USERPROFILE%\.ai-dupe\config.json`，重启 dsh 后生效：

| 字段 | 默认 | 说明 |
|---|---|---|
| `minIntervalSeconds` | 30 | 两次思考至少间隔多少秒 |
| `urgentIntervalSeconds` | 5 | 窒息、受伤时的间隔 |
| `dailyLimit` | 300 | 每天最多思考几次。一次思考可能包含多次模型请求 |
| `sessionTurns` | 40 | 思考多少次后换新会话，记忆会保留 |

小人的记忆在 `%USERPROFILE%\.ai-dupe\dupes\` 下，每个小人一个文件夹。在里面新建 `persona.md` 可以补充他的性格，换新会话时生效。

存档里不会写入任何内容，可以随时停用模组。

## 安全

- 模组只监听本机，端口和令牌每次启动都会更换。
- 小人的会话只有 5 个工具：看周围、选任务、说话、记事和定目标，不能执行命令或读写文件。

## 开发

```powershell
cd D:\VSRepos\ONIMods\AiDupe\dsh-plugin; node --test
```
