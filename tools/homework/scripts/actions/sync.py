from common import HomeworkError, preview


def run(repo, args):
    course, number, path = repo.assignment(args.course, args.number)
    branch = repo.branch()
    if branch != f'{course}-HW{number}':
        raise HomeworkError('Sync must run on the matching homework branch.')
    relative = repo.git_path(path)
    message = args.message or f'Update {branch}'
    repo.plan(f'sync {course} homework {number}', [f'stage only {relative}', f'commit if changed: {message}', 'push the current branch'])
    print('Current status:\n' + repo.git('status', '--short', '--branch'))
    if preview(args):
        return
    repo.commit_assignment(relative, message)
    repo.git('push', 'origin', branch)
    print(f'Synced {branch}; unrelated working-tree changes were not staged.')
