# AIDupe 开发

给想自己编译、改代码或发布的人看。只是想玩的话，看 [README](../README.md) 就够了。

| 文件夹 | 内容 |
|---|---|
| `Mod/` | 缺氧模组，是小人的身体：感知周围、执行决定、显示对话气泡 |
| `dsh-plugin/` | DeepSeek Harness 插件，是小人的大脑：唤醒 DeepSeek，保存记忆和目标 |
| `art/` | 贴图和动作，见 [art/README.md](../art/README.md) |

两边通过只监听本机的 HTTP 接口连接。模组把端口和令牌写在 `%USERPROFILE%\.ai-dupe\connection.json`，插件从那里读，所以和模组装在哪个文件夹无关。

下面的命令都在仓库根目录的 PowerShell 里运行。

## 编译并安装模组

需要 .NET SDK 和装好的游戏。先关闭游戏，再运行：

```powershell
dotnet build AIDupe\Mod -c Release -p:Deploy=true
```

- 模组会装到 `文档\Klei\OxygenNotIncluded\mods\Dev\AIDupe`。
- 默认在仓库往上两级的 `SteamLibrary` 里找游戏，例如仓库在 `D:\VSRepos\ONIMods` 时是 `D:\SteamLibrary`。游戏在别处时，加上 `-p:ONIManagedDir="...\OxygenNotIncluded_Data\Managed"`。

## 从本地安装插件

已经用别的办法装过时，先[卸载](../README.md#常见问题)。完全退出 DeepSeek Harness（包括托盘图标），然后运行：

```powershell
& "$env:LOCALAPPDATA\Programs\DeepSeek Harness\resources\runtime\cli\bin\dsh.cmd" plugin --profile desktop add "$PWD\AIDupe\dsh-plugin"
```

改完代码，重启 DeepSeek Harness 就生效。提示 peerDependencies 的 WARN 可以忽略。

## 从 GitHub 安装插件

想试还没发布到 npm 的版本时，把上面命令里 `add` 后面的路径换成 GitHub 地址：

```powershell
& "$env:LOCALAPPDATA\Programs\DeepSeek Harness\resources\runtime\cli\bin\dsh.cmd" plugin --profile desktop add "github:Pharus25/ONIMods#path:/AIDupe/dsh-plugin"
```

- 地址必须带 `#path:/AIDupe/dsh-plugin`。只填仓库地址也会显示安装成功，但插件不会启用。
- 这样装的是下载好的副本，仓库更新后要重新运行命令才会更新。

## 改代码时注意

- 配置界面用的是 [PLib](https://github.com/peterhaneve/ONIMods)（作者 Peter Han，MIT 许可），放在 `Mod/lib/PLib.dll`，安装时一起复制。加一项设置，只要在 `Mod/ModSettings.cs` 里加一个属性，再在用到的地方读 `ModSettings.Current`。
- 给她加新的信息时，只给她能感觉到的，不给精确数字，并说明这只是她身边的情况。不然她走几步看到的变了，就会以为是殖民地变了。

运行插件的测试（需要 Node.js）：

```powershell
Push-Location AIDupe\dsh-plugin; node --test; Pop-Location
```

## 发布

先发布插件，再发布模组，免得玩家订阅了模组却找不到插件。

### 插件（npm）

先改大 `dsh-plugin/package.json` 里的 `version`（第一次发布不用改），同一个版本号不能重复发布。没登录过 npm 时先运行 `npm login`，然后：

```powershell
Push-Location AIDupe\dsh-plugin; npm publish; Pop-Location
```

插件页显示的介绍是 `dsh-plugin/README.md`，会一起发布。

### 模组（创意工坊）

1. 改大 `Mod/Mod Configs/mod_info.yaml` 里的 `version`（第一次发布不用改）。
2. 按[上面的步骤](#编译并安装模组)编译安装，`Dev\AIDupe` 文件夹里的就是要上传的内容。
3. 准备一张工坊封面图，然后上传。
4. 自己订阅一次，停用 `Dev` 里的那份，确认动作、说话和设置都正常。
5. 第一次发布后，把 [README](../README.md) 和[插件的 README](../dsh-plugin/README.md) 里标着“待填”的地方换成工坊链接。插件的 README 改过后，要再发布一次 npm 才会更新。

如果改动需要两边一起更新，在工坊的更新说明里提醒玩家也更新插件：工坊的模组会自动更新，插件不一定会。
