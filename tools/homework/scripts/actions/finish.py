import re
from common import HomeworkError, preview


def run(repo, args):
    branch = repo.branch()
    match = re.fullmatch(r'(.+)-HW([1-9][0-9]*)', branch)
    if not match:
        raise HomeworkError('Finish must run from a homework branch, not main or another branch.')
    _, _, path = repo.assignment(match.group(1), int(match.group(2)))
    relative = repo.git_path(path)
    message = f'Complete {branch}'
    repo.check_assignment_commit(relative, require_clean_outside=True)
    repo.plan(f'finish and merge {branch}', [f'stage only {relative}', f'commit if changed: {message}', 'require a clean worktree before merging', f'push origin/{branch}', 'switch to main and pull origin/main with --ff-only', f'merge {branch} into main with --no-ff and push main', f'after successful main push, delete origin/{branch} and local {branch}'])
    print('Current status:\n' + repo.git('status', '--short', '--branch'))
    if preview(args):
        return
    repo.commit_assignment(relative, message, require_clean_outside=True)
    repo.clean('finish homework')
    repo.git('push', 'origin', branch)
    try:
        repo.git('switch', 'main')
        repo.git('pull', '--ff-only', 'origin', 'main')
    except HomeworkError:
        repo.git_result('switch', branch)
        raise
    try:
        repo.git('merge', '--no-ff', branch, '-m', f'Merge homework branch {branch} to main (via Homework Manager)')
    except HomeworkError as error:
        abort = repo.git_result('merge', '--abort')
        back = repo.git_result('switch', branch)
        raise HomeworkError(f'Merge failed; homework branch was preserved. Abort exit: {abort.returncode}; return-to-branch exit: {back.returncode}.\n{error}')
    try:
        repo.git('push', 'origin', 'main')
    except HomeworkError as error:
        raise HomeworkError(f'The merge exists locally on main, but pushing main failed. No branch was deleted.\n{error}')
    print(f'Merged and pushed {branch} to main.')
    if repo.git_result('merge-base', '--is-ancestor', branch, 'main').returncode:
        print(f'WARNING: cannot verify {branch} is an ancestor of main; no branch was deleted.')
        return
    for arguments in [('push', 'origin', '--delete', branch), ('branch', '-d', branch)]:
        result = repo.git_result(*arguments)
        if result.returncode:
            print('WARNING: branch cleanup failed: ' + result.stdout.strip())
