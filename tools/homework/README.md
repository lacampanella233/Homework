# Homework Manager：业务逻辑与 CLI 手册

Homework Manager 提供本地作业管理命令：查询仓库、创建课程和作业、编译、同步与完成作业，以及比较离线作业快照、登记平台作业与本地作业的对应关系、导入本地浏览器会话缓存。

程序位于 `tools/homework/`，可直接从终端、VS Code Task 或未来插件调用；Skill 只指导 AI 如何使用同一个 CLI。程序、测试和依赖均在本目录维护。

本文由 AI 辅助编写，已有行为依据当前源码说明，待开发流程明确标为规划。仓库规则见 [AGENTS.md](../../AGENTS.md)，Codex 操作约束见 [SKILL.md](../../.agents/skills/homework-manager/SKILL.md)，开发路线与进度见 [AUTOMATION_PLAN.md](../../AUTOMATION_PLAN.md)。

## 1. 运行入口

需要 Python 3.9 或更新版本和 Git；编译需要 MacTeX 中的 `latexmk`、XeLaTeX；`Open` 使用 macOS 应用。管理脚本只使用 Python 标准库，无需安装第三方 Python 包。目标仓库需要已有本地 `main` 分支；Git 同步操作需要配置 `origin`。

以下命令假定终端位于 Homework 仓库根目录：

```sh
python3 tools/homework/scripts/homework.py --help
python3 tools/homework/scripts/homework.py Status
```

统一格式为 `python3 .../homework.py <Action> [options]`，Action 名区分大小写。始终调用这个入口，不直接运行 `scripts/actions/` 下的文件。

- 默认仓库根目录根据脚本位置确定，不依赖终端工作目录；在其他目录调用时需要写出脚本的正确路径。
- `--repo-path <path>` 用于隔离测试或显式选择另一份 checkout，不会切换终端工作目录。
- 快照、课程映射、绑定和会话文件的相对路径，均相对于终端工作目录解析。
- 含空格的参数用引号包围，例如 `--bindings "/path/with spaces/bindings.json"`。
- `--help` 展示统一参数列表；各 Action 适用的参数以本文对应条目为准。

## 2. 业务流程

### 2.1 日常作业管理

```text
Status 查询
→ NewHomework 创建作业分支、目录和模板
→ 录入题目、人工编写作业
→ Compile 编译并检查 PDF
→ Sync 提交并推送当前作业
→ Finish 合并到 main、推送并清理作业分支
```

新课程先通过 `NewCourse` 创建。`NewHomework` 生成作业骨架，题目转录由现有 [Problem Importer Skill](../../.agents/skills/homework-problem-importer/SKILL.md) 配合 Codex 处理；管理命令不负责解题。编译成功只表示编译器完成工作，数学内容仍需检查。

作业位于 `<course>/<number>/<number>.tex`，分支名为 `<course>-HW<number>`。新作业复制根目录当前版本的 `homework.sty`，保留旧作业中的历史副本。同名编译 PDF 可追踪，其他题目和图形 PDF 保持本地、被 Git 忽略；原件不能只依靠 Git 恢复。

### 2.2 阶段二总流程：离线作业识别与绑定（已实现）

快照记录观察到的作业信息，课程映射提供默认建议，作业绑定保存人工确认的本地位置。典型调用过程如下；每个命令独立执行，预览后需要重新运行并加 `--apply`，不会等待交互式确认。

```mermaid
flowchart TD
    P[旧快照] --> C[CompareAssignments]
    N[当前快照] --> C
    M[课程映射] -. 可选 .-> C
    B[绑定文件] -. 只读查询时可选 .-> C
    C --> R[显示新增、更新、默认课程与已有绑定]
    R --> H[人工选择平台作业和本地课程、编号]
    H --> V[BindAssignment 读取并检查现有目标]
    N --> V
    B -- 写入时必需 --> V
    V --> Q[预览目标、操作和备份覆盖行为]
    Q --> A[确认后重新运行并加 --apply]
    A --> K[重新读取并校验]
    K --> D{是否实际新增绑定}
    K -- 数据错误或冲突 --> X[报错并停止]
    D -- 相同关系 --> E[无需写入]
    D -- 新增 --> F[将旧绑定复制到固定 .bak]
    F --> S[保存新绑定列表]
    S --> O[后续查询读取这份绑定]
```

**比较规则**

- 用 `(course_id, assignment_id)` 识别平台作业，不根据标题匹配。身份在每份快照内必须唯一。
- 当前存在、旧快照不存在：新增。身份相同但 `title` 或 `due_at` 变化：更新。
- 信息相同的作业不显示；只在旧快照中出现的记录不产生删除操作。新增和更新各自保持当前快照中的顺序。
- 截止时间目前按字符串比较，不计算时区、逾期或剩余时间。
- 比较命令不写文件，也不会自动把 `current` 保存成下一次的 `previous`。

**课程建议与具体绑定**

| 数据 | 含义 | 例子 |
|---|---|---|
| 课程映射 | 平台课程对应的默认本地课程，不包含作业编号 | `course_42 → Algebra-1` |
| 作业绑定 | 经确认的平台作业对应的完整本地位置 | `(course_42, hw_7) → (Algebra-1, 9)` |

已有作业绑定是确认目标的依据。标题、截止时间、默认课程变化或一次快照缺项，都不会自动改写或删除绑定。平台 ID 与本地编号不必相同。

`CompareAssignments` 的展示含义：

| 输出 | 含义 |
|---|---|
| `Local course: ...` | 课程映射的默认建议 |
| `Local course: (unmapped)` | 提供了映射文件，但没有该课程的条目 |
| `Local assignment: ...` | 已确认的具体绑定 |
| `Local assignment: (unbound)` | 提供了绑定文件，但没有该项作业的绑定 |

未提供对应文件时，省略对应行，表示本次未查询该来源。如果默认课程与已有绑定不同，仅对本次显示的受影响记录向 `stderr` 输出 `WARNING:`，继续展示，退出码仍为 `0`。

