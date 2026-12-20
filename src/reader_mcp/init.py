"""Create a ready Reader vault or adopt an existing folder (#453)."""

import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import webbrowser

from .browse import Browse
from .search_guard import run_index
from .vault_config import read_default, record_default, resolve
from .voices import Registry

DEFAULT_VAULT_NAME = "Reader Vault"
_CHECKOUT_TEMPLATES = Path(__file__).resolve().parents[2] / "templates"
_PACKAGED_TEMPLATES = Path(__file__).resolve().parent / "templates"
_GITIGNORE = ".reader/\n.DS_Store\n"
_INBOX_README = "# Inbox\n\nDrop Markdown or PDF arrivals here for Reader to file.\n"
_TEMPLATE_FILES = (
    ("voices.read-only.json", "voices.json"),
    ("vault-AGENTS.md", "AGENTS.md"),
)
_STARTER_CANDIDATES = (
    "library/.gitkeep",
    "inbox/README.md",
    ".obsidian/.gitkeep",
    ".gitignore",
    "voices.json",
    "AGENTS.md",
)


def _template_text(name: str) -> str:
    for base in (_PACKAGED_TEMPLATES, _CHECKOUT_TEMPLATES):
        candidate = base / name
        if candidate.is_file():
            return candidate.read_text(encoding="utf-8")
    raise ValueError(f"Missing packaged template: {name}")


_GIT_OVERRIDE_VARS = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_COMMON_DIR",
)


def _git_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in _GIT_OVERRIDE_VARS}
    env.setdefault("GIT_TERMINAL_PROMPT", "0")
    return env


def _git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=_git_env(),
        capture_output=True,
        text=True,
        check=check,
    )


def _git_config_value(cwd: Path, key: str, *, include_local: bool) -> str:
    if include_local:
        return _git(cwd, "config", key, check=False).stdout.strip()
    for scope in ("--global", "--system"):
        res = _git(cwd, "config", scope, key, check=False)
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    return ""


def _has_git_identity(target: Path, *, has_existing_repo: bool) -> bool:
    cwd = target if target.is_dir() else Path.cwd()
    cfg_name = _git_config_value(cwd, "user.name", include_local=has_existing_repo)
    cfg_email = _git_config_value(cwd, "user.email", include_local=has_existing_repo)
    author_name = os.environ.get("GIT_AUTHOR_NAME", "").strip() or cfg_name
    author_email = os.environ.get("GIT_AUTHOR_EMAIL", "").strip() or cfg_email
    committer_name = os.environ.get("GIT_COMMITTER_NAME", "").strip() or cfg_name
    committer_email = os.environ.get("GIT_COMMITTER_EMAIL", "").strip() or cfg_email
    return bool(author_name and author_email and committer_name and committer_email)


def _check_unrecognized_data(target: Path) -> None:
    for name in ("library", "inbox", ".reader", ".obsidian"):
        entry = target / name
        if entry.is_symlink() or (entry.exists() and not entry.is_dir()):
            raise ValueError(
                f"{entry} exists but is not a regular directory. Nothing was changed or repaired."
            )
    for rel in ("voices.json", "AGENTS.md", ".gitignore", "inbox/README.md", "indexes/settings.json"):
        file = target / rel
        if file.is_symlink() or (file.exists() and not file.is_file()):
            raise ValueError(
                f"{file} exists but is not a regular file. Nothing was changed or repaired."
            )
    voices_file = target / "voices.json"
    if voices_file.is_file():
        try:
            Registry(target).load()
        except (OSError, UnicodeError, ValueError) as exc:
            raise ValueError(
                f"Unrecognized Reader data in {voices_file}: {exc}. Nothing was changed or repaired."
            ) from exc
    settings_file = target / "indexes/settings.json"
    if settings_file.is_file():
        try:
            Browse(target).settings()
        except (OSError, UnicodeError, ValueError) as exc:
            raise ValueError(
                f"Unrecognized Reader data in {settings_file}: {exc}. Nothing was changed or repaired."
            ) from exc


def _is_existing_vault(target: Path) -> bool:
    return (
        target.is_dir()
        and (target / "library").is_dir()
        and (target / "inbox").is_dir()
        and (target / ".git").exists()
    )


def _resolve_target(raw_path: str | None, *, yes: bool) -> Path:
    if raw_path:
        return Path(os.path.abspath(Path(raw_path).expanduser()))
    default = Path.home() / DEFAULT_VAULT_NAME
    if yes or not sys.stdin.isatty():
        return Path(os.path.abspath(default))
    answer = input(f"Vault path [{default}]: ").strip()
    return Path(os.path.abspath(Path(answer or default).expanduser()))


