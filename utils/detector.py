import torch
import torch.serialization
from ultralytics.nn.tasks import DetectionModel

# PyTorch 2.6+ compatibility for trusted local model weights.
torch.serialization.add_safe_globals([DetectionModel])

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from ultralytics import YOLO
from collections import Counter
from math import hypot


# ============================================================
# 1. LOAD MODELS
# ============================================================

print("Loading EcoSort AI models...")

# Your custom 18-class TACO waste detector.
waste_model = YOLO("model/best_v2.pt")

# COCO pose model: detects people and estimates their wrists/elbows.
# Downloads yolov8s-pose.pt automatically on first run.
pose_model = YOLO("yolov8s-pose.pt")


# ============================================================
# 2. TACO CLASSES AND MATERIAL MAPPING
# ============================================================

# Class order MUST match data_v2.yaml / the trained model.
TACO_NAMES = [
    "Aluminium foil",
    "Bottle cap",
    "Bottle",
    "Broken glass",
    "Can",
    "Carton",
    "Cigarette",
    "Cup",
    "Lid",
    "Other litter",
    "Other plastic",
    "Paper",
    "Plastic bag - wrapper",
    "Plastic container",
    "Pop tab",
    "Straw",
    "Styrofoam piece",
    "Unlabeled litter",
]

TACO_TO_MATERIAL = {
    "aluminium foil": "metal",
    "bottle cap": "plastic",
    "bottle": "plastic",
    "broken glass": "glass",
    "can": "metal",
    "carton": "cardboard",
    "cigarette": "trash",
    "cup": "plastic",
    "lid": "plastic",
    "other litter": "trash",
    "other plastic": "plastic",
    "paper": "paper",
    "plastic bag - wrapper": "plastic",
    "plastic container": "plastic",
    "pop tab": "metal",
    "straw": "plastic",
    "styrofoam piece": "trash",
    "unlabeled litter": "trash",
}

BOX_COLORS = {
    "cardboard": (180, 120, 60, 235),
    "glass": (0, 160, 170, 235),
    "metal": (185, 170, 35, 235),
    "paper": (55, 110, 205, 235),
    "plastic": (210, 55, 55, 235),
    "trash": (75, 75, 75, 235),
}


# ============================================================
# 3. DETECTION SETTINGS
# ============================================================

# Lower candidate threshold helps small / partly occluded waste.
RAW_WASTE_CONFIDENCE = 0.10

# Ordinary waste away from a person.
WASTE_CONFIDENCE = 0.18

# A candidate over a person's body is accepted only when it is
# close to a wrist/hand AND has at least this confidence.
HANDHELD_MIN_CONFIDENCE = 0.32

# Slightly higher threshold for metal, as in your original code.
METAL_MIN_CONFIDENCE = 0.25

# Person pose threshold.
PERSON_CONFIDENCE = 0.30
KEYPOINT_CONFIDENCE = 0.20

# Inference settings.
IOU_THRESHOLD = 0.50
FULL_IMAGE_SIZE = 1280
TILE_IMAGE_SIZE = 960
TILE_SIZE = 768
TILE_OVERLAP = 0.25
MAX_DETECTIONS = 1000
MIN_BOX_AREA = 16
DUPLICATE_IOU = 0.50


# ============================================================
# 4. VALIDATE MODEL CLASSES
# ============================================================

if len(waste_model.names) != len(TACO_NAMES):
    raise ValueError(
        f"best_v2.pt contains {len(waste_model.names)} classes, "
        f"but this file expects {len(TACO_NAMES)}. "
        "Check the class order in data_v2.yaml."
    )

print("Waste model classes:", waste_model.names)
print("EcoSort AI models loaded.")


def prepare_image(image):
    if not isinstance(image, Image.Image):
        raise TypeError("Input must be a PIL Image.")
    return image.convert("RGB")


def get_taco_name(class_id):
    """Use model-stored class names when they match the TACO mapping."""
    names = waste_model.names
    model_name = names.get(class_id) if isinstance(names, dict) else names[class_id]
    normalized = str(model_name).strip().lower()

    if normalized in TACO_TO_MATERIAL:
        return normalized

    # Fallback is valid only if your model class order matches TACO_NAMES.
    if 0 <= class_id < len(TACO_NAMES):
        return TACO_NAMES[class_id].lower()
    return None


