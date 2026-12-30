# Tasks: The two attack videos again, after the fixes

**Input**: issue 47, `specs/002-security-fixes/spec.md` (FR-023), `attacks/security/README.md` ("How the videos were made"), the notes of the first two videos
**Tests**: the kit's own last check is the test. It compares every answer of the engine with the captions and saves no video when one differs.

- [x] T001 The unchanged kit on the fixed engine (`e5d0640`): no video, because its page can't reach the engine and its captions are the old ones
- [x] T002 The check in `attacks/security/recording/record.py`: each answer in order, the block, the known devices, the trust, every batch taken (FR-023)
- [x] T003 The backend between page and engine in `record.py` and `page.html`; new captions with the commit, read from the copy
- [x] T004 The new check on the attacked version (`026b149`): both scenes refused
- [x] T005 Both videos on `e5d0640`, looked at frame by frame; a note for each in `attacks/security/videos/`
- [x] T006 `README.md` and `RESULT.md`. No new problem, so `problems.md` isn't changed

## Coverage

| Acceptance criterion | Checked by |
|---|---|
| Same scenes, page and attack | The diff of `recording/`; each note lists what differs |
| Captions say what happened, and name the commit | T002; the commit comes from the copy's git |
| The result comes from the engine | T002, T004 |
| Each video has its text file | T005 |
| Nothing private is visible | T005 |
| Must not: a caption that promises more than the recording shows | T002, T005 |