“新增”和“未绑定”是独立概念：绑定 B 后，继续比较同一对快照，B 仍属于新增，只是现在会显示它的本地位置。

**确认和保存**

`BindAssignment` 根据当前快照中的两个平台 ID 选择作业，目标课程和编号必须显式提供。它不读取课程映射替你选择目标，也不创建作业目录；目标目录及同名 `.tex` 必须已存在。

- 已有完全相同的绑定：无需修改，不备份、不保存。
- 同一平台作业已绑定到其他位置，或目标已被其他平台作业占用：报错，不自动改绑。
- 新增关系：保留其他记录，预览展示目标和备份覆盖行为；加 `--apply` 后重新读取校验，先备份旧文件，再保存新列表。

备份固定为原文件名加 `.bak`，例如 `bindings.json.bak`，每次覆盖上一次备份，只保留上一版。备份失败停止保存；保存使用同目录临时文件替换目标，失败会报错，已完成的备份保留。没有自动恢复、历史轮换或并发写入协调机制。

### 2.3 阶段二验收流程：2.7 串联场景（已通过）

这一图记录验收场景，不增加新的生产功能。现有 `test_offline_assignment_workflow` 通过真实 CLI 串联两个 Action，在临时目录和隔离仓库中检查结果。

```mermaid
flowchart TD
    T0[准备旧、新快照及课程映射<br/>A 已绑定，B 尚未绑定] --> T1[比较：A 截止时间更新，B 新增]
    T1 --> T2[预览绑定 B<br/>绑定文件不变，不创建备份]
    T2 --> T3[显式执行绑定 B<br/>保留 A，备份旧列表，保存 B]
    T3 --> T4[比较同一对快照<br/>B 仍为新增，同时显示本地位置]
    T4 --> T5[比较后续暂时缺少 B 的快照<br/>已有绑定仍保留]
    T5 --> T6[用含 B 的快照重复绑定 B<br/>无需修改，备份保持不变]
    T6 --> T7[核对输入、作业源文件及 Git 状态未变]
```

该场景说明：快照描述平台信息，绑定描述已确认的对应关系。两者独立保存；平台记录一次缺项，不构成删除本地绑定的依据。

### 2.4 阶段三：网络学堂只读读取（逐步接入）

