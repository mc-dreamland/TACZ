# TACZ Paper

## 网易客户端桥接

网易玩家使用本项目对应的行为包和资源包。服务端通过兼容的
`ProtocolSupportCustomPacket` API 收发 `TaczBridgeC2S` / `TaczBridgeS2C` 事件，
命名空间为 `TACZ`。该插件及其支持网易自定义包的 Floodgate/Geyser 环境须已正常运行。
Java 玩家继续使用原来的 `tacz:paper` 通道。

手动构建可从 Maven 本地仓库读取兼容版本的 `ProtocolSupportCustomPacket`；
这是 `compileOnly` 依赖，不会被打进 TACZ 插件。不要使用仓库中基于旧 `Connection` API 的源码版本替代它。

同时更新 Paper 插件和网易行为包后重新进服。客户端会自动发起握手，接收并校验服务端枪械目录，
服务端日志出现 `TACZ bridge ready: 玩家名 (NetEase)` 且 `/tacz status` 显示已就绪后，
再执行 `/tacz give 玩家名 gun bujidao:ar_01`。无需删除发枪命令的就绪检查。

网易端复用已有枪械模型、HUD、声音及动作资源，枪械身份、弹药、射速、换弹和伤害由 Paper 决定。
服务端新增型号仍须在网易资源包中有对应资源。网易改装键 Z 和 `/tacz refit`、工作台及弹药箱
使用可由 Geyser 显示的原版容器菜单，所有交易仍经过原有权限、会话令牌及物品校验。
弹药箱菜单左键取出、右键存入，普通点击操作 64 发，Shift 点击最多操作 4096 发。

桥接验证：在 `paper/` 运行 `test build`；在网易项目运行
`python -B tests/test_paper_protocol.py`。将 `TACZ_PAPER_GUNPACK` 指向
`paper/build/generated/pack/default-pack.zip`，将 `TACZ_PAPER_WIRE_FIXTURE` 指向
`paper/build/netease-wire-fixture.json`，可额外验证真实枪包和 Java 生成的握手消息。
这些自动检查不能替代实际客户端的渲染、输入和混合战斗联调。

本模块为 **Paper 1.21.11 / Java 21** 提供 TACZ 服务端逻辑。客户端使用本仓库构建的 **NeoForge 1.21.10 MOD / Java 21**。1.21.10 客户端连接 1.21.11 服务端仍需额外配置兼容的原版协议转换方案；TACZ 桥接不负责原版版本转换。TACZ 动作和菜单通过 `tacz:paper` Plugin Message 通道传输，桥接协议为 5。

## 支持范围

当前内置资源已替换为 BJD 的 10 把枪和 4 个专用瞄具，保留 TACZ 公共弹药与配件。枪械使用 `bujidao:` 命名空间；旧枪不再注册。初始数值、特殊效果和现有服务器目录替换步骤见 [BJD 枪包说明](../docs/bjd-gunpack.md)。构建额外生成 `build/distributions/tacz-paper-bjd-config.zip`，可用于替换插件的五类目录配置。

- 首次启动导出仓库默认枪包，之后从独立目录读取枪械、弹药、配件、兼容标签和工作台配方，支持多级子目录与新增物品 ID。弹药箱容量在 `config.yml` 配置。
- 服务端处理开火、弹药扣除、射速、拔枪、换弹、拉栓、射击模式、瞄准、热量、近战及配件参数。
- 逐 tick 弹道支持遮挡、实体穿透、距离伤害、头部/躯干/腿部判定、穿甲、燃烧和爆炸；伤害进入 Bukkit 事件。
- 客户端接入现有枪模、第一/第三人称渲染、背包和掉落物渲染、HUD、动画及声音。子弹模型、曳光和默认包拖尾由客户端复用原 MOD 渲染；Paper 继续逐 tick 计算弹道、碰撞和伤害。
- 命中方块显示弹孔、材质碎屑和声音；命中实体接入原 MOD 的准星、爆头/击杀音效及受击反馈。爆炸效果由服务端触发，不额外生成弹孔。
- 工作台由 `/tacz workbench` 打开原 MOD 的 `GunSmithTableScreen`，包含分类、枪包/名称/手持兼容筛选、模型预览、材料数量和制作，不绑定或注册方块。改装按键 Z 和 `/tacz refit` 使用原 MOD 的枪械改装界面，保留枪械预览、配件槽、属性展示和可编辑激光颜色；弹药箱支持命令和右键，使用与原生工作台一致风格的专用存取界面。

