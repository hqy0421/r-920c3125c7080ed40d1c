"""Planning for nested, single-fold signatures with millimetre trim geometry."""

from dataclasses import asdict, dataclass, replace

from .manuscript import Page, dimension, identifier

GRAIN_AXES = ("none", "width", "height")
FOLD_AXIS = "height"


@dataclass(frozen=True)
class Stock:
    name: str
    width: int
    height: int
    margin: int
    turn: str
    grain: str = "none"
    gripper: int = 0

    @classmethod
    def read(cls, record):
        stock = cls(
            identifier(record["name"], "stock name"),
            dimension(record["width"], "Stock width"),
            dimension(record["height"], "Stock height"),
            dimension(record["margin"], "Stock edge allowance"),
            record["turn"],
            record.get("grain", "none"),
            record.get("gripper", 0),
        )
        if stock.turn not in ("long", "short"):
            raise ValueError("Sheet turnover must be long or short")
        if stock.grain not in GRAIN_AXES:
            raise ValueError("Paper grain must be declared along the sheet width or height")
        if type(stock.gripper) is not int or not 0 <= stock.gripper <= 4000:
            raise ValueError("Gripper allowance must be an integer in 0..4000 mm")
        if 2 * stock.margin >= min(stock.width, stock.height):
            raise ValueError("Allowance leaves no printable area")
        if stock.gripper >= min(stock.width, stock.height):
            raise ValueError("Gripper allowance leaves no printable area")
        if stock.printable_height <= 0:
            raise ValueError("Gripper allowance leaves no printable area")
        return stock

    @property
    def printable_top(self):
        """Leading edge unavailable to artwork: the gripper strip or the allowance."""
        return max(self.margin, self.gripper)

    @property
    def printable_height(self):
        return self.height - self.printable_top - self.margin

    @property
    def fold_parallel_grain(self):
        """The single fold is vertical, so the grain must run along the sheet height."""
        return self.grain in ("none", FOLD_AXIS)

    @property
    def grain_label(self):
        return f"{self.grain}-run grain" if self.grain != "none" else "undeclared grain"

    @property
    def fold_detail(self):
        if self.grain == "none":
            return "Paper grain is not declared, so the fold cannot be verified against it."
        if self.grain == "width":
            return (
                f"Fold line at {self.width / 2:g} mm runs vertically, across the "
                f"width-run grain (running left to right)."
            )
        return f"Fold line at {self.width / 2:g} mm is parallel to the height-run grain."

    @property
    def gripper_detail(self):
        if self.gripper <= 0:
            return "No gripper strip is required on the leading edge."
        edge = "leading"
        if self.gripper <= self.margin:
            return f"Gripper strip of {self.gripper} mm on the {edge} edge clears the trim."
        return (
            f"Gripper strip of {self.gripper} mm on the {edge} edge leaves "
            f"{self.printable_height} mm for artwork."
        )

    def rotated(self):
        """The same physical sheet fed turned by 90 degrees for re-imposition."""
        flipped = {"width": "height", "height": "width", "none": "none"}[self.grain]
        return replace(self, width=self.height, height=self.width, grain=flipped)

    def record(self):
        """Stable snapshot; undeclared defaults stay out so old proofs keep their digest."""
        data = {
            "name": self.name, "width": self.width, "height": self.height,
            "margin": self.margin, "turn": self.turn,
        }
        if self.grain != "none":
            data["grain"] = self.grain
        if self.gripper:
            data["gripper"] = self.gripper
        return data


@dataclass(frozen=True)
class Rect:
    x: float
    y: float
    width: int
    height: int


@dataclass(frozen=True)
class Slot:
    binding: int
    number: int
    page: Page | None


@dataclass(frozen=True)
class Placement:
    panel: str
    slot: Slot
    trim: Rect | None
    rotation: int


@dataclass(frozen=True)
class Sheet:
    number: int
    front: tuple[Placement, ...]
    back: tuple[Placement, ...]


@dataclass(frozen=True)
class Signature:
    number: int
    first: int
    capacity: int
    stock: Stock
    slots: tuple[Slot, ...]
    sheets: tuple[Sheet, ...]

    def snapshot(self):
        return {
            "number": self.number, "first": self.first, "capacity": self.capacity,
            "stock": self.stock.record(),
            "pages": [slot.page.record() for slot in self.slots if slot.page is not None],
            "sheets": [
                {"number": sheet.number, "front": [placement_record(p) for p in sheet.front],
                 "back": [placement_record(p) for p in sheet.back]}
                for sheet in self.sheets
            ],
        }


@dataclass(frozen=True)
class Orientation:
    """One feed direction of the stock, checked before artwork may be signed."""

    label: str
    stock: Stock
    fold_ok: bool
    fold_detail: str
    gripper_ok: bool
    gripper_detail: str
    trim_ok: bool
    trim_issues: tuple[str, ...]

    @property
    def usable(self):
        return self.fold_ok and self.gripper_ok and self.trim_ok

    def blockers(self):
        if not self.fold_ok:
            return (self.fold_detail,)
        if not self.gripper_ok:
            return (self.gripper_detail,)
        return self.trim_issues


