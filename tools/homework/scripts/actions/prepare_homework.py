"""AI-assisted preparation of one confirmed homework and its original files."""

import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from actions import bind_assignment, download_attachments, new_homework, read_course_files, read_homeworks
from assignment_data import add_assignment_binding, build_binding_index
from assignment_storage import load_assignments, load_bindings
from common import HomeworkError
from session_storage import validate_session_path


def select_source(repo, args, source):
    """List candidates or resolve the exact IDs supplied by the caller."""
    session = None
    if args.session_file:
        session = validate_session_path(args.session_file, repo.root)
        if not session.is_file():
            raise HomeworkError('Session file does not exist.')
    if source == 'course_files':
        if args.assignment_id or args.current or args.bindings or bool(args.entry_id) != bool(args.file_id):
            raise HomeworkError('Course files use --entry-id and --file-id together, without homework options.')
        rows, _, session = read_course_files.list_files(repo, args)
        if not args.entry_id:
            return None
        key = ('entry_id', 'file_id')
        ids = (args.entry_id, args.file_id)
    else:
        if args.entry_id or args.file_id:
            raise HomeworkError('Homework attachments require --assignment-id instead of file IDs.')
        rows = load_assignments(args.current) if args.current else read_homeworks.read_assignments(repo, args)
        rows = [row for row in rows if row['course_id'] == args.course_id]
        if not args.assignment_id:
            for row in rows:
                print(f"{row['assignment_id']} | {row['title']} | {row['due_at']}")
            print(f'Assignments: {len(rows)}')
            return None
        key = ('assignment_id',)
        ids = (args.assignment_id,)
    for row in rows:
        if tuple(row[field] for field in key) == ids:
            return row, session
    raise HomeworkError('Selected source missing or replaced. Review the list again.')


def save_progress(path, state):
    stream = NamedTemporaryFile(mode='w', dir=path.parent, delete=False, encoding='utf-8')
    temp = Path(stream.name)
    try:
        with stream:
            json.dump(state, stream)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def load_progress(path):
    if not path.exists():
        return None
    state = json.loads(path.read_text(encoding='utf-8'))
    fields = {'identity', 'file_id', 'course', 'number', 'commit', 'pushed'}
    if (not isinstance(state, dict) or not fields.issubset(state)
            or type(state['number']) is not int or state['number'] <= 0
            or type(state['pushed']) is not bool or not isinstance(state['commit'], str)):
        raise HomeworkError(f'Invalid preparation record: {path}')
    return state


def check_target(repo, args, branch, target):
    if repo.branch() != branch or repo.attachment_target(args.course, args.number) != target:
        raise HomeworkError('Branch or assignment changed. Check Status before continuing.')


