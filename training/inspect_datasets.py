
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent.parent
DATASETS = ROOT / "DATASETS"


def inspect_dataset(name, image_dir, label_dir):
    print(f"\n{'=' * 50}")
    print(f" DATASET: {name}")
    print(f"{'=' * 50}")

    if not image_dir.exists() or not label_dir.exists():
        print("ERROR: Image or label directory not found.")
        return

    images = {
        p.stem: p
        for p in image_dir.iterdir()
        if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png"}
    }

    labels = {
        p.stem: p
        for p in label_dir.iterdir()
        if p.is_file() and p.suffix.lower() == ".txt"
    }

    image_ids = set(images)
    label_ids = set(labels)

    print(f"Images found: {len(images)}")
    print(f"Labels found: {len(labels)}")
    print(f"Images without labels: {len(image_ids - label_ids)}")
    print(f"Labels without images: {len(label_ids - image_ids)}")

    class_counts = Counter()
    annotation_count = 0
    empty_labels = 0
    invalid_lines = 0

    for image_id in image_ids & label_ids:
        try:
            lines = labels[image_id].read_text(encoding="utf-8").splitlines()

            if not any(line.strip() for line in lines):
                empty_labels += 1

            for line in lines:
                if not line.strip():
                    continue

                values = line.split()

                if len(values) != 5:
                    invalid_lines += 1
                    continue

                try:
                    class_id = int(values[0])
                    coordinates = [float(v) for v in values[1:]]

                    if class_id < 0 or any(
                        not 0 <= value <= 1 for value in coordinates
                    ):
                        invalid_lines += 1
                        continue

                    class_counts[class_id] += 1
                    annotation_count += 1

                except ValueError:
                    invalid_lines += 1

        except OSError:
            invalid_lines += 1

    print(f"Matched image-label pairs: {len(image_ids & label_ids)}")
    print(f"Empty label files: {empty_labels}")
    print(f"Total valid annotations: {annotation_count}")
    print(f"Invalid annotation lines: {invalid_lines}")

    print("\nAnnotations by class ID:")

    for class_id, count in sorted(class_counts.items()):
        print(f"  Class {class_id}: {count}")


def main():
    inspect_dataset(
        "CUBIT TRAIN",
        DATASETS / "CUBIT/images/train2017",
        DATASETS / "CUBIT/labels/train2017"
    )

    inspect_dataset(
        "CUBIT VALIDATION",
        DATASETS / "CUBIT/images/val2017",
        DATASETS / "CUBIT/labels/val2017"
    )

    inspect_dataset(
        "MBDD2025",
        DATASETS / "MBDD2025/JPEGImages",
        DATASETS / "MBDD2025/Labels"
    )


if __name__ == "__main__":
    main()
