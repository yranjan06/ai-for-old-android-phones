# Format speed test (2026-12-18)

LFM2-350M (dense, fits in RAM, so no flash streaming) converted to each format with
`llama-quantize --allow-requantize --pure --token-embedding-type q6_K` from the Q4_0 file.
The embedding table stays Q6_K in every file because this model ties it to the output
layer, so it is part of every token's compute. Requantizing hurts quality, but this test
only measures speed. IQ3_XXS and IQ2_S need an importance matrix; it was made from
`calib_mixed.txt` (our prompts and eval questions in English, Hindi and Hinglish).

Run on the phone with `scripts/format_speed.sh`: 128 tokens, 2 threads on the two
Cortex-A76 cores, 3 runs per format, median. Battery temperature stayed between 32.6 and
34.2 C. File-level bpw includes the Q6_K embedding table.

See summary.md for the table and raw.txt for every run.
