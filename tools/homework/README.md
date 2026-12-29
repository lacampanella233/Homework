# Homework Manager：业务逻辑与 CLI 手册

Homework Manager 提供本地作业管理命令：查询仓库、创建课程和作业、编译、同步与完成作业，以及读取网络学堂课程、课程文件和作业、保存与比较快照、登记平台与本地作业的对应关系、下载题目附件、管理本机登录和浏览器会话缓存。

程序位于 `tools/homework/`，可从终端、VS Code Task 或 AI 调用；Skill 指导 AI 使用同一个 CLI。

本文由 AI 辅助编写。仓库规则见 [AGENTS.md](../../AGENTS.md)，Codex 操作约束见 [SKILL.md](../../.agents/skills/homework-manager/SKILL.md)。开发计划与进度单独记录在 [AUTOMATION_PLAN.md](../../AUTOMATION_PLAN.md)。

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

### 网络学堂依赖

平台读取需要 Node.js >=22。Node 客户端使用固定版本的 `@robertying/thu-learn-lib`，实际版本见 [package.json](node/package.json) 和 [package-lock.json](node/package-lock.json)。在仓库根目录安装并检查：

```sh
npm --prefix tools/homework/node ci --ignore-scripts --no-audit --no-fund
npm --prefix tools/homework/node run check
```

`npm ci` 按锁文件安装，会替换 `tools/homework/node/node_modules`；该目录由 Git 忽略。`--ignore-scripts` 禁用依赖安装脚本，无需全局安装客户端。加载检查只检查客户端接口，不登录或查询课程。

## 2. 业务流程

### 2.1 日常作业管理

```text
Status 查询
→ NewHomework 创建作业分支、目录和模板
→ 录入题目、人工编写作业
→ Compile 编译并检查 PDF
→ Sync（可选）保存并推送中途进度
→ Finish 提交最终改动、推送、合并到 main、推送并清理作业分支
```

新课程先通过 `NewCourse` 创建。`NewHomework` 生成作业骨架，题目转录由现有 [Problem Importer Skill](../../.agents/skills/homework-problem-importer/SKILL.md) 配合 Codex 处理；管理命令不负责解题。编译成功只表示编译器完成工作，数学内容仍需检查。

作业位于 `<course>/<number>/<number>.tex`，分支名为 `<course>-HW<number>`。新作业复制根目录当前版本的 `homework.sty`，保留旧作业中的历史副本。同名编译 PDF 可追踪，其他题目和图形 PDF 保持本地、被 Git 忽略；原件不能只依靠 Git 恢复。

### 2.1.1 从网络学堂准备作业

`PrepareHomework` 将选题、初始化、绑定和归档串起来。课程配置 `homeworkFileSource` 缺省为 `homework`。Analysis-1 已设为 `course_files`，沿用 `homeworkFilePattern` 推荐。以下 ID 和编号均为示例。

先列出候选。命令会使用保存登录，也可传 `--session-file`。普通作业可用 `--current` 指定已有快照进行离线预览。课程文件会列出完整列表和可用的推荐。

```sh
python3 tools/homework/scripts/homework.py PrepareHomework --course Physics-1 --course-id course_a
python3 tools/homework/scripts/homework.py PrepareHomework --course Analysis-1 --course-id course_b
```

选定后用对应命令预览。普通作业需要已有的仓库外绑定文件，首次使用时准备内容为 `[]` 的文件。课程文件需同时提供两个 ID。

```sh
python3 tools/homework/scripts/homework.py PrepareHomework --course Physics-1 --course-id course_a \
  --assignment-id hw_a --bindings "$HOME/Library/Application Support/Homework/bindings.json"
python3 tools/homework/scripts/homework.py PrepareHomework --course Analysis-1 --course-id course_b \
  --entry-id entry_b --file-id file_b
```

核对来源、目标和推送计划，在所选命令末尾加预览提示的 `--number 9 --apply`（用实际编号）。新目标会更新 main、创建并推送初始化分支。普通作业再备份并写入绑定、下载教师附件。课程文件复核文件身份后直接归档。已绑定的目标须在对应作业分支上执行，可先用 `Switch`。成功时最后一行 `homework-problem-importer:` 后的 JSON 给出分支、原件实际路径及目标主文件。请求 Codex 录入时可同时指定题号范围和前缀，由 Skill 完成转录与编译。

**重试**　保留相同的来源 ID、编号和绑定路径，先预览再执行。初始化提交生成后，程序在本机 Git 公共目录保存 `homework-<摘要>.json`，记录来源身份、目标、提交和推送结果。推送失败时复核本地提交与远程分支后补推，绑定或下载失败可接着处理。重复下载会复用相同原件。无附件时停止交接。初始化提交前中断、记录缺失或分支冲突时用 `Status` 核对现场。记录随本机 Git 目录保存，其他克隆需另行核实。管理命令通过同仓库文件锁协调创建、切换、绑定、归档、同步和完成操作。

