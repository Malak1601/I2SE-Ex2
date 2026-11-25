"""Counting the people in a class photo, and comparing that with the check-ins.

Design (Strategy pattern): `HeadcountService` works with any `PeopleDetector`.
- `YoloPeopleDetector` runs the YOLO model locally: free, works offline, and the
  photo never leaves the lecturer's computer (privacy).
- Tests use a fake detector, so they do not need the 1.5 GB AI library.
Another detector (e.g. a cloud AI service) can be added without changing anything else.

Privacy: the photo is processed in memory and never saved; only the numbers are stored.

Settings were chosen by measurement on the lecturer's 21 class photos
(scripts/benchmark_headcount.py): at YOLO's default image size (640) the back rows
are too small and only about a third of the students are found; at 1920 the boxes
are almost all on real people, at ~1.4 s per photo on a laptop CPU.
"""
import io
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps, UnidentifiedImageError


@dataclass(frozen=True)
class Box:
    """One detected person: corners in pixels, and how sure the model is (0..1)."""
    x1: float
    y1: float
    x2: float
    y2: float
    confidence: float


@dataclass(frozen=True)
class HeadcountResult:
    count: int
    boxes: list[Box]
    seconds: float
    annotated_jpeg: bytes  # the photo with numbered boxes, shown once and not stored


class PhotoError(ValueError):
    """The upload is not a usable photo. The message is safe to show."""


class DetectorUnavailable(RuntimeError):
    """The AI model could not be loaded (e.g. the library is not installed)."""


# ----- detectors -------------------------------------------------------------
class PeopleDetector(ABC):
    @abstractmethod
    def detect(self, image: Image.Image) -> list[Box]:
        """Return a box for every person in the image."""


class YoloPeopleDetector(PeopleDetector):
    PERSON = 0  # class id of "person" in the COCO dataset YOLO was trained on

    def __init__(self, model_path: str, image_size: int = 1920, confidence: float = 0.25):
        self.model_path = model_path
        self.image_size = image_size
        self.confidence = confidence
        self._model = None
        self._lock = threading.Lock()  # one photo at a time; the model is not thread-safe

    def _load(self):
        # Imported here, not at the top: the library is large and slow to import,
        # and the rest of the app must keep working even if it is not installed.
        try:
            from ultralytics import YOLO
        except ImportError as e:
            raise DetectorUnavailable(
                "Photo counting needs the 'ultralytics' package (see README).") from e
        Path(self.model_path).parent.mkdir(parents=True, exist_ok=True)
        return YOLO(self.model_path)  # downloads the model file the first time

    def detect(self, image: Image.Image) -> list[Box]:
        with self._lock:
            if self._model is None:
                self._model = self._load()
            result = self._model.predict(image, imgsz=self.image_size, conf=self.confidence,
                                         classes=[self.PERSON], verbose=False)[0]
        return [Box(*xyxy, confidence=conf)
                for xyxy, conf in zip(result.boxes.xyxy.tolist(), result.boxes.conf.tolist())]


# ----- the service -----------------------------------------------------------
class HeadcountService:
    MAX_PIXELS = 50_000_000  # refuse absurdly large images (protects memory)

    def __init__(self, detector: PeopleDetector):
        self._detector = detector

    def count(self, photo_bytes: bytes) -> HeadcountResult:
        image = self._open(photo_bytes)
        start = time.perf_counter()
        boxes = self._detector.detect(image)
        seconds = time.perf_counter() - start
        return HeadcountResult(len(boxes), boxes, seconds, self._annotate(image, boxes))

    def _open(self, photo_bytes: bytes) -> Image.Image:
        if not photo_bytes:
            raise PhotoError("No photo was uploaded.")
        try:
            image = Image.open(io.BytesIO(photo_bytes))  # reads only the header (size, format)
            if image.width * image.height > self.MAX_PIXELS:
                raise PhotoError("This photo is too large.")
            image.load()                                  # now decode the pixels
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
            raise PhotoError("This file is not a photo we can read (use JPG or PNG).") from None
        # Phones save the rotation separately (EXIF); apply it so people are upright.
        return ImageOps.exif_transpose(image).convert("RGB")

    @staticmethod
    def _annotate(image: Image.Image, boxes: list[Box]) -> bytes:
        image = image.copy()
        draw = ImageDraw.Draw(image)
        width = max(2, image.width // 400)
        for i, b in enumerate(boxes, 1):
            draw.rectangle((b.x1, b.y1, b.x2, b.y2), outline=(230, 30, 30), width=width)
            draw.text((b.x1 + width + 2, b.y1 + width), str(i), fill=(255, 235, 0))
        image.thumbnail((1600, 1600))  # smaller to send back to the browser
        out = io.BytesIO()
        image.save(out, format="JPEG", quality=80)
        return out.getvalue()


# ----- comparing the photo with the check-ins --------------------------------
OK = "ok"
MORE_CHECKINS = "more_checkins"    # more check-ins than people: someone may have checked in a friend
FEWER_CHECKINS = "fewer_checkins"  # more people than check-ins: some students have not checked in yet


@dataclass(frozen=True)
class PhotoComparison:
    people_in_photo: int
    checked_in: int
    tolerance: int
    verdict: str

    @property
    def difference(self) -> int:
        return self.checked_in - self.people_in_photo


def compare(people_in_photo: int, checked_in: int, tolerance_percent: float = 10.0) -> PhotoComparison:
    """Is the number of check-ins believable, given the photo?

    A photo never shows everyone perfectly (people hidden behind others, cut off at
    the edges), so small differences are accepted: at least 2 people, or
    `tolerance_percent` of the larger number.
    The result is only a warning for the lecturer: it never removes anyone.
    """
    tolerance = max(2, round(max(people_in_photo, checked_in) * tolerance_percent / 100))
    diff = checked_in - people_in_photo
    if diff > tolerance:
        verdict = MORE_CHECKINS
    elif -diff > tolerance:
        verdict = FEWER_CHECKINS
    else:
        verdict = OK
    return PhotoComparison(people_in_photo, checked_in, tolerance, verdict)
