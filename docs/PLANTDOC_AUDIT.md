# PlantDoc repository snapshot audit

**Audit date:** 20 December 2026  
**Source:** https://github.com/pratikkayal/PlantDoc-Dataset  
**Audited Git tree:** `5467f6012d78d1c446145d5f582da6096f852ae8`  
**Audit scope:** GitHub repository metadata, paths, split folders, file extensions and Git blob identities. Image pixels have not yet been downloaded or visually inspected.

## Snapshot inventory

| Check | Observed result |
|---|---:|
| Image files under `train/` and `test/` | 2,578 |
| Training files | 2,342 |
| Test files | 236 |
| Class folders in training | 28 |
| Class folders in test | 27 |
| Image extensions | 2,576 JPG, 1 JPEG, 1 PNG |
| Exact duplicate content groups | 12 |
| Duplicate groups crossing train/test | 11 |
| Duplicate groups with conflicting folder labels | 9 |
| Class folders without any test image | 1 |

The repository paper abstract describes 2,598 images across 13 plant species and up to 17 disease classes. The current repository tree instead exposes 2,578 image files across 28 class folders. This difference must be reconciled against the paper and source release before treating the folder names as the definitive label taxonomy.

The smallest folder is `Tomato two spotted spider mites leaf`, with only two training images and no test image. The dataset is therefore not a balanced 28-class benchmark.

## Exact-duplicate findings

Git blob identities were compared across all image paths. Twelve exact-content groups were found; eleven cross the supplied training and test folders. Nine groups appear under more than one class label.

Examples include:

- Corn images duplicated between `Corn Gray leaf spot` and `Corn leaf blight`.
- Potato images duplicated between `Potato leaf early blight` and `Potato leaf late blight`.
- A tomato image duplicated between `Tomato leaf bacterial spot` and `Tomato Septoria leaf spot`.
- Same-label images duplicated across train and test, including Blueberry and Tomato categories.

This means the supplied test split is contaminated by exact duplicates from training, and some exact copies have conflicting class-folder labels. The official test folder must not be reported as an independent final evaluation set without a full cleanup and label review.

## Licence and provenance caution

The repository contains a CC BY 4.0 licence file. Its README also says the images were scraped from the internet. The repository-level licence does not, by itself, establish that the dataset authors had authority to relicense every underlying third-party photograph. Individual image provenance and rights have not been audited.

**Decision: `legal_review_required` for commercial training.** Keep attribution and the original licence text. Do not include this source in a commercial-training manifest until the rights chain has been reviewed or the relevant permissions have been obtained.

## Current decision

PlantDoc remains a useful multi-crop research candidate, but it is **not approved as-is** for training or final evaluation.

Before any training use:

1. Download a version-pinned archive outside Git and record its checksum.
2. Verify every image decodes and run pixel-level SHA-256 and perceptual duplicate checks.
3. Remove or reconcile exact duplicates, especially those assigned conflicting labels.
4. Review the class taxonomy against the paper and original image sources; do not infer disease labels from folder names alone.
5. Manually review a sample of every class, all duplicate conflicts and ambiguous healthy/disease categories with an agricultural expert.
6. Rebuild splits using verified image/source groups. Do not retain the current train/test boundary where duplicate groups cross it.
7. Keep Digital Green separate as an external field-style evaluation source; report only classes with adequate, reconciled support.

No PlantDoc image archive has been downloaded in this audit, no training manifest has been created, and no model has been trained. The counts above are repository-tree findings, not an image-quality or agronomic label-validation result.

## Source references

- Dataset repository and README: https://github.com/pratikkayal/PlantDoc-Dataset
- Dataset paper: Singh et al., *PlantDoc: A Dataset for Visual Plant Disease Detection*, DOI: https://doi.org/10.1145/3371158.3371196
- Repository licence: https://github.com/pratikkayal/PlantDoc-Dataset/blob/master/LICENSE.txt