def run(repo, args):
    if not args.course or not args.course_id or not args.course_id.strip():
        raise HomeworkError('PrepareHomework requires --course and --course-id.')
    if args.overwrite or args.open or args.previous or args.course_mapping or args.branch or args.message:
        raise HomeworkError('Unsupported PrepareHomework option.')
    if repo.course_path(args.course) != repo.root / args.course:
        raise HomeworkError('Course directory must not be a symbolic link.')
    settings = repo.config()['courses'].get(args.course, {})
    source = settings.get('homeworkFileSource', 'homework')
    if source not in ('homework', 'course_files'):
        raise HomeworkError('Invalid homeworkFileSource. Choose homework or course_files.')
    if args.apply and not args.number:
        raise HomeworkError('Pass the confirmed --number with --apply.')
    selected = select_source(repo, args, source)
    if selected is None:
        if args.apply:
            raise HomeworkError('Select the exact source IDs before applying.')
        return
    row, session = selected
    identity = [source, args.course_id, args.assignment_id or args.entry_id]
    digest = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
    journal = repo.common_dir() / f'homework-{digest}.json'
    state = load_progress(journal)
    bound = None
    if source == 'homework':
        if not args.bindings:
            raise HomeworkError('Provide --bindings for the selected assignment.')
        args.bindings = args.bindings.expanduser().absolute()
        backup = Path(str(args.bindings) + '.bak')
        if args.bindings.is_symlink() or backup.is_symlink() or repo.root in args.bindings.resolve().parents:
            raise HomeworkError('Use a regular external bindings file and backup.')
        if args.current and args.current.resolve() in (args.bindings.resolve(), backup.resolve()):
            raise HomeworkError('Keep the snapshot separate from bindings and backup.')
        bindings = load_bindings(args.bindings)
        bound = build_binding_index(bindings).get((args.course_id, args.assignment_id))
    if state:
        if state['identity'] != identity or state['file_id'] != args.file_id:
            raise HomeworkError('Recorded file identity changed. Review the source.')
        recorded = (state['course'], state['number'])
        if bound and bound != recorded:
            raise HomeworkError('Binding conflicts with recorded assignment.')
        bound = recorded
    if bound:
        if args.course != bound[0] or args.number not in (None, bound[1]):
            raise HomeworkError(f'Existing target is {bound[0]}/{bound[1]}.')
        args.number = bound[1]
    else:
        repo.clean('prepare homework')
        plan = repo.new_assignment(args)
        new_homework.show_plan(repo, args, plan)
        args.number = plan[2]

    branch = f'{args.course}-HW{args.number}'
    target = repo.root / args.course / str(args.number)
    if bound:
        check_target(repo, args, branch, target)
        if state and repo.git_result('merge-base', '--is-ancestor', state['commit'], 'HEAD').returncode:
            raise HomeworkError('Current branch does not contain the recorded initialization.')
    pending_push = state and not state['pushed']
    if pending_push:
        repo.clean('retry initialization push')
        if repo.git('rev-parse', 'HEAD') != state['commit']:
            raise HomeworkError('Initialization commit changed. Inspect the branch before retrying.')
        print(f"Retry push of {branch} at {state['commit']}")
    tex = target / f'{args.number}.tex'
    print(f"Source: {identity} | {row['title']} | {args.file_id or row.get('due_at', '')}")
    print(f'Archive into {target} | branch {branch} | transcription target {tex}')
    if source == 'homework':
        assignment = dict(row, local_course=args.course)
        if add_assignment_binding(bindings, assignment, args.number) != bindings:
            print(f'Add binding to {args.bindings}, replacing backup {args.bindings}.bak')
    if not args.apply:
        print(f'Preview only. Keep the selected IDs and pass --number {args.number} --apply.')
        return

    if not bound:
        state = dict(identity=identity, file_id=args.file_id, course=args.course,
                     number=args.number, pushed=False)

        def remember_commit(commit):
            state['commit'] = commit
            save_progress(journal, state)

        if repo.git('ls-remote', '--heads', 'origin', f'refs/heads/{branch}'):
            raise HomeworkError(f'Remote branch {branch} already exists.')
        new_homework.initialize(repo, args, plan, on_commit=remember_commit)
    elif pending_push:
        remote = repo.git('ls-remote', '--heads', 'origin', f'refs/heads/{branch}')
        if remote and remote.split()[0] != state['commit']:
            raise HomeworkError('Remote branch differs from the recorded initialization.')
        repo.git('push', '--set-upstream', 'origin', branch)
    check_target(repo, args, branch, target)
    if state and not state['pushed']:
        state['pushed'] = True
        save_progress(journal, state)
    if source == 'homework':
        latest = load_bindings(args.bindings)
        updated = add_assignment_binding(latest, assignment, args.number)
        if updated != latest and bound and not state:
            raise HomeworkError('Existing binding disappeared. Review the plan.')
        bind_assignment.save_if_changed(args.bindings, latest, updated)
        files = download_attachments.archive_teacher_files(repo, args, target, branch, session)
    else:
        files = [read_course_files.archive_course_file(repo, args, row, target, branch, session)]
    if not files:
        raise HomeworkError('No teacher file available. Supply the original before transcription.')
    check_target(repo, args, branch, target)
    print('homework-problem-importer: ' + json.dumps({
        'originals': [str(path) for path in files], 'target': str(tex), 'branch': branch,
    }, ensure_ascii=False))