def placement_record(placement):
    slot = placement.slot
    return {
        "panel": placement.panel, "binding": slot.binding,
        "logical_page": slot.number if slot.page is not None else None,
        "page_id": slot.page.id if slot.page is not None else None,
        "revision": slot.page.revision if slot.page is not None else None,
        "trim": asdict(placement.trim) if placement.trim is not None else None,
        "rotation": placement.rotation,
    }


def validate_capacity(capacity):
    if type(capacity) is not int or capacity not in (4, 8, 12, 16):
        raise ValueError("Signature capacity must be 4, 8, 12 or 16")
    return capacity


def plan(pages, stock, capacity):
    validate_capacity(capacity)
    return tuple(
        impose_signature(index // capacity + 1, index + 1, pages[index:index + capacity], stock, capacity)
        for index in range(0, len(pages), capacity)
    )


def impose_signature(number, first, pages, stock, capacity):
    slots = tuple(
        Slot(index + 1, first + index, pages[index] if index < len(pages) else None)
        for index in range(capacity)
    )
    sheets = []
    for layer in range(capacity // 4):
        low, high = 2 * layer, capacity - 1 - 2 * layer
        front = build_side((slots[high], slots[low]), stock, rotation=0)
        back_slots = (slots[low + 1], slots[high - 1])
        rotation = 0
        if stock.turn == "short":
            back_slots = back_slots[::-1]
            rotation = 180
        sheets.append(Sheet(layer + 1, front, build_side(back_slots, stock, rotation)))
    return Signature(number, first, capacity, stock, slots, tuple(sheets))


def build_side(slots, stock, rotation):
    return tuple(
        Placement(panel, slot, trim_rect(panel, slot.page, stock), rotation)
        for panel, slot in zip(("left", "right"), slots)
    )


def trim_rect(panel, page, stock):
    if page is None:
        return None
    fold = stock.width / 2
    if panel == "left":
        center = (stock.margin + fold) / 2
    else:
        center = (fold + stock.width - stock.margin) / 2
    top, bottom = stock.printable_top, stock.height - stock.margin
    return Rect(center - page.width / 2, top + (bottom - top - page.height) / 2, page.width, page.height)


def trim_fits(placement, stock):
    rect = placement.trim
    if rect is None:
        return True
    fold = stock.width / 2
    left, right = (stock.margin, fold) if placement.panel == "left" else (fold, stock.width - stock.margin)
    return (
        left <= rect.x and rect.x + rect.width <= right
        and stock.printable_top <= rect.y and rect.y + rect.height <= stock.height - stock.margin
    )


def trim_issues(signature, stock=None):
    stock = stock or signature.stock
    issues = []
    for sheet in signature.sheets:
        for side in ("front", "back"):
            for placement in getattr(sheet, side):
                if not trim_fits(placement, stock):
                    page = placement.slot.number
                    issues.append(
                        f"Sheet {sheet.number} {side} {placement.panel}: page {page} trim "
                        "exceeds the printable panel"
                    )
    return tuple(issues)


def check_orientation(label, pages, stock, capacity, number=1):
    """Check fold/grain, gripper clearance and panel fit for one feed direction."""
    signature = impose_signature(number, 1, pages, stock, capacity)
    tallest = max((page.height for page in pages if page is not None), default=0)
    gripper_ok = tallest <= stock.printable_height
    if stock.gripper > stock.margin and not gripper_ok:
        gripper_detail = (
            f"Gripper strip of {stock.gripper} mm on the leading edge leaves "
            f"{stock.printable_height} mm; the tallest trim is {tallest} mm."
        )
    elif not gripper_ok:
        gripper_detail = (
            f"The sheet leaves {stock.printable_height} mm between allowances; "
            f"the tallest trim is {tallest} mm."
        )
    else:
        gripper_detail = stock.gripper_detail
    issues = () if not gripper_ok else trim_issues(signature)
    return Orientation(
        label, stock, stock.fold_parallel_grain, stock.fold_detail,
        gripper_ok, gripper_detail, not issues, issues,
    )


def signature_orientations(signature):
    """The current direction and the same sheet fed turned by 90 degrees."""
    pages = tuple(slot.page for slot in signature.slots if slot.page is not None)
    current = check_orientation(
        "As loaded", pages, signature.stock, signature.capacity, signature.number
    )
    rotated_stock = signature.stock.rotated()
    if rotated_stock == signature.stock:
        return (current,)
    alternate = check_orientation(
        "Rotated 90°", pages, rotated_stock, signature.capacity, signature.number
    )
    return (current, alternate)


def reading_order_issues(signature):
    """Both sides must carry every binding slot exactly once for the folded order."""
    seen = {}
    for sheet in signature.sheets:
        for side in ("front", "back"):
            for placement in getattr(sheet, side):
                seen.setdefault(placement.slot.binding, []).append((sheet.number, side, placement))
    issues = []
    for slot in signature.slots:
        uses = seen.get(slot.binding, [])
        if len(uses) != 1:
            issues.append(
                f"Binding slot {slot.binding} appears on {len(uses)} sides; "
                "the folded reading order cannot be cross-checked"
            )
            continue
        placement = uses[0][2]
        if slot.page is not None and placement.slot.number != slot.number:
            issues.append(
                f"Binding slot {slot.binding} carries page {placement.slot.number} "
                f"but the reading order expects page {slot.number}"
            )
        if placement.trim is None and slot.page is not None:
            issues.append(f"Binding slot {slot.binding} lost the trim rectangle")
    return tuple(issues)