def _populate_vault(
    root: Path,
    *,
    obsidian: bool,
    created_files: list[str],
    created_dirs: list[Path],
) -> None:
    for dirname in ("library", "inbox"):
        folder = root / dirname
        if not folder.exists() and not folder.is_symlink():
            folder.mkdir(parents=True)
            created_dirs.append(folder)
        if not any(folder.iterdir()):
            if dirname == "inbox":
                readme = folder / "README.md"
                readme.write_text(_INBOX_README, encoding="utf-8")
                created_files.append("inbox/README.md")
            else:
                keep = folder / ".gitkeep"
                keep.write_text("", encoding="utf-8")
                created_files.append(f"{dirname}/.gitkeep")

    if obsidian:
        obs = root / ".obsidian"
        if not obs.exists() and not obs.is_symlink():
            obs.mkdir(parents=True)
            created_dirs.append(obs)
        if obs.is_dir() and not any(obs.iterdir()):
            keep = obs / ".gitkeep"
            keep.write_text("", encoding="utf-8")
            created_files.append(".obsidian/.gitkeep")

    gitignore = root / ".gitignore"
    if not gitignore.exists() and not gitignore.is_symlink():
        gitignore.write_text(_GITIGNORE, encoding="utf-8")
        created_files.append(".gitignore")

    for src_name, dest_name in _TEMPLATE_FILES:
        dest = root / dest_name
        if not dest.exists() and not dest.is_symlink():
            dest.write_text(_template_text(src_name), encoding="utf-8")
            created_files.append(dest_name)


def _build_keyword_index(root: Path) -> None:
    if os.environ.get("READER_INDEX_WORKER") == "1":
        from .search import Search

        result = Search(root).index(semantic=False)
    else:
        result = run_index(root, semantic=False)
    if isinstance(result, dict) and result.get("complete") is False:
        raise ValueError("Keyword search index did not complete.")


def _web_command(target: Path) -> str:
    try:
        resolved = resolve(None)
    except (OSError, ValueError):
        resolved = None
    if resolved is not None and resolved.vault == target.resolve():
        return "reader web"
    return f"reader --root {shlex.quote(str(target))} web"


def _check_tracked_deletions(target: Path) -> None:
    tracked: set[str] = set()
    ls_files = _git(target, "ls-files", "-z", "--", *_STARTER_CANDIDATES, check=False)
    if ls_files.returncode == 0:
        tracked.update(p for p in ls_files.stdout.split("\0") if p)
    ls_tree = _git(target, "ls-tree", "-z", "--name-only", "HEAD", "--", *_STARTER_CANDIDATES, check=False)
    if ls_tree.returncode == 0:
        tracked.update(p for p in ls_tree.stdout.split("\0") if p)
    deleted = sorted(p for p in tracked if not (target / p).exists() and not (target / p).is_symlink())
    if deleted:
        names = ", ".join(deleted)
        raise ValueError(
            f"Refusing to overwrite pending deletion of tracked file(s): {names}. "
            "Commit or restore them before running `reader init --adopt`."
        )


def _rollback_created(
    created_files: list[str],
    created_dirs: list[Path],
    root: Path,
    git_created: bool,
    reader_created: bool = False,
    allow_git: bool = True,
) -> None:
    if allow_git and not git_created and created_files and (root / ".git").exists():
        _git(root, "rm", "--cached", "--quiet", "--ignore-unmatch", "--", *created_files, check=False)
    for rel in reversed(created_files):
        (root / rel).unlink(missing_ok=True)
    for folder in reversed(created_dirs):
        try:
            folder.rmdir()
        except OSError:
            pass
    if reader_created and (root / ".reader").is_dir():
        shutil.rmtree(root / ".reader", ignore_errors=True)
    if git_created and (root / ".git").is_dir():
        shutil.rmtree(root / ".git", ignore_errors=True)


def _init_git_and_commit(root: Path, created_files: list[str], state: dict[str, bool]) -> None:
    if not (root / ".git").exists():
        res = _git(root, "init", check=False)
        if res.returncode != 0:
            raise ValueError(f"git init failed: {(res.stderr or res.stdout).strip()}")
        state["git_created"] = True
    if created_files:
        add = _git(root, "add", "--", *created_files, check=False)
        if add.returncode != 0:
            raise ValueError(f"git add failed: {(add.stderr or add.stdout).strip()}")
        commit = _git(root, "commit", "--only", "-m", "Initialize Reader vault", "--", *created_files, check=False)
        if commit.returncode != 0:
            raise ValueError(f"git commit failed: {(commit.stderr or commit.stdout).strip()}")


