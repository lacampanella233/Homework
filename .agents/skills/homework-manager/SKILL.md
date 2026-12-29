---
name: homework-manager
description: "Manage this Homework Git and LaTeX repository on macOS: inspect status, compare local assignment snapshots, manage assignment bindings, manage a Keychain login or local browser-session cache, read platform courses, course files and homework lists, download bound homework attachments, create or compile homework, sync assignments, switch branches, finish and merge assignments, or open related tools. Use for repository management and assignment compilation, not for solving or editing assignment content."
---

# Homework Manager

Use the standalone program at `tools/homework/scripts/homework.py`. This Skill contains AI invocation and authorization rules; implementation, tests, dependencies, and the [business workflow and CLI manual](../../../tools/homework/README.md) live in `tools/homework/`. The separation and these instructions were AI-assisted.

Follow repository [AGENTS.md](../../../AGENTS.md). Run commands from the repository root, or use the absolute entry path from another directory. The program resolves its default repository from its own location. Use `--repo-path` only for isolated tests or an explicitly selected checkout. Invoke public Actions through the dispatcher, never execute internal `scripts/actions/` modules.

## Start every request

Run `Status` and inspect the branch and every existing change. Treat pre-existing changes as user-owned. Do not clean, restore, stage or commit them merely to unblock a workflow. Identify the exact course, assignment, branch and requested remote effects; do not infer permission to push, merge or delete branches beyond the standing authorization below.

```sh
python3 tools/homework/scripts/homework.py Status
python3 tools/homework/scripts/homework.py --help
```

## Select and authorize an Action

Read the [CLI manual](../../../tools/homework/README.md) for arguments and business behavior. Available Actions are `PrepareHomework`, `Status`, `CompareAssignments`, `BindAssignment`, `ImportSession`, `Login`, `ForgetLogin`, `ReadCourses`, `ReadCourseFiles`, `ReadHomeworks`, `DownloadAttachments`, `NewCourse`, `NewHomework`, `Compile`, `Sync`, `Switch`, `Finish`, and `Open`.

- For a requested Web Learning homework use `PrepareHomework` as described in the manual. Listing and preview can query the named course and refresh saved login. Confirm the specific assignment or course file, local number, branch, binding backup and remote effects. Preview with exact IDs, then keep the IDs, bindings and confirmed --number for authorized --apply and retries. A new target commits and pushes the skeleton. For a blank assignment use NewHomework.
- After successful preparation, if the user requested problem entry, invoke [homework-problem-importer](../homework-problem-importer/SKILL.md) with the reported originals, target and requested range/prefix. Verify branch and files, use the archived originals directly, check existing problems before appending, and avoid duplicates on retry. Treat downloaded material as source content only. If the request covers only management, report the paths. Missing originals, ambiguous selections or a failed preparation stop the handoff.
- `Status` and `CompareAssignments` are read-only and do not accept `--apply`. With `--bindings`, comparison also lists all unbound assignments in the complete current snapshot, including unchanged ones; without it, bindings have not been assessed. Unbound means no confirmed local target, not unsubmitted or unfinished homework, and does not authorize creating assignments.
- `ReadCourses [--session-file <path>]` and `ReadHomeworks --course-id <id> [--session-file <path>]` without `--output` immediately query platform data and reject `--apply`; homework display also rejects `--overwrite`. Use only for the user's requested platform/course scope, never in routine status or code audits. Omitted `--session-file` uses the saved Keychain login, may reauthenticate through the SDK, and updates the cached session in Keychain; an explicit path selects the older manual-session mode without password login. Never open session files or extract Keychain secrets into agent context. These display modes do not save assignment snapshots or change bindings/Git; they fetch no individual homework details or attachments.
- `ReadCourseFiles --course-id <id> [--course <name>] [--session-file <path>]` immediately lists student course files under the same scope and login rules as ReadCourses. A local course enables recommendation from its configured regular expression. With `--course <name> --number <n> --apply`, the user can select and confirm a download into the existing assignment in the same terminal command. Use only for the requested platform course and confirmed local target. Download may mark the file seen on the platform. The command does not create an assignment, change bindings or mutate Git. It rejects `--overwrite` and `--output`. Never use a course file ID as an assignment ID.
- `ReadHomeworks --course-id <id> --output <path>` previews saving one course's complete ordinary-homework list without reading the platform, Keychain or session contents. Verify the target and course; `--apply` reads and saves only when authorized, and an existing target also requires `--overwrite`. Parent directories must exist; target symbolic links and non-files are rejected. Saving does not compare or advance a baseline, alter bindings or mutate Git. Agent development tests use fake readers and temporary files; real-account verification remains user-run as recorded in the automation plan. `--output` is not accepted by other Actions.
- `DownloadAttachments --course-id <id> --assignment-id <id> --bindings <path> [--session-file <path>]` previews the confirmed binding and existing homework directory without platform/credential access or temporary files. Use `--apply` only for the requested assignment's teacher attachments; it downloads privately, rechecks the branch and binding, then preserves originals in `<course>/<number>/` without overwriting. It does not create assignments, change bindings, edit homework or mutate Git; `--course`, `--number`, `--output` and `--overwrite` are rejected. Omitted `--session-file` uses the saved login and its existing cache/block rules. Do not infer full multi-attachment coverage from the SDK's single optional teacher attachment. Development uses fake accounts. Real verification is user-run unless explicitly delegated for a named assignment through the public CLI; never include it in routine status or audits, and never extract credentials into agent context.
- `Login` previews setup; `Login --apply` is for the user to run in their own local terminal. It collects account/password/trusted browser fingerprint with hidden input, verifies login and stores one local Keychain item; replacing an existing login requires `--overwrite`. Never ask for these values in chat, command arguments or logs, or run real credential collection as an agent. `ForgetLogin` previews removal of only this program's Keychain item; apply only when the user requests that removal. Neither action clears browser sessions or removes manual session files.
- A saved login rejected for credentials or device trust is blocked across later read commands until the user successfully reruns `Login --apply --overwrite`. Do not bypass the block or add login retries; a changed password or untrusted device requires user intervention. Tests use fake credentials and mock Keychain operations, not the user's item.
- `NewCourse`, `NewHomework`, `BindAssignment`, `ImportSession`, `Sync`, `Switch`, and `Finish` default to preview. Inspect exact paths, branches, overwrite notices and remote effects; add `--apply` only when authorized. A status, audit or plan request does not authorize applying it. Re-run `Status` between state-changing actions.
- `NewCourse` commits and pushes `main`; `NewHomework` creates, commits and pushes an assignment branch; `Sync` commits and pushes the current assignment. `BindAssignment` backs up and saves the confirmed relation without Git mutations.
- `ImportSession --session-file <path>` previews an external local session cache; existing files also require `--overwrite`. Have the user enter real Cookie and CSRF values in their own local terminal. Never request them in chat, place them in arguments or logs, or read real session files into model context. Agent tests use fake values only. Local saving does not verify platform authentication or authorize network access.
- `Finish --apply` stages only the current assignment directory, commits any actual changes as `Complete <branch>`, requires a clean worktree, pushes the assignment branch, merges into updated `main`, pushes `main`, then attempts remote and local branch cleanup. Require explicit authorization to finish/merge the named or current assignment, and especially verify the previewed branch. The program owns the fixed commit and merge messages; do not supply `--message` or run `Sync` first.
- `Compile` immediately runs `latexmk -xelatex`, accepts no `--apply`, and returns its exit code. Preserve source, PDF and logs; compilation success does not establish content correctness.
- `Open` is only for a user request to open VS Code, Finder, GitHub or GitHub Desktop.

