# Legal Client File Sorter

**Sorts a messy folder of client documents into Contracts, Evidence, Filings and Correspondence, and logs every move.**

Law offices collect scans, letters, contracts and photos in one downloads folder. This command-line script, using only the Python standard library, files them by type in one go. A folder of 12 dummy client documents is included to try it on.

| Before and after | The run and its log |
|---|---|
| ![Client files before and after sorting](screenshots/file-sorter-before-after.png) | ![File sorter terminal output and log](screenshots/file-sorter-run.png) |

## Where files go

| Folder | Extensions |
|---|---|
| `Contracts` | `.doc`, `.docx` |
| `Evidence` | `.jpg`, `.jpeg`, `.png` |
| `Filings` | `.pdf` |
| `Correspondence` | `.txt`, `.eml` |
| `Other` | everything else |

Matching ignores case, so `court_order.PDF` is a filing.

## What it shows

- Safe file moves: a file never overwrites another; duplicates become `name_1`, `name_2`
- An audit trail: every move is appended to `sort_log.txt` with a timestamp, from and to; failures go to the error output
- Only the top level of the folder is sorted, so running it twice doesn't reshuffle files already filed

## Run it

From this folder:

```powershell
python sort_files.py ".\dummy_client_documents"
python sort_files.py "C:\Path\To\Folder"
```

The script moves files rather than copying them and has no undo, so try it on a copy first.

## Improvements I'd make next

- A `--dry-run` flag that prints what would move without moving anything.
- An `--undo` command that reads `sort_log.txt` and puts files back.
- Read the categories from a config file, and sort by client name or case number from the file name, not just the type.
- pytest tests using a temporary folder.