外部配置沿用 TACZ 参数格式，但不直接导入任意第三方枪包 ZIP、执行任意服务端 Lua 或注册自定义方块、靶子矿车。默认枪包使用的服务端脚本行为由 Java 状态机实现，新增型号需使用已支持的机制。模型、贴图、动画、音效和显示资源仍由客户端枪包提供，服务器同步参数与物品索引；新增资源时也要更新客户端资源。Paper 不提供 Forge/KubeJS 的服务端事件及接口。

命中使用服务端简化部位体积：直立/潜行根据实体当前包围盒和眼睛位置生成；玩家趴下、游泳、鞘翅和激流姿态按身体朝向生成横向体积，游泳和飞行分别处理原点偏移。手臂归入躯干，不跟随手部动画。该模型不包含精确动画骨骼、Forge multipart 和历史命中补偿，姿态过渡与特殊生物模型仍可能有视觉偏差。爆炸使用径向伤害及 Bukkit 爆炸事件，方块破坏算法与原 MOD 不完全相同。

## 构建

两个模块各自使用自己的 Gradle Wrapper（根目录 8.14.3，Paper 9.2.0），分别管理 ModDevGradle 和 paperweight 的构建环境。根目录的 `build` 已通过 `buildPaper` 任务调用插件 Wrapper，一次构建会生成 MOD、插件和插件默认配置 ZIP。IDEA 重新加载根 Gradle 项目后，运行右侧面板根项目的 `build` 即可一起构建；插件代码需要独立导入时，仍可链接 `paper/settings.gradle.kts`。

MOD 与插件：在仓库根目录使用 Java 21：

```powershell
.\gradlew.bat test build
```

客户端的 Controllable 与 Framework 兼容 API 通过 `gradle.properties` 中固定的文件 ID 从 Curse Maven 解析，均为 `compileOnly`；无需向 `libs/` 添加旧的 1.21.10 副本。

只构建 MOD 时运行 `./gradlew build -x buildPaper`；只构建插件可在根目录运行 `./gradlew buildPaper`。根目录的 `--offline`、`--rerun-tasks` 和 `-x test` 会透传到插件构建，插件失败也会使根构建失败。IDEA 的“构建项目 / Ctrl+F9”主要编译代码，打包 JAR 请运行 Gradle 的 `build`。

插件也可以在 `paper/` 目录独立构建，使用 Java 21：

```powershell
.\gradlew.bat test build
```

Linux/macOS 对应使用 `sh ./gradlew`。构建产物分别位于根目录 `build/libs/` 和 `paper/build/libs/`；客户端部署 `tacz-1.21.10-neoforge-1.1.8+neoforge.1.21.10.hotfix2.jar`，该 JAR 已包含内嵌依赖，不要部署 sources JAR 或旧 Forge 构建产物。

