# 大肥鱼复制人 (DeepSeek Included)

**缺氧，但不缺大肥鱼。**

<p align="center">
  <img src="art/preview/idle.gif" alt="待机" width="200">
  <img src="art/preview/walk.gif" alt="走路" width="200">
  <img src="art/preview/run.gif" alt="跑步" width="200">
</p>

给《缺氧》的殖民地加一个由 DeepSeek 当大脑的小人，默认叫大肥鱼。她自己决定做什么，会说话、记事、定目标，你也可以在游戏里直接跟她聊天。她长什么样、怎么走路、怎么睡觉，都是专门画的，可以在[动作图鉴](https://pharus25.github.io/ONIMods/)里逐个播放。

## 她会做什么

- **自己选活干**：从你安排的任务里挑一件，也会自己在身边挖矿、收野生作物、收拾东西。
- **造小东西**：想造床、餐桌、梯子、灯和装饰时，会先问你，你同意了才动手。
- **跟你聊天**：打字跟她说话，她用头顶的气泡回答。可以请她做事，她也可能不愿意。
- **出门探索**：闲着时会去迷雾边上逛逛，记得在哪里见过什么。
- **求救**：回不了家时会发通知，等你来救她。
- **记得发生过的事**：记忆跟着存档走，读旧存档时会回到那时候的记忆。

呼吸、吃饭、睡觉和红色警报仍由游戏处理，不用担心她想得太久忘了喘气。

## 安装前先看

- 除了这个模组，还需要 **DeepSeek Harness 桌面版 0.3.x 或 0.4.x** 和它的插件，以及 **DeepSeek API 密钥**。只装模组的话，她只是个普通小人，不会思考和聊天。
- **思考会花钱**：用的是你的 DeepSeek API，按你的账号计费。默认每天最多思考 300 次，可以在[设置](#设置)里改少。
- 建议先用存档的副本试。

## 安装

1. 在[创意工坊](https://steamcommunity.com/sharedfiles/filedetails/?id=3864308880)订阅“大肥鱼复制人 (DeepSeek Included)”，启动游戏，在模组列表里启用它。
2. 打开 DeepSeek Harness，在 Settings → Models 填好 DeepSeek API 密钥。
3. 在 DeepSeek Harness 的插件页按名称安装 `dsh-oni-dupe`，然后完全退出（包括托盘图标），再重新打开。

玩的时候让 DeepSeek Harness 保持打开。模组更新后，也顺便更新一下插件并重启 DeepSeek Harness，免得两边版本对不上。

## 开始玩

- **新殖民地**：除了你选的 3 个小人，她会自己多出来。
- **旧存档，或者她死了**：选中打印舱，点“呼叫 AI 小人”。不占用打印次数。

她到来时会有通知，点一下就能找到她。同一时间只有一个 AI 小人。

- **跟她说话**：选中她，点“说话”，打字后按回车。游戏暂停时也能聊。
- **答复她想造的东西**：点通知，再点“同意”或“不同意”。淡黄色的虚影就是她想造的位置。
- **让她只做你安排的活**：选中打印舱，点“不让她自己找活”，她也不会再出门探索。

她挑活、造东西和探索的详细规则，见[玩法细节](docs/gameplay.md)。

## 设置

在游戏主菜单打开“模组”，点“大肥鱼复制人 (DeepSeek Included)”那一行的“选项”。改完点“好的”就保存，不用重启游戏，对所有存档都有效。

| 选项 | 默认 | 说明 |
|---|---|---|
| 名字 | 大肥鱼 | 最多 12 个字，留空就用默认的。已经在殖民地里的，下次载入存档时改名；在游戏里用别的办法改的名字，读档后会换回来 |
| 气泡大小 | 75% | 头顶的对话气泡相对游戏界面的大小 |
| 每天最多思考几次 | 300 | 按现实中的一天算，写新角色也算一次。一次思考可能包含多次模型请求 |

设置存在 `文档\Klei\OxygenNotIncluded\mods\config\AIDupe\config.json`，重装模组也还在。想[补充她的性格](docs/gameplay.md#记忆和存档)，或者[改思考的间隔](docs/gameplay.md#不常用的设置)，见玩法细节。

## 常见问题

**她不说话，也不回答我**

依次检查：DeepSeek Harness 是不是开着，`dsh-oni-dupe` 装好后有没有重启过它，API 密钥填了没有、余额够不够。如果她说明天再聊，是今天的思考次数用完了。

**没开 DeepSeek Harness 能玩吗**

能。她会像普通小人一样生活，照样有自己的样子和动作，只是不思考也不聊天。

**停用模组后，存档还能用吗**

能载入，她会变成普通小人，个别界面可能显示一个原版角色的头像。

**怎么卸载**

在创意工坊取消订阅模组。插件在完全退出 DeepSeek Harness 后，用 PowerShell 运行这条命令卸载：

```powershell
& "$env:LOCALAPPDATA\Programs\DeepSeek Harness\resources\runtime\cli\bin\dsh.cmd" plugin --profile desktop remove dsh-oni-dupe
```

她的记忆留在 `%USERPROFILE%\.ai-dupe\`，不想要了可以自己删掉。

**安全吗**

模组只监听本机，端口和令牌每次启动都会更换。小人只能看周围、选任务、休息、说话、记事和定目标，不能在你的电脑上执行命令或读写文件。她看到的情况和你跟她说的话会发给 DeepSeek，用来决定她做什么、说什么。

## 更多

- [玩法细节](docs/gameplay.md)：详细规则、记忆和存档、不常用的设置
- [开发](docs/development.md)：自己编译、改代码、发布
- [贴图和动作](art/README.md)：她是怎么画出来的

玩家自制，与 DeepSeek 和 Klei 官方无关。`dsh-plugin/` 用 [MIT 许可证](dsh-plugin/LICENSE)，不包括缺氧模组和美术。游戏里的设置界面用的是 [PLib](https://github.com/peterhaneve/ONIMods)（作者 Peter Han，MIT 许可）。