# ============================================================
# 5. GENERATE OVERLAPPING IMAGE TILES
# ============================================================

def generate_tiles(image, tile_size=TILE_SIZE, overlap=TILE_OVERLAP):
    img_w, img_h = image.size
    if img_w <= tile_size and img_h <= tile_size:
        return [(0, 0, image)]

    stride = max(1, int(tile_size * (1 - overlap)))

    def positions(length):
        if length <= tile_size:
            return [0]
        values = list(range(0, length - tile_size + 1, stride))
        last = length - tile_size
        if not values or values[-1] != last:
            values.append(last)
        return values

    tiles = []
    for y in positions(img_h):
        for x in positions(img_w):
            right = min(x + tile_size, img_w)
            bottom = min(y + tile_size, img_h)
            tiles.append((x, y, image.crop((x, y, right, bottom))))
    return tiles


# ============================================================
# 6. PERSON DETECTION + HAND / WRIST ZONES
# ============================================================

def detect_people_and_hand_zones(image, confidence=PERSON_CONFIDENCE):
    """
    Finds person bounding boxes and approximate hand regions.

    COCO pose keypoints:
      left elbow=7, right elbow=8, left wrist=9, right wrist=10.

    A detected waste box overlapping a person's body is ignored,
    unless it is close to one of the estimated hand/wrist regions.
    """
    image = prepare_image(image)
    img_array = np.asarray(image)

    results = pose_model.predict(
        source=img_array,
        conf=confidence,
        imgsz=960,
        iou=IOU_THRESHOLD,
        verbose=False,
    )

    people = []

    for result in results:
        if result.boxes is None or len(result.boxes) == 0:
            continue
        if result.keypoints is None:
            continue

        person_boxes = result.boxes.xyxy.cpu().numpy()
        keypoints_xy = result.keypoints.xy.cpu().numpy()

        if result.keypoints.conf is not None:
            keypoints_conf = result.keypoints.conf.cpu().numpy()
        else:
            # Some model/runtime combinations may not return per-keypoint confidence.
            keypoints_conf = np.ones(keypoints_xy.shape[:2], dtype=float)

        for person_index, person_box in enumerate(person_boxes):
            x1, y1, x2, y2 = map(int, person_box.tolist())
            person_box = [x1, y1, x2, y2]
            person_height = max(1, y2 - y1)

            # Hand zones scale with the person's size in the image.
            hand_radius = max(20.0, min(95.0, person_height * 0.11))
            extension_radius = max(18.0, min(80.0, person_height * 0.085))
            zones = []

            points = keypoints_xy[person_index]
            point_conf = keypoints_conf[person_index]

            # Each side: (elbow keypoint, wrist keypoint).
            for elbow_id, wrist_id in ((7, 9), (8, 10)):
                if wrist_id >= len(points) or elbow_id >= len(points):
                    continue
                if point_conf[wrist_id] < KEYPOINT_CONFIDENCE:
                    continue

                wrist_x, wrist_y = points[wrist_id]
                elbow_x, elbow_y = points[elbow_id]

                # Zone centred at the wrist / hand.
                zones.append({
                    "x": float(wrist_x),
                    "y": float(wrist_y),
                    "r": hand_radius,
                })

                # Extend the zone a little beyond the wrist in the
                # elbow-to-wrist direction, where a held object often sits.
                if point_conf[elbow_id] >= KEYPOINT_CONFIDENCE:
                    dx = float(wrist_x - elbow_x)
                    dy = float(wrist_y - elbow_y)
                    length = hypot(dx, dy)
                    if length > 1:
                        ux, uy = dx / length, dy / length
                        extension = person_height * 0.075
                        zones.append({
                            "x": float(wrist_x + ux * extension),
                            "y": float(wrist_y + uy * extension),
                            "r": extension_radius,
                        })

            people.append({
                "bbox": person_box,
                "hand_zones": zones,
            })

    print(f"People found: {len(people)}")
    return people


