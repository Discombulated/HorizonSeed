# Gate 1 Poppler validation

## Result

The actual Poppler and Tesseract path completed. Gate 1 remains open.
Source binding and extraction coverage failed on the repository PDF. External
annotation comparison also found substantial text errors. No downstream proof
reliability or production readiness is claimed.

## Environment

The local portable Poppler 26.09.0 distribution was downloaded through WinGet.
Its archive SHA-256 was
`7a6f256a0ddf7536182246a5733331bf4677cbcc34f4663774947ad34556c8d0`.
Tesseract 5.5.6 was extracted from the WinGet-verified installer, SHA-256
`094084a2c183be3b2d834ae5e15a942ebb85695ea164b1364e50d650c931d7e8`.
English data came from `tesseract-ocr/tessdata_fast` commit
`87416418657359cb625c412a48b6e1d6d41c29bd`, SHA-256
`7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2`.
These tools were placed under the local work directory and were not added to
the repository or installed as application dependencies.

## Repository PDF

Input `data/2026-national-defense-strategyHorizon.pdf` had SHA-256
`ef923286a1619be687e3f42320ba9830232a78c57c967826eaa5b381c5031cc2`.
The 34-page run used OCR on pages 1, 3, 5 and 6. All page slots were present
and no pages remained below the sparse-text threshold. The extracted text
SHA-256 was `033ada27f688d13f106c7cec7ac7348b0d37f584a4ccd0c1e53aa550de9c3ba1`.
Of 397 claims, 389 bound uniquely, 2 were ambiguous and 6 unresolved.
The fidelity gate failed with incomplete coverage and source binding.
The numeric binding ratio was 0/18. Sparse-page checks alone do not establish
faithful reading order or transcription. This exposed document is diagnostic.

## External annotation comparison

The pinned [OmniDocBench dataset](https://huggingface.co/datasets/opendatalab/OmniDocBench)
revision is `aa1ee96d106dbe53d0ae59474d75c6e6d9b53fec`. Its annotation
SHA-256 is recorded in `omnidocbench-selection.json`. The dataset authors
describe manual annotation and expert quality inspection. Per-case independent
adjudicator decisions and disagreement records were not supplied here.

The first pilot selected one English research-report page and had only 189
reference characters. Its result is preserved in `omnidocbench-initial-pilot.json`.
The replacement sample used the first four English academic pages with at least
500 annotated text characters in each of the single- and double-column groups,
sorted by image path. Selection preceded evaluation of those eight pages.
The sample was not used to tune extraction.

The source images were converted to raster PDFs. All eight exercised OCR.
Reference text consists of nonignored text-bearing annotation blocks in their
annotated order. NFC and whitespace collapse were applied to both sides.
The comparison includes insertions, deletions and substitutions.

| Measure | Result |
| --- | --- |
| Character error rate | 3,716 / 19,204 = 19.35% |
| Word error rate | 1,073 / 3,080 = 34.84% |

Per-page counts and hashes are in `omnidocbench-results.json` and
`omnidocbench-selection.json`. These are text error rates for a small external
sample. Formula and table content without a text field is absent from the
reference, while OCR can include it. Reading order and layout affect the score.
This does not measure semantic accuracy, PDF text-layer accuracy on this sample,
or independent policy interpretation. No confidence interval or general
population estimate is justified by this selection.

## Reproduction

With Poppler and Tesseract on PATH and `TESSDATA_PREFIX` pointing to English
language data, run the following from the repository root. Preparation requires
Pillow and internet access. Evaluation requires RapidFuzz.

```text
python tools/prepare_omnidocbench_sample.py <new-sample-directory>
python tools/evaluate_omnidocbench_sample.py <sample-directory> <new-results.json>
python tools/analyse_pdf_provenance.py <input.pdf> --document-id nds-poppler --output-dir <new-directory>
```

Source pages and OCR text are kept outside the repository. Review the dataset's
copyright terms before redistributing source material. The prepared PDFs are
derived images, so their hashes may vary with the Pillow version.

## Remaining work

Resolve source-binding failures, measure text-layer and OCR fidelity on a
broader independently reviewed sample, and obtain adjudicated examples for
tables, reading order, qualifiers and cross-page sentences. Record reviewer
decisions and disagreements. Freeze the evaluation protocol before tuning and
use a fresh held-out set after any repairs. Gate 2 remains deferred.