### 2.2 作业识别与绑定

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
- 信息相同的作业不列入新增或更新；只在旧快照中出现的记录不产生删除操作。新增和更新各自保持当前快照中的顺序。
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
| `Unbound assignments (N)` | 提供绑定文件后，从完整当前快照查询的全部未绑定作业 |

未提供对应文件时，省略对应行，表示本次未查询该来源。如果默认课程与已有绑定不同，仅对本次显示的受影响记录向 `stderr` 输出 `WARNING:`，继续展示，退出码仍为 `0`。

“新增”和“未绑定”是独立概念：绑定 B 后，继续比较同一对快照，B 仍属于新增，只是现在会显示它的本地位置。

`CompareAssignments` 提供 `--bindings` 时，在新增和更新之后追加 `Unbound assignments (N)`，按 `(course_id, assignment_id)` 从完整 current 快照筛选并保持原顺序。没有变化的作业也会出现；某条作业可能同时属于新增/更新和未绑定，因此三项数量不能相加。提供课程映射时，未绑定列表也显示默认课程或 `(unmapped)`。未绑定只表示缺少本地对应关系，不等于未提交或未完成，不自动创建作业。

不提供 --bindings 时，不显示该部分，表示未查询而非未绑定数量为 0；提供空绑定列表 [] 时，完整当前快照中的全部作业都是未绑定。全部已绑定或当前快照为空时显示 0。此查询不修改快照、映射、绑定或 Git。

**确认和保存**

`BindAssignment` 根据当前快照中的两个平台 ID 选择作业，目标课程和编号必须显式提供。它不读取课程映射替你选择目标，也不创建作业目录；目标目录及同名 `.tex` 必须已存在。

- 已有完全相同的绑定：无需修改，不备份、不保存。
- 同一平台作业已绑定到其他位置，或目标已被其他平台作业占用：报错，不自动改绑。
- 新增关系：保留其他记录，预览展示目标和备份覆盖行为；加 `--apply` 后重新读取校验，先备份旧文件，再保存新列表。

备份固定为原文件名加 `.bak`，例如 `bindings.json.bak`，每次覆盖上一次备份，只保留上一版。备份失败停止保存；保存使用同目录临时文件替换目标，失败会报错，已完成的备份保留。没有自动恢复、历史轮换或并发写入协调机制。

### 2.3 网络学堂读取与快照比较