def box_overlaps_person(detection_box, person_box, threshold=0.20):
    """True when most of a waste candidate lies within a person's box."""
    x1, y1, x2, y2 = detection_box
    px1, py1, px2, py2 = person_box

    ix1 = max(x1, px1)
    iy1 = max(y1, py1)
    ix2 = min(x2, px2)
    iy2 = min(y2, py2)

    intersection = max(0, ix2 - ix1) * max(0, iy2 - iy1)
    detection_area = max(1, (x2 - x1) * (y2 - y1))
    overlap_ratio = intersection / detection_area

    center_x = (x1 + x2) / 2
    center_y = (y1 + y2) / 2
    center_inside = px1 <= center_x <= px2 and py1 <= center_y <= py2

    return center_inside or overlap_ratio >= threshold


def detection_is_near_hand(detection_box, hand_zones):
    """Check whether a detected item's box reaches a wrist/hand zone."""
    x1, y1, x2, y2 = detection_box

    for zone in hand_zones:
        cx = zone["x"]
        cy = zone["y"]
        radius = zone["r"]

        # Distance from the hand-zone centre to the nearest point
        # on the candidate bounding box.
        nearest_x = min(max(cx, x1), x2)
        nearest_y = min(max(cy, y1), y2)
        distance = hypot(cx - nearest_x, cy - nearest_y)

        if distance <= radius:
            return True

    return False


def filter_person_related_detections(detections, people):
    """
    Remove clothing/body false positives while retaining waste
    close to a person's hands.

    Waste outside a person bounding box remains eligible.
    Waste over a person's body is only retained when it is near
    a confident wrist/hand zone and passes a higher confidence gate.
    """
    if not people:
        return detections

    kept = []
    removed = 0

    for detection in detections:
        bbox = detection["bbox"]
        person_overlap = False
        near_any_hand = False

        for person in people:
            if box_overlaps_person(bbox, person["bbox"]):
                person_overlap = True
                if detection_is_near_hand(bbox, person["hand_zones"]):
                    near_any_hand = True
                # A box may overlap more than one person; check all.

        if not person_overlap:
            kept.append(detection)
            continue

        # A body/clothing detection is discarded unless it is near a hand.
        if near_any_hand and detection["confidence"] >= HANDHELD_MIN_CONFIDENCE:
            kept.append(detection)
        else:
            removed += 1

    print(f"Person/clothing-overlap candidates ignored: {removed}")
    return kept


# ============================================================
# 7. CONVERT MODEL BOXES TO ORIGINAL IMAGE COORDINATES
# ============================================================

def process_waste_result(
    result,
    offset_x,
    offset_y,
    img_w,
    img_h,
    final_confidence=WASTE_CONFIDENCE,
):
    detections = []

    if result.boxes is None:
        return detections

    for box in result.boxes:
        class_id = int(box.cls[0].cpu().item())
        confidence = float(box.conf[0].cpu().item())

        taco_name = get_taco_name(class_id)
        if taco_name is None:
            continue

        material = TACO_TO_MATERIAL.get(taco_name)
        if material is None:
            continue

        required_confidence = (
            max(final_confidence, METAL_MIN_CONFIDENCE)
            if material == "metal"
            else final_confidence
        )
        if confidence < required_confidence:
            continue

        x1, y1, x2, y2 = (
            box.xyxy[0].cpu().numpy().astype(int).tolist()
        )

        x1 += offset_x
        x2 += offset_x
        y1 += offset_y
        y2 += offset_y

        x1 = max(0, min(x1, img_w - 1))
        y1 = max(0, min(y1, img_h - 1))
        x2 = max(0, min(x2, img_w - 1))
        y2 = max(0, min(y2, img_h - 1))

        if max(0, x2 - x1) * max(0, y2 - y1) < MIN_BOX_AREA:
            continue

        taco_display_name = next(
            (name for name in TACO_NAMES if name.lower() == taco_name),
            TACO_NAMES[class_id],
        )

        detections.append({
            "bbox": [x1, y1, x2, y2],
            "label": material,
            "object_type": "waste",
            "taco_name": taco_display_name,
            "material": material,
            "class_id": class_id,
            "confidence": round(confidence, 3),
        })

    return detections


# ============================================================
# 8. DEDUPLICATE OVERLAPPING FULL-IMAGE / TILE PREDICTIONS
# ============================================================

def calculate_iou(box_a, box_b):
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b

    ix1 = max(ax1, bx1)
    iy1 = max(ay1, by1)
    ix2 = min(ax2, bx2)
    iy2 = min(ay2, by2)

    intersection = max(0, ix2 - ix1) * max(0, iy2 - iy1)
    area_a = max(0, ax2 - ax1) * max(0, ay2 - ay1)
    area_b = max(0, bx2 - bx1) * max(0, by2 - by1)
    union = area_a + area_b - intersection

    return intersection / union if union > 0 else 0.0


