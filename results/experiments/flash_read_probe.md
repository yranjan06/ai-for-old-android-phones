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

## Same probe on the low-bit-expert file C (2026-12-19, ~00:55)

File `LFM2.5-8B-A1B-e3k-C-from-q8_0.gguf` (written to the phone on 18 Dec, 21:27). The Q4_0 file is
no longer on the phone, so this is a different day, not a side-by-side run. Phone at 24.8 °C, idle.

| How it was read | Q4_0 (17 Dec) | File C (19 Dec) |
|---|---|---|
| 1 stream, 1 MB blocks, 512 MiB | 427 MB/s | 430 MB/s |
| 1 stream, 4 MB blocks, 512 MiB | 493 MB/s | 359 MB/s |
| 4 streams at once, 2 MB blocks, 4 × 120 MiB (timed from the laptop) | 139 MB/s | **370 MB/s, and 399 MB/s at four other offsets** |
| Same four regions read again straight away (from the page cache) | - | 2664 MB/s |

The second read of the same regions shows what a cached read looks like; the first reads were far
below that, so they came from flash. One stream reads at about the same speed for both files, but four
scattered streams are 2.7–2.9× faster on file C. The engine saw the same thing (214 → 330–370 MiB/s).
So the difference shows up with plain `dd`, outside the engine and independent of the weight format.
Still open: whether it is the file (where its blocks ended up on the flash) or the day (state of the
storage). Needs both files on the phone at the same time, or two freshly written slices of each.
