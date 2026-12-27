# M-X step 6: capacity memory

Paper design from `capacity/`. Tags: S = published source, A = assumed, C = calculated. Nothing has been built or measured.

## Result

- **No LPDDR5X on the modules.** The plan had 3 TB spread over 24 modules at 28.8 TB/s. All paused chats together move about 80 GB/s, so
  ordinary server memory beside the host processor is fast enough.
- **New parts:** 768 GB of DDR5 (12 sticks of 64 GB) and 12 disks of 6.4 TB.
- **Coding agents get 65% to 141% more output from the box**, because chats are no longer thrown away and read again.
  Per dollar that is 47% to 114% more. The box parts go from about $252,000 to $286,000.
- **A paused chat is back in 35 ms** in the typical case and 107 ms in the slowest 1%. This makes a model call about 3% longer.

## Why it matters

A coding agent stops after almost every answer to run a tool, and often waits minutes for a person. While it waits, its chat takes up 1.5 GB (C, median).
If that chat is dropped, the box must read about 80,000 tokens again, which costs 0.7 seconds of the whole machine.

Sessions follow two published traces: TraceLab (Claude Code and Codex, people answer after 1.4 minutes) and GitHub Copilot (7.4 minutes).
The average chat is 100,000 tokens long. Some values that shape the sessions are mine: a 25,000-token first prompt, 20,000 of it shared by everyone, and a
summary down to 40,000 tokens when a chat reaches 200,000.

## Options

Output tokens/s at 92% load. This is much lower than the benchmark figure because each call also reads new text and long chats are slower.

| Option | Box parts | TraceLab: tok/s | per $1,000 | Copilot: tok/s | per $1,000 |
|---|---|---|---|---|---|
| Old plan: 3 TB on modules, half for a weight copy | $254k | 11,931 | 47.0 | 8,040 | 31.7 |
| 1.5 TB on modules, 12 disks | $286k | 19,695 | 68.9 | 19,364 | 67.7 |
| **Host 768 GB, 12 disks** | **$286k** | **19,694** | **69.0** | **19,363** | **67.8** |
| Host 1.5 TB, 8 disks | $289k | 19,668 | 68.0 | 19,025 | 65.7 |
| Host 1.5 TB, 12 disks | $309k | 19,695 | 63.8 | 19,364 | 62.8 |
| Rubin, today's delays | $1,196k | 41,041 | 34.3 | 41,041 | 34.3 |
| Rubin, delays halved | $1,196k | 62,614 | 52.4 | 62,614 | 52.4 |

The disks do most of the work: without them, 768 GB to 3 TB of memory loses 3% to 6% of the chats, and each loss is expensive. The old-plan row includes two small disks for start-up.

Host memory is priced at $30 per GB, the best new offer I found in December 2026. LPDDR5X is at the $15.20 we already used, so the
comparison is hard on the host option. It still ties, and it takes the memory controller, its wires and its failures off our module.

Rubin never loses a chat here, and gets 10 ms for each block of new text where we get 5. Its cost is still my estimate.

## How a chat moves

1. A chat ends its turn. The board sends its state (434 MB) and any new history to host memory.
2. If nothing happens for 1 to 2 minutes and memory is full, the chat moves to disk. There it stays for 13 hours or more.
3. When the tool or the person answers, the chat goes back over one PCIe 5.0 x16 link per board.

| Link per board | Busy | Typical | Slowest 5% | Slowest 1% |
|---|---|---|---|---|
| PCIe 5.0 x8 | 55% | 91 ms | 248 ms | 358 ms |
| **PCIe 5.0 x16** | **28%** | **35 ms** | **77 ms** | **107 ms** |
| PCIe 6.0 x16 | 14% | 16 ms | 29 ms | 43 ms |
| LPDDR5X on every module | 5% | 5 ms | 13 ms | 22 ms |

## Weights and failures

| Event | What happens |
|---|---|
| Start-up | 1.56 TB of weights load in about 13 seconds from the 12 disks (C) |
| Damaged weight row | read again from disk. One step stalls for 0.1 to 0.2 ms. This replaces the LPDDR5X copy in step 3 |
| One disk fails | the weights have two copies. Chats on that disk are read again from their text |
| Host fails | the box stops. Reading every open chat again takes up to 55 minutes of box time |
| Memory errors | server DDR5 has its own error correction, which LPDDR5X lacks |

User history still has one copy. A lost chat costs time and no data, as long as the application keeps the text.

## Attacks

Tokens/s per $1,000 for the chosen design:

| Change | TraceLab | Copilot |
|---|---|---|
| None | 69.0 | 67.8 |
| Host memory costs twice as much | 63.8 | 62.7 |
| Disks cost twice as much | 57.4 | 56.4 |
| First prompt twice as long | 57.8 | 57.0 |
| Answers three times longer | 124.7 | 124.2 |
| Twice the calls on the x16 link | 1% of chats wait over 180 ms | about the same |

**Disk wear is the weak point.** Copilot-like use writes the disks full 4.0 times a day, and they are rated for 3 (A). They would last about 4 years, against 5 in the
TraceLab case. Keeping the 434 MB state in 16 bits would cut writes by almost 40%, but nobody has shown that K3 still answers well that way.

## Effect on the benchmark figures

The benchmark workloads never pause, so they gain nothing and pay for the extra parts.

| Workload | Tok/s | Per $1,000 at $252k | Per $1,000 at $286k |
|---|---|---|---|
| Benchmark code, 400 | 192,636 | 766 | 674 |
| Benchmark code, 800 | 181,126 | 720 | 633 |
| Agent code, 400 | 157,884 | 628 | 552 |
| Creative text, 400 | 146,242 | 581 | 511 |
| Agent code, 100K | 68,322 | 272 | 239 |

A buyer who only runs short chats could leave out most of the disks.

## Checks

- The memory formula matches an event-by-event replay within 0.02 percentage points of lost chats.
- The queue model matches the textbook formula for one server within 4%.
- Box speed at each chat length comes from the step 5 box model, for output and for new text separately.

## Not proven

- How one x16 link reaches six modules: a switch chip, or one module that passes data on over the board links. Its cost is not included.
- Chats do not move between boards. A busy board could make its chats wait longer than shown.
- The pauses of one trace value may not be independent of the others. I drew them separately.
- Host software must start the transfer within 0.1 ms.
- Bulk prices for memory and disks. The ones here are list prices, and both markets are moving.

## Files

`passes.py`, `sessions.py`, `resume.py`, `choose.py`, `test_capacity.py` and the matching result files. The 3D model in `model3d/` shows the new layout.

## Sources

- [GitHub Copilot sessions](https://arxiv.org/pdf/2608.00101) and [TraceLab sessions](https://arxiv.org/pdf/2606.30560)
- [DDR5 server memory offer, December 2026](https://www.bacloud.com/en/blog/230/when-will-ram-prices-drop-global-memory-market-outlook-20242026.html); other trackers show [$36 to $52 per GB](https://nemixram.com/blogs/news/ddr5-rdimm-price-per-gb)
- [Disk prices 2026](https://tech-insider.org/nand-shortage-ssd-prices-2026/)
- [LPDDR5X module speed](https://www.guru3d.com/story/samsung-details-lpddr5x-socamm2-with-1536gb-s-bandwidth/)
