# Finding locations

File names, directory names and path encodings are untrusted. Reports print an exact path only when the **whole path** belongs to the scanner's fixed public vocabulary, such as `config.txt`, `README.md` or `src/main.py`. Every other path receives a label such as `[staged-file-0003]`. A label identifies the third change in the local scanner's Git ordering, counting deletions and exclusions. The line number counts physical LF-delimited lines in the staged destination. CRLF counts as one line ending.

To look up a label, stay in the same worktree with the same index and run this command in a **private local terminal** using the installed Ghost Guard Python environment. Replace `3` with the number from the label. The command deliberately displays one path, with control characters escaped. Its output can contain confidential file names.

```shell
python -c "import os,sys; from pathlib import Path; from ghost_guard.git import repo_root,staged_changes; entries=staged_changes(repo_root(Path.cwd())); i=int(sys.argv[1]); sys.exit('Position outside current index') if not 1<=i<=len(entries) else print(ascii(os.fsdecode(entries[i-1].path)))" 3
```

The scanner captures Git object IDs and reads their contents locally. Before returning it checks the staged change list and the staged `.ghostignore` object ID again. A detected change requires a rescan. Labels can move after staging, unstaging, committing or switching branches. Run a fresh scan before looking up a stale label. The scan does not lock other Git processes. A writer that switches and restores index states between checks, or changes the index after a successful scan, falls outside this consistency check.
