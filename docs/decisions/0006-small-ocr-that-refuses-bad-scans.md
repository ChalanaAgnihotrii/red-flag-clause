# 0006: A small OCR tool that refuses bad scans

**Decision:** read scanned pages with RapidOCR, and refuse a page when any line is unreadable.

**Why not Docling, as first planned:** it is a larger tool that downloads several models. We need only the text, in reading order. RapidOCR brings its models in the package and reads a page in a few seconds without a GPU.

**What the test showed.** Ten invented contracts with 77 labelled clauses were turned into images and spoiled in four ways:

| Scan | Read word for word | Read with at most 1 character in 20 wrong | Contracts refused |
|---|---|---|---|
| Clean | 77 of 77 | 77 of 77 | 0 of 10 |
| Tilted by 1.5 degrees | 72 of 77 | 77 of 77 | 0 of 10 |
| Like a phone photo | 16 of 77 | 20 of 77 | 7 of 10 |
| Like a poor fax | 0 of 77 | 0 of 77 | 10 of 10 |

In the phone photo row, all 20 clauses of the three accepted contracts were read. The other 57 are in the seven refused contracts.

By default the tool drops lines it is unsure of without saying so. For a contract that is the worst mistake, because the dropped line could be the dangerous one. So those lines are kept, and one of them is enough to refuse the scan and ask for a better one. The limit is a score of 0.8. It was chosen on these same images: good lines scored 0.86 or more, and garbled ones 0.65 or less. A first limit of 0.6 let three garbled clauses through.

The price is that a poor phone photo is often refused. That is better than a review with a hole in it.

**Limits:** the images were made by code with one font. No real scan, stamp, signature, table or handwriting has been tested. Small slips can remain, so a quote from a scan should be compared with the paper.
