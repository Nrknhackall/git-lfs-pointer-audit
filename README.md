# git-lfs-pointer-audit

Offline structural validator for Git LFS pointer files. It checks the v1 version line, UTF-8/LF encoding, key order/uniqueness, SHA-256 OID, non-negative size, and the 1024-byte maximum. It never downloads the referenced object.

## Requirements

Python 3.11 or newer. Standard library only.

## Usage

```powershell
python lfs_pointer_audit.py path\to\pointer-file --json
```

Unknown sorted extension keys are accepted and reported. Empty files, which Git LFS treats as empty content rather than a pointer, are not accepted as pointers. Exit codes: 0 valid, 1 findings, 2 unreadable file.

## Tests

```powershell
python -m unittest -v
```

## License

MIT. See [LICENSE](LICENSE).
