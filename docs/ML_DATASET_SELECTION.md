# Crop disease dataset selection

This note records the initial dataset choices for the crop-disease research pipeline. Dataset size alone is not a reason to use a source. We need reliable labels, realistic images, traceable provenance, group-aware splits and permission for the intended use.

## Recommended initial sources

| Dataset | What it contributes | Current decision | Important limitations |
|---|---|---|---|
| Digital Green Crop Disease Expert Annotations | Farmer-submitted field photographs with agronomist-reviewed crop and diagnosis labels; 989 unique images across 74 crop types. The card reports 161 Andhra Pradesh images and 36 Telangana images. | **Priority field-evaluation source.** Start by auditing supported crop/diagnosis overlap and image quality. | Small and imbalanced; 37 images have more than one expert annotation. Collapse/reconcile annotations per image before splitting. Use only image, crop and diagnosis fields; do not ingest free-text details because they can contain treatment or pesticide recommendations. The dataset has no official train/validation/test split. |
| Groundnut plant leaf images (Koppal) | 10,361 published image files across six groundnut conditions, collected in natural settings in Karnataka. | **Priority crop-specific training candidate**, after checking the archive and metadata. | The paper says the set includes processed images; the description reports 3,059 original field photographs. Determine original-to-derived relationships from the supplied metadata and keep each family in one split. Do not assume all 10,361 are independent field photographs. |
| PlantDoc | Paper reports 2,598 images, 13 plant species and up to 17 disease classes. Current repository tree contains 2,578 files in 28 class folders. | **Hold pending duplicate, label and rights review.** | Metadata audit found 12 exact duplicate groups, 11 crossing train/test and 9 with conflicting folder labels. README says images were scraped from the internet; underlying image rights are not individually verified. See [PlantDoc audit](PLANTDOC_AUDIT.md). |
| PlantVillage | 54,306 images across 14 crop species and 26 diseases. | **Research baseline only until rights review.** | Many images have controlled backgrounds and may not represent field photos. The registry records share-alike terms that need review before commercial use. Kaggle mirrors are not independent datasets and do not replace upstream licence checks. |

## Recommended sequence

1. Download only the selected source archives to local ml/data/raw/. Do not put image archives or model weights in Git.
2. Save the exact source URL, version, download date, licence text and citation alongside the local data. Keep the source registry accurate.
3. Inspect archive structure and metadata before writing a class mapping. Never infer disease labels from a folder name without checking the source's own label definition.
4. For Digital Green, use one record per unique image. Where several experts reviewed the same image, reconcile the labels or mark disagreements for expert review; never place duplicate reviews in different splits.
5. For Groundnut Koppal, inspect the workbook and file naming to identify original images and derived/cropped/augmented images. Assign the whole family to one split. If that relationship cannot be established, do not claim a plant-independent test split.
6. Run manifest validation, image-quality audit and near-duplicate screening. Manually review label conflicts and a sample of flagged and unflagged images.
7. Train a baseline only after the audit. Keep an independent source (preferably farmer-field photographs) untouched for final evaluation.
8. Record per-crop and per-condition metrics, class support, confusion matrix, abstention behaviour and failure examples. A single aggregate accuracy score is insufficient.

## Licensing and use controls

- A licence shown on a dataset card or repository is a starting point, not a legal opinion. Keep the original licence and attribution with the dataset.
- allowed_with_attribution means the source has an explicit permissive licence recorded in the registry; attribution and licence obligations still apply.
- legal_review_required and non_commercial_only sources must not enter a commercial-training manifest.
- A Kaggle upload or mirror must be checked separately. Do not infer that the uploader owns the underlying images or that a competition dataset can be reused outside its rules.
- Do not copy farmer identities, contact details, GPS, chat text or unrelated personal data into training metadata.
- Never use free-text advice fields as labels or training targets for treatment recommendations. The application will not generate pesticide or chemical prescriptions.

## Source references

- Digital Green, Crop Disease Expert Annotations: https://huggingface.co/datasets/DigiGreen/Crop_Disease_Images
- Manvikar and Reddy, Dataset of groundnut plant leaf images for classification and detection, Mendeley Data v3: https://data.mendeley.com/datasets/22p2vcbxfk/3; paper DOI: https://doi.org/10.1016/j.dib.2023.109185
- Singh et al., PlantDoc: A Dataset for Visual Plant Disease Detection, CoDS-COMAD 2020, DOI: https://doi.org/10.1145/3371158.3371196; repository: https://github.com/pratikkayal/PlantDoc-Dataset
- Mohanty et al., Using Deep Learning for Image-Based Plant Disease Detection, Frontiers in Plant Science 2016, DOI: https://doi.org/10.3389/fpls.2016.01419

## Current status

A controlled Digital Green snapshot was downloaded and checked in an earlier validation run. The snapshot contained 989 image files; all files decoded and there were no duplicate paths. The image-level annotation adapter accepted 872 records and sent 117 records to manual review because of conflicting or multi-diagnosis labels. The accepted records covered 223 crop-condition combinations, with a severe long tail: 153 combinations had only one or two images, 47 had three to nine, and 23 had ten or more.

Digital Green remains reserved for independent field-style evaluation, not baseline training. The 117 review records are not accepted labels. Near-duplicate screening, image-quality audit, EXIF review and human visual label review have not yet been completed. The raw archive and audit outputs are not stored in Git.

No training manifest or model checkpoint has been produced, and no model has been trained. The official PlantDoc repository tree has now been inspected at commit 5467f6012d78d1c446145d5f582da6096f852ae8. It contains 2,578 image files in 28 class folders, not the 2,598 / up-to-17-class summary in the paper abstract. A metadata-only audit found 12 exact duplicate groups; 11 cross train/test and 9 cross class labels. Its current supplied test split is not safe as an independent test set. The README describes internet-scraped images, so the repository CC BY 4.0 label is not enough to clear underlying image rights for commercial use. See [the PlantDoc audit](PLANTDOC_AUDIT.md).

Groundnut Koppal remains the first crop-specific candidate, but **training is on hold** after inspecting the supplied archive and workbook. All 10,361 JPEGs decode and the six archive class totals match the paper. The workbook has 10,360 rows, one archive image is missing a metadata row, 147 repeated File IDs (143 with conflicting labels), and no original-photo family identifier. Exact-byte screening found 10 duplicate groups, including eight cross-label healthy/nutrition-deficiency groups; none crossed the supplied train/test folders. Near-duplicate screening and source-family mapping are still required, so the supplied test split cannot yet be certified as leakage-resistant. See [the updated Groundnut audit](GROUNDNUT_DATASET_AUDIT.md). This is not a claim that any model is accurate or ready for farmer use.