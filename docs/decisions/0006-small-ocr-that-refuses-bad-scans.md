# 0006: A small OCR tool that refuses bad scans

**Decision:** read scanned pages with RapidOCR, and refuse a page when any line is unreadable.

**Why not Docling, as first planned:** it is a larger tool that downloads several models. We need only the text, in reading order. RapidOCR brings its models in the package and reads a page in a few seconds without a GPU.

**What the test showed.** Ten invented contracts with 77 labelled clauses were turned into images and spoiled in four ways:

| Scan | Read word for word | Read with at most 1 character in 20 wrong | Contracts refused |
|---|---|---|---|
| Clean | 77 of 77 | 77 of 77 | 0 of 10 |
| Tilted by 1.5 degrees | 72 of 77 | 77 of 77 | 0 of 10 |
| Like a phone photo | 41 of 77 | 56 of 77 | 2 of 10 |
| Like a poor fax | 0 of 77 | 0 of 77 | 10 of 10 |

The clauses missing from the phone photo row are the ones in the two refused contracts.

By default the tool drops lines it is unsure of without saying so. For a contract that is the worst mistake, because the dropped line could be the dangerous one. So those lines are kept, and one of them is enough to refuse the scan and ask for a better one.

**Limits:** the images were made by code with one font. No real scan, stamp, signature, table or handwriting has been tested. Small slips can remain, so a quote from a scan should be compared with the paper.