Paper 使用 [paperweight-userdev](https://docs.papermc.io/paper/dev/userdev/) 的 1.21.11 dev bundle，可直接引用 Paper API、CraftBukkit、Mojang 映射 NMS，产物标记为 `MOJANG_PRODUCTION`。当前逻辑主要使用 Paper API。

## 部署和首次使用

1. 将 `tacz-paper-*-paper-SNAPSHOT.jar` 放入 Paper 1.21.11 的 `plugins/`，使用 Java 21 启动。
2. 客户端安装 NeoForge 21.10.64 或同系列更新版和本仓库新构建的 MOD，保留默认枪包资源，配置好 1.21.10 → 1.21.11 原版协议转换后连接服务器。旧版未经桥接修改的 TACZ 客户端无法使用这些插件物品。
3. `/tacz status` 显示客户端桥接“已就绪”后，由 OP 或控制台发放物品。当前使用桥接协议 **5**，工作台和弹药箱响应带会话关联，必须同时更新客户端和插件；协议 1/2/3/4 的旧版本不能与新版本混用。物品继续以 PDC 的类型与型号 ID 识别。
4. 玩家使用原 TACZ 按键射击、换弹、瞄准和改装；使用插件工作台命令制作物品。

例如：

```text
/tacz give Steve gun bujidao:ar_01
/tacz give Steve ammo tacz:762x39 128
/tacz give Steve attachment tacz:ammo_mod_fmj
/tacz ammobox Steve 1
/tacz workbench
/tacz refit
/tacz supplies
```

插件发放的枪默认未装弹。真实背包中的物品始终是原版载体，禁止用客户端创造栏的原生 MOD 物品替代插件发放物品。

射速沿用枪包参数（默认 AK-47 为 600 RPM，即每发约 100ms）。客户端按本地计划发送射击请求，服务器回执不重新延长下一发冷却；服务器只暂存一条提前不超过 50ms 到达的请求，到期重新检查枪械和玩家状态。网络或 tick 的短暂抖动不会直接丢掉这一发，也不会补发长时间卡顿期间积累的射击。弹药、伤害及射速上限仍由插件判定。

弹匣或膛室供弹枪的本地枪声、枪口动画和后坐力随客户端计划播放，连发组内也按枪包间隔安排。服务端开火回执携带请求序号与组内索引，已播放的本地效果不会再次播放；拒绝或中断会取消未发生的后续效果。直接从背包供弹的武器暂时仍等待服务端确认后播放。弹量快照仍由插件同步，命中提示、弹孔和伤害不在客户端预测。其他玩家的开火效果继续根据服务端事件播放。

常规状态每 2 tick 同步一次（20 TPS 时约 100ms），处理动作后会立即同步；连发实际击发的 tick 也会同步弹量与射击水位，避免客户端把同一发的消耗重复扣入临时显示。

换弹期间可以跳跃。实际装填阶段会暂停疾跑，进入收尾阶段后允许疾跑。普通整弹匣换弹不会因尝试疾跑或开火而被取消；支持逐发装填中断的枪械可提前收尾，已经装入的弹药保留。切换或丢弃枪械仍会终止当前换弹。

按 Z 打开原生改装界面后，从背包选择兼容配件进行安装或卸下。枪械预览和颜色调节在客户端显示，物品增减及最终颜色由插件校验并保存。安装、卸下后的服务器回执更新当前界面，不重置选中的配件槽；关闭界面或换枪后，迟到回执不会重新打开窗口。此改装更新需要同时替换客户端 MOD 和插件。

工作台使用登录时同步的完整服务器配方目录，客户端为原生界面构造只用于展示的配方，不注册 NeoForge 服务端容器或改写客户端配方管理器。分类、搜索和浏览不需要向插件翻页；点击制作才发送带会话令牌的请求，插件按实际背包扣料并发放物品。创造模式也沿用插件的材料要求。旧版 Forge 材料标签使用两端共用的原版材料映射，插件物品不能充当普通材料。客户端版本无法识别的材料显示占位图及 `?`，由服务端最终判定。

弹药箱原 MOD 没有独立窗口；Paper 专用窗口提供弹药选择、箱内数量与容量、物品预览，以及单个、整组或全部存取（每次最多 4096）。原生箱子补给菜单 `/tacz supplies` 继续仅限 OP。工作台和弹药箱成功操作后保留当前选择，等待回执时不能重复提交；退出、死亡、切世界或远离打开位置时终止界面。迟到回执不会重新打开已关闭窗口，超时也不会自动重试扣料交易。

## 命令和权限

命令提供 Tab 补全，ID 可省略 `tacz:` 前缀。`give` 和 `ammobox <玩家>` 的发放目标必须在线且桥接就绪。

| 命令 | 用途 | 权限 / 默认 |
| --- | --- | --- |
| `/tacz help` | 查看帮助 | 所有人 |
| `/tacz status` | 查看插件和桥接状态 | `tacz.status` / 所有人 |
| `/tacz list <gun\|ammo\|attachment\|box> [页码]` | 分页查看可用 ID | `tacz.list` / 所有人 |
| `/tacz give <玩家> <类型> <ID> [数量]` | 发放枪械、弹药、配件、弹药箱 | `tacz.give` / OP |
| `/tacz supplies` | 箱子菜单领取主手枪械适配的弹药和配件 | 仅 OP 玩家 |
| `/tacz workbench` | 打开工作台 | `tacz.workbench` / 所有人 |
| `/tacz refit` | 改装手持枪械或卸下弹药 | `tacz.refit` / 所有人 |
| `/tacz ammobox` | 打开手持弹药箱 | `tacz.ammobox` / 所有人 |
| `/tacz ammobox <玩家> [等级 0–2]` | 发放普通、金或钻石弹药箱 | `tacz.ammobox` + `tacz.give` / OP |
| `/tacz reload` | 校验并重载目录配置，向客户端重新同步 | `tacz.reload` / OP |

`tacz.use` 控制枪械使用，默认所有玩家；`tacz.admin` 包含以上权限节点，默认 OP。`supplies` 单独检查 OP 身份，授权 `tacz.admin` 或通配权限不能让非 OP 使用。工作台和改装界面使用玩家背包中的实际材料，物品数量和兼容性全部由服务器检查。满背包时多余产物掉落在玩家处并设置拥有者。

OP 主手持有插件枪械后执行 `/tacz supplies`，打开原生箱子补给菜单。普通左键或右键点击弹药/配件领取 1 个；Shift 点击弹药领取一整组，数量遵循该弹药的堆叠上限（例如 7.62×39 为 60），Shift 点击配件仍领取 1 个。配件同时按枪械支持的槽位和兼容标签筛选，过多时可翻页。菜单打开期间更换枪械、失去 OP 身份或重载插件后不能继续领取。

## 配置

首次启动生成 `plugins/TACZ/config.yml`：

- `ammo-box.capacity.0/1/2`：新建普通/金/钻石弹药箱容量，默认 192/384/768。已有箱子保留创建时容量；同一箱子只存放一种弹药，清空后可换种类。
- `gameplay.crawling`：是否允许 TACZ 爬行，默认 true。已有配置可在 `gameplay` 下添加 `crawling: false`，执行 `/tacz reload` 生效。
- `gameplay.max-active-bullets`：同时模拟的子弹上限，默认 8192。
- `gameplay.ignite-blocks`：燃烧弹是否能点燃方块，默认 false。
- `gameplay.ignite-entities`：是否允许枪包中的点燃实体效果，默认 true。
- `gameplay.explosion-block-damage`：是否允许具有破坏属性的弹药破坏方块，默认 false。
- `gameplay.explosion-knockback`：是否允许爆炸击退，默认 true。
- `gameplay.hit-slowdown.amount`：子弹命中后目标移速降低的比例（0–1），默认 0.5，即瞬间降到 50%；设为 0 关闭。
- `gameplay.hit-slowdown.duration-ticks`：命中减速线性恢复到正常所需的 tick 数，默认 15（0.75 秒）。再次命中重新计时，不叠加。
- `gameplay.damage-flash.duration-ticks` 控制玩家中弹时屏幕边缘泛红的持续时间，默认 6 tick（0.3 秒）。再次中弹重新计时，设为 0 或负数可关闭。修改后执行 `/tacz reload`，下次中弹时生效。

子弹命中不再击退目标，只有多弹丸枪械（霰弹枪，`bullet_amount` > 1）按枪包中的 `knockback` 击退。近战和爆炸击退不变。

首次启动会将默认条目导出为独立 JSON 文件。每个分类递归读取 `.json` 文件，下面展示一种自行整理后的目录结构：

```text
plugins/TACZ/
├─ config.yml
├─ guns/
│  └─ tacz/rifles/ak47.json
├─ ammos/
│  └─ tacz/rifle/762x39.json
├─ attachments/
│  └─ tacz/scopes/scope_standard_8x.json
├─ attachment_tags/
│  └─ tacz/scope.json
├─ recipes/
│  └─ tacz/gun/ak47.json
└─ .pack-files-v1
```

子目录只用于整理文件，物品身份由文件中的 `id`（例如 `tacz:ak47` 或 `custom:rifle_a`）决定。可直接移动、重命名文件，不能在多个文件中重复定义同类 ID。默认配置只在首次初始化时补齐，之后不会覆盖用户修改，也不会自动恢复已删除的条目。

| 目录 | 每份 JSON 的字段 | 用途 |
| --- | --- | --- |
| `guns` | `id`、`modeldata`（可选）、`index`、`data`、`allow_attachments` | `modeldata` 设置原版 CustomModelData；`index` 定义名称、显示资源、分类；`data` 定义伤害、射速、弹容、装填等；`allow_attachments` 定义兼容配件 ID 或 `#标签` |
| `ammos` | `id`、`modeldata`（可选）、`index` | 弹药名称、显示资源、堆叠数等 |
| `attachments` | `id`、`modeldata`（可选）、`index`、`data` | 配件类型、显示资源、属性加成 |
| `attachment_tags` | `id`、`values` | 可复用的配件分组，`values` 包含配件 ID 或其他 `#标签` |
| `recipes` | `id`、`recipe` | 工作台合成配方，`recipe` 保留原 `materials`、`result`、`type` 结构 |

例如修改 AK-47 时，直接编辑导出文件中的 `data.rpm`、`data.bullet.damage`、`data.ammo_amount` 等字段；存在 `data.bullet.extra_damage.damage_adjust` 时，应同时调整距离伤害各档。原枪包字段完整保留在 `index`/`data` 内。加载器会为每个物品生成独立的数据索引，`index.data` 无需手动维护。当前支持 `reload.type` 为 `magazine` 或 `inventory`，逐发换弹沿用默认枪包的受支持脚本机制。

新增型号可复制同机制的现有文件，更换 `id`、名称和参数，并引用客户端已有的 `index.display` 资源；新增弹药时同步修改枪械的 `data.ammo`。物品直接以 `kind` 与 `id` 识别，不需要配置 CMD 或分配模型编号。插件不再生成、读取或修改 `model-mappings.json`；旧文件即使存在也会被忽略。

需要为基岩版提供原版 CustomModelData 时，在 `guns/bujidao/ar_01.json` 等物品文件的最外层配置 `modeldata`，与 `id`、`index`、`data` 同级；弹药和配件也使用相同字段。布吉岛默认枪械为 `3000000–3000009`，6 种弹药为 `3001000–3001005`，10 个配件为 `3002000–3002009`。固定对应关系保存在插件的 `default-modeldata.json`，不会因新增物品或文件排序改变已有编号；其他新型号默认 `0`。省略、`null` 或 `0` 表示不设置，也不覆盖物品已有的外部 CMD。正整数会写入标准 `minecraft:custom_model_data` 组件的第一个 float 槽，保留该组件已有的 strings、flags、colors。编号必须是非负 32 位整数，且能被 float 精确表示，避免基岩版映射编号被舍入；常用的 `1–16777216` 均可使用。非法配置会拒绝本次重载。

三个弹药箱使用 `config.yml` 的 `ammo-box.modeldata.0/1/2`，默认分别为 `3003000/3003001/3003002`；`0` 禁用，缺省沿用对应默认编号。`/tacz reload` 会先校验这三项再切换枪包，非法值不会部分应用。已经初始化的物品目录不会自动覆盖原有 `modeldata: 0`，升级时可按新配置 ZIP 逐项补入对应编号。

修改后执行 `/tacz reload`，再领取枪械即可携带配置的 CMD。后续换弹、改装等状态写入同样应用当前编号，重载不会主动遍历所有背包和容器。该字段只在插件端保存，不加入 TACZ 客户端同步目录或 `tacz:bridge` JSON，客户端 MOD 继续按原有 NBT/PDC 识别，无需更新 MOD。基岩版的模型资源与物品映射需与这里的编号对应。

修改完成后使用 `/tacz reload`。插件先校验所有文件、引用与同步包大小，全部通过后才替换运行中的枪包并向在线客户端重新同步；失败时命令/日志给出错误，保留原枪包。删除型号时需一并处理引用它的枪械、配方或标签。启动时没有可用旧配置，错误会阻止插件启用。

现有物品仍按新配置校验：降低弹容前先退弹，删除射击模式前将旧枪切到保留的模式，禁止或删除配件前先从旧枪拆下。删除型号或改变 `id` 会使对应旧物品失去定义；本次没有加入跨背包、容器和离线玩家的物品迁移。普通伤害、射速等数值调整无需重新发枪。

### 命中部位与伤害倍率

直接子弹命中分为 `head`（头部）、`torso`（躯干，含手臂）、`legs`（腿部）。每段弹道选择最先进入的区域和最近实体，墙体仍会截断检测；先碰到腿或身体时，不会再把同一实体后方的头部算成爆头。近战与爆炸范围伤害沿用各自原有计算，不套部位倍率。

枪械 JSON 中的 `data.bullet.extra_damage.head_shot_multiplier` 继续决定爆头倍率，配件对该倍率的修改仍生效。可以在同一个 `extra_damage` 对象内添加：

```json
"body_part_multipliers": {
  "torso": 1.0,
  "legs": 0.75
}
```

这只是新增字段，保留原有 `armor_ignore`、`damage_adjust` 等内容。躯干/腿部未配置时均为 `1`，不自动改变原有普通命中伤害；各倍率允许 `0–100` 的有限数字。最终先按距离计算基础伤害，再乘所中部位的一个倍率，随后进入穿甲与 Bukkit 伤害流程。客户端继续使用原来的爆头/普通命中反馈，腿部不额外播放专属音效。

`config.yml` 的 `hitboxes` 控制区域形状，支持 `/tacz reload`：

```yaml
hitboxes:
  default-profile: generic
  profiles:
    humanoid:
      head-width: 0.85
      head-height: 0.25
      legs-height: 0.45
    generic:
      head-width: 0.85
      head-height: 0.25
  entities:
    minecraft:player:
      profile: humanoid
    minecraft:zombie:
      profile: humanoid
      legs-height: 0.42
    minecraft:slime:
      profile: body
```

- `humanoid`：头、躯干、腿三分区。玩家、僵尸/骷髅系列、村民、灾厄村民、猪灵、末影人和盔甲架默认使用此规则。
- `generic`：有界的眼高头部区域和其余躯干，头部向实体身体朝向的前侧定位，不给四足动物强加人形腿部区间。
- `body`：整体按躯干处理。史莱姆、岩浆怪、蜘蛛/洞穴蜘蛛、潜影贝、鱿鱼/发光鱿鱼、恶魂、悦灵和恼鬼默认使用此规则。
- `head-width` 是头部相对身体的宽度比例，`head-height` 是头部沿身体长轴的比例，`legs-height` 是腿部占身体长轴的比例；实体条目可以单独覆盖这些值。直立头部同时受眼高和实际实体箱约束。

未写入旧 `config.yml` 的设置会使用上述内置默认值。区域配置、枪械倍率与目录数据先校验再重载，非法数值或未知实体/规则会阻止本次重载，保留当前可用配置。

## 物品与通信

`shared/` 提供两端共用的消息编码、物品身份解析和分片逻辑。登录流程为 `hello → welcome → pack → ready`：先校验协议，再同步服务器加载的枪包参数与物品索引，最后启用玩法。同步包不再携带 CMD 编号映射。单消息不超过 30,000 字节；分片带 SHA-256，限制压缩/解压大小。动作带单调序号并限频，菜单交易还校验会话令牌、槽位、物品实例、距离和权限。

弹道使用独立的 `ballistics` 消息，每名观察者按 tick 合并生成、结束、命中及低频校正记录。每批最多 128 条记录，同时受 30,000 字节上限限制，超限分包，保持事件顺序。客户端根据初始位置、速度、重力和阻力自行推进展示，不上传子弹位置或命中结果；服务端在命中处终止可视弹体。批次携带真实维度标识，切世界、断线和重新握手清理旧展示状态。子弹附近的观察者可收到中途状态快照，不需要逐 tick 广播每颗子弹的位置。

载体分别为木棍、纸、燧石和箱子，身份和状态保存在 `tacz:bridge` PDC 的 JSON 中。`kind` 区分枪械/弹药/配件/弹药箱，`id` 对应服务器目录中的型号；枪械和弹药箱以 `instance` UUID 区分实例，弹药和配件无需每件独立 UUID，因此可以正常堆叠。弹药、膛室、配件、射击模式、热量和颜色仍保存在物品上。

客户端读取标签后校验型号是否在当前同步目录中，并创建临时 MOD 物品视图，通过枪械 ID 和显示资源加载模型。物品发放和渲染均不要求 `CustomModelData`；枪械、弹药、配件或弹药箱配置中设置了正数 `modeldata` 时，插件会把它写入原版 CMD，供基岩版映射使用；未配置时保留外部 CMD。CMD 不影响 TACZ 身份识别，仅有 CMD 而无有效 PDC 标签的普通物品不会成为枪械。两端共用类型、型号、载体和实例校验；服务端继续验证堆叠数量、弹量、配件兼容性等权威状态。真实网络与背包中的 ItemStack 仍是原版载体。对应 Geyser mapping 和网易资源打包说明见 [Geyser 对接](../integrations/geyser/README.md)。

动作通过消息同步。换枪、死亡、离线、跨世界和重新握手清理临时动作状态；弹药、配件、枪内热量及箱内弹药保存在物品上。原版合成、烧炼、铁砧等变换路径会保护插件物品，普通容器储存和移动仍可使用。

## 验证

自动测试覆盖默认包引用/标签、目录首次导出与递归加载、配置重载失败回滚、无 CMD 的物品识别与状态持久化、忽略旧编号表、默认配件参数、换弹阶段、伤害衰减和射速、客户端射击调度与服务端早到请求、协议边界、分片校验、弹道消息合批大小与顺序、弹道观察范围/结束清理/命中反馈、菜单消息大小、补给菜单权限与领取，以及库存事务的扣料、退弹、令牌过期和重放防护。构建和服务测试不能代替真实的 NeoForge 1.21.10 → 版本转换 → Paper 1.21.11 联调与多人流量压测。

实机验收应检查：

- 登录握手，`/tacz status` 就绪，背包/手持/掉落模型正常。
- 普通枪、手动拉栓枪、逐发装填霰弹枪、连发枪、热量枪和爆炸弹药的换弹与射击。
- 站立、潜行、地面趴下、水中不同俯仰的游泳、鞘翅和激流姿态下，从正面、侧面、背面射击头/躯干/腿；确认墙体遮挡、近目标先命中、横躺脚部超出原版碰撞箱也可命中，检查倍率与原爆头提示。
- 同配置 AK-47 在单机与服务器连续开火，从首发到末发比较耗时（排除拔枪和换弹）；测试约 50ms/100ms 延迟及非整 tick 射速，确认不逐枪累加网络等待，切枪/换弹后没有遗留待发射击。
- 两名玩家互看瞄准、射击、换弹和持枪动画，核对声音和命中反馈。
- 第一/第三人称曳光、火箭模型和拖尾；贴近墙面射击不穿墙显示，远距离子弹正常结束，命中方块留弹孔，实体命中/爆头/击杀反馈不重复。
- 多人连射和霰弹枪下的弹道合批流量；旁观者进入/离开弹道范围、跨世界、重连或重载后无残留子弹。
- 中途切槽、改装、死亡、重连和 `/tacz reload` 后无复制弹药或永久动作锁。
- Z 和 `/tacz refit` 打开原生枪械预览、配件槽和属性面板；配件安装/拆卸、缩容退弹和激光调色；关闭、换枪、响应延迟及满背包时状态正常，颜色经拆卸/重装与重连后保留；工作台材料不足不扣物品；重复菜单请求不重复产出。
- OP 手持枪械打开补给菜单，适配弹药/配件正确；普通点击领取 1 个，Shift 点击弹药按其上限领取整组；非 OP、快捷换位和拖拽不能取走菜单模板。
- 箱子存取、直接供弹、空箱换弹种及满背包操作的数量守恒。
- 容器往返、丢弃拾取、下线重登后型号、配件和弹药保持；原版变换不能消费这些载体。
- Bukkit 取消伤害/爆炸/点燃事件、关闭 PvP、队伍友伤设置生效。
