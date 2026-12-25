# AiDupe：由 DeepSeek 当大脑的缺氧小人

| 部分 | 作用 |
|---|---|
| `Mod/` | 缺氧模组，是小人的身体：感知周围、执行决定、显示对话气泡 |
| `dsh-plugin/` | DeepSeek Harness 插件，是小人的大脑：唤醒 DeepSeek，保存记忆和目标 |

小人做完一件事、遇到危险或新的一天开始时，插件会唤醒 DeepSeek。DeepSeek 从游戏判定他当前能做的任务里选一件，寻路和动画仍由游戏完成。呼吸、吃饭、睡觉和红色警报等任务始终由原版处理。没有打开 dsh 时，他就是普通小人。

一直没事做时，每过半个周期（游戏里 300 秒）也会唤醒一次，他可能自言自语或想想目标。每次闲下来最多 3 次，做过别的事后重新算。

## 他怎么来

- **新殖民地**：除了你选的 3 个小人，还会多出一个 AI 小人。
- **旧存档，或者他死了**：选中打印舱，点“呼叫 AI 小人”。这不占用打印次数，也不影响倒计时。
- 同一时间只有一个 AI 小人，他活着时没有呼叫按钮。每次来的都是新的人，不会继承上一个人的记忆。

他的名字、简介和性格由 DeepSeek 提前写好，用掉一个再写下一个。还没写好时会用内置角色。特质和技能由游戏随机。

每次来的人长相都一样，是专门画的蓝发鲸鱼女仆，有自己的动作、表情和头像。穿氧气服、喷气服、铅服和氧气面罩时也有专门画的样子；穿其他太空服（例如别的模组加的）时，会暂时显示原版小人的样子。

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
5. 开始新殖民地，或者载入旧存档后从打印舱呼叫他。他到来时会有通知，点一下就能找到他。

他和同伴聊得开心时会抱一抱，差不多同时干完活时会击掌或碰拳，同伴也会一起做。这些不需要打开 DeepSeek Harness，也不影响双方的数值。

玩的时候让 DeepSeek Harness 保持打开。dsh 里会出现“缺氧小人 名字”的会话，可以看到他的想法，也可以直接跟他聊天。“缺氧小人 新角色”是在写下一个人。

### 在游戏里跟他说话

选中他，点“说话”，打字后按回车。他头顶先出现“……”，一般几秒后用气泡回答，输入框里也会显示。可以接着说下一句，按 Esc 或点别处关闭。游戏暂停时也能聊。

- 在他眼里，你是打印舱里传来的声音。
- 可以请他做事，但只能是他当时能做的任务，例如已经标记的挖掘、已经放好的蓝图。他也可能不愿意。
- 你说话时，他可以放下手里的活，换成你说的那件，不管哪件更优先。平时他自己挑活，仍然按你设的优先级。
- 可以叫他停下休息。他愿意的话会放下手里的活，歇 30 到 600 秒（游戏时间），再叫他干活就提前结束。歇着时照样吃饭、睡觉、躲避危险，红色警报时照常干活。
- 说话不受思考间隔限制，但算进每天的思考次数。次数用完时他会说明天再聊。
- 没有打开 DeepSeek Harness 时，输入框下面会提示，打好的字会留着。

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
| `minIntervalSeconds` | 30 | 两次思考至少间隔多少秒，你跟他说话时不用等 |
| `urgentIntervalSeconds` | 5 | 窒息、受伤时的间隔 |
| `dailyLimit` | 300 | 每天最多思考几次，写新角色也算一次。一次思考可能包含多次模型请求 |
| `sessionTurns` | 40 | 思考多少次后换新会话，记忆会保留 |

小人的记忆在 `%USERPROFILE%\.ai-dupe\dupes\` 下，每个小人一个文件夹，`character.json` 是他的角色。在里面新建 `persona.md` 可以补充他的性格，换新会话时生效。

记忆跟着存档走：每次存档（包括自动存档）都会备份他的记忆和目标，读档时换回那一刻的，并换一个新会话，没存档的事他就不记得了。

- 备份在他文件夹的 `saves` 里。删掉以后，读对应的存档时记忆保持原样。
- 加入这个功能之前的存档没有备份，读档时记忆也保持原样，重新存一次就好。
- 你直接在 dsh 里跟他聊的内容，要等他下次思考后才算新内容。刚存完档就去聊、聊完马上读档，他可能还记得。

存档里只会在他身上加两个标签，用来在读档后认出他和找到他的记忆备份。他的编号借用自一个原版角色，所以停用模组后存档仍能载入，他会变成普通小人。个别界面可能显示那个原版角色的头像。

从 0.1.0 升级后，以前用按钮设置的 AI 小人会恢复成普通小人，请从打印舱重新呼叫。

## 安全

- 模组只监听本机，端口和令牌每次启动都会更换。
- 小人的会话只有 6 个工具：看周围、选任务、休息、说话、记事和定目标，不能执行命令或读写文件。写新角色的会话只能交出角色。

## 开发

AI 小人的贴图和动作怎么画、还差哪些、怎么测试，见 [art/README.md](art/README.md)。

```powershell
cd D:\VSRepos\ONIMods\AiDupe\dsh-plugin; node --test
```
