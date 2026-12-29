# dsh-oni-dupe：缺氧小人的大脑

这是 DeepSeek Harness（dsh）插件，让 DeepSeek 成为《缺氧》里一个小人的大脑：她自己决定做什么，会说话、记事和定目标，也能跟你聊天。

**只装这个插件没有效果**，还要在[创意工坊](https://steamcommunity.com/sharedfiles/filedetails/?id=3864308880)订阅缺氧模组**大肥鱼复制人 (DeepSeek Included)**。它长什么样、怎么玩，见[大肥鱼复制人的介绍](https://github.com/Pharus25/ONIMods/tree/main/AIDupe)。

## 安装

需要 DeepSeek Harness 桌面版 0.3.x 或 0.4.x（已用 0.3.0-rc.5 和 0.4.0-rc.1 测试）和 DeepSeek API 密钥。

1. 在 DeepSeek Harness 的插件页按名称安装 `dsh-oni-dupe`，或者完全退出 DeepSeek Harness（包括托盘图标）后运行：

   ```powershell
   & "$env:LOCALAPPDATA\Programs\DeepSeek Harness\resources\runtime\cli\bin\dsh.cmd" plugin --profile desktop add dsh-oni-dupe
   ```

   提示 peerDependencies 的 WARN 可以忽略。

2. 重新打开 DeepSeek Harness，玩的时候让它保持打开。
3. 在游戏的模组列表启用“大肥鱼复制人 (DeepSeek Included)”，开始新殖民地，或者载入旧存档后从打印舱呼叫她。

## 会用到什么

- 她思考时会使用你的 DeepSeek API，按你的账号计费。默认每天最多思考 300 次，可以在游戏的模组选项里改。
- 她的记忆存在 `%USERPROFILE%\.ai-dupe\`，卸载插件不会删掉。
- 小人的会话只有 6 个工具：看周围、选任务、休息、说话、记事和定目标，不能执行命令或读写文件。

## 许可

玩家自制，与 DeepSeek 和 Klei 官方无关。

本插件用 [MIT 许可证](LICENSE)，不包括缺氧模组和美术。
