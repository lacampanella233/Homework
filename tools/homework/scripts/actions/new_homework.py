import shutil
from common import HomeworkError, latex_text, open_target


def show_plan(repo, args, plan):
    _, branch, number, _, semester, language, display = plan
    steps = [
        'switch to main and pull origin/main with --ff-only',
        f'create and switch to branch {branch}',
        f'create {args.course}/{number}/{number}.tex and copy root homework.sty',
        f'semester={semester}; language={language}; course label={display}',
        'allow only the compiled homework PDF via the assignment .gitignore',
        f'commit and push {branch} with upstream',
    ]
    if args.open:
        steps.append('open the assignment in VS Code after push')
    repo.plan(f'create {args.course} homework {number}', steps)


def run(repo, args):
    repo.clean('create homework')
    plan = repo.new_assignment(args)
    number = plan[2]
    show_plan(repo, args, plan)
    if not args.apply:
        print(f'Preview only; pass --number {number} with --apply to use this assignment number.')
        return
    initialize(repo, args, plan)


def initialize(repo, args, plan, *, on_commit=None):
    path, branch, number, style, semester, language, display = plan
    repo.git('switch', 'main')
    repo.git('pull', '--ff-only', 'origin', 'main')
    repo.clean('create homework')
    refreshed_plan = repo.new_assignment(args)
    if refreshed_plan != plan:
        show_plan(repo, args, refreshed_plan)
        raise HomeworkError('Homework plan changed after updating main; review the new plan before applying.')
    repo.git('switch', '-c', branch)
    path.mkdir()
    shutil.copyfile(style, path / 'homework.sty')
    source = '\\documentclass{article}\n' + f'\\usepackage[{language}]{{homework}}\n\n' + f'\\config{{{display}}}{{{latex_text(semester)}}}{{{number}}}\n\n' + '\\begin{document}\n\n\n\n\\end{document}\n'
    (path / f'{number}.tex').write_text(source, encoding='utf-8')
    (path / '.gitignore').write_text(f'# Allow the compiled homework PDF; other PDFs remain ignored.\n!/{number}.pdf\n', encoding='utf-8')
    repo.git('add', '--', repo.git_path(path))
    repo.git('commit', '-m', f'Initialize {branch}')
    if on_commit:
        on_commit(repo.git('rev-parse', 'HEAD'))
    repo.git('push', '--set-upstream', 'origin', branch)
    print(f'Created and pushed {branch}.')
    if args.open:
        open_target(repo, path, 'code')