def init_vault(
    raw_path: str | None = None,
    *,
    adopt: bool = False,
    trust_repo: bool = False,
    obsidian: bool = False,
    yes: bool = False,
    no_open: bool = False,
    port: int = 8766,
) -> dict[str, object]:
    target = _resolve_target(raw_path, yes=yes)
    if target.exists() and not target.is_dir():
        raise ValueError(f"{target} exists and is not a directory.")

    # Fail before creating or moving anything if the user's settings file is unreadable.
    current_default = read_default()

    if target.exists():
        _check_unrecognized_data(target)
        if _is_existing_vault(target):
            if current_default is None:
                record_default(target)
            return {
                "status": "already_initialized",
                "vault": str(target),
                "created_files": [],
                "web_command": _web_command(target),
            }
        has_entries = any(target.iterdir())
        if has_entries and not adopt:
            raise ValueError(
                f"{target} is not empty and is not a Reader vault. "
                "Re-run with --adopt to initialize it without moving or committing existing files."
            )

    git_marker = target / ".git"
    has_existing_repo = target.is_dir() and (git_marker.exists() or git_marker.is_symlink())
    git_skipped = has_existing_repo and not trust_repo
    if has_existing_repo and trust_repo:
        _check_tracked_deletions(target)
    if not git_skipped and not _has_git_identity(target, has_existing_repo=has_existing_repo):
        raise ValueError(
            "Git identity is not configured. Set user.name and user.email before running `reader init`:\n"
            '  git config --global user.name "Your Name"\n'
            '  git config --global user.email "you@example.com"'
        )

    use_staging = not target.exists() or not any(target.iterdir())
    created_files: list[str] = []
    created_dirs: list[Path] = []
    state = {"git_created": False}

    if use_staging:
        target.parent.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=".reader-init-", dir=target.parent))
        try:
            _populate_vault(staging, obsidian=obsidian, created_files=created_files, created_dirs=created_dirs)
            _build_keyword_index(staging)
            _init_git_and_commit(staging, created_files, state)
            if target.exists():
                target.rmdir()
            os.replace(staging, target)
        except BaseException:
            shutil.rmtree(staging, ignore_errors=True)
            raise
    else:
        reader_existed = (target / ".reader").exists()
        try:
            _populate_vault(target, obsidian=obsidian, created_files=created_files, created_dirs=created_dirs)
            _build_keyword_index(target)
            if not git_skipped:
                _init_git_and_commit(target, created_files, state)
        except BaseException:
            _rollback_created(
                created_files,
                created_dirs,
                target,
                state["git_created"],
                reader_created=not reader_existed,
                allow_git=not git_skipped,
            )
            raise

    config_path = record_default(target)
    return {
        "status": "initialized",
        "vault": str(target),
        "created_files": created_files,
        "git_skipped": git_skipped,
        "config_file": str(config_path),
        "web_command": _web_command(target),
        "obsidian": obsidian,
        "no_open": no_open,
        "port": port,
    }


def main(args) -> int:
    try:
        result = init_vault(
            args.path,
            adopt=args.adopt,
            trust_repo=args.trust_repo,
            obsidian=args.obsidian,
            yes=args.yes,
            no_open=args.no_open,
            port=args.port,
        )
    except (ValueError, OSError) as exc:
        print(f"Reader: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, indent=2))
        return 0

    if result["status"] == "already_initialized":
        print(f"Already a Reader vault: {result['vault']}")
        print(f"Run `{result['web_command']}` to open it.")
        return 0

    if result.get("git_skipped"):
        print("✓ Reader vault initialized.")
        print("✓ Search index built.")
        print("")
        print("Existing Git repository detected.")
        print("Git integration skipped. Starter files remain untracked.")
        print(f"Default vault recorded in: {result['config_file']}")
        print(f"Run `{result['web_command']}` (or `reader --root {shlex.quote(str(result['vault']))} web`) to open it.")
    else:
        print(f"Initialized Reader vault: {result['vault']}")
        print(f"Default vault recorded in: {result['config_file']}")
        print(f"Run `{result['web_command']}` (or `reader --root {shlex.quote(str(result['vault']))} web`) to open it.")

    if not args.no_open and not args.yes and sys.stdin.isatty():
        answer = input("Start Reader and open your browser now? [y/N]: ").strip().lower()
        if answer in ("y", "yes"):
            from .web import serve_web

            serve_web(Path(result["vault"]), args.port, "You", on_ready=webbrowser.open)
    return 0