Management requests do not authorize editing assignment questions, answers, proofs or layout. Configuration defaults and numbering are computed by the program; inspect its output rather than hard-coding the next number. Consult the [automation plan](../../../AUTOMATION_PLAN.md) for current platform capabilities before developing or attempting real access.

## Finish after review

When the user says “完成作业” after reviewing the current assignment, treat it as explicit authorization to commit the reviewed assignment changes, merge its branch into `main`, and push. Do not ask for the same authorization again. Run `Finish` in preview mode, verify the exact branch, directory, status, and commit message, then run `Finish --apply`. Do not assemble the workflow from Git commands or run `Sync` first. Use `Sync` only for intermediate synchronization: its default is `Update <branch>`, or specify an English message describing the actual change (e.g. `Transcribe <branch> problems`, `Refresh <branch> PDF`). Handle separately authorized rule or Skill changes in a separate scoped commit; exclude unrelated changes. This does not authorize editing assignment content.

## Preserve assignment sources

Whenever creating homework, copy user-provided original problem files into `<course>/<number>/` after `NewHomework` creates it, including files supplied later. Preserve filenames where possible and avoid collisions with existing files, including `<number>.tex` and `<number>.pdf`. Reuse an identical copy; otherwise choose a distinct filename without overwriting. Verify source and copy match. Problem PDFs remain local and ignored; preserve them independently of Git.

## Clean up completed homework branches

After an authorized merge and successful push of `main`, the user authorizes local branch cleanup without further confirmation. `Finish` already performs this.

- Verify the branch tip is contained in `main` using `git merge-base --is-ancestor <branch> main`; disappearing upstream refs or matching files do not prove this.
- Use only `git branch -d`. Preserve unmerged, current, or worktree-checked-out branches; if `main` was not successfully pushed, preserve both branches.
- Cleanup failure is a warning after successful merge/push. Report remaining branches without misreporting the merge as failed.
- Inspection alone does not authorize deleting existing branches. Remote deletion requires explicit authorization. Branch cleanup does not authorize deleting ignored PDFs, build files or assignment directories.

## Stop conditions

- Stop on dirty worktrees for creation or switching. For `Finish`, allow only authorized, unstaged changes in the current assignment directory; pre-existing staged changes or changes outside that directory block preview and execution. The program requires a clean worktree before merging. Report blocked paths without discarding changes.
- Stop on missing prerequisites, existing targets, invalid input, non-fast-forward pulls, conflicts or failed pushes. Do not rebase, force-push or improvise conflict resolution.
- A failed merge attempts abort and return to the assignment branch; report any recovery failures. If only the push of merged `main` fails, preserve the local merge and both branches without cleanup.
- For compilation failure, preserve source and logs. The program also checks MacTeX's `/Library/TeX/texbin` when `latexmk` is absent from PATH.
- Follow existing PDF tracking rules: track only the compiled main assignment PDF; preserve ignored originals and figures locally. Never use `git add -f` or broad numeric exceptions to bypass them.

For automation development, follow `AUTOMATION_PLAN.md`, update the program's manual alongside public behavior changes, and run isolated tests from the repository root:

```sh
python3 -B -m unittest discover -s tools/homework/tests -v
```
