from __future__ import annotations

import hashlib
import os
import subprocess

from dotenv import load_dotenv
from itertools import combinations
from swesmith.constants import TEMP_PATCH, BugRewrite, CodeEntity

try:
    load_dotenv()
except (PermissionError, OSError):
    # If .env file can't be read (e.g., sandboxing), continue without it
    pass


DEVNULL = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}


def apply_code_change(candidate: CodeEntity, bug: BugRewrite) -> None:
    """Replaces lines in a file between start_line and end_line (inclusive) with replacement_code."""
    with open(candidate.file_path, "r") as file:
        lines = file.readlines()
    if (
        candidate.line_start < 1
        or candidate.line_end > len(lines)
        or candidate.line_start > candidate.line_end
    ):
        raise ValueError("Invalid line range specified.")
    change = [
        f"{' ' * candidate.indent_level * candidate.indent_size}{x}"
        if len(x.strip()) > 0
        else x
        for x in bug.rewrite.splitlines(keepends=True)
    ]

    # If the last line being replaced ends with one or more newlines,
    # ensure the last line of the replacement also end with the same number of newlines.
    curr_last_line = lines[candidate.line_end - 1]
    num_newlines = len(curr_last_line) - len(curr_last_line.rstrip("\n"))
    change[-1] = change[-1].rstrip("\n") + "\n" * num_newlines

    with open(candidate.file_path, "w") as file:
        # NOTE: This assumes that the candidate.line_start and candidate.line_end
        # are 1-based indices, as is common in many text editors.
        file.writelines(
            (lines[: candidate.line_start - 1] + change + lines[candidate.line_end :])
        )


def apply_patches(repo: str, patch_files: list[str], debug: bool = False) -> str | None:
    """Apply multiple patches to a target local directory, and get the combined patch."""
    cwd = os.getcwd()
    os.chdir(repo)
    try:
        for patch_file in patch_files:
            # Handle absolute vs relative paths
            if os.path.isabs(patch_file):
                patch_path = patch_file  # Absolute path - use directly
            else:
                patch_path = os.path.join("..", patch_file)  # Relative path - go up one level
            
            if debug:
                print(f"  DEBUG: Applying {patch_path}")
                print(f"  DEBUG: cwd={os.getcwd()}, exists={os.path.exists(patch_path)}")
            subprocess.run(
                ["git", "apply", patch_path], check=True, **DEVNULL
            )
        patch = get_patch(os.getcwd(), reset_changes=True)

        # Sanity check that merged patch applies cleanly
        with open(TEMP_PATCH, "w") as f:
            f.write(patch)
        subprocess.run(["git", "apply", TEMP_PATCH], check=True, **DEVNULL)
        return patch
    except subprocess.CalledProcessError:
        return None
    finally:
        if os.path.exists(TEMP_PATCH):
            os.remove(TEMP_PATCH)
        # Reset git state before changing directory back
        try:
            subprocess.run(["git", "reset", "--hard"], check=True, **DEVNULL)
            subprocess.run(["git", "clean", "-fdx"], check=True, **DEVNULL)
        except subprocess.CalledProcessError:
            # If git reset fails (e.g., not a git repo or sandboxing), continue anyway
            pass
        os.chdir(cwd)


def get_bug_directory(log_dir, candidate: CodeEntity):
    """Get the bug directory path for a given candidate."""
    signature_hash = hashlib.sha256(candidate.signature.encode()).hexdigest()[:8]
    return (
        log_dir
        / candidate.file_path.replace("/", "__")
        / f"{candidate.name}_{signature_hash}"
    )


def get_combos(items, r, max_combos) -> list[tuple]:
    """Get `max_combos` combinations of items of length r or greater."""
    all_combos = []
    for new_combo in combinations(items, r):
        all_combos.append(new_combo)
        if max_combos != -1 and len(all_combos) >= max_combos:
            break
    return sorted(all_combos, key=len)


def get_patch(repo: str, reset_changes: bool = False):
    """Get the patch for the current changes in a Git repository."""
    if (
        not os.path.isdir(repo)
        or subprocess.run(["git", "-C", repo, "status"], **DEVNULL).returncode != 0
    ):
        raise FileNotFoundError(f"'{repo}' is not a valid Git repository.")

    subprocess.run(["git", "-C", repo, "add", "-A"], check=True, **DEVNULL)
    patch = subprocess.run(
        ["git", "-C", repo, "diff", "--staged"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    if len(patch.strip()) == 0:
        return None
    # Use shell=True to handle paths with spaces properly
    subprocess.run(f"git -C {repo!r} restore --staged .", shell=True, check=True, **DEVNULL)
    subprocess.run(f"git -C {repo!r} reset --hard", shell=True, check=True, **DEVNULL)
    subprocess.run(f"git -C {repo!r} clean -fdx", shell=True, check=True, **DEVNULL)
    patch_file = os.path.join(repo, TEMP_PATCH)
    with open(patch_file, "w") as f:
        f.write(patch)
    subprocess.run(["git", "-C", repo, "apply", TEMP_PATCH], check=True)
    if reset_changes:
        subprocess.run(["git", "-C", repo, "reset", "--hard"], check=True, **DEVNULL)
        subprocess.run(["git", "-C", repo, "clean", "-fdx"], check=True, **DEVNULL)
    return patch
