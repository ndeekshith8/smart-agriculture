# Groundnut Koppal dataset intake audit

**Audit date:** 21 December 2026  
**Dataset:** Dataset of groundnut plant leaf images for classification and detection  
**Version:** Mendeley Data v3, DOI 10.17632/22p2vcbxfk.3  
**Source:** https://data.mendeley.com/datasets/22p2vcbxfk/3  
**Evidence reviewed:** official dataset record, linked Data in Brief article, user-supplied ZIP archive and Metadata.xlsx workbook.

## Source facts

The Mendeley v3 record lists a ZIP archive (`Groundnut_Leaf_dataset.zip`) and a workbook (`Metadata.xlsx`). The record displays CC BY 4.0. The source article reports that images were captured in natural groundnut fields in Koppal, Karnataka, with assistance from a pathologist.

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

## Supplied-file verification

Both supplied files were opened successfully and inspected without extracting the archive to disk.

| Item | ZIP archive | Metadata workbook |
|---|---:|---:|
| File size | 117,033,315 bytes | 312,212 bytes |
| SHA-256 | `b15a69b3ce431ae239e96d94fd2d68b02f6a4fb95e70c7c419c8860e42b387c3` | `ce5727c4d26df7483b9dfd627cae95b45b7ed6cca7f2c6ef2e5691a787127337` |
| Structure | 10,361 image files, 14 directories | Train, Test and empty Sheet3 |
| Image checks | 10,361 JPEGs; all decoded; all 256 × 256 | 7,910 Train rows; 2,450 Test rows |

The archive contains 7,910 training images and 2,451 test images. The six folder counts exactly match the six published class totals:

| Condition | Train | Test | Total |
|---|---:|---:|---:|
| Healthy leaf | 1,462 | 409 | 1,871 |
| Early leaf spot | 1,322 | 409 | 1,731 |
| Late leaf spot | 1,491 | 405 | 1,896 |
| Nutrition deficiency | 1,255 | 410 | 1,665 |
| Rust | 1,315 | 409 | 1,724 |
| Early rust | 1,065 | 409 | 1,474 |
| **Total** | **7,910** | **2,451** | **10,361** |

The workbook has 10,360 data rows. One archive image, `test/early_leaf_spot_1/dr_0_1138.jpg`, has no matching workbook record. The workbook's three columns after the serial number are `File Id`, `Diseases Name` and `Train/Test`; it contains no explicit original-capture, plant, or augmentation-family identifier.

## Integrity and label findings

- All 10,361 image files are valid decodable JPEGs at 256 × 256 pixels.
- There are 10 exact byte-identical duplicate groups (20 files). Eight groups place the same exact image in both `healthy_leaf` and `nutrition_deficiency` folders. Two other duplicate groups repeat an image within the same class. All exact duplicate groups are inside the training split; no byte-identical image group crosses train/test.
- The workbook contains 147 repeated `File Id` values. In 143 of those repeated-ID groups, the rows carry conflicting condition labels. Twenty-four repeated IDs occur in both workbook Train and Test records. Since file IDs are not globally unique, a manifest must use the full archive-relative path, not the basename alone.
- The archive's class-folder counts reconcile exactly with the published paper totals. The workbook has one fewer row than the archive and its repeated IDs make basename-only reconciliation ambiguous.
- A visual spot-check of the eight exact duplicate cross-label groups confirms that identical leaf images are assigned to both healthy and nutrition-deficiency folders. This is a label-integrity issue requiring expert adjudication; this audit does not independently diagnose the leaves.

## Original-image family / leakage assessment

The paper says the 10,361 processed images were generated from 3,059 raw photographs through cropping/resizing and augmentation. The supplied workbook does **not** provide a parent-photo or family ID. File IDs alone do not establish which crops or augmented variants came from the same original photograph.

The archive's existing Train/Test folders can be preserved as the source's supplied split, but they cannot yet be certified as plant- or capture-independent. A 64-bit perceptual-hash screen at Hamming distance ≤4 found 839 candidate pairs (39 at distance 0, 221 at distance 2 and 579 at distance 4); none crossed the supplied Train/Test boundary. The eight cross-class candidate pairs were the same exact healthy/nutrition-deficiency duplicates identified by SHA-256. This screen is heuristic and cannot prove that transformed crops from one original capture do not cross splits. Source-family mapping remains outstanding.

## Suitability assessment

This is a promising **groundnut-specific candidate** because the source describes real field photographs from Karnataka, pathologist-assisted annotation and six conditions relevant to a groundnut crop workflow.

It is not a general multi-crop dataset. It cannot train or validate disease recognition for rice, cotton, chilli or other crops.

Nutrition deficiency is not an infectious disease. The model taxonomy must preserve it as a separate crop-condition class rather than describing every output as a disease. The farmer-facing feature should use a neutral term such as “crop issue” and route uncertain cases to an agricultural expert.

## Intake decision and next gates

**Decision: do not train yet.** Archive integrity and class-folder totals pass, but the dataset is not approved for a training run until the label conflicts and image-family leakage risks are addressed.

1. Preserve the two original supplied files unchanged and retain their SHA-256 checksums.
2. Build a path-based manifest from the archive folders; never join rows by basename alone.
3. Hold all eight exact duplicate healthy/nutrition-deficiency pairs for agricultural-expert label adjudication. Do not silently choose one label.
4. Investigate the 143 conflicting repeated-ID groups and the 24 IDs repeated across Train/Test. Distinguish basename reuse from actual image-family overlap using file content and source provenance.
5. Run perceptual near-duplicate screening across all images, especially across the supplied Train/Test folders. Review candidates manually.
6. Obtain the original-to-derived mapping or original raw photographs if available. If family mapping cannot be established, do not claim a leakage-resistant test set; keep the source's test split clearly marked as source-provided and report this limitation.
7. Ask a groundnut pathologist/agricultural expert to review a stratified sample from all six classes, with priority to early rust versus rust and nutrition deficiency versus healthy.
8. After adjudication, create a versioned, group-aware manifest and only then run the MobileNetV3-Small baseline. Keep Digital Green reserved for independent field-style evaluation.

## References

- Mendeley Data v3 record and file list: https://data.mendeley.com/datasets/22p2vcbxfk/3
- Manvikar and Reddy (2023), *Dataset of groundnut plant leaf images for classification and detection*, Data in Brief 48, 109185, DOI: https://doi.org/10.1016/j.dib.2023.109185
- Full article: https://pmc.ncbi.nlm.nih.gov/articles/PMC10293989/
- Licence: CC BY 4.0, as displayed on the Mendeley dataset record.