网络适配层通过 [robertying/thu-learn-lib](https://github.com/robertying/thu-learn-lib) 读取平台数据。`ReadCourses` 查询当前学期的学生课程；`ReadHomeworks` 查询指定课程的普通作业列表，可按授权保存快照，再交给 `CompareAssignments` 比较。

```mermaid
flowchart TD
    H[ReadCourses 获取平台课程 ID] --> A[选择一门课程与登录方式]
    A --> K[ReadCourseFiles 列出文件并推荐]
    K --> J[选中文件并确认后归档到已有作业]
    A --> P[ReadHomeworks --output 预览保存路径]
    P --> F[确认后重新运行并加 --apply]
    F --> N[读取作业列表]
    N --> V{列表完整且字段有效}
    N -- 网络或认证错误 --> E[报错并保留旧快照]
    V -- 否 --> E
    V -- 是 --> S[安全保存快照并显示结果]
    S -- 保存失败 --> E
    S --> C[CompareAssignments 比较同课程的两份快照]
    Previous[上一份完整快照] --> C
    B[可选课程映射与绑定文件] --> C
    C --> O[展示新增、更新及未绑定作业]
    O --> R[下次将本次快照传给 --previous]
```

作业快照分支中，预览不请求平台，添加 `--apply` 后才读取和保存。不指定 `--output` 则立即读取并显示列表。每门课程单独保留快照，下次直接选择本次文件作为 `--previous`。提供 `--bindings` 后，未绑定查询始终检查完整当前快照，包括没有变化的作业。

**课程文件与作业条目**

老师直接将题目上传到“课程文件”时，即使作业列表为空，也可以用 `ReadCourseFiles` 找到题目。程序查询文件和分类，按平台返回的顺序展示完整列表。指定本地课程后，程序可以根据该课程的正则规则推荐文件。指定已有作业目录并加 `--apply` 后，可以在同一次命令中选中并确认下载。流程无需平台作业 ID 或绑定文件。

分类查询失败时仍展示文件。主列表缺失、格式异常或同一课程内的条目 ID 重复时，整次查询报错，不显示部分结果。只有平台明确返回空列表时才显示零条。课程文件没有作业截止时间，上传时间仅用于辨认文件。

**普通作业的读取范围与完整性**

- SDK 合并未交、已交未批、已批三类普通作业列表，额外查询优秀作业元数据；优秀作业不会作为额外普通记录输出，其查询失败不影响普通列表。
- 三类普通列表任一失败，整次读取失败，不返回部分作业。明确的空列表是合法结果，错误不会被当成空列表。
- 成功响应的 `aaData` 必须为数组，`iTotalDisplayRecords` 必须为非负安全整数或纯数字字符串，数组长度必须等于该总数。
- `iTotalDisplayRecords` 是筛选后总数，不使用筛选前的 `iTotalRecords`；不要求响应回显 `iDisplayStart`、`iDisplayLength`，不以 30 条限制数量。
- 不自动翻页；发现截断或计数异常就报错。完整性检查依赖服务端计数准确。
- 读取命令不获取单份作业详情、下载附件、创建本地作业或提交答案，也不修改绑定或 Git。保存快照需要显式指定 `--output`。

**模块分工**

Node 子进程调用 SDK，通过 JSON 向 Python 传递数据；Python 负责字段校验与转换、CLI、比较和存储。诊断与数据分开，不输出密码、Cookie 或令牌。平台读取与绑定保存相互独立，具体本地位置通过 `BindAssignment` 确认。

### 2.4 本地原件归档

[archive_attachment](scripts/attachment_storage.py) 将原始附件保存到对应的 `<course>/<number>/`，返回实际保存文件的 `Path`。它是供 `DownloadAttachments` 复用的底层 Python 接口，调用即复制文件。

```text
archive_attachment(source, assignment_dir) -> Path
```

- `source`、`assignment_dir` 接受字符串或 `Path`，支持 `~` 和相对路径；相对路径按终端工作目录解释。
- 调用方根据已确认的作业绑定解析目标目录；目录必须预先存在，不存在时先通过 `NewHomework` 初始化。源文件必须为普通文件，源文件和目标目录均不能是符号链接。
- 文件名取自 `source.name`，尽量保留原名，例如 `Algebra-1/7/HW7.pdf`；下载适配需在临时目录保留经过校验的原始附件名。同名同内容复用；同名不同内容另存为 `HW7-2.pdf`、`HW7-3.pdf` 等，再次保存相同版本会复用对应文件。不同原始文件名分别保留。
- `<number>.*`（包括主 `.tex`、编译 PDF 和日志）、`homework.sty`、`latexmkrc` 等名称会加 `source-` 前缀，点号开头的名称加 `source` 前缀。例如附件 `7.pdf` 保存为 `source-7.pdf`，即使尚未编译也不会占用 `7.pdf`；`.gitignore` 保存为 `source.gitignore`。非法路径字符、控制字符及不安全结尾报错。
- 先复制到作业目录中的临时文件，完整复制后才发布正式文件；失败或中断时清理临时文件，不修改源文件。SHA-256 仅用于比较内容，不作为文件名或另建内容库。
- 已有文件从不覆盖；重名目录或符号链接会跳过并选择下一编号，不跟随链接。原始题目 PDF 继续被 Git 忽略，只有编译后的 `<number>.pdf` 放行；Git 不能恢复这些原件，需要时另外备份。
- 函数只保存字节，不判断 PDF 或下载响应是否有效，不访问网络或改变绑定。平台作业到目录的对应关系复用现有绑定。

### 2.5 附件读取与临时下载

[homework-attachments.mjs](node/homework-attachments.mjs) 提供下载和暂存的底层 Node 接口，由 `DownloadAttachments` 和 `ReadCourseFiles` 的下载模式复用。

```text
readHomeworkAttachments(helper, courseId, assignmentId) -> Promise<attachments>
downloadAttachment(helper, attachment, temporaryDir, {requestTimeout = 10000}) -> Promise<file>
downloadHomeworkAttachments(helper, courseId, assignmentId, temporaryDir) -> Promise<files>
```

- `helper` 是已有会话客户端。读取时先查询指定课程的列表，以 `baseId` 对应的 `assignmentId` 精确选择一条，再调用 SDK 的 `getHomeworkDetail`；身份缺失或重复报错。
- 当前 SDK 只暴露一份教师题目附件，因此结果为 0 或 1 条。不选择参考答案、学生提交文件或批改附件；真实使用需核对网页，不能据此保证多附件场景完整。
- 内部附件对象仅含 SDK 的 `id`、`name`、`downloadUrl`。下载地址可能包含认证参数，只在 Node 内存中使用，不写入日志或持久记录。
- 下载复用 SDK 的 `download` 处理会话、Cookie、CSRF 和受限重登。底层请求不跟随重定向；重定向、HTTP 错误、空文件、部分响应、长度不符或超时均报错并清理本次临时文件。
- `temporaryDir` 必须是调用方准备的私有临时目录，拒绝直接符号链接。文件按经过校验的原名写入，权限为 600，已有目标不覆盖。文件名中的目录分隔符、控制字符等报错。
- HTML 错误响应不能作为普通 PDF 或图片保存；PDF 还检查前 1024 字节中的 `%PDF-` 标记。这是基础响应检查，不是完整的 PDF 解析或内容正确性验证；其他格式不做专门的文件结构校验。
- 成功返回 `{attachment_id, filename, path, size}`，其中 `size` 为实际字节数，不包含 URL 或凭据。调用方核对路径位于自己的临时目录后，再通过 `archive_attachment` 保存到已确认的作业目录，并负责清理临时目录。

## 3. JSON 数据约定

文件使用 UTF-8。以下 ID、日期和本地位置均为格式示例；文件名由调用方选择，没有隐式的默认数据目录。状态文件优先保存在仓库外，以便跨作业分支使用。

**课程列表**：Node 向 Python 传递的对象；`ReadCourses` 将其显示为文本。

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

**平台作业记录**：Node 向 Python 传递的列表，保留 SDK 字段名。

```json
[
  {"baseId": "hw_1", "title": "Homework 1", "deadline": "2026-12-08T23:59:00+08:00"}
]
```

Python 将 `baseId` 转为 `assignment_id`、`deadline` 转为 `due_at`，并添加查询上下文中的 `course_id`。`baseId` 对应平台作业 `zyid`；SDK 的 `id` 是学生作业记录 `xszyid`，不作为快照身份。三个 SDK 字段均须为字符串，转换后继续检查重复身份。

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

快照保存先校验字段与身份，再写同目录临时文件，完成后发布到目标路径。默认拒绝覆盖；`ReadHomeworks --output` 仅在同时指定 `--apply --overwrite` 时允许替换已有文件。父目录必须存在，目标不能是符号链接；保存不自动备份，失败时清理临时文件。

## 4. CLI 命令参考

表中 `[]` 表示可选参数，不要把方括号输入终端。`--number` 的 CLI 范围为 `1` 到 `2147483647`。

| Action 与参数 | 行为 | 执行方式 |
|---|---|---|
| `Status` | 显示仓库、分支、origin、课程及下一编号、配置和 Git 状态 | 只读，不接受 `--apply` |
| `PrepareHomework --course <name> --course-id <id>` | 列出候选，指定来源 ID 后预览初始化和归档，见 2.1.1 | 带确认编号和 `--apply` 后创建或续跑并交接原件 |
| `CompareAssignments --previous <path> --current <path> [--course-mapping <path>] [--bindings <path>]` | 比较快照并展示默认课程、具体绑定；所有提供的文件都会校验 | 只读，不接受 `--apply` |
| `BindAssignment --current <path> --course-id <id> --assignment-id <id> --course <name> --number <n> --bindings <path>` | 确认一项平台作业到现有本地作业的绑定，六项参数均必填 | 默认预览，`--apply` 备份并保存 JSON；无 Git 写操作 |
| `ImportSession --session-file <path> [--overwrite]` | 将隐藏输入的 Cookie 和 CSRF token 保存到仓库外的本地 JSON；不验证平台认证 | 默认预览，`--apply` 保存；已有文件另需 `--overwrite`；无网络或 Git 写操作 |
| `Login [--overwrite]` | 隐藏输入凭据，验证后存入 macOS 钥匙串 | 默认预览；`--apply` 登录并保存，替换已有登录另需 `--overwrite` |
| `ForgetLogin` | 只移除本程序的钥匙串项目，不退出浏览器或删除 JSON | 默认预览，`--apply` 移除 |
| `ReadCourses [--session-file <path>]` | 默认使用钥匙串登录读取课程，也可指定会话文件 | 立即执行，不接受 `--apply`；钥匙串模式可自动登录并更新会话，不写映射、快照或 Git |
| `ReadCourseFiles --course-id <id> [--course <name>] [--session-file <path>]` | 列出课程文件，指定本地课程时按配置推荐 | 立即查询，显示完整列表 |
| `ReadCourseFiles --course-id <id> --course <name> --number <n> --apply [--session-file <path>]` | 选择课程文件并归档到已有作业 | 交互确认后下载，保留已有文件 |
| `ReadHomeworks --course-id <id> [--session-file <path>]` | 读取一个平台课程的作业 ID、标题和截止时间 | 立即执行，不接受 `--apply` 或 `--overwrite`；不保存快照，不改绑定或 Git |
| `ReadHomeworks --course-id <id> --output <path> [--session-file <path>] [--overwrite]` | 读取并保存单课程快照 | 默认预览；`--apply` 才读取和保存，已有目标另需 `--overwrite` |
| `DownloadAttachments --course-id <id> --assignment-id <id> --bindings <path> [--session-file <path>]` | 将指定平台作业的教师附件保存到已绑定的作业目录 | 默认预览；`--apply` 下载和保存，不覆盖已有文件，无 Git 写操作 |
| `NewCourse --course <name>` | 更新 `main`，创建课程 `.gitkeep`，提交并推送 `main` | 默认预览，`--apply` 执行 |
| `NewHomework --course <name> [--number <n>] [--semester <text>] [--language auto\|zh\|en] [--display-course <text>] [--open]` | 更新 `main`，创建作业分支、模板及 PDF 放行规则，提交并推送新分支 | 默认预览，`--apply` 执行 |
| `Compile [--course <name>] [--number <n>]` | 在目标目录运行 `latexmk -xelatex`，生成 PDF 和日志 | 立即执行，不接受 `--apply` |
| `Sync [--course <name>] [--number <n>] [--message <text>]` | 仅暂存目标作业目录，有变化时提交，然后推送当前分支 | 默认预览，`--apply` 执行 |
| `Switch --branch <name>` | 切换到已有本地分支，并从对应 origin 分支 `pull --ff-only` | 默认预览，`--apply` 执行 |
| `Finish` | 提交当前作业目录的改动（如有），推送当前作业分支，更新 `main`，合并、推送 `main`，再尝试删除远程和本地作业分支 | 默认预览，`--apply` 执行 |
| `Open [--course <name>] [--number <n>] [--tool <tool>]` | 打开仓库、课程或作业对应的工具 | 立即执行，不接受 `--apply` |

### 4.1 新建课程和作业

```sh
python3 tools/homework/scripts/homework.py NewCourse --course "新课程名称"
python3 tools/homework/scripts/homework.py NewHomework --course Analysis-1
```

确认计划后，`NewCourse` 加 `--apply` 执行。`NewHomework` 请把预览中的编号显式传给 `--number`，再加 `--apply`。这两个操作均涉及提交和远程推送。

- 创建和切换要求工作区干净，预览也会检查；完成作业允许已获授权的当前作业目录内未暂存改动，合并前仍须干净。
- `NewCourse` 只创建课程目录中的 `.gitkeep`，不自动写入课程配置。
- 默认新编号为课程内所有纯数字目录名的最大值加一；`--number` 可显式指定目标，已有目录或分支会被拒绝。
- `NewHomework` 会在更新 `main` 前后校验计划。若自动编号或显示的模板默认值发生变化，程序展示新计划并以非零状态停止，届时 `main` 已更新，尚未创建作业分支。若目标目录或分支已被占用，直接报错。省略 `--number` 的执行以该次运行开始时的计划为准。要让另一次预览的编号在执行时保持固定，使用预览提示的 `--number`。
- 学期来自 `homework.config.json` 的 `courses.<name>.semester`，可用 `--semester` 覆盖。
- 语言在 `auto` 下优先从最近数字作业中的主 `.tex` 继承，再使用配置的 `defaultLanguage`；`--language zh` 或 `en` 可显式覆盖。
- 显示名优先使用 `--display-course`，否则尝试继承最近作业的 `\config` 第一项，默认使用目录名。未配置且无法继承语言时，需要显式提供语言；未配置学期时需要 `--semester`。
- `--open` 仅用于新建成功后打开 VS Code，预览时不会打开。

### 4.2 编译、同步和完成

```sh
python3 tools/homework/scripts/homework.py Compile --course Analysis-1 --number 7
python3 tools/homework/scripts/homework.py Sync
python3 tools/homework/scripts/homework.py Finish
```

`Compile` 和 `Sync` 可以从当前 `<course>-HW<number>` 分支推断省略的课程和编号；不能推断时显式提供。`Sync` 还要求当前分支与目标作业完全一致，执行时拒绝任何已有暂存改动；未变化时只推送，不制造空提交。其他目录的未暂存改动不会被顺带暂存。

`Finish` 始终以当前作业分支为目标，不接受 `--course`、`--number`、`--branch` 或 `--message`。预览与执行均拒绝已有暂存改动和作业目录外的改动（忽略文件不计）；确认预览中的分支、路径和提交信息后加 `--apply`。程序仅暂存当前作业目录，有实际改动时提交，核对工作区干净后推送作业分支并合并。无需先调用 `Sync`；已同步的作业不会制造空提交。

#### 提交命名

| 操作 | 提交信息 |
|---|---|
| 新建课程 | `Add new course: <course>` |
| 新建作业 | `Initialize <branch>` |
| 普通同步 | `Update <branch>` |
| 完成作业 | `Complete <branch>` |
| 合并作业 | `Merge homework branch <branch> to main (via Homework Manager)` |

普通 `Sync --message` 可指定实际变化的英文描述，例如 `Transcribe Analysis-1-HW10 problems` 或 `Refresh Analysis-1-HW10 PDF`。`Finish` 的完成和合并提交信息固定由程序生成。历史提交无需修改。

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

第一条只读，指定 --bindings 后还显示完整当前快照的未绑定列表；第二条默认预览。确认后给第二条加 `--apply`，成功后重新运行第一条可查询保存的绑定及剩余未绑定记录。只想查询当前未绑定作业时，可把 --previous 和 --current 都指向同一快照，新增/更新为 0 仍可显示未绑定列表。以后持续使用同一份绑定文件，不用当前快照重建它。

要连续比较，先用 `--previous A.json --current B.json` 查看变化。下次导出到新文件 `C.json` 后，改用 `--previous B.json --current C.json`，直接沿用 `B.json` 原有路径。

### 4.5 本地会话导入

会话文件模式使用官方网页登录后的 Cookie 和 CSRF token，不启用自动密码登录。先指定仓库外位置预览；以下路径为占位示例：

```sh
python3 tools/homework/scripts/homework.py ImportSession \
  --session-file "/path/to/private/session.json"
```

- 默认显示规范化目标、创建或替换操作及预览提示，不读取输入、不创建目录。目标已存在时，预览和执行都需要 `--overwrite`。
- 确认后在同一命令上加 `--apply`，在自己的本地终端分别隐藏输入 Cookie header 值和 CSRF token；已有文件还需显式加 `--overwrite`。输入为空、隐藏输入不可用或输入中断时停止。
- 保存为 UTF-8 JSON 对象：`{"cookie_header": "...", "csrf_token": "..."}`，两个字段均为去除首尾空白后的非空字符串。新文件权限为 600，新建的直接父目录权限为 700；已有目录权限不改变。无历史备份，替换会丢弃旧缓存。
- 成功只表示本地文件保存完成。命令不访问网络或验证会话，不改变作业内容、Git 状态或绑定记录。

在官方网页登录后，从 Chrome Network 中同一个成功的网络学堂请求获取 Cookie header 值和解码后的 `_csrf` 查询参数。通过本机终端隐藏输入，不放入命令参数、日志或 AI 对话。Cookie header 应为 `name=value; other=value`，不是浏览器导出的 Cookie 文件；缓存过期后需重新导入。日常使用可选择 [钥匙串登录](#48-保存登录与自动重新登录)，减少手动导入。

### 4.6 读取平台课程

先通过 `Login` 设置本机登录，再读取当前学期课程：

```sh
python3 tools/homework/scripts/homework.py ReadCourses
```

此命令会发起网络请求，没有预览模式；不接受 `--apply`。成功显示学期 ID、课程数量、课程 ID 和英文名，空英文名显示 `(not given)`，同时保留 ID；空列表显示零条。所有数据取得且校验通过后才输出，失败不显示部分课程。

也可显式传 `--session-file "/path/to/private/session.json"` 使用会话文件模式：仓库内路径、目标符号链接、非普通文件或文件缺失均报错。该模式不启用自动密码登录，会话过期后需重新导入。异常由入口转换为错误输出和退出码，不打印会话内容。命令不创建课程、不保存映射或快照，也不要求干净的 Git 工作区。

#### 4.6.1 查找与下载课程作业文件

从 `ReadCourses` 的结果中复制目标课程的 `course_id`，替换下方的 `platform_course_id`。默认使用钥匙串中的保存登录，必要时自动重新登录，校验成功后更新会话缓存。

```sh
python3 tools/homework/scripts/homework.py ReadCourseFiles --course-id "platform_course_id"
```

已有仓库外的手动会话文件时，可以改用以下命令。会话失效时需要重新导入。

```sh
python3 tools/homework/scripts/homework.py ReadCourseFiles --course-id "platform_course_id" \
  --session-file "$HOME/Library/Application Support/Homework/session.json"
```

以下为模拟输出。

```text
course_id: platform_course_id
files: 1 in total

[1] 第九次作业
category: 习题
uploaded_at: 2026-12-10T12:30:00+08:00
type: pdf | size: 195008 bytes
entry_id: entry_9 | file_id: file_9
```

- `[1]` 是本次列表序号。标题是网页显示名，可能没有扩展名。缺少分类、上传时间或类型时显示 `(not given)`。
- `entry_id` 标识这门课中的文件条目，`file_id` 标识实际存储的文件。多个条目可能指向同一个文件。两者都不能用作 `DownloadAttachments` 的 `--assignment-id`。

要让程序推荐文件，在 `homework.config.json` 的 `courses` 中为对应课程添加 `homeworkFilePattern`，与现有的 `semester`、`defaultLanguage` 并列。例如可添加以下字段。

```json
{
  "homeworkFilePattern": "(?i)(作业|homework|problem[ _-]*set)"
}
```

程序用 Python 正则搜索网页标题，按实际上传时间推荐匹配项中最新的一项。未配置规则时可以直接手选。没有匹配、最新时间并列或某个匹配项的时间无法解析时，由你从完整列表选。无效的正则会在查询前报错。

已有作业目录时，可以用同一条命令查询、选择并下载。将例子里的平台课程 ID、本地课程名和作业编号换成实际值。

```sh
python3 tools/homework/scripts/homework.py ReadCourseFiles --course-id "platform_course_id" \
  --course Algebra-1 --number 7 --apply
```

有推荐时按回车选中它，或者输入任意文件的列表序号，也可以输入 `q` 退出。核对选中的标题和目标路径后输入 `y` 才下载。只想查看推荐时，传 `--course` 即可。下载模式要求目标目录及主 `.tex` 已存在，下载前重新核对条目 ID 和存储文件 ID。

归档优先保留平台下载响应提供的安全文件名，缺失时使用列表标题及可用的类型后缀。同名同内容复用，同名不同内容另存。平台可能把下载文件标为已读。该命令不接受 `--overwrite` 或 `--output`。

### 4.7 读取一门课程的作业

使用 `ReadCourses` 返回的平台 `course_id`，不要用本地目录名 `Algebra-1` 代替：

```sh
python3 tools/homework/scripts/homework.py ReadHomeworks \
  --course-id "platform_course_id"
```

`course_id` 必填且不能全为空白；默认使用钥匙串登录，也可显式指定 `--session-file` 使用会话文件模式。无 --output 时立即查询，不接受 --apply/--overwrite。成功输出课程 ID、assignments 总数，以及每条 assignment_id、title、due_at；截止时间为空时显示 `(not given)`，空列表显示零条。全部读取和校验成功后才输出，失败不显示部分结果，错误和中断沿用入口退出码。

可选保存一门课程的全部普通作业，以下先预览，确认后加 --apply：

```sh
python3 tools/homework/scripts/homework.py ReadHomeworks \
  --course-id "platform_course_id" \
  --output "$HOME/Library/Application Support/Homework/current.json"
```

- 预览只检查输出路径和覆盖许可，显示课程、绝对路径及创建/替换操作，不读取平台、钥匙串或会话内容，不创建文件或目录。
- --apply 后才读取并安全保存；已有目标还需 --overwrite。保存成功后显示作业结果和保存路径，失败不显示保存成功。
- 路径展开 ~，相对路径按终端工作目录解释；父目录须已存在，拒绝目标符号链接和已有非普通文件。建议存仓库外，但不会禁止仓库内路径；不新增备份。
- 合法空列表可保存为 []。读取/校验失败不写快照，写入失败保留原文件；数据格式复用现有四字段列表，可直接交给 CompareAssignments。--output 仅适用于 ReadHomeworks。

保存不自动比较或推进基准，不修改绑定、不下载附件、不初始化作业、不改变 Git。读取范围和完整性检查见 [网络学堂读取与快照比较](#23-网络学堂读取与快照比较)。

### 4.8 保存登录与自动重新登录

设置一次后，读取命令按需复用会话或自动登录。学校仍可撤销设备信任、要求二次认证，因此不能保证永久免认证。程序没有后台定时保活。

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
2. 找到 `id.tsinghua.edu.cn` 的 `/do/off/ui/auth/login/check` 请求。在 Payload → Form Data 中复制 `fingerPrint` 的值。只复制这一字段的值，不含字段名；这是设备指纹，与 Cookie 或 `_csrf` 不同。必须完成官方认证后再使用该值。若没看到请求，先确认 Network 在登录前已经打开；不要把完整请求、HAR 或指纹发送给 AI。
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
- Python 只在执行本次登录/查询/下载时读取该项目。SDK 复用有效会话，过期后重新登录并重试一次；成功且结果校验通过后保存更新的会话。每个请求或附件传输上限 10 秒；钥匙串模式的整个 Node 操作上限 120 秒。会话文件模式的列表读取上限为 30 秒，附件下载进程上限为 120 秒。
- 网络故障保留原数据；密码错误或 DEVICE_NOT_TRUSTED 会记录阻止状态，之后的读取不会反复尝试登录，直到用户成功执行 Login --apply --overwrite。保存失败不报告查询成功。并行的钥匙串操作由本机文件锁拒绝，避免多个登录互相破坏会话；临时目录的锁文件不含任何凭据。
- SDK 的 `NOT_LOGGED_IN`（自动重登后仍无可用会话）、`ERROR_FETCH_FROM_ID`（认证票据获取失败）、`ERROR_ROAMING`（票据交接后的网络学堂会话建立失败）、`INVALID_RESPONSE`、`UNEXPECTED_STATUS` 分别显示固定安全错误码。ERROR_ROAMING 附加经过整数范围检查的 HTTP 状态码；不输出原始响应、URL、票据或凭据，也不因此阻止保存凭据或增加认证重试。先根据具体错误定位，不把所有失败都当成需要重新输入密码。

### 4.9 下载已绑定作业的附件

先确认平台作业与本地目录的绑定，再预览：

```sh
python3 tools/homework/scripts/homework.py DownloadAttachments \
  --course-id "platform_course_id" \
  --assignment-id "platform_assignment_id" \
  --bindings "/path/to/bindings.json"
```

- 三项参数均必填。目标完全取自绑定，不接受 `--course`、`--number`、`--output` 或 `--overwrite`。未绑定时先用 `BindAssignment` 确认；目标目录及同名 `.tex` 必须存在，命令不创建作业。
- 默认只检查本地绑定、目标和会话路径，展示平台身份、目标目录、登录方式及保留规则；不读取平台、会话内容或钥匙串，不创建临时文件。
- 核对后在同一命令末尾添加 `--apply`。默认使用保存登录，可通过 `--session-file "/path/to/private/session.json"` 选择手动会话；后者不自动密码登录。
- 每次运行都会读取当前绑定。执行先下载到私有临时目录，校验返回的文件路径、名称及大小，随后与本次下载开始时的分支、绑定和目标比较；变化时停止并要求重新预览。目标路径和主 `.tex` 拒绝符号链接。
- 最终使用 [附件保存规则](#24-本地原件归档)：保留原名、相同版本复用、新版加序号、避开主文件及配置。成功显示实际路径和大小；`Attachment available` 也可能表示复用了已有副本。
- 失败或中断清理本次临时目录，不报告保存成功。无教师附件时显示 SDK 未返回附件；若预期存在，应核对官方网页。当前 SDK 的单附件限制见 [附件读取与临时下载](#25-附件读取与临时下载)。
- 不改绑定、不编辑正文、不提交或推送 Git；允许工作区已有未提交修改。保存登录模式可更新缓存会话，或在凭据被拒绝时记录既有的自动登录阻止状态。原始题目 PDF 仍被 Git 忽略。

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

## 6. 程序结构

| 文件 | 职责 |
|---|---|
| [homework.py](scripts/homework.py) | 参数解析、仓库初始化和 Action 白名单分派 |
| [common.py](scripts/common.py) | 公共命令执行、路径、Git 和仓库规则 |
| [actions/](scripts/actions/) | 各 Action 的步骤安排和输出 |
| [assignment_data.py](scripts/assignment_data.py) | 快照比较、课程映射、绑定唯一性与新增绑定 |
| [assignment_storage.py](scripts/assignment_storage.py) | JSON 读取、校验、备份和保存 |
| [attachment_storage.py](scripts/attachment_storage.py) | 附件保存到对应作业目录、保留原名、处理重名及失败清理 |
| [attachment_bridge.py](scripts/attachment_bridge.py) | 手动会话下载进程调用，以及两种会话返回的临时文件核验 |
| [homework-attachments.mjs](node/homework-attachments.mjs) | 指定作业的教师附件读取、SDK 下载与临时响应检查 |
| [session_storage.py](scripts/session_storage.py) | 会话目标路径检查与保存，由 ImportSession 调用 |
| [login_keychain.py](scripts/login_keychain.py) | 一项 macOS 钥匙串数据的存取与本机并发锁 |
| [saved_login.py](scripts/saved_login.py) | 隐藏输入、私有管道通信、错误处理与会话更新 |
| [saved-reader.mjs](node/saved-reader.mjs) | 复用 SDK 的凭据提供器、会话恢复及自动重登；仅由 Python 私有管道调用 |
| [learn_data.py](scripts/learn_data.py) | 将所选网络学堂客户端的记录转换为内部作业格式 |
| [learn_bridge.py](scripts/learn_bridge.py) | 启动短时 Node 进程，校验 JSON 输出后调用字段转换 |
| [node/](node/) | 固定版本客户端、加载检查、会话与课程/作业读取脚本 |
| [tests/](tests/) | 数据规则、文件失败路径、CLI 与跨命令流程测试 |