阶段三把模拟数据换成网络学堂返回的数据，再复用阶段二规则。用户已选择 [robertying/thu-learn-lib](https://github.com/robertying/thu-learn-lib)，已确认真实课程和作业读取，以及间隔 12 小时后仍能读取。响应结构/计数检查经过修正后，已通过离线测试及用户本次真实重读；自动保存快照仍待接入。以下是目标流程，当前 CLI 尚不能执行这条完整链路。

```mermaid
flowchart TD
    H[人工选择学期与一门课程] --> A[建立或复用有效会话<br/>需要认证时通过官方入口完成]
    A --> N[Node.js 调用已选 fork<br/>读取课程与作业列表]
    N --> J[将 JSON 结果交给 Python]
    J --> T[normalize_homeworks<br/>转换为已有作业记录格式]
    T --> V{结果完整且字段有效}
    N -- 网络或会话错误 --> E[报错并保留上一份完整快照]
    V -- 否 --> E
    V -- 是 --> C[复用阶段二比较规则与绑定查询]
    P[上一份完整快照] --> C
    B[可选课程映射与绑定文件] --> C
    C --> S[成功后保存本次完整快照<br/>作为下次比较的基准]
    C -- 比较或校验失败 --> E
    S -- 保存失败 --> E
    S --> O[展示新增、更新和已有绑定]
```

**分步开发与学习安排**

| 小步 | 工作与验证目标 | 分工与重点 |
|---|---|---|
| 3.1 调查客户端（已完成） | 核对许可证、认证与读取接口，选择 fork | AI 调查，用户判断取舍 |
| 3.2 字段转换（已完成） | `normalize_homeworks` 的 5 项离线测试验证字段映射、顺序、输入保持和重复身份 | 用户写 Python，AI 审查并补测试；学习外部格式与内部格式的边界 |
| 3.3 最小进程通信 | 作业模拟通信已验证；Python/Node 课程链路已通过真实读取 | 学习输入输出、退出码及依赖管理 |
| 3.4 一门真实课程验证 | 课程、作业列表及间隔使用已通过本次真实验证 | 用户实践 Python 并核对网页；AI 负责 Node 适配与测试 |
| 3.5 快照与现有流程衔接 | 完整读取、校验、比较后保存快照；失败保留上次完整结果 | 复用已有数据规则；具体 CLI、保存方式和首次基准初始化在这一步明确 |
| 3.6 阶段验收 | 模拟网络失败、会话过期与部分列表失败，核对错误不会被当成空列表；人工核对真实结果 | 自动测试复用 `unittest`，真实账号检查单独进行 |

**模块边界**

- Node 程序只负责调用现有客户端；Python 保留 CLI、字段转换、比较和存储。先使用短时子进程，不增加 HTTP 服务或常驻进程。
- 进程成功时以 JSON 传递数据，诊断日志与数据分开，日志不包含密码、Cookie 或令牌。有效会话可复用，具体认证、会话交接和存储方式在真实访问前明确，凭据不经过 AI 对话。
- Python 的转换入口先把 `baseId`、`title`、`deadline` 对应到 `assignment_id`、`title`、`due_at`，课程 ID 由调用上下文提供。`id` 与 `baseId` 含义不同；真实课程验证后确认身份及时间约定。
- 快照同步和绑定保存是独立流程。同步不修改 `bindings.json`，新作业的具体位置仍通过 `BindAssignment` 人工确认。

**保存与验收边界**

新快照必须对应明确的课程范围并完整读取。合法的空列表可以是正常结果；超时、会话失效或部分读取失败不能被吞掉后当作空列表保存。确认数据、比较和保存均成功后，才推进下一次比较的基准；失败时保留上一次完整快照。

图中的自动保存和基准推进是阶段三的规划，不是当前 `CompareAssignments` 的行为。阶段三先验证一门课程，之后再扩展范围；附件下载归入阶段四，作业初始化与转录衔接归入阶段五，平台辅助提交归入阶段六。

推进比较基准只表示已读取这次信息，不代表作业已绑定或已完成；推进后如何继续查询未绑定记录，在 3.5 接入实际 CLI 时明确。

**本地通信示例（AI 辅助实现）**

[learn_bridge.py](scripts/learn_bridge.py) 提供 `read_node_homeworks(course_id, session_file, script_path)`：启动 `node <script_path> <session_file> <course_id>`，分别捕获 UTF-8 标准输出和标准错误，最多等待 30 秒。两个路径先展开 `~` 再转换为绝对路径。脚本成功时，标准输出必须仅含一个 JSON 列表，每条记录的 `baseId`、`title`、`deadline` 均为字符串；额外字段允许存在。Python 检查这些字段后复用 `normalize_homeworks`，重复身份仍由已有规则拒绝。

进程启动失败、超时、非零退出或无效输出均报错；不会变成成功的空列表。标准错误不混入 JSON，也不自动展示其可能包含的敏感内容；异常转换用 from None 抑制原始异常链。通信测试使用[假数据脚本](tests/fixtures/mock_learn.mjs)，并用模拟 fetch 验证 Python→Node→实际 SDK 链路；均不访问真实网络，不证明平台列表完整或认证可用。假数据脚本接受会话路径参数但不读取文件，因此下面的示例不需要创建会话文件。

在仓库根目录运行以下示例，可以看到转换后的内部作业记录：

```sh
python3 -B - <<'PY'
import json
from pathlib import Path
import sys

program = Path("tools/homework")
sys.path.insert(0, str(program / "scripts"))
from learn_bridge import read_node_homeworks

assignments = read_node_homeworks(
    "course_1", Path("unused-session.json"), program / "tests/fixtures/mock_learn.mjs"
)
print(json.dumps(assignments, ensure_ascii=False, indent=2))
PY
```

**客户端依赖准备（AI 辅助配置）**

Node 部分集中在 [node/](node/)；现有 Python CLI 仍只使用标准库。根据[已核对版本的配置](https://github.com/robertying/thu-learn-lib/blob/0305ee55364546bc604c7af8bae183400956a952/package.json)，安装 `@robertying/thu-learn-lib@9.1.4`，运行要求为 Node >=22。

| 文件或目录 | 用途 |
|---|---|
| [package.json](node/package.json) | 直接依赖的固定版本、Node 要求和检查命令；`private` 防止误发布 |
| [package-lock.json](node/package-lock.json) | 固定实际解析出的依赖版本、下载位置及完整性摘要；与配置一同保留 |
| `node_modules/` | 下载的库及间接依赖；由局部 `.gitignore` 忽略，可按锁文件重建 |
| [check-client.mjs](node/check-client.mjs) | 导入客户端和 Cookie 配置，创建空会话对象，检查所需读取方法存在 |

在仓库根目录安装锁定依赖并运行检查：

```sh
npm --prefix tools/homework/node ci --ignore-scripts --no-audit --no-fund
npm --prefix tools/homework/node run check
```

[`npm ci`](https://docs.npmjs.com/cli/v11/commands/npm-ci/) 按锁文件重新安装依赖，会替换该项目的 `node_modules`；`--ignore-scripts` 禁用依赖安装脚本。首次锁文件由本项目的 `npm install` 生成，后续重建使用上述命令，无需全局安装客户端或另外安装 pnpm。

检查脚本不调用登录或课程接口，也不是交给 `read_node_homeworks` 的读取脚本：它输出检查结果文本，而桥接函数要求作业 JSON 列表。Node 课程、作业读取分别由 read-courses.mjs、read-homeworks.mjs 提供；Python 公开入口分别为 ReadCourses、ReadHomeworks，均已通过离线验收。

**会话恢复：课程读取已通过真实验证**

所选版本的[认证说明](https://github.com/robertying/thu-learn-lib/blob/0305ee55364546bc604c7af8bae183400956a952/README.md#logging-in)支持恢复 Cookie jar，并通过 `setCSRFToken` 恢复对应令牌。`ensureSession()` 会发送会话探测请求；没有凭据提供器时，会话过期直接失败。Cookie jar 不会自动继承浏览器状态，其序列化格式也不同于浏览器直接导出的 Cookie 文件。

AI 新增 [session.test.mjs](node/session.test.mjs)，用假 Cookie、假令牌和替换后的 `fetch` 验证：恢复后传递 Cookie/令牌、过期后停止且不尝试密码登录，以及缺少令牌时不能只凭 Cookie 恢复。这三项测试均通过，没有真实网络访问：

```sh
npm --prefix tools/homework/node test
```

首次验证由用户在官方网页手工登录，使用仓库外 `~/Library/Application Support/Homework/session.json`。这是明文的 Cookie/CSRF 临时缓存，2026-12-02 用户已确认这种方式能正确读取课程。此后用户明确委托 AI 实现更便捷的长期登录：默认使用 macOS 钥匙串和 SDK 自动重登，设置方法见 [4.8](#48-保存登录与自动重新登录)。旧 JSON 文件保留，只有显式指定 --session-file 时使用；不会自动导入或删除它。AI 未读取真实会话或访问账号。

Python/Node 课程链路与公开 ReadCourses Action 已通过模拟测试及用户本机真实验证。首轮作业核对只针对用户选择的一门课程，失败不推进快照基准。

当前用户选择 Chrome，先核对“代数-1”。从 Chrome Network 的同一成功请求中读取 Cookie 值及解码后的 `_csrf` 查询参数，通过 ImportSession 本地隐藏输入交接，再构造 Cookie jar；课程接口已验证，作业接口尚未真实核对。“物理-1”待下载作业作为后续识别与附件归档案例保留。

会话存储位于 [session_storage.py](scripts/session_storage.py)：AI 辅助实现的 `validate_session_path` 展开 `~`、返回绝对路径，拒绝目标符号链接、当前仓库内的路径及已存在的非普通文件；检查本身不创建目录或读取内容。用户实现的 `save_session` 用私有临时文件保存 UTF-8 JSON，默认拒绝覆盖，只有 `overwrite=True` 才替换；失败时清理本次临时文件，不保留历史备份。通过 [ImportSession](#45-本地会话导入) 调用；自动测试只用假数据，真实会话由用户在本机管理。文件权限不等于加密。

**Node 会话转换与加载（AI 辅助实现，离线验证）**

[session.mjs](node/session.mjs) 提供两个入口，均不发请求、不配置密码登录：

| 函数 | 输入与结果 |
|---|---|
| `createLearnClient(session)` | 两字段对象 → 配置好 Cookie 和 CSRF token 的 `Learn2018Helper`；同步，不读文件 |
| `await loadLearnClient(sessionFile)` | 显式文件路径 → 异步读取 UTF-8 JSON、解析并复用上一个函数，得到客户端；不改写文件 |

加载失败时报简短的 `Error`，JSON 语法错误报 `SyntaxError`；不传播可能含文件内容的原始解析诊断或 cause。字段和 Cookie 校验仍由 `createLearnClient` 完成。加载函数不发请求；公开 ReadCourses Action 通过下述 Node 脚本和 Python 桥接读取课程。两个工厂函数支持可选 `{requestTimeout}`（毫秒），未指定时保留 SDK 默认行为。

Cookie header 是 `name=value; other=value` 字符串，与 `CookieJar.fromJSON` 所需格式不同。转换函数按分号拆开各项，保留值中的等号及空值，复用库的 `CookieJar`，将 Cookie 限定到 `https://learn.tsinghua.edu.cn` 的当前主机、路径 `/` 并设置 Secure。请求头不含原 Cookie 的路径和到期元数据，这些信息不能从该字符串恢复；重复名称会报错，避免在同一路径下静默覆盖。

字段必须是非空字符串；控制字符、不合适的 Cookie 名称及重复名称均报 `TypeError`。错误不附带输入内容或可能包含原值的底层异常。[session-client.test.mjs](node/session-client.test.mjs) 的 12 项测试覆盖转换和加载、输入及文件保持、多 Cookie 和特殊值、无效输入、Cookie 的主机与 HTTPS 范围及会话失效；文件测试使用临时目录和假数据，全局 fetch 均被替换。连同已有库接口测试，共 15 项 Node 测试通过，不代表真实服务端认证已通过。

## 3. JSON 数据约定

文件使用 UTF-8。以下 ID、日期和本地位置均为格式示例；文件名由调用方选择，没有隐式的默认数据目录。状态文件优先保存在仓库外，以便跨作业分支使用。

**课程列表**（ReadCourses 已通过离线测试和用户本机真实验证）：Node 成功时向 Python 输出一个对象。

```json
{
  "semester_id": "semester_demo",
  "courses": [
    {"course_id": "course_a", "english_name": "Algebra I"}
  ]
}
```

- semester_id、course_id 为非空且非纯空白的字符串；course_id 是平台课程 ID，与作业记录和课程映射中的同名标识一致。
- courses 是列表，可为 []；列表内 course_id 唯一，英文名可以重复。每条记录必需的 english_name 为字符串，允许空字符串以保留英文名缺失的课程，展示时可用 ID 兜底。
- 允许额外字段。SDK 字段 id、englishName 分别转换为 course_id、english_name；显示名不用于生成本地目录。
- 查询失败通过 stderr 和非零退出码表示，不伪装成成功的空列表。此结构独立于现有作业列表接口。

Python 的 [validate_course_list](scripts/learn_data.py) 按用户委托由 AI 实现，接收已解析的对象；合法时返回 None，非法时抛 ValueError 并指出字段或课程索引。校验不修改输入、不读写文件或访问网络；8 项新增测试覆盖结构、类型、空 ID、重复 ID、可空英文名和输入保持。

**Node 课程读取进程接口（AI 辅助实现）**

[read-courses.mjs](node/read-courses.mjs) 的内部命令格式为 `node read-courses.mjs <session-file>`，只接收会话文件路径，不接收 Cookie 或 token 值。它加载客户端，依次调用 getCurrentSemester、getCourseList，再将 id/englishName 转为上述字段；默认学生视角、不额外查询课表，也不重复调用 ensureSession。

成功向 stdout 输出一份 JSON，退出码 0；读取、会话失效或请求失败时 stdout 不输出部分结果，stderr 只给简短诊断，退出码 1；参数数量不合适时退出码 2。Python 接入后仍须调用 validate_course_list 检查收到的数据。

课程请求上限暂定每次 10 秒，正常两次串行请求；Python 课程桥接设置 30 秒进程总上限。8 项课程测试用假会话、模拟 fetch 和隔离子进程核对结果、失败与退出码；实际 SDK 超时用 5 毫秒模拟验证。课程读取已由用户完成真实验证，自动测试仍不使用真实账号。

Python 的 [read_node_courses(session_file, script_path)](scripts/learn_bridge.py) 由 AI 沿用已有通信模式实现：将两个路径规范化后通过参数列表启动 Node，分别捕获 UTF-8 stdout/stderr，先核对退出码，再解析 JSON 并调用 validate_course_list，返回课程对象。失败不返回空列表，不透传原始诊断或可能带输出内容的异常链。ReadCourses Action 复用现有检查拒绝仓库内路径、目标符号链接与非普通文件；底层桥接不替调用方选择或授权路径。

[11 项课程桥接测试](tests/test_learn_course_bridge.py) 覆盖进程失败、参数、编码、数据与完整 SDK 假响应链路；后者需要锁定 Node 依赖，缺失时会跳过，不能将跳过视为通过。作业桥接沿用独立函数，未抽取额外的通用调用框架。

**Node 作业读取进程接口（AI 辅助实现）**

[read-homeworks.mjs](node/read-homeworks.mjs) 的内部接口为 `node read-homeworks.mjs <session-file> <course-id>`。复用 loadLearnClient，调用 getHomeworkList(courseId, {details: "none"})，不查询单份作业详情、不下载附件。成功时 stdout 输出一个列表，保持 SDK 字段名：

```json
[
  {"baseId": "hw_1", "title": "Homework 1", "deadline": "2026-12-08T23:59:00+08:00"}
]
```

SDK 将未交、已交未批、已批三类列表按顺序合并，并额外查询优秀作业元数据，共四个并行请求。三类普通列表任一报错则整次失败；可选优秀作业列表失败不影响结果，其记录不作为额外普通作业输出。每个请求上限为 10 秒；会话失效不自动登录或重试，已启动的并行请求可能继续到完成或超时。退出码沿用成功 0、执行失败 1、参数错误 2，失败不输出部分 JSON，也不传播 SDK 原始诊断。

字段与重复身份校验继续由 Python 负责；此处不自动去重。SDK 本身会把缺失 object/aaData 兜底为空列表；现由 AI 辅助实现的 [homework-response.mjs](node/homework-response.mjs) 在 SDK 读取响应前检查三类普通列表的成功响应：

- aaData 必须为数组；空数组在筛选后总数为 0 时有效。
- iTotalDisplayRecords 必须提供，接受非负安全整数或仅含数字的字符串；缺失、null、布尔值等均报错，不假定为 0。
- aaData.length 必须等于 iTotalDisplayRecords。按 [DataTables 字段约定](https://legacy.datatables.net/usage/server-side.html)，后者是筛选后总数，不使用筛选前的 iTotalRecords。iDisplayStart/iDisplayLength 属于请求分页参数，不要求响应提供或用其判定完整性，也不以 30 限制作业数量。

通过克隆响应检查，原响应继续由 SDK 消费；两种登录模式均接入，课程/认证/可选优秀作业请求处理保持不变。任一必需列表缺失、计数异常或不完整，整次读取失败，不返回部分结果；钥匙串模式也不保存新会话或阻止凭据。暂不自动翻页或猜测分页参数。此检查依赖服务端计数准确，不能证明服务端绝不会漏报作业。

钥匙串模式的完整性错误会附加固定端点名（zyListWj/zyListYjwg/zyListYpg）及失败项：aaData、iTotalDisplayRecords 或 aaData.length。Node/Python 两端仅传递、显示白名单名称，不输出响应值、正文、URL 或凭据；这类错误不能直接当作登录过期或服务器实际漏数据的证据。

用户已核对一次真实作业列表，并提供未交空列表的计数样本；新增检查曾因不必要地要求 iDisplayStart 而报错。取消此响应条件、保留数组和筛选总数校验后，用户于 2026-12-03 确认重读返回全部作业，本次真实兼容验证通过。快照保存 CLI 和基准推进尚未实现，读取失败没有覆盖快照的路径。

[19 项作业读取测试](node/read-homeworks.test.mjs)覆盖三类列表、字段与时间转换、空列表、可选请求失败、各普通列表缺失/截断/失败、超时、会话失效、错误脱敏、重复 ID 保持和进程参数。另有 [12 项响应检查测试](node/homework-response.test.mjs)与[保存登录测试](node/saved-reader.test.mjs)，覆盖计数类型、缺失筛选总数、分页参数未回显不影响完整结果、超过 30 条的完整结果、重登后截断不返回新会话及诊断白名单。完整 Python 248 项、Node 64 项及加载检查通过，无跳过；全部使用假文件和模拟 fetch，不访问真实账号。

**作业快照**：`previous.json`、`current.json` 都是记录列表，四个字段均为字符串；空列表 `[]` 有效。

```json
[
  {
    "course_id": "course_42",
    "assignment_id": "hw_7",
    "title": "第七次作业",
    "due_at": "2026-11-30 23:59"
  }
]
```

**课程映射**：JSON 对象，键为平台课程 ID，值为本地课程目录名；空对象 `{}` 有效。

```json
{
  "course_42": "Algebra-1"
}
```

**作业绑定**：记录列表；两个平台 ID 和本地课程是字符串，`local_number` 是正整数，不接受布尔值。平台身份和本地位置均不能重复。

```json
[
  {
    "course_id": "course_42",
    "assignment_id": "hw_7",
    "local_course": "Algebra-1",
    "local_number": 9
  }
]
```

首次使用时，由你明确准备内容为 `[]` 的绑定文件。上面的非空列表仅演示已保存记录的结构；文件缺失仍然报错，不会自动初始化。快照和绑定记录允许额外字段，比较目前只检查标题和截止时间的变化。

字段类型和函数契约集中记录于 [assignment_data.py](scripts/assignment_data.py)；文件校验与保存见 [assignment_storage.py](scripts/assignment_storage.py)。

离线函数 `save_assignments(path, assignments, *, overwrite=False)` 已由 AI 辅助实现：先校验字段与身份，再写同目录 UTF-8 临时文件；默认用硬链接发布，拒绝覆盖，只有 overwrite=True 才替换。支持 ~，拒绝目标符号链接，不创建父目录、不自动备份；失败时清理本次临时文件。当前尚无快照保存 CLI，真实读取到比较基准的自动衔接仍待完成。

## 4. CLI 命令参考

表中 `[]` 表示可选参数，不要把方括号输入终端。`--number` 的 CLI 范围为 `1` 到 `2147483647`。

| Action 与参数 | 行为 | 执行方式 |
|---|---|---|
| `Status` | 显示仓库、分支、origin、课程及下一编号、配置和 Git 状态 | 只读，不接受 `--apply` |
| `CompareAssignments --previous <path> --current <path> [--course-mapping <path>] [--bindings <path>]` | 比较快照并展示默认课程、具体绑定；所有提供的文件都会校验 | 只读，不接受 `--apply` |
| `BindAssignment --current <path> --course-id <id> --assignment-id <id> --course <name> --number <n> --bindings <path>` | 确认一项平台作业到现有本地作业的绑定，六项参数均必填 | 默认预览，`--apply` 备份并保存 JSON；无 Git 写操作 |
| `ImportSession --session-file <path> [--overwrite]` | 将隐藏输入的 Cookie 和 CSRF token 保存到仓库外的本地 JSON；不验证平台认证 | 默认预览，`--apply` 保存；已有文件另需 `--overwrite`；无网络或 Git 写操作 |
| `Login [--overwrite]` | 隐藏输入凭据，验证后存入 macOS 钥匙串 | 默认预览；`--apply` 登录并保存，替换已有登录另需 `--overwrite` |
| `ForgetLogin` | 只移除本程序的钥匙串项目，不退出浏览器或删除 JSON | 默认预览，`--apply` 移除 |
| `ReadCourses [--session-file <path>]` | 默认使用钥匙串登录读取课程，也可指定旧会话文件 | 立即执行，不接受 `--apply`；钥匙串模式可自动登录并更新会话，不写映射、快照或 Git |
| `ReadHomeworks --course-id <id> [--session-file <path>]` | 读取一个平台课程的作业 ID、标题和截止时间 | 同上；不取单份详情、不下载或保存快照，不改绑定或 Git |
| `NewCourse --course <name>` | 更新 `main`，创建课程 `.gitkeep`，提交并推送 `main` | 默认预览，`--apply` 执行 |
| `NewHomework --course <name> [--number <n>] [--semester <text>] [--language auto\|zh\|en] [--display-course <text>] [--open]` | 更新 `main`，创建作业分支、模板及 PDF 放行规则，提交并推送新分支 | 默认预览，`--apply` 执行 |
| `Compile [--course <name>] [--number <n>]` | 在目标目录运行 `latexmk -xelatex`，生成 PDF 和日志 | 立即执行，不接受 `--apply` |
| `Sync [--course <name>] [--number <n>] [--message <text>]` | 仅暂存目标作业目录，有变化时提交，然后推送当前分支 | 默认预览，`--apply` 执行 |
| `Switch --branch <name>` | 切换到已有本地分支，并从对应 origin 分支 `pull --ff-only` | 默认预览，`--apply` 执行 |
| `Finish` | 推送当前作业分支，更新 `main`，合并、推送 `main`，再尝试删除远程和本地作业分支 | 默认预览，`--apply` 执行 |
| `Open [--course <name>] [--number <n>] [--tool <tool>]` | 打开仓库、课程或作业对应的工具 | 立即执行，不接受 `--apply` |

### 4.1 新建课程和作业

```sh
python3 tools/homework/scripts/homework.py NewCourse --course "新课程名称"
python3 tools/homework/scripts/homework.py NewHomework --course Analysis-1
```

确认计划后，在对应命令末尾加 `--apply`。这两个操作均涉及提交和远程推送。

- 创建、切换和完成作业要求工作区干净，预览也会检查；已有修改需由你决定如何处理。
- `NewCourse` 只创建课程目录中的 `.gitkeep`，不自动写入课程配置。
- 默认新编号为课程内所有纯数字目录名的最大值加一；`--number` 可显式指定目标，已有目录或分支会被拒绝。
- `NewHomework` 执行时会更新 `main`，然后重新计算未显式指定的编号和模板默认值。因此预览不锁定自动编号；需要固定已核对的编号时显式提供 `--number`。
- 学期来自 `homework.config.json` 的 `courses.<name>.semester`，可用 `--semester` 覆盖。
- 语言在 `auto` 下优先从最近数字作业中的主 `.tex` 继承，再使用配置的 `defaultLanguage`；`--language zh` 或 `en` 可显式覆盖。
- 显示名优先使用 `--display-course`，否则尝试继承最近作业的 `\config` 第一项，默认使用目录名。未配置且无法继承语言时，需要显式提供语言；未配置学期时需要 `--semester`。
- `--open` 仅用于新建成功后打开 VS Code，预览时不会打开。

### 4.2 编译、同步和完成

```sh
python3 tools/homework/scripts/homework.py Compile --course Analysis-1 --number 7
python3 tools/homework/scripts/homework.py Sync --message "完成本次作业"
python3 tools/homework/scripts/homework.py Finish
```

`Compile` 和 `Sync` 可以从当前 `<course>-HW<number>` 分支推断省略的课程和编号；不能推断时显式提供。`Sync` 还要求当前分支与目标作业完全一致，执行时拒绝任何已有暂存改动；未变化时只推送，不制造空提交。其他目录的未暂存改动不会被顺带暂存。

`Finish` 始终以当前作业分支为目标，不靠 `--course` 或 `--number` 选择另一份作业。先检查预览中的分支名，确认后才加 `--apply`。通常先用 `Sync --apply` 保存并推送作业，再在干净工作区执行 `Finish --apply`。

合并后的 `main` 推送失败时，保留本地合并和分支；推送成功后清理分支失败是 warning，不把已完成的合并误报为失败。本地分支使用安全删除，不强制删除。

### 4.3 切换和打开

```sh
python3 tools/homework/scripts/homework.py Switch --branch main
python3 tools/homework/scripts/homework.py Open --course Analysis-1 --number 7 --tool code
```

`Switch` 需要对应的本地分支已存在，并在切换后更新该分支；加 `--apply` 才执行。

`Open` 的 `--tool` 可选 `code`（默认）、`finder`、`web`、`desktop`；`explorer` 是 `finder` 的兼容别名。未指定课程和编号时打开仓库；仅指定课程则打开课程目录，指定编号时定位作业，此时省略的课程可从作业分支推断。`web` 打开 origin 对应的 GitHub 仓库首页，`desktop` 打开仓库，二者不跳转到具体作业页面。

### 4.4 比较与绑定

以下路径、ID 和编号为示例；使用前替换为自己的快照文件和已经核对的本地目标。数据目录需由你准备，命令不会自动创建。

```sh
python3 tools/homework/scripts/homework.py CompareAssignments \
  --previous /path/to/data/previous.json \
  --current /path/to/data/current.json \
  --course-mapping /path/to/data/course_mapping.json \
  --bindings /path/to/data/bindings.json

python3 tools/homework/scripts/homework.py BindAssignment \
  --current /path/to/data/current.json \
  --course-id course_42 --assignment-id hw_7 \
  --course Algebra-1 --number 9 \
  --bindings /path/to/data/bindings.json
```

第一条只读；第二条默认预览。确认后给第二条加 `--apply`，成功后重新运行第一条即可查询保存的绑定。以后持续使用同一份绑定文件，不用当前快照重建它。

### 4.5 本地会话导入

用户编写了 CLI 注册、隐藏输入与保存流程，创建/替换预览及测试由 AI 辅助补充。先指定仓库外位置预览；以下路径为占位示例：

```sh
python3 tools/homework/scripts/homework.py ImportSession \
  --session-file "/path/to/private/session.json"
```

- 默认显示规范化目标、创建或替换操作及预览提示，不读取输入、不创建目录。目标已存在时，预览和执行都需要 `--overwrite`。
- 确认后在同一命令上加 `--apply`，在自己的本地终端分别隐藏输入 Cookie header 值和 CSRF token；已有文件还需显式加 `--overwrite`。输入为空、隐藏输入不可用或输入中断时停止。
- 保存为 UTF-8 JSON 对象：`{"cookie_header": "...", "csrf_token": "..."}`，两个字段均为去除首尾空白后的非空字符串。新文件权限为 600，新建的直接父目录权限为 700；已有目录权限不改变。无历史备份，替换会丢弃旧缓存。
- 成功只表示本地文件保存完成。命令不访问网络或验证会话，不改变作业内容、Git 状态或绑定记录。

真实 Cookie 和令牌只由用户在本机输入，不放入命令参数、日志或 AI 对话。当前开发验收只用假值和临时目录；真实会话采集在 Node 读取入口准备好后单独进行。

### 4.6 读取平台课程

Action 由用户编写，AI 负责测试、入口注册与调用文档。用户在自己的终端准备好会话并核对访问范围后，可通过统一入口运行，以下路径为占位示例：

```sh
python3 tools/homework/scripts/homework.py ReadCourses
```

先通过 Login 设置钥匙串登录。此命令会发起网络请求，没有预览模式；不接受 --apply。成功显示学期 ID、课程数量、课程 ID 和英文名，空英文名显示 `(not given)`，同时保留 ID；空列表显示零条。所有数据取得且校验通过后才输出，失败不显示部分课程。

也可显式传 --session-file "/path/to/private/session.json" 使用旧模式：仓库内路径、目标符号链接和非普通文件会报错；文件不存在时交给底层加载处理。旧模式不启用自动密码登录。异常由入口转换为错误输出和退出码，不打印会话内容。命令不创建课程、不保存映射或快照，也不要求干净的 Git 工作区。2026-12-02 用户已确认旧模式真实课程输出正确；钥匙串模式仍待首次真实验证，自动测试只用假会话。

### 4.7 读取一门课程的作业

Action 与入口注册由用户完成，AI 辅助修正参数检查并编写测试、维护调用文档。使用 ReadCourses 返回的平台 course_id，不使用本地目录名 Algebra-1 代替：

```sh
python3 tools/homework/scripts/homework.py ReadHomeworks \
  --course-id "platform_course_id"
```

course_id 必填且不能全为空白；默认使用钥匙串登录，也可显式指定 --session-file 使用旧模式。命令立即查询，不接受 --apply。成功输出课程 ID、assignments 总数，以及每条 assignment_id、title、due_at；截止时间为空时显示 `(not given)`，空列表显示零条。全部读取和校验成功后才输出，失败不显示部分结果，错误和中断沿用入口退出码。

命令不保存快照或绑定、不下载附件、不初始化作业、不改变 Git。网络底层使用 SDK 的三类普通列表与可选优秀作业元数据查询，具体边界和完整性限制见前文。首次真实作业验证由用户在本机对代数-1 运行，与官方网页逐项核对所有提交状态下的数量、标题、平台身份及截止时间；CLI 成功不单独证明列表完整。

### 4.8 保存登录与自动重新登录

本功能由用户明确委托 AI 设计实现。目标是一次设置后按需自动登录；学校仍可撤销设备信任、要求二次认证，不能承诺永久免认证。没有后台定时保活。

```mermaid
flowchart LR
    C[读取命令] --> K[macOS 钥匙串<br/>凭据与缓存会话]
    K --> N[通过 stdin 管道交给 Node]
    N --> S{缓存是否有效}
    S -- 是 --> Q[查询数据]
    S -- 否 --> L[SDK 使用凭据重新登录一次]
    L --> Q
    Q --> V[Python 校验结果]
    V --> U[更新钥匙串中的会话]
    U --> O[显示课程或作业]
    L -- 密码错误或设备不受信任 --> B[记录阻止自动登录<br/>提示人工重新设置]
```

**首次设置（只由你在本机完成）**

1. 在 Chrome 官方身份认证页面打开开发者工具 Network，勾选 Preserve log；完成一次正常登录、所需的二次认证和信任设备。
2. 找到 `id.tsinghua.edu.cn` 的 `/do/off/ui/auth/login/check` 请求。在 Payload → Form Data 中复制 `fingerPrint` 的值。只复制这一字段的值，不含字段名；这是设备指纹，不是先前的 Cookie 或 `_csrf`。必须完成官方认证后再使用该值。若没看到请求，先确认 Network 在登录前已经打开；不要把完整请求、HAR 或指纹发送给 AI。
3. 在仓库根目录运行：

```sh
python3 tools/homework/scripts/homework.py Login --apply
```

按顺序输入学号/账号、学校密码和设备指纹，均隐藏输入（屏幕不显示字符是正常的）。程序用 SDK 验证登录，再保存一个 `Homework.network-learning` / `default` 钥匙串项目；失败不覆盖旧项目。macOS 可能弹出钥匙串访问授权。已有项目需要显式添加 --overwrite；更换密码或恢复设备信任后也用 Login --apply --overwrite 更新。

**日常使用与移除**

```sh
python3 tools/homework/scripts/homework.py ReadCourses
python3 tools/homework/scripts/homework.py ReadHomeworks --course-id "平台课程ID"
python3 tools/homework/scripts/homework.py ForgetLogin
```

ForgetLogin 默认只预览，确认移除时添加 --apply。它只删除该钥匙串项目，不注销官方网页，也不删除以前导入的 session.json。

**保存与失败行为**

- 一个钥匙串项目同时保存账号、密码、设备指纹、完整 Cookie jar 和 CSRF；不把这些值写入仓库、普通 JSON、环境变量、命令参数或日志。Python 与 Node 通过捕获的私有管道交换，输出给用户的只有业务结果和限定的错误信息。钥匙串依赖 macOS 的权限保护，不能视为与同用户的所有程序完全隔离。
- Python 只在执行本次登录/查询时读取该项目。SDK 复用有效会话，过期后重新登录并重试一次；成功且结果校验通过后保存更新的会话。每个请求上限 10 秒；包含 SSO 登录的整个 Node 操作上限 120 秒，旧会话文件模式仍为 30 秒。
- 网络故障保留原数据；密码错误或 DEVICE_NOT_TRUSTED 会记录阻止状态，之后的读取不会反复尝试登录，直到用户成功执行 Login --apply --overwrite。保存失败不报告查询成功。并行的钥匙串操作由本机文件锁拒绝，避免多个登录互相破坏会话；临时目录的锁文件不含任何凭据。
- 钥匙串适配使用 Python 标准库 ctypes 调用 [Apple Security API](https://developer.apple.com/documentation/security/secitemcopymatching(_:_:))，不新增 Python 依赖。实现独立于作业数据、Git 和附件管理。测试只操作假存储；原生符号/CF 数据转换已检查，真实钥匙串存取权限及本账号自动重登仍须用户首次设置和过期后实际验证。

## 5. 输出与失败处理

目前 CLI 输出供人阅读的文本，没有 `--json` 接口。

| 退出码 | 含义 |
|---|---|
| `0` | 正常完成，也包含预览、无需修改或只有默认课程差异提示 |
| `1` | 入口捕获的业务错误、文件错误或数据错误 |
| `2` | 参数解析错误，例如缺少 Action、未知选项或为只读命令添加 `--apply` |
| `130` | 入口捕获到用户中断 |

`Compile` 直接返回 `latexmk` 的退出码，可能与上表数字重叠，应结合编译输出判断。入口的 `ERROR:` 写入 `stderr`；比较的课程差异 warning 也写入 `stderr`，`Finish` 的分支清理 warning 当前打印到 `stdout`。

Git 操作分多步执行，不承诺失败时全部回到操作前：例如提交成功但推送失败，已有本地提交仍保留。根据错误和 `Status` 核对当前状态再处理，不用批量还原或清理命令消除现场。编译失败时保留源文件与日志。

## 6. 代码与验证入口

| 文件 | 职责 |
|---|---|
| [homework.py](scripts/homework.py) | 参数解析、仓库初始化和 Action 白名单分派 |
| [common.py](scripts/common.py) | 公共命令执行、路径、Git 和仓库规则 |
| [actions/](scripts/actions/) | 各 Action 的步骤安排和输出 |
| [assignment_data.py](scripts/assignment_data.py) | 快照比较、课程映射、绑定唯一性与新增绑定 |
| [assignment_storage.py](scripts/assignment_storage.py) | JSON 读取、校验、备份和保存 |
| [session_storage.py](scripts/session_storage.py) | 会话目标路径检查与保存，由 ImportSession 调用；仅经过离线验证 |
| [login_keychain.py](scripts/login_keychain.py) | 一项 macOS 钥匙串数据的存取与本机并发锁 |
| [saved_login.py](scripts/saved_login.py) | 隐藏输入、私有管道通信、错误处理与会话更新 |
| [saved-reader.mjs](node/saved-reader.mjs) | 复用 SDK 的凭据提供器、会话恢复及自动重登；仅由 Python 私有管道调用 |
| [learn_data.py](scripts/learn_data.py) | 将所选网络学堂客户端的记录转换为内部作业格式 |
| [learn_bridge.py](scripts/learn_bridge.py) | 启动短时 Node 进程，校验 JSON 输出后调用字段转换；当前用假数据验证 |
| [node/](node/) | 固定版本客户端、加载检查、会话与课程/作业读取脚本 |
| [tests/](tests/) | 数据规则、文件失败路径、CLI 与跨命令流程测试 |

运行完整测试，或只运行离线业务串联场景：

```sh
python3 -B -m unittest discover -s tools/homework/tests -v
python3 -B -m unittest discover -s tools/homework/tests \
  -p test_homework.py -k offline_assignment_workflow -v
```

测试使用临时目录和隔离仓库。离线场景验证比较、预览、保存、重读、快照缺项及重复执行，不访问网络学堂。`test_learn_bridge.py` 还会启动真实 Node 进程读取假数据；缺少 Node 时这部分测试会显示跳过，不能视为通信已验收。

课程和作业列表已分别接入 ReadCourses、ReadHomeworks；课程已真实验证，作业列表仍待用户核对。作业比较仍使用本地 JSON，自动保存快照尚未实现。附件下载、自动衔接作业初始化与转录、平台辅助提交属于后续开发；具体进度以开发计划为准。
