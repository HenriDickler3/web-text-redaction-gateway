### TL;DR

- A redaction stage should transform accepted text and avoid copying matched values into its own diagnostic report.
- This project combines exact literal rules with two narrow built-in detectors, merges overlapping spans, and includes Markdown code blocks in the scan.
- Reports use page numbers, rule numbers, and counts while omitting source URLs, matched text, offsets, and original-text digests.
- Nstdata Crawl is an optional acquisition step; the local transformation makes no model call and does not certify that all sensitive content was found.

## Put an inspectable transformation before downstream use

A text redaction gateway is a boundary between an accepted page body and the next consumer of that body. The useful output is transformed text together with enough information to review what the configured rules did. A log that repeats a removed credential would undermine that boundary.

This repository implements a local preparation stage: `complete Markdown observation → explicit policy → matched spans → transformed Markdown → safe summary`. It does not forward the result to a language model. Keeping the forwarding step separate makes the exact outgoing artifact available for human inspection.

The original example resembles a fictional support note. It contains an example address, a synthetic fixture key, literal phrases, repeated occurrences, accented text, and a code block. Those values were authored for the tutorial and are not credentials or customer records.

## Install the local stage and run its original example

The project needs Python 3.12 and the pinned dependencies in `requirements.txt`. The complete test suite also starts a local HTTP fixture service and uses the installed SDK, so local loopback binding must be permitted.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

No real API key is required for the original files, transformation, or loopback tests. Optional remote collection requires a valid `NSTDATA_API_KEY`, service access, and permission to retrieve the selected public page. Authenticated cloud collection was not run for this publication package.

Execute the fictional policy and observations:

```bash
python redact.py demo --out runs/demo
```

The demo produces one transformed body from two observations. The other observation remains in review because its capture is truncated. The accepted body has six replacement spans. Open the [transformed Markdown](examples/demo/page-001.md) and [safe JSON report](examples/demo/report.json) together to inspect the result.

## Admit text only when its observation is complete

The loader requires a completed task, a true success flag, a known successful target HTTP status, the Markdown format, and an explicitly false truncation flag. A missing or unknown flag is not treated as confirmation. Body paths must remain inside the manifest directory and contain readable, nonempty UTF-8 text.

The input is bounded to ten observations and one MiB per file. An unacceptable observation receives a review reason without a transformed body. The report does not assign a clean status to an unobserved page merely because no matches were available to count.

Source captures need separate handling. The optional collector stores original content inside a private capture directory so the operator can review the acquisition result. That directory is excluded from a normal Git upload. Redaction output should be reviewed under the same access rules until an operator has decided it is appropriate to share.

## Define exact literals and narrowly supported detectors

The policy file names two lists: `literals` and `detectors`. Literal values are matched exactly and case-sensitively. A period, bracket, or other expression character inside a literal remains an ordinary character because the implementation escapes the value before compiling a matcher.

The only detector names are `email` and `lab_key`. The first recognizes a limited ASCII address shape. The second recognizes this tutorial's fictional uppercase key pattern. Neither detector claims to validate all email addresses or discover arbitrary credential formats. Unsupported detector names and arbitrary regular expressions are rejected.

Python's [regular-expression interface](https://docs.python.org/3.12/library/re.html) supplies matching and literal escaping. The policy deliberately exposes a smaller surface than that interface: at most twenty nonempty literal rules, limited literal lengths, and at most the two known detectors. This makes a proposed policy change straightforward to review.

A literal rule does not silently normalize Unicode or ignore case. The accented fixture phrase matches its exact spelling, while another capitalization can remain untouched. Choose rules based on the representation you actually intend to send downstream and include representative test cases for that representation.

## Merge spans before replacing the original string

The transformation identifies all configured matches before editing the text. It then sorts the intervals and merges overlapping or touching spans. A longer secret containing a shorter configured phrase therefore produces one replacement span rather than a partially exposed remainder.

Rule counts and replacement counts describe different things. Two rules can match the same region, so their combined match count can exceed the number of replacement spans. The report records both concepts using rule numbers; it never copies literal values into rule labels.

The replacement is the fixed string `[REDACTED]`. Markdown code blocks are scanned with the rest of the document. An example key inside a fenced command should not pass through merely because the text is formatted as code. The project does not parse or preserve executable meaning after a replacement; inspect any transformed command before using it.

The match limit is 10,000 spans per body. A transformation that exceeds that limit is held for review instead of writing a partial result. The original source remains available in its private location. No source file is modified in place.

## Keep the report independent of matched values

The report uses page ordinals, output filenames, rule ordinals, match counts, replacement counts, and character counts. It omits original source URLs, matched strings, character offsets, and source-text digests. The design follows the practical concern in [OWASP's logging guidance](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) that diagnostic records can themselves expose sensitive information.

This does not make every retained field harmless in every environment. Counts can reveal operational information, and unmatched sensitive material may still appear in transformed files. Apply an appropriate access and retention policy to both the artifacts and the source material.

The command-line path reports generic failure messages without echoing input values. For example, an invalid policy should not print the policy text while explaining the error. Detailed debugging should happen in an authorized private environment with careful control over its logs.

## Add acquisition after the local policy is tested

The optional collection step uses the [Nstdata Python SDK](https://docs.nstdata.io/docs/sdks/python/overview?utm_source=github-post&utm_content=web-text-redaction-gateway) to retrieve Markdown. The service retrieves content; this repository applies the redaction policy. No native provider redaction or sensitive-data discovery feature is assumed.

**Credential gap:** the following cloud collection command is unrun. Load your own valid key into the process environment and choose a public page you are authorized to collect. `.env.example` documents the variable; the program does not load `.env` automatically.

```bash
python collect.py --url https://example.com/ --out captures/page
```

Inspect the saved observation before passing `captures/page/pages.json` to the redaction stage. Referenced content is read while the SDK client remains open, and uncertain tasks are not automatically resubmitted.

The following fixture command intentionally returns exit code 2 because one observation stays in review:

```bash
python redact.py redact --manifest fixtures/pages.json --policy policy.json --out runs/review
```

Exit 0 indicates that every supplied observation was transformed under the configured rules. It is not a declaration that the resulting text contains no sensitive information. Exit 1 indicates invalid input or an execution failure. Choose a fresh output directory for each run; existing directories are refused.

## FAQ

**Q: Does the gateway guarantee removal of all personal information?**

No. The rules cover only the configured literals and supported detector shapes. Human review and additional context-specific controls may still be needed.

**Q: Are Markdown code blocks excluded?**

No. The entire accepted string is scanned, including code fences. A replacement can alter a command, so review transformed examples before execution.

**Q: Why omit matched text from the report?**

Repeating a removed value in diagnostics would create another copy of that value. Rule ordinals and counts explain the configured transformation without doing that.

**Q: Does a zero-match result mean the text is safe to send?**

No. Zero matches mean only that these particular rules found nothing. Unrecognized sensitive material can remain.

**Q: Can the original demonstration run without a service key?**

Yes. The fictional fixtures and local transformation run without credentials. Only optional remote collection requires your own authorized service access.
