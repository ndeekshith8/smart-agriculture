# Groundnut Koppal dataset intake audit

**Audit date:** 20 December 2026  
**Dataset:** Dataset of groundnut plant leaf images for classification and detection  
**Version:** Mendeley Data v3, DOI 10.17632/22p2vcbxfk.3  
**Source:** https://data.mendeley.com/datasets/22p2vcbxfk/3  
**Evidence reviewed:** official dataset record and the linked Data in Brief article. The archive and Metadata.xlsx have not yet been downloaded or inspected.

## Source facts

The Mendeley v3 record lists a 112 MB ZIP archive (`Groundnut_Leaf_dataset.zip`) and a 305 KB workbook (`Metadata.xlsx`). The record displays CC BY 4.0. The source article reports that images were captured in natural groundnut fields in Koppal, Karnataka, with assistance from a pathologist.

The article describes two field locations in Koppal district and collection across Kharif and Rabi seasons. It reports 3,059 raw photographs, then cropping/resizing and augmentation to create 10,361 processed images at 256 × 256 pixels.

The six published categories and counts are:

| Condition | Published processed-image count |
|---|---:|
| Healthy leaf | 1,871 |
| Early leaf spot | 1,731 |
| Late leaf spot | 1,896 |
| Nutrition deficiency | 1,665 |
| Rust | 1,724 |
| Early rust | 1,474 |
| **Total** | **10,361** |

## Suitability assessment

This is a promising **groundnut-specific training candidate** because the source describes real field photographs from Karnataka, pathologist-assisted annotation and six conditions relevant to a groundnut crop workflow.

It is not a general multi-crop dataset. It cannot train or validate disease recognition for rice, cotton, chilli or other crops.

Nutrition deficiency is not an infectious disease. The model taxonomy must preserve it as a separate crop-condition class rather than describing every output as a disease. The farmer-facing feature should use a neutral term such as “crop issue” and route uncertain cases to an agricultural expert.

## Critical data-integrity risks

- The 10,361 files are not 10,361 independent field captures. The paper states that 3,059 raw photographs were cropped/resized and augmented to create the larger processed set.
- The paper describes augmentation using horizontal flips, shear, zoom and rotation. Related variants from one original photograph must remain in a single split.
- The metadata workbook must be inspected to determine whether it maps each processed file to its original photograph. Do not invent group IDs from filenames unless the relationship is verified.
- If reliable original-to-derived mapping is unavailable, use only a clearly identified raw/original image subset for group-aware splitting, or keep the source out of the training manifest until the relationship can be established.
- The article reports a high result for its own DenseNet experiment, but that score is not independent evidence for our model. We must create our own leakage-resistant split and external evaluation.
- The article's experiment description says it used infected-leaf photographs for evaluation while the dataset contains six categories including healthy leaves. Confirm the exact split and class inclusion from the workbook and archive before reproducing any reported metric.

## Intake steps before training

1. Download the exact Mendeley v3 ZIP and Metadata.xlsx. Record retrieval date, file sizes and SHA-256 checksums.
2. Preserve the original archive and workbook unchanged under `ml/data/raw/groundnut_koppal/`.
3. Inspect every workbook sheet, column, identifier and row count. Determine how the 3,059 original captures map to 10,361 processed files.
4. Reconcile workbook counts with the six published category totals and actual directory/file counts.
5. Decode every image; record dimensions, file format, corruption and exact SHA-256 duplicates.
6. Run perceptual near-duplicate screening and check that each original-photo family has one split only.
7. Review a stratified sample from all six conditions with an agricultural expert, especially early rust versus rust and nutrition deficiency versus disease.
8. Build an explicit class mapping and a group-aware train/validation/test manifest. Keep Digital Green out of training for the first run so it remains an independent field-style evaluation source.
9. Train the MobileNetV3-Small baseline only after the manifest, rights attribution and audit report are complete.

## Decision

**Conditional candidate — not yet approved for training.** The public record and paper establish a useful source, licence and collection context, but the metadata workbook and image archive are still required to prove group relationships, label consistency and image integrity.

## References

- Mendeley Data v3 record and file list: https://data.mendeley.com/datasets/22p2vcbxfk/3
- Manvikar and Reddy (2023), *Dataset of groundnut plant leaf images for classification and detection*, Data in Brief 48, 109185, DOI: https://doi.org/10.1016/j.dib.2023.109185
- Full article: https://pmc.ncbi.nlm.nih.gov/articles/PMC10293989/
- Licence: CC BY 4.0, as displayed on the Mendeley dataset record.
