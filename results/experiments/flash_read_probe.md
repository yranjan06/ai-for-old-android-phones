# Flash read probe (2026-12-17)

How fast can this phone's storage (UFS 2.2) actually read the model file? Read-only test with `dd`
on parts of the 4.84 GB model file that had not been read recently. Android's toybox `dd` has no
`iflag=direct`, so these reads go through the page cache and get the kernel's read-ahead.

| How it was read | Speed |
|---|---|
| 1 stream, 128 KB blocks, 512 MiB | 379 MB/s |
| 1 stream, 1 MB blocks, 512 MiB | 427 MB/s |
| 1 stream, 4 MB blocks, 512 MiB | 493 MB/s |
| 1 stream, 16 MB blocks, 512 MiB | 447 MB/s |
| 4 streams at once, 2 MB blocks, 4 × 120 MiB at different offsets (timed from the laptop) | 139 MB/s |
| For comparison: bmoe-cli expert reads during decode (O_DIRECT, 4 lanes, ~2 MB pieces) | 205–224 MB/s |
| For comparison: bmoe-cli's own `--plan` probe, O_DIRECT 2 MB, 4 lanes | 234 MB/s |

Long sequential reads run at about twice the speed the engine gets. Several reads at scattered
offsets are much slower. Expert reads are scattered (each expert is split across three tensors),
so a file layout that keeps a layer's experts contiguous might close part of the gap. Not tested yet.