def remove_duplicate_detections(detections):
    detections = sorted(
        detections,
        key=lambda item: item["confidence"],
        reverse=True,
    )

    kept = []
    for detection in detections:
        is_duplicate = False

        for previous in kept:
            if detection["class_id"] != previous["class_id"]:
                continue

            if calculate_iou(detection["bbox"], previous["bbox"]) >= DUPLICATE_IOU:
                is_duplicate = True
                break

        if not is_duplicate:
            kept.append(detection)

    return kept


# ============================================================
# 9. MAIN DETECTION FUNCTION
# ============================================================

def detect_objects(image, conf_threshold=WASTE_CONFIDENCE):
    """
    Detect waste in normal images and human-containing images.

    Person bodies/clothing are filtered out. Waste near a person's
    wrists/hands can remain as a detection. People are never returned
    as EcoSort objects.
    """
    image = prepare_image(image)
    img_w, img_h = image.size
    img_array = np.asarray(image)

    print("\n========== ECOSORT SCAN ==========")
    print(f"Image size: {img_w} x {img_h}")

    # Identify person boxes and estimated hand zones first.
    people = detect_people_and_hand_zones(image)

    # Full-image inference.
    print("Running full-image waste detection...")
    full_results = waste_model.predict(
        source=img_array,
        conf=RAW_WASTE_CONFIDENCE,
        iou=IOU_THRESHOLD,
        imgsz=FULL_IMAGE_SIZE,
        augment=True,
        max_det=MAX_DETECTIONS,
        verbose=False,
    )

    detections = []
    for result in full_results:
        detections.extend(
            process_waste_result(
                result, 0, 0, img_w, img_h,
                final_confidence=conf_threshold,
            )
        )

    print(f"Full-image waste candidates: {len(detections)}")

    # Tile inference provides larger views of small waste objects.
    tiles = generate_tiles(image)
    print(f"Running tile detection on {len(tiles)} tile(s)...")

    for tile_index, (offset_x, offset_y, tile) in enumerate(tiles, start=1):
        print(f"  Tile {tile_index}/{len(tiles)}")

        tile_results = waste_model.predict(
            source=np.asarray(tile),
            conf=RAW_WASTE_CONFIDENCE,
            iou=IOU_THRESHOLD,
            imgsz=TILE_IMAGE_SIZE,
            max_det=500,
            verbose=False,
        )

        for result in tile_results:
            detections.extend(
                process_waste_result(
                    result,
                    offset_x,
                    offset_y,
                    img_w,
                    img_h,
                    final_confidence=conf_threshold,
                )
            )

    print(f"Candidates before deduplication: {len(detections)}")

    # Merge repeated detections from overlapping tiles.
    detections = remove_duplicate_detections(detections)

    # Remove clothing/body false positives but preserve items close to hands.
    detections = filter_person_related_detections(detections, people)

    print(f"Final waste objects: {len(detections)}")
    print("=================================\n")

    return detections


# ============================================================
# 10. SMALL, READABLE ANNOTATIONS
# ============================================================

def draw_boxes(image, detections):
    annotated = prepare_image(image).copy()
    if not detections:
        return annotated

    draw = ImageDraw.Draw(annotated, "RGBA")
    img_w, img_h = annotated.size
    min_dimension = min(img_w, img_h)

    font_size = max(10, min(14, int(min_dimension * 0.025)))
    try:
        font = ImageFont.truetype("arial.ttf", font_size)
    except Exception:
        try:
            font = ImageFont.truetype("DejaVuSans-Bold.ttf", font_size)
        except Exception:
            font = ImageFont.load_default()

    line_width = 2 if min_dimension >= 700 else 1
    pad_x, pad_y = 5, 3
    used_label_rects = []

    short_names = {
        "Aluminium foil": "Foil",
        "Bottle cap": "Cap",
        "Bottle": "Bottle",
        "Broken glass": "Glass",
        "Can": "Can",
        "Carton": "Carton",
        "Cigarette": "Cigarette",
        "Cup": "Cup",
        "Lid": "Lid",
        "Other litter": "Litter",
        "Other plastic": "Plastic",
        "Paper": "Paper",
        "Plastic bag - wrapper": "Bag",
        "Plastic container": "Container",
        "Pop tab": "Pop tab",
        "Straw": "Straw",
        "Styrofoam piece": "Styrofoam",
        "Unlabeled litter": "Litter",
    }

    for detection in sorted(detections, key=lambda d: d["confidence"], reverse=True):
        x1, y1, x2, y2 = detection["bbox"]
        material = detection["material"]
        color = BOX_COLORS.get(material, (70, 70, 70, 230))

        draw.rectangle(
            [x1, y1, x2, y2],
            outline=color,
            width=line_width,
        )

        taco_name = detection["taco_name"]
        short_name = short_names.get(taco_name, taco_name)
        label = f"{material.upper()} | {short_name} {round(detection['confidence'] * 100)}%"

        text_box = draw.textbbox((0, 0), label, font=font)
        text_w = text_box[2] - text_box[0]
        text_h = text_box[3] - text_box[1]
        label_w = min(img_w, text_w + 2 * pad_x)
        label_h = text_h + 2 * pad_y
        label_x = max(0, min(x1, img_w - label_w))

        candidate_ys = [y1 - label_h - 3, y1 + 3, y2 + 3]
        label_y = None

        for candidate_y in candidate_ys:
            candidate_y = max(0, min(candidate_y, img_h - label_h))
            rect = (label_x, candidate_y, label_x + label_w, candidate_y + label_h)
            overlap = any(
                not (rect[2] <= old[0] or rect[0] >= old[2] or
                     rect[3] <= old[1] or rect[1] >= old[3])
                for old in used_label_rects
            )
            if not overlap:
                label_y = candidate_y
                break

        if label_y is None:
            label_y = max(0, min(y1 - label_h - 3, img_h - label_h))

        used_label_rects.append(
            (label_x, label_y, label_x + label_w, label_y + label_h)
        )

        draw.rounded_rectangle(
            [label_x, label_y, label_x + label_w, label_y + label_h],
            radius=3,
            fill=color,
        )

        # Clip text to the available width.
        visible_label = label
        while visible_label and draw.textbbox((0, 0), visible_label, font=font)[2] > label_w - 2 * pad_x:
            visible_label = visible_label[:-1]
        if visible_label != label:
            visible_label = visible_label.rstrip() + "…"

        draw.text(
            (label_x + pad_x, label_y + pad_y - 1),
            visible_label,
            fill=(255, 255, 255, 255),
            font=font,
        )

    return annotated


# ============================================================
# 11. SCAN SUMMARY
# ============================================================

def get_scan_summary(detections):
    materials = ["cardboard", "glass", "metal", "paper", "plastic", "trash"]

    material_counts = Counter(d["material"] for d in detections)
    taco_counts = Counter(d["taco_name"] for d in detections)
    total = len(detections)

    return {
        "total_objects": total,
        "total_waste": total,
        "material_counts": {
            material: material_counts.get(material, 0)
            for material in materials
        },
        "taco_class_counts": dict(taco_counts),
        "waste_detected": total > 0,
        "message": (
            f"Detected {total} waste item(s)."
            if total else "No items detected."
        ),
    }


def scan_image(image):
    """Run detection, draw annotations and create the scan summary."""
    image = prepare_image(image)
    detections = detect_objects(image)
    annotated_image = draw_boxes(image, detections)
    summary = get_scan_summary(detections)
    return annotated_image, detections, summary


def print_scan_report(summary):
    print("\n========== ECOSORT AI SCAN REPORT ==========")
    print("Total objects:", summary["total_objects"])
    print("Total waste:", summary["total_waste"])
    print("\nMaterial-wise counts:")
    for material, count in summary["material_counts"].items():
        print(f"{material.upper():15s}: {count}")
    print("\nTACO class counts:")
    for name, count in summary["taco_class_counts"].items():
        print(f"{name:25s}: {count}")
    print("\nStatus:", summary["message"])
    print("============================================\n")


# ============================================================
# 12. OPTIONAL LOCAL TEST
# ============================================================

if __name__ == "__main__":
    test_image = Image.open("test_image.jpg")
    annotated, detections, summary = scan_image(test_image)
    annotated.save("ecosort_annotated.jpg")
    print_scan_report(summary)
    print("Saved: ecosort_annotated.jpg")
